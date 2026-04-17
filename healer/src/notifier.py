"""
Slack Notifier
Author: Vishnu Raj
Sends real-time healing alerts to Slack with full context
"""

import logging
import requests
import json
from datetime import datetime, timezone

logger = logging.getLogger("notifier")


class SlackNotifier:
    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url
        self.enabled     = bool(webhook_url)

        if not self.enabled:
            logger.warning("Slack webhook URL not set — alerts will be logged only.")

    def send_pod_alert(self, namespace, pod_name, issue, action, dry_run=False):
        """Send a pod healing alert to Slack."""
        emoji  = "🔧" if "DRY-RUN" not in action else "🧪"
        status = "✅ Remediation applied" if "DRY-RUN" not in action else "🧪 Dry-run — no changes made"

        text = (
            f"{emoji} *[AUTO-HEALER] Pod Issue Detected & Handled*\n"
            f"{'━' * 40}\n"
            f"*Namespace* : `{namespace}`\n"
            f"*Pod*       : `{pod_name}`\n"
            f"*Issue*     : `{issue}`\n"
            f"*Action*    : {action}\n"
            f"*Time*      : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
            f"*Status*    : {status}\n"
            f"{'━' * 40}"
        )
        self._send(text)

    def send_node_alert(self, node_name, issue, action, dry_run=False):
        """Send a node healing alert to Slack."""
        emoji  = "🖥️"
        status = "✅ Action taken" if "DRY-RUN" not in action else "🧪 Dry-run only"

        text = (
            f"{emoji} *[AUTO-HEALER] Node Issue Detected*\n"
            f"{'━' * 40}\n"
            f"*Node*   : `{node_name}`\n"
            f"*Issue*  : `{issue}`\n"
            f"*Action* : {action}\n"
            f"*Time*   : {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}\n"
            f"*Status* : {status}\n"
            f"{'━' * 40}"
        )
        self._send(text)

    def _send(self, text: str):
        """Post message to Slack webhook."""
        logger.info(f"[ALERT] {text.splitlines()[0]}")

        if not self.enabled:
            logger.info(f"[SLACK-DISABLED] Message:\n{text}")
            return

        try:
            response = requests.post(
                self.webhook_url,
                data=json.dumps({"text": text}),
                headers={"Content-Type": "application/json"},
                timeout=5
            )
            if response.status_code != 200:
                logger.error(f"Slack returned {response.status_code}: {response.text}")
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")
