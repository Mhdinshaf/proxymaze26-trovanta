"""Tests for POST /config and GET /config."""

import pytest

from app.state import app_state


@pytest.mark.anyio
async def test_get_default_config(client):
    """GET /config returns defaults when nothing has been set."""
    resp = await client.get("/config")
    assert resp.status_code == 200
    data = resp.json()
    assert data["check_interval_seconds"] == 30
    assert data["request_timeout_ms"] == 5000


@pytest.mark.anyio
async def test_set_and_get_config(client):
    """POST /config updates config, GET /config reflects the change."""
    resp = await client.post("/config", json={
        "check_interval_seconds": 10,
        "request_timeout_ms": 2000,
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["check_interval_seconds"] == 10
    assert data["request_timeout_ms"] == 2000

    resp2 = await client.get("/config")
    assert resp2.json() == data


@pytest.mark.anyio
async def test_config_accepts_unknown_fields(client):
    """POST /config must silently accept extra fields."""
    resp = await client.post("/config", json={
        "check_interval_seconds": 15,
        "request_timeout_ms": 3000,
        "unknown_field": "should be ignored",
    })
    assert resp.status_code == 200


@pytest.mark.anyio
async def test_config_signals_change(client):
    """POST /config sets config_changed event."""
    assert not app_state.config_changed.is_set()
    await client.post("/config", json={
        "check_interval_seconds": 5,
        "request_timeout_ms": 1000,
    })
    assert app_state.config_changed.is_set()
