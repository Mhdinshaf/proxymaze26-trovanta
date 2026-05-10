"""Tests for GET /alerts."""

import pytest

from app.state import Alert, app_state
from app.utils import utc_now


@pytest.mark.anyio
async def test_alerts_empty(client):
    """GET /alerts returns empty array initially."""
    resp = await client.get("/alerts")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.anyio
async def test_alerts_returns_all(client):
    """GET /alerts returns both active and resolved alerts."""
    alert1 = Alert(
        alert_id="alert-001",
        status="resolved",
        failure_rate=0.3,
        total_proxies=10,
        failed_proxies=3,
        failed_proxy_ids=["px-1", "px-2", "px-3"],
        threshold=0.2,
        fired_at=utc_now(),
        resolved_at=utc_now(),
    )
    alert2 = Alert(
        alert_id="alert-002",
        status="active",
        failure_rate=0.25,
        total_proxies=8,
        failed_proxies=2,
        failed_proxy_ids=["px-4", "px-5"],
        threshold=0.2,
        fired_at=utc_now(),
    )
    app_state.alerts.extend([alert1, alert2])
    app_state.active_alert = alert2

    resp = await client.get("/alerts")
    data = resp.json()
    assert len(data) == 2
    assert data[0]["alert_id"] == "alert-001"
    assert data[0]["status"] == "resolved"
    assert data[0]["resolved_at"] is not None
    assert data[1]["alert_id"] == "alert-002"
    assert data[1]["status"] == "active"
    assert data[1]["resolved_at"] is None


@pytest.mark.anyio
async def test_alert_required_fields(client):
    """Each alert has all required fields per spec."""
    alert = Alert(
        alert_id="alert-test",
        status="active",
        failure_rate=0.3,
        total_proxies=10,
        failed_proxies=3,
        failed_proxy_ids=["px-1", "px-2", "px-3"],
        threshold=0.2,
        fired_at=utc_now(),
    )
    app_state.alerts.append(alert)
    app_state.active_alert = alert

    resp = await client.get("/alerts")
    data = resp.json()[0]
    required = [
        "alert_id", "status", "failure_rate", "total_proxies",
        "failed_proxies", "failed_proxy_ids", "threshold",
        "fired_at", "resolved_at", "message",
    ]
    for field in required:
        assert field in data, f"Missing field: {field}"
