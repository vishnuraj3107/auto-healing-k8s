"""
Prometheus Metrics
Author: Vishnu Raj
Custom metrics exposed by the auto-healer
"""

from prometheus_client import Counter, Gauge, start_http_server


class HealerMetrics:
    def __init__(self):
        self.actions_total = Counter(
            "healer_actions_total",
            "Total number of healing actions taken",
            ["action_type", "namespace"]
        )
        self.pods_restarted = Counter(
            "healer_pods_restarted_total",
            "Total pods automatically restarted"
        )
        self.nodes_cordoned = Counter(
            "healer_nodes_cordoned_total",
            "Total nodes cordoned due to health issues"
        )
        self.incidents_active = Gauge(
            "healer_incidents_active",
            "Number of currently active incidents"
        )

    def start_server(self, port=8080):
        start_http_server(port)
