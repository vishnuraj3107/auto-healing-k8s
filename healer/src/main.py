"""
Auto-Healing Kubernetes Infrastructure
Author: Vishnu Raj
Entry point — runs the healing loop every 30 seconds
"""

import time
import logging
import os
import signal
import sys
from kubernetes import config as k8s_config

from pod_healer    import PodHealer
from node_healer   import NodeHealer
from notifier      import SlackNotifier
from incident_logger import IncidentLogger
from metrics       import HealerMetrics

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("/var/log/auto-healer.log")
    ]
)
logger = logging.getLogger("auto-healer")

# ── Config ────────────────────────────────────────────────────────────────────
HEAL_INTERVAL_SECONDS  = int(os.getenv("HEAL_INTERVAL", "30"))
DRY_RUN                = os.getenv("DRY_RUN", "false").lower() == "true"
SLACK_WEBHOOK_URL      = os.getenv("SLACK_WEBHOOK_URL", "")
CRASH_RESTART_THRESHOLD = int(os.getenv("CRASH_RESTART_THRESHOLD", "3"))
CPU_THRESHOLD_PERCENT  = float(os.getenv("CPU_THRESHOLD_PERCENT", "80.0"))


def load_k8s_config():
    """Load in-cluster config if running in K8s, else use local kubeconfig."""
    try:
        k8s_config.load_incluster_config()
        logger.info("Loaded in-cluster Kubernetes config.")
    except k8s_config.ConfigException:
        k8s_config.load_kube_config()
        logger.info("Loaded local kubeconfig.")


def signal_handler(sig, frame):
    logger.info("Shutting down auto-healer gracefully...")
    sys.exit(0)


def main():
    logger.info("=" * 60)
    logger.info("  Auto-Healing Kubernetes Infrastructure — Starting")
    logger.info(f"  Heal interval : {HEAL_INTERVAL_SECONDS}s")
    logger.info(f"  Dry-run mode  : {DRY_RUN}")
    logger.info(f"  Crash threshold: {CRASH_RESTART_THRESHOLD} restarts")
    logger.info(f"  CPU threshold  : {CPU_THRESHOLD_PERCENT}%")
    logger.info("=" * 60)

    # Graceful shutdown on SIGTERM (Kubernetes sends this on pod deletion)
    signal.signal(signal.SIGTERM, signal_handler)
    signal.signal(signal.SIGINT,  signal_handler)

    load_k8s_config()

    # Initialise components
    metrics  = HealerMetrics()
    logger_i = IncidentLogger()
    notifier = SlackNotifier(SLACK_WEBHOOK_URL)

    pod_healer  = PodHealer(
        notifier=notifier,
        incident_logger=logger_i,
        metrics=metrics,
        crash_threshold=CRASH_RESTART_THRESHOLD,
        dry_run=DRY_RUN
    )
    node_healer = NodeHealer(
        notifier=notifier,
        incident_logger=logger_i,
        metrics=metrics,
        cpu_threshold=CPU_THRESHOLD_PERCENT,
        dry_run=DRY_RUN
    )

    metrics.start_server(port=8080)
    logger.info("Prometheus metrics server started on :8080/metrics")

    # ── Main healing loop ──────────────────────────────────────────────────
    cycle = 0
    while True:
        cycle += 1
        logger.info(f"── Healing cycle #{cycle} ──────────────────────────")

        try:
            pod_healer.run()
        except Exception as e:
            logger.error(f"Pod healer error: {e}", exc_info=True)

        try:
            node_healer.run()
        except Exception as e:
            logger.error(f"Node healer error: {e}", exc_info=True)

        logger.info(f"Cycle #{cycle} complete. Sleeping {HEAL_INTERVAL_SECONDS}s...")
        time.sleep(HEAL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
