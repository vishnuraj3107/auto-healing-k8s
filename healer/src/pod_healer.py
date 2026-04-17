"""
Pod Healer
Author: Vishnu Raj
Detects CrashLoopBackOff and Failed pods, remediates automatically
"""

import logging
from datetime import datetime, timezone, timedelta
from kubernetes import client

logger = logging.getLogger("pod-healer")


class PodHealer:
    def __init__(self, notifier, incident_logger, metrics,
                 crash_threshold=3, dry_run=False):
        self.v1              = client.CoreV1Api()
        self.apps_v1         = client.AppsV1Api()
        self.notifier        = notifier
        self.incident_logger = incident_logger
        self.metrics         = metrics
        self.crash_threshold = crash_threshold
        self.dry_run         = dry_run
        self._recently_healed = {}   # pod_name → last_heal_time

    def run(self):
        """Main entry — scan all namespaces for unhealthy pods."""
        pods = self.v1.list_pod_for_all_namespaces(watch=False)
        healed = 0

        for pod in pods.items:
            if self._should_skip(pod):
                continue

            issue = self._detect_issue(pod)
            if issue:
                success = self._remediate(pod, issue)
                if success:
                    healed += 1

        if healed:
            logger.info(f"Healed {healed} pod(s) this cycle.")
        else:
            logger.info("All pods healthy. No action required.")

    def _should_skip(self, pod):
        """Skip system pods and recently healed pods."""
        ns = pod.metadata.namespace

        # Skip kube-system except our own healer
        if ns in ("kube-system", "kube-public", "kube-node-lease"):
            return True

        # Skip if healed in last 5 minutes (avoid heal loops)
        key = f"{ns}/{pod.metadata.name}"
        if key in self._recently_healed:
            elapsed = datetime.now(timezone.utc) - self._recently_healed[key]
            if elapsed < timedelta(minutes=5):
                return True

        return False

    def _detect_issue(self, pod):
        """Return issue type string if pod is unhealthy, else None."""
        phase = pod.status.phase

        # Check container statuses
        if not pod.status.container_statuses:
            return None

        for cs in pod.status.container_statuses:
            # CrashLoopBackOff
            if (cs.state and cs.state.waiting and
                    cs.state.waiting.reason == "CrashLoopBackOff"):
                if cs.restart_count >= self.crash_threshold:
                    return f"CrashLoopBackOff (restarts: {cs.restart_count})"

            # OOMKilled
            if (cs.last_state and cs.last_state.terminated and
                    cs.last_state.terminated.reason == "OOMKilled"):
                return "OOMKilled"

            # ImagePullBackOff
            if (cs.state and cs.state.waiting and
                    cs.state.waiting.reason in ("ImagePullBackOff", "ErrImagePull")):
                return cs.state.waiting.reason

        # Pending for more than 10 minutes
        if phase == "Pending" and pod.metadata.creation_timestamp:
            age = datetime.now(timezone.utc) - pod.metadata.creation_timestamp
            if age > timedelta(minutes=10):
                return f"Pending too long ({int(age.total_seconds() / 60)} min)"

        return None

    def _remediate(self, pod, issue):
        """Take healing action based on issue type."""
        name      = pod.metadata.name
        namespace = pod.metadata.namespace
        key       = f"{namespace}/{name}"

        logger.warning(f"[HEALING] {key} — Issue: {issue}")

        try:
            if "CrashLoopBackOff" in issue or "OOMKilled" in issue:
                action = self._restart_pod(pod)
            elif "ImagePullBackOff" in issue or "ErrImagePull" in issue:
                action = "Skipped — image pull issue requires manual fix"
                logger.warning(f"  {key}: ImagePullBackOff — alerting only, no auto-fix")
            elif "Pending" in issue:
                action = "Slack alert sent — pending pod may need node resources"
            else:
                action = "Unknown issue — alert sent"

            # Record heal time to prevent re-healing too quickly
            self._recently_healed[key] = datetime.now(timezone.utc)

            # Send Slack alert
            self.notifier.send_pod_alert(
                namespace=namespace,
                pod_name=name,
                issue=issue,
                action=action,
                dry_run=self.dry_run
            )

            # Log incident
            self.incident_logger.log(
                resource_type="Pod",
                resource_name=key,
                issue=issue,
                action=action
            )

            # Increment Prometheus counter
            self.metrics.pods_restarted.inc()
            self.metrics.actions_total.labels(
                action_type="pod_restart",
                namespace=namespace
            ).inc()

            return True

        except Exception as e:
            logger.error(f"Failed to remediate {key}: {e}", exc_info=True)
            return False

    def _restart_pod(self, pod):
        """Delete pod so Kubernetes recreates it fresh."""
        name      = pod.metadata.name
        namespace = pod.metadata.namespace

        if self.dry_run:
            logger.info(f"  [DRY-RUN] Would delete pod {namespace}/{name}")
            return "DRY-RUN: Pod would be deleted and rescheduled"

        self.v1.delete_namespaced_pod(
            name=name,
            namespace=namespace,
            body=client.V1DeleteOptions(grace_period_seconds=0)
        )
        logger.info(f"  Deleted pod {namespace}/{name} — K8s will recreate it.")
        return "Pod deleted and rescheduled by Kubernetes"
