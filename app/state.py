"""
Concurrency-safe in-memory application state.

All mutable state lives in a single AppState instance, guarded by an asyncio.Lock.
The lock must be acquired for every read/write to ensure consistency across the
background monitor, alert lifecycle, and API endpoints.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from app.config import DEFAULT_CHECK_INTERVAL_SECONDS, DEFAULT_REQUEST_TIMEOUT_MS


# ---------------------------------------------------------------------------
# Data containers
# ---------------------------------------------------------------------------

@dataclass
class ProxyEntry:
    """Runtime state for a single monitored proxy."""
    id: str
    url: str
    status: str = "pending"  # "pending" | "up" | "down"
    last_checked_at: str | None = None
    consecutive_failures: int = 0
    total_checks: int = 0
    successful_checks: int = 0
    history: list[dict] = field(default_factory=list)


@dataclass
class Alert:
    """A single alert lifecycle instance."""
    alert_id: str
    status: str  # "active" | "resolved"
    failure_rate: float
    total_proxies: int
    failed_proxies: int
    failed_proxy_ids: list[str]
    threshold: float
    fired_at: str
    resolved_at: str | None = None
    message: str = "Proxy pool failure rate exceeded threshold"


@dataclass
class Webhook:
    """Registered webhook receiver."""
    webhook_id: str
    url: str


@dataclass
class Integration:
    """Registered Slack/Discord integration."""
    integration_id: str
    type: str  # "slack" | "discord"
    webhook_url: str
    username: str = "ProxyWatch"
    events: list[str] = field(default_factory=lambda: ["alert.fired", "alert.resolved"])


# ---------------------------------------------------------------------------
# Centralized application state
# ---------------------------------------------------------------------------

class AppState:
    """
    Single source of truth for all in-memory application state.

    Attributes:
        lock: asyncio.Lock guarding all mutations.
        config_changed: asyncio.Event to wake the monitor loop on config/pool changes.
        check_interval_seconds: Current monitoring cadence.
        request_timeout_ms: Current HTTP probe timeout.
        proxies: Ordered dict of proxy_id -> ProxyEntry.
        alerts: Append-only archive of all alerts.
        active_alert: Pointer to the currently active alert (or None).
        webhooks: Registered webhook receivers.
        integrations: Registered Slack/Discord integrations.
        total_checks: Global counter of health checks performed.
        webhook_deliveries: Global counter of successful webhook deliveries.
        delivered_events: Set tracking (webhook_id, alert_id, event) tuples for
                          exactly-once delivery guarantee.
    """

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.config_changed = asyncio.Event()

        # Runtime config
        self.check_interval_seconds: int = DEFAULT_CHECK_INTERVAL_SECONDS
        self.request_timeout_ms: int = DEFAULT_REQUEST_TIMEOUT_MS

        # Proxy pool
        self.proxies: dict[str, ProxyEntry] = {}

        # Alerts
        self.alerts: list[Alert] = []
        self.active_alert: Alert | None = None

        # Webhooks & integrations
        self.webhooks: list[Webhook] = []
        self.integrations: list[Integration] = []

        # Metrics
        self.total_checks: int = 0
        self.webhook_deliveries: int = 0

        # Exactly-once delivery tracking: {(webhook_id/integration_id, alert_id, event_type)}
        self.delivered_events: set[tuple[str, str, str]] = set()

    def reset(self) -> None:
        """Reset all state — used in tests."""
        self.check_interval_seconds = DEFAULT_CHECK_INTERVAL_SECONDS
        self.request_timeout_ms = DEFAULT_REQUEST_TIMEOUT_MS
        self.proxies.clear()
        self.alerts.clear()
        self.active_alert = None
        self.webhooks.clear()
        self.integrations.clear()
        self.total_checks = 0
        self.webhook_deliveries = 0
        self.delivered_events.clear()
        self.config_changed.clear()


# Module-level singleton
app_state = AppState()
