"""
Alert lifecycle state machine.

Rules (from spec):
- Threshold is 0.20. Fire when failure_rate >= 0.20, resolve when < 0.20.
- At most one active alert at any time.
- A continuous breach updates the existing alert in place (no duplicate fires).
- After resolution, a fresh breach creates a brand-new alert_id.
- failed_proxy_ids always equals the set of proxies currently classified as down.
"""

from __future__ import annotations

from app.config import ALERT_THRESHOLD
from app.state import Alert, AppState
from app.utils import generate_alert_id, utc_now


def evaluate_alerts(state: AppState) -> tuple[str | None, Alert | None]:
    """
    Evaluate the current pool state and fire/resolve/update alerts as needed.

    MUST be called while holding state.lock.

    Returns:
        (event_type, alert) — the event to deliver, or (None, None) if no transition.
        event_type is "alert.fired" | "alert.resolved" | None.
    """
    total = len(state.proxies)
    if total == 0:
        # Empty pool: if there's an active alert, resolve it
        if state.active_alert is not None:
            return _resolve_active(state)
        return None, None

    down_ids = [
        pid for pid, p in state.proxies.items() if p.status == "down"
    ]
    down_count = len(down_ids)
    failure_rate = down_count / total

    if failure_rate >= ALERT_THRESHOLD:
        # Breach condition
        if state.active_alert is None:
            # Fire new alert
            return _fire_new(state, failure_rate, total, down_count, down_ids)
        else:
            # Update existing active alert in place (no new event)
            alert = state.active_alert
            alert.failure_rate = failure_rate
            alert.total_proxies = total
            alert.failed_proxies = down_count
            alert.failed_proxy_ids = sorted(down_ids)
            return None, None
    else:
        # Pool is healthy
        if state.active_alert is not None:
            return _resolve_active(state)
        return None, None


def _fire_new(
    state: AppState,
    failure_rate: float,
    total: int,
    down_count: int,
    down_ids: list[str],
) -> tuple[str, Alert]:
    """Create and store a new active alert."""
    alert = Alert(
        alert_id=generate_alert_id(),
        status="active",
        failure_rate=round(failure_rate, 4),
        total_proxies=total,
        failed_proxies=down_count,
        failed_proxy_ids=sorted(down_ids),
        threshold=ALERT_THRESHOLD,
        fired_at=utc_now(),
    )
    state.alerts.append(alert)
    state.active_alert = alert
    return "alert.fired", alert


def _resolve_active(state: AppState) -> tuple[str, Alert]:
    """Resolve the currently active alert."""
    alert = state.active_alert
    assert alert is not None
    alert.status = "resolved"
    alert.resolved_at = utc_now()
    # Update final failed state to reflect current pool
    down_ids = [pid for pid, p in state.proxies.items() if p.status == "down"]
    alert.failed_proxies = len(down_ids)
    alert.failed_proxy_ids = sorted(down_ids)
    if len(state.proxies) > 0:
        alert.failure_rate = round(len(down_ids) / len(state.proxies), 4)
    state.active_alert = None
    return "alert.resolved", alert
