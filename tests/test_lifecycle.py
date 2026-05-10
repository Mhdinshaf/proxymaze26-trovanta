"""
End-to-end alert lifecycle tests.

Tests the full fire → resolve → re-breach cycle by directly manipulating
proxy state and calling the alerting evaluator, verifying the exact behavior
required by the spec.
"""

import pytest

from app.config import ALERT_THRESHOLD
from app.services.alerting import evaluate_alerts
from app.state import ProxyEntry, app_state
from app.utils import utc_now


def _add_proxies(count: int, down_count: int = 0) -> None:
    """Helper: add N proxies, first `down_count` are down, rest up."""
    for i in range(count):
        pid = f"px-{i + 1:03d}"
        status = "down" if i < down_count else "up"
        app_state.proxies[pid] = ProxyEntry(
            id=pid,
            url=f"https://provider.example/proxy/{pid}",
            status=status,
            last_checked_at=utc_now(),
        )


class TestAlertLifecycle:
    """Tests for the alert lifecycle state machine."""

    def test_no_alert_when_healthy(self):
        """No alert fires when failure rate < threshold."""
        _add_proxies(10, down_count=1)  # 10% failure
        event, alert = evaluate_alerts(app_state)
        assert event is None
        assert alert is None
        assert app_state.active_alert is None

    def test_fire_alert_at_threshold(self):
        """Alert fires when failure rate reaches exactly 0.20."""
        _add_proxies(10, down_count=2)  # 20% failure
        event, alert = evaluate_alerts(app_state)
        assert event == "alert.fired"
        assert alert is not None
        assert alert.status == "active"
        assert alert.failure_rate >= ALERT_THRESHOLD
        assert alert.failed_proxies == 2
        assert len(alert.failed_proxy_ids) == 2
        assert app_state.active_alert is alert
        assert len(app_state.alerts) == 1

    def test_fire_alert_above_threshold(self):
        """Alert fires when failure rate > 0.20."""
        _add_proxies(10, down_count=5)  # 50% failure
        event, alert = evaluate_alerts(app_state)
        assert event == "alert.fired"
        assert alert.failure_rate == 0.5

    def test_no_duplicate_fire(self):
        """Continuous breach does not produce duplicate active alerts."""
        _add_proxies(10, down_count=3)
        event1, alert1 = evaluate_alerts(app_state)
        assert event1 == "alert.fired"

        # Another evaluation with breach still active
        event2, alert2 = evaluate_alerts(app_state)
        assert event2 is None  # No new event
        assert app_state.active_alert is alert1  # Same alert
        assert len(app_state.alerts) == 1  # No duplicates

    def test_resolve_on_recovery(self):
        """Alert resolves when failure rate drops below threshold."""
        _add_proxies(10, down_count=3)
        evaluate_alerts(app_state)  # Fire

        # Recover: bring proxies back up
        for pid in list(app_state.proxies):
            app_state.proxies[pid].status = "up"

        event, alert = evaluate_alerts(app_state)
        assert event == "alert.resolved"
        assert alert.status == "resolved"
        assert alert.resolved_at is not None
        assert app_state.active_alert is None

    def test_rebreach_creates_new_alert(self):
        """After resolution, a fresh breach creates a brand-new alert_id."""
        _add_proxies(10, down_count=3)

        # Fire first alert
        _, alert1 = evaluate_alerts(app_state)
        first_id = alert1.alert_id

        # Resolve
        for pid in app_state.proxies:
            app_state.proxies[pid].status = "up"
        evaluate_alerts(app_state)

        # Re-breach
        count = 0
        for pid in app_state.proxies:
            if count < 4:
                app_state.proxies[pid].status = "down"
                count += 1

        event, alert2 = evaluate_alerts(app_state)
        assert event == "alert.fired"
        assert alert2.alert_id != first_id  # Brand new ID
        assert app_state.active_alert is alert2
        assert len(app_state.alerts) == 2  # Both in archive

        # First alert unchanged
        assert app_state.alerts[0].status == "resolved"
        assert app_state.alerts[0].alert_id == first_id

    def test_failed_proxy_ids_accuracy(self):
        """failed_proxy_ids always equals the set of currently down proxies."""
        _add_proxies(10, down_count=3)
        evaluate_alerts(app_state)

        expected_down = sorted([
            pid for pid, p in app_state.proxies.items() if p.status == "down"
        ])
        assert app_state.active_alert.failed_proxy_ids == expected_down

    def test_update_active_alert_on_new_failure(self):
        """Active alert updates failed_proxy_ids when more proxies fail."""
        _add_proxies(10, down_count=2)
        evaluate_alerts(app_state)
        assert app_state.active_alert.failed_proxies == 2

        # Additional proxy fails
        app_state.proxies["px-005"].status = "down"
        evaluate_alerts(app_state)

        assert app_state.active_alert.failed_proxies == 3
        assert "px-005" in app_state.active_alert.failed_proxy_ids

    def test_empty_pool_resolves_alert(self):
        """If pool becomes empty while alert is active, resolve it."""
        _add_proxies(5, down_count=2)
        evaluate_alerts(app_state)
        assert app_state.active_alert is not None

        app_state.proxies.clear()
        event, alert = evaluate_alerts(app_state)
        assert event == "alert.resolved"
        assert app_state.active_alert is None

    def test_empty_pool_no_fire(self):
        """Empty pool does not fire an alert."""
        event, alert = evaluate_alerts(app_state)
        assert event is None
        assert alert is None
