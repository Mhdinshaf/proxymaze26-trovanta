"""
Pydantic models for request/response validation.
All request models use extra="allow" to silently accept unknown fields per spec.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

class ConfigRequest(BaseModel):
    """POST /config request body."""
    model_config = ConfigDict(extra="allow")

    check_interval_seconds: int
    request_timeout_ms: int


class ConfigResponse(BaseModel):
    """GET /config & POST /config response."""
    check_interval_seconds: int
    request_timeout_ms: int


# ---------------------------------------------------------------------------
# Proxies
# ---------------------------------------------------------------------------

class ProxiesRequest(BaseModel):
    """POST /proxies request body."""
    model_config = ConfigDict(extra="allow")

    proxies: list[str]
    replace: bool = False


class ProxySummary(BaseModel):
    """Per-proxy entry in GET /proxies response."""
    id: str
    url: str
    status: str
    last_checked_at: str | None = None
    consecutive_failures: int = 0


class ProxiesListResponse(BaseModel):
    """GET /proxies response."""
    total: int
    up: int
    down: int
    failure_rate: float
    proxies: list[ProxySummary]


class ProxyAccepted(BaseModel):
    """Per-proxy entry in POST /proxies response."""
    id: str
    url: str
    status: str


class ProxiesAcceptedResponse(BaseModel):
    """POST /proxies response."""
    accepted: int
    proxies: list[ProxyAccepted]


class CheckRecord(BaseModel):
    """Single check-history entry."""
    checked_at: str
    status: str


class ProxyDetail(BaseModel):
    """GET /proxies/{id} response — full proxy detail."""
    id: str
    url: str
    status: str
    last_checked_at: str | None = None
    consecutive_failures: int = 0
    total_checks: int = 0
    uptime_percentage: float = 0.0
    history: list[CheckRecord] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------

class AlertResponse(BaseModel):
    """Single alert in GET /alerts response."""
    alert_id: str
    status: str  # "active" | "resolved"
    failure_rate: float
    total_proxies: int
    failed_proxies: int
    failed_proxy_ids: list[str]
    threshold: float
    fired_at: str
    resolved_at: str | None = None
    message: str


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------

class WebhookRequest(BaseModel):
    """POST /webhooks request body."""
    model_config = ConfigDict(extra="allow")

    url: str


class WebhookResponse(BaseModel):
    """POST /webhooks response."""
    webhook_id: str
    url: str


# ---------------------------------------------------------------------------
# Integrations
# ---------------------------------------------------------------------------

class IntegrationRequest(BaseModel):
    """POST /integrations request body."""
    model_config = ConfigDict(extra="allow")

    type: str  # "slack" | "discord"
    webhook_url: str
    username: str = "ProxyWatch"
    events: list[str] = Field(default_factory=lambda: ["alert.fired", "alert.resolved"])


class IntegrationResponse(BaseModel):
    """POST /integrations response."""
    integration_id: str
    type: str
    webhook_url: str


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

class MetricsResponse(BaseModel):
    """GET /metrics response."""
    total_checks: int
    current_pool_size: int
    active_alerts: int
    total_alerts: int
    webhook_deliveries: int
