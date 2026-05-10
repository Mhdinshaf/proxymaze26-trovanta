"""GET /alerts — Alert archive endpoint."""

from fastapi import APIRouter

from app.models import AlertResponse
from app.state import app_state

router = APIRouter()


@router.get("/alerts", response_model=list[AlertResponse])
async def get_alerts():
    """Return all alerts, both active and resolved."""
    async with app_state.lock:
        return [
            AlertResponse(
                alert_id=a.alert_id,
                status=a.status,
                failure_rate=a.failure_rate,
                total_proxies=a.total_proxies,
                failed_proxies=a.failed_proxies,
                failed_proxy_ids=list(a.failed_proxy_ids),
                threshold=a.threshold,
                fired_at=a.fired_at,
                resolved_at=a.resolved_at,
                message=a.message,
            )
            for a in app_state.alerts
        ]
