"""GET /metrics — Operational monitoring endpoint."""

from fastapi import APIRouter

from app.models import MetricsResponse
from app.state import app_state

router = APIRouter()


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Return operational monitoring data."""
    async with app_state.lock:
        return MetricsResponse(
            total_checks=app_state.total_checks,
            current_pool_size=len(app_state.proxies),
            active_alerts=1 if app_state.active_alert is not None else 0,
            total_alerts=len(app_state.alerts),
            webhook_deliveries=app_state.webhook_deliveries,
        )
