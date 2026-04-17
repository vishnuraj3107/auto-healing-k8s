"""
Unit Tests — Auto-Healer
Author: Vishnu Raj
"""

import pytest
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

from pod_healer      import PodHealer
from notifier        import SlackNotifier
from incident_logger import IncidentLogger
from metrics         import HealerMetrics


@pytest.fixture
def components():
    notifier = SlackNotifier("")          # no webhook — silent
    logger_i = IncidentLogger()
    metrics  = HealerMetrics()
    return notifier, logger_i, metrics


@pytest.fixture
def healer(components):
    notifier, logger_i, metrics = components
    return PodHealer(
        notifier=notifier,
        incident_logger=logger_i,
        metrics=metrics,
        crash_threshold=3,
        dry_run=True                      # always dry-run in tests
    )


def make_pod(name="test-pod", namespace="default",
             phase="Running", restart_count=0, reason=None):
    """Helper to create a mock pod object."""
    pod = MagicMock()
    pod.metadata.name      = name
    pod.metadata.namespace = namespace
    pod.status.phase       = phase

    cs = MagicMock()
    cs.restart_count = restart_count
    cs.state.waiting.reason    = reason
    cs.last_state.terminated   = None
    pod.status.container_statuses = [cs]
    pod.metadata.creation_timestamp = datetime.now(timezone.utc)
    return pod


class TestPodHealer:

    def test_healthy_pod_no_issue(self, healer):
        pod = make_pod(restart_count=0, reason="")
        assert healer._detect_issue(pod) is None

    def test_crashloop_detected(self, healer):
        pod = make_pod(restart_count=5, reason="CrashLoopBackOff")
        issue = healer._detect_issue(pod)
        assert issue is not None
        assert "CrashLoopBackOff" in issue

    def test_below_threshold_no_heal(self, healer):
        pod = make_pod(restart_count=2, reason="CrashLoopBackOff")
        issue = healer._detect_issue(pod)
        assert issue is None

    def test_image_pull_detected(self, healer):
        pod = make_pod(restart_count=0, reason="ImagePullBackOff")
        issue = healer._detect_issue(pod)
        assert issue is not None
        assert "ImagePullBackOff" in issue

    def test_skip_kube_system(self, healer):
        pod = make_pod(namespace="kube-system")
        assert healer._should_skip(pod) is True

    def test_dry_run_restart(self, healer):
        pod = make_pod(name="crash-pod", namespace="staging",
                       restart_count=5, reason="CrashLoopBackOff")
        result = healer._restart_pod(pod)
        assert "DRY-RUN" in result


class TestSlackNotifier:

    def test_no_webhook_no_crash(self):
        n = SlackNotifier("")
        # Should not raise even without webhook
        n.send_pod_alert("ns", "pod", "issue", "action")

    def test_send_calls_requests(self):
        with patch("notifier.requests.post") as mock_post:
            mock_post.return_value.status_code = 200
            n = SlackNotifier("https://hooks.slack.com/fake")
            n.send_pod_alert("prod", "web-pod", "CrashLoop", "restarted")
            mock_post.assert_called_once()
