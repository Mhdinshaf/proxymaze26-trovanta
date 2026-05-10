"""
Webhook and integration delivery service with retry logic.

Delivery requirements (from spec):
- Content-Type: application/json
- Deliver within 60 seconds of the state transition
- Retry on 500, 502, 503, 504 until success
- Exactly one successful delivery per receiver per transition (no duplicates)
"""

from __future__ import annotations

import asyncio
import logging
import time

import httpx

from app.config import (
    RETRYABLE_STATUS_CODES,
    WEBHOOK_BACKOFF_MULTIPLIER,
    WEBHOOK_INITIAL_BACKOFF_SECONDS,
    WEBHOOK_MAX_RETRY_SECONDS,
)
from app.state import Alert, AppState, Integration
from app.utils import unix_epoch

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def deliver_event(state: AppState, event_type: str, alert: Alert) -> None:
    """
    Deliver a webhook event to all registered receivers and integrations.
    Spawns background tasks for each delivery — does not block the caller.
    """
    # Build core webhook payload
    payload = _build_webhook_payload(event_type, alert)

    # Snapshot receivers under lock for concurrency safety
    async with state.lock:
        webhooks = list(state.webhooks)
        integrations = list(state.integrations)

    # Deliver to webhook receivers
    for wh in webhooks:
        dedup_key = (wh.webhook_id, alert.alert_id, event_type)
        asyncio.create_task(
            _deliver_with_retry(state, wh.url, payload, dedup_key)
        )

    # Deliver to integrations
    for integ in integrations:
        if event_type in integ.events:
            dedup_key = (integ.integration_id, alert.alert_id, event_type)
            if integ.type == "slack":
                integ_payload = _build_slack_payload(event_type, alert, integ)
            elif integ.type == "discord":
                integ_payload = _build_discord_payload(event_type, alert, integ)
            else:
                continue
            asyncio.create_task(
                _deliver_with_retry(state, integ.webhook_url, integ_payload, dedup_key)
            )


# ---------------------------------------------------------------------------
# Payload builders
# ---------------------------------------------------------------------------

def _build_webhook_payload(event_type: str, alert: Alert) -> dict:
    """Build the raw webhook payload per spec."""
    if event_type == "alert.fired":
        return {
            "event": "alert.fired",
            "alert_id": alert.alert_id,
            "fired_at": alert.fired_at,
            "failure_rate": alert.failure_rate,
            "total_proxies": alert.total_proxies,
            "failed_proxies": alert.failed_proxies,
            "failed_proxy_ids": list(alert.failed_proxy_ids),
            "threshold": alert.threshold,
            "message": alert.message,
        }
    else:  # alert.resolved
        return {
            "event": "alert.resolved",
            "alert_id": alert.alert_id,
            "resolved_at": alert.resolved_at,
        }


def _build_slack_payload(event_type: str, alert: Alert, integ: Integration) -> dict:
    """Build Slack-formatted payload per bonus spec."""
    if event_type == "alert.fired":
        color = "#FF0000"
        title = "🚨 Alert Fired"
        text = f"{alert.message}"
        fields = [
            {"title": "Alert ID", "value": alert.alert_id},
            {"title": "Failure Rate", "value": str(alert.failure_rate)},
            {"title": "Failed Proxies", "value": str(alert.failed_proxies)},
            {"title": "Threshold", "value": str(alert.threshold)},
            {"title": "Failed IDs", "value": ", ".join(alert.failed_proxy_ids)},
            {"title": "Fired At", "value": alert.fired_at},
        ]
        ts = unix_epoch(alert.fired_at)
    else:
        color = "#00FF00"
        title = "✅ Alert Resolved"
        text = f"Alert {alert.alert_id} has been resolved."
        fields = [
            {"title": "Alert ID", "value": alert.alert_id},
            {"title": "Failure Rate", "value": str(alert.failure_rate)},
            {"title": "Failed Proxies", "value": str(alert.failed_proxies)},
            {"title": "Threshold", "value": str(alert.threshold)},
            {"title": "Failed IDs", "value": ", ".join(alert.failed_proxy_ids)},
            {"title": "Fired At", "value": alert.fired_at},
        ]
        ts = unix_epoch(alert.resolved_at) if alert.resolved_at else unix_epoch(alert.fired_at)

    return {
        "username": integ.username,
        "text": f"{title}: {text}",
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": title}},
            {"type": "section", "text": {"type": "mrkdwn", "text": text}},
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Alert ID*\n{alert.alert_id}"},
                    {"type": "mrkdwn", "text": f"*Failure Rate*\n{alert.failure_rate}"},
                    {"type": "mrkdwn", "text": f"*Failed Proxies*\n{alert.failed_proxies}"},
                    {"type": "mrkdwn", "text": f"*Threshold*\n{alert.threshold}"},
                    {"type": "mrkdwn", "text": f"*Failed IDs*\n{', '.join(alert.failed_proxy_ids)}"},
                    {"type": "mrkdwn", "text": f"*Fired At*\n{alert.fired_at}"},
                ],
            },
            {
                "type": "context",
                "elements": [{"type": "mrkdwn", "text": "ProxyMaze Alert System"}],
            },
        ],
        "attachments": [
            {
                "color": color,
                "fields": fields,
                "footer": "ProxyMaze Alert System",
                "ts": ts,
            }
        ],
    }


