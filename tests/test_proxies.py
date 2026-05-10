"""Tests for proxy pool endpoints."""

import pytest

from app.state import app_state


@pytest.mark.anyio
async def test_post_proxies_creates_pool(client):
    """POST /proxies loads proxies with pending status."""
    resp = await client.post("/proxies", json={
        "proxies": [
            "https://provider.example/proxy/px-101",
            "https://provider.example/proxy/px-102",
        ]
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["accepted"] == 2
    assert len(data["proxies"]) == 2
    for p in data["proxies"]:
        assert p["status"] == "pending"
        assert p["id"] in ["px-101", "px-102"]


@pytest.mark.anyio
async def test_post_proxies_append_mode(client):
    """Without replace, proxies are appended."""
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-102"]
    })
    resp = await client.get("/proxies")
    assert resp.json()["total"] == 2


@pytest.mark.anyio
async def test_post_proxies_replace_mode(client):
    """With replace=true, pool is cleared then loaded."""
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-201"],
        "replace": True,
    })
    resp = await client.get("/proxies")
    data = resp.json()
    assert data["total"] == 1
    assert data["proxies"][0]["id"] == "px-201"


@pytest.mark.anyio
async def test_post_proxies_ignores_unknown_fields(client):
    """POST /proxies accepts unknown fields without error."""
    resp = await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"],
        "some_extra_field": 42,
    })
    assert resp.status_code == 201


@pytest.mark.anyio
async def test_get_proxies_empty_pool(client):
    """GET /proxies on empty pool returns zeros."""
    resp = await client.get("/proxies")
    data = resp.json()
    assert data["total"] == 0
    assert data["failure_rate"] == 0.0
    assert data["proxies"] == []


@pytest.mark.anyio
async def test_get_proxy_detail(client):
    """GET /proxies/{id} returns proxy details."""
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    resp = await client.get("/proxies/px-101")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "px-101"
    assert data["status"] == "pending"
    assert data["total_checks"] == 0
    assert data["uptime_percentage"] == 0.0
    assert data["history"] == []


@pytest.mark.anyio
async def test_get_proxy_detail_404(client):
    """GET /proxies/{id} returns 404 for unknown IDs."""
    resp = await client.get("/proxies/nonexistent")
    assert resp.status_code == 404


@pytest.mark.anyio
async def test_get_proxy_history(client):
    """GET /proxies/{id}/history returns array."""
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    resp = await client.get("/proxies/px-101/history")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.anyio
async def test_get_proxy_history_404(client):
    """GET /proxies/{id}/history returns 404 for unknown IDs."""
    resp = await client.get("/proxies/nonexistent/history")
    assert resp.status_code == 404


@pytest.mark.anyio
async def test_delete_proxies(client):
    """DELETE /proxies clears pool."""
    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    resp = await client.delete("/proxies")
    assert resp.status_code == 204

    resp2 = await client.get("/proxies")
    assert resp2.json()["total"] == 0


@pytest.mark.anyio
async def test_delete_proxies_preserves_alerts(client):
    """DELETE /proxies must not delete existing alerts."""
    # Manually create an alert
    from app.state import Alert
    from app.utils import utc_now
    alert = Alert(
        alert_id="alert-test",
        status="resolved",
        failure_rate=0.3,
        total_proxies=10,
        failed_proxies=3,
        failed_proxy_ids=["px-1", "px-2", "px-3"],
        threshold=0.2,
        fired_at=utc_now(),
        resolved_at=utc_now(),
    )
    app_state.alerts.append(alert)

    await client.post("/proxies", json={
        "proxies": ["https://provider.example/proxy/px-101"]
    })
    await client.delete("/proxies")

    resp = await client.get("/alerts")
    assert len(resp.json()) == 1
    assert resp.json()[0]["alert_id"] == "alert-test"
