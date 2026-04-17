"""
Incident Logger
Author: Vishnu Raj
Logs every healing action with timestamp for audit trail
"""

import logging
import json
import os
from datetime import datetime, timezone

logger = logging.getLogger("incident-logger")

LOG_FILE = os.getenv("INCIDENT_LOG_FILE", "/var/log/incidents.jsonl")


class IncidentLogger:
    def __init__(self):
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

    def log(self, resource_type: str, resource_name: str,
            issue: str, action: str):
        """Write structured incident log entry."""
        entry = {
            "timestamp":     datetime.now(timezone.utc).isoformat(),
            "resource_type": resource_type,
            "resource_name": resource_name,
            "issue":         issue,
            "action":        action,
        }

        # Append to JSONL file
        try:
            with open(LOG_FILE, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            logger.error(f"Failed to write incident log: {e}")

        logger.info(
            f"[INCIDENT] {resource_type} {resource_name} | "
            f"Issue: {issue} | Action: {action}"
        )
