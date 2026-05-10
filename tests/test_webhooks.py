"""Tests for POST /webhooks."""

import pytest


@pytest.mark.anyio
async def test_register_webhook(client):
    """POST /webhooks registers a receiver and returns 201."""
    resp = await client.post("/webhooks", json={
        "url": "https://receiver.example/webhook"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "webhook_id" in data
    assert data["url"] == "https://receiver.example/webhook"
    assert data["webhook_id"].startswith("wh-")


@pytest.mark.anyio
async def test_register_webhook_ignores_extra_fields(client):
    """POST /webhooks accepts unknown fields without error."""
    resp = await client.post("/webhooks", json={
        "url": "https://receiver.example/webhook",
        "extra": "ignored",
    })
    assert resp.status_code == 201
