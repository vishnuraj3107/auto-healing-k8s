"""
Node Healer
Author: Vishnu Raj
Detects overloaded/unhealthy nodes and takes corrective action
"""

import logging
import requests
import os
from datetime import datetime, timezone, timedelta
from kubernetes import client

logger = logging.getLogger("node-healer")

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://prometheus-operated.monitoring:9090")


class NodeHealer:
    def __init__(self, notifier, incident_logger, metrics,
                 cpu_threshold=80.0, dry_run=False):
        self.v1              = client.CoreV1Api()
        self.notifier        = notifier
        self.incident_logger = incident_logger
        self.metrics         = metrics
        self.cpu_threshold   = cpu_threshold
        self.dry_run         = dry_run
        self._cordoned_nodes = set()

    def run(self):
        """Scan all nodes for health issues."""
        nodes = self.v1.list_node()

        for node in nodes.items:
            name = node.metadata.name

            # Check node conditions
            issue = self._detect_node_issue(node)
            if issue:
                self._remediate_node(node, issue)
                continue

            # Check CPU via Prometheus
            cpu = self._get_node_cpu(name)
            if cpu is not None and cpu > self.cpu_threshold:
                self._handle_high_cpu(node, cpu)

    def _detect_node_issue(self, node):
        """Check Kubernetes node conditions."""
        if not node.status.conditions:
            return None

        for condition in node.status.conditions:
            # Node is NotReady
            if condition.type == "Ready" and condition.status != "True":
                return f"NodeNotReady (status: {condition.status})"
            # Disk pressure
            if condition.type == "DiskPressure" and condition.status == "True":
                return "DiskPressure"
            # Memory pressure
            if condition.type == "MemoryPressure" and condition.status == "True":
                return "MemoryPressure"
            # PID pressure
            if condition.type == "PIDPressure" and condition.status == "True":
                return "PIDPressure"

        return None

    def _get_node_cpu(self, node_name):
        """Query Prometheus for node CPU usage percentage."""
        query = (
            f'100 - (avg by(instance) '
            f'(rate(node_cpu_seconds_total{{mode="idle",instance=~"{node_name}.*"}}[5m])) * 100)'
        )
        try:
            response = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query",
                params={"query": query},
                timeout=5
            )
            data = response.json()
            results = data.get("data", {}).get("result", [])
            if results:
                return float(results[0]["value"][1])
        except Exception as e:
            logger.debug(f"Could not fetch CPU for {node_name}: {e}")
        return None

    def _handle_high_cpu(self, node, cpu_percent):
        """Handle node with high CPU usage."""
        name = node.metadata.name
        logger.warning(f"[NODE] {name} CPU at {cpu_percent:.1f}% (threshold: {self.cpu_threshold}%)")

        # If critically high (>95%), cordon the node
        if cpu_percent > 95.0 and name not in self._cordoned_nodes:
            action = self._cordon_node(node)
        else:
            action = f"CPU at {cpu_percent:.1f}% — autoscaling triggered via annotation"
            self._trigger_autoscaler(node)

        self.notifier.send_node_alert(
            node_name=name,
            issue=f"High CPU: {cpu_percent:.1f}%",
            action=action,
            dry_run=self.dry_run
        )
        self.incident_logger.log(
            resource_type="Node",
            resource_name=name,
            issue=f"CPU={cpu_percent:.1f}%",
            action=action
        )
        self.metrics.actions_total.labels(
            action_type="node_cpu_action",
            namespace="cluster"
        ).inc()

    def _remediate_node(self, node, issue):
        """Cordon unhealthy node and alert."""
        name = node.metadata.name
        logger.warning(f"[NODE] {name} — Issue: {issue}")

        action = self._cordon_node(node)

        self.notifier.send_node_alert(
            node_name=name,
            issue=issue,
            action=action,
            dry_run=self.dry_run
        )
        self.incident_logger.log(
            resource_type="Node",
            resource_name=name,
            issue=issue,
            action=action
        )
        self.metrics.nodes_cordoned.inc()

    def _cordon_node(self, node):
        """Mark node as unschedulable to stop new pod placement."""
        name = node.metadata.name

        if self.dry_run:
            logger.info(f"  [DRY-RUN] Would cordon node {name}")
            return f"DRY-RUN: Node {name} would be cordoned"

        if name in self._cordoned_nodes:
            return f"Node {name} already cordoned"

        body = {"spec": {"unschedulable": True}}
        self.v1.patch_node(name, body)
        self._cordoned_nodes.add(name)
        logger.info(f"  Cordoned node {name} — no new pods will be scheduled here.")
        return f"Node cordoned — new pods will be scheduled on healthy nodes"

    def _trigger_autoscaler(self, node):
        """Add annotation to signal cluster autoscaler to provision new node."""
        if self.dry_run:
            return

        body = {
            "metadata": {
                "annotations": {
                    "cluster-autoscaler.kubernetes.io/scale-down-disabled": "true"
                }
            }
        }
        try:
            self.v1.patch_node(node.metadata.name, body)
        except Exception as e:
            logger.debug(f"Autoscaler annotation failed: {e}")
