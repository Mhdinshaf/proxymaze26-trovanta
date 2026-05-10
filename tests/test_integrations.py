"""Tests for POST /integrations."""

import pytest


@pytest.mark.anyio
async def test_register_slack_integration(client):
    """POST /integrations registers a Slack integration."""
    resp = await client.post("/integrations", json={
        "type": "slack",
        "webhook_url": "https://receiver.example/slack",
        "username": "ProxyWatch",
        "events": ["alert.fired", "alert.resolved"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["type"] == "slack"
    assert data["integration_id"].startswith("int-")


@pytest.mark.anyio
async def test_register_discord_integration(client):
    """POST /integrations registers a Discord integration."""
    resp = await client.post("/integrations", json={
        "type": "discord",
        "webhook_url": "https://receiver.example/discord",
        "username": "ProxyWatch",
        "events": ["alert.fired", "alert.resolved"],
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["type"] == "discord"


@pytest.mark.anyio
async def test_integration_ignores_extra_fields(client):
    """POST /integrations accepts unknown fields."""
    resp = await client.post("/integrations", json={
        "type": "slack",
        "webhook_url": "https://receiver.example/slack",
        "username": "Bot",
        "events": ["alert.fired"],
        "channel": "#alerts",  # unknown field
    })
    assert resp.status_code == 201