def _build_discord_payload(event_type: str, alert: Alert, integ: Integration) -> dict:
    """Build Discord-formatted payload per bonus spec."""
    if event_type == "alert.fired":
        color = 16711680  # Red: 0xFF0000
        title = "🚨 Alert Fired"
        description = alert.message
        timestamp = alert.fired_at
        fields = [
            {"name": "Alert ID", "value": alert.alert_id, "inline": True},
            {"name": "Failure Rate", "value": str(alert.failure_rate), "inline": True},
            {"name": "Failed Proxies", "value": str(alert.failed_proxies), "inline": True},
            {"name": "Threshold", "value": str(alert.threshold), "inline": True},
            {"name": "Failed IDs", "value": ", ".join(alert.failed_proxy_ids), "inline": False},
        ]
    else:
        color = 65280  # Green: 0x00FF00
        title = "✅ Alert Resolved"
        description = f"Alert {alert.alert_id} has been resolved."
        timestamp = alert.resolved_at or alert.fired_at
        fields = [
            {"name": "Alert ID", "value": alert.alert_id, "inline": True},
            {"name": "Failure Rate", "value": str(alert.failure_rate), "inline": True},
            {"name": "Failed Proxies", "value": str(alert.failed_proxies), "inline": True},
            {"name": "Threshold", "value": str(alert.threshold), "inline": True},
            {"name": "Failed IDs", "value": ", ".join(alert.failed_proxy_ids), "inline": False},
        ]

    return {
        "username": integ.username,
        "embeds": [
            {
                "title": title,
                "description": description,
                "color": color,
                "fields": fields,
                "timestamp": timestamp,
                "footer": {"text": "ProxyMaze Alert System"},
            }
        ],
    }


# ---------------------------------------------------------------------------
# Retry engine
# ---------------------------------------------------------------------------

async def _deliver_with_retry(
    state: AppState,
    url: str,
    payload: dict,
    dedup_key: tuple[str, str, str],
) -> None:
    """
    POST payload to url with exponential-backoff retry on transient failures.
    Uses dedup_key to guarantee exactly-once successful delivery.
    """
    backoff = WEBHOOK_INITIAL_BACKOFF_SECONDS
    deadline = time.monotonic() + WEBHOOK_MAX_RETRY_SECONDS

    async with httpx.AsyncClient() as client:
        while True:
            # Stop if another task already delivered this event
            async with state.lock:
                if dedup_key in state.delivered_events:
                    return

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error(
                    "Webhook delivery to %s expired before success for %s", url, dedup_key
                )
                return
            try:
                resp = await client.post(
                    url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=min(10.0, remaining),
                )
                if 200 <= resp.status_code < 300:
                    async with state.lock:
                        if dedup_key not in state.delivered_events:
                            state.delivered_events.add(dedup_key)
                            state.webhook_deliveries += 1
                    return
                if resp.status_code not in RETRYABLE_STATUS_CODES:
                    logger.error(
                        "Webhook delivery to %s failed with non-retryable status %s for %s",
                        url,
                        resp.status_code,
                        dedup_key,
                    )
                    return
            except (httpx.RequestError, httpx.TimeoutException) as exc:
                logger.warning("Webhook delivery to %s failed: %s", url, exc)

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                logger.error(
                    "Webhook delivery to %s exhausted retry window for %s", url, dedup_key
                )
                return

            # If we're near the deadline, retry immediately without waiting full backoff
            if remaining >= backoff:
                await asyncio.sleep(backoff)
            backoff = min(backoff * WEBHOOK_BACKOFF_MULTIPLIER, 16.0)
