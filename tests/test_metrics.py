"""Tests for GET /metrics."""

import pytest

from app.state import Alert, app_state
from app.utils import utc_now


@pytest.mark.anyio
async def test_metrics_initial(client):
    """GET /metrics returns zeroed counters initially."""
    resp = await client.get("/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_checks"] == 0
    assert data["current_pool_size"] == 0
    assert data["active_alerts"] == 0
    assert data["total_alerts"] == 0
    assert data["webhook_deliveries"] == 0


@pytest.mark.anyio
async def test_metrics_reflects_pool_size(client):
    """Metrics reflects current pool size after loading proxies."""
    await client.post("/proxies", json={
        "proxies": [
            "https://provider.example/proxy/px-1",
            "https://provider.example/proxy/px-2",
        ]
    })
    resp = await client.get("/metrics")
    assert resp.json()["current_pool_size"] == 2


@pytest.mark.anyio
async def test_metrics_reflects_alerts(client):
    """Metrics counts active and total alerts."""
    alert = Alert(
        alert_id="alert-m1",
        status="active",
        failure_rate=0.3,
        total_proxies=10,
        failed_proxies=3,
        failed_proxy_ids=["px-1"],
        threshold=0.2,
        fired_at=utc_now(),
    )
    app_state.alerts.append(alert)
    app_state.active_alert = alert

    resp = await client.get("/metrics")
    data = resp.json()
    assert data["active_alerts"] == 1
    assert data["total_alerts"] == 1
