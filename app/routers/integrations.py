"""POST /integrations — Slack/Discord integration registration."""

from fastapi import APIRouter

from app.models import IntegrationRequest, IntegrationResponse
from app.state import Integration, app_state
from app.utils import generate_integration_id

router = APIRouter()


@router.post("/integrations", status_code=201, response_model=IntegrationResponse)
async def register_integration(body: IntegrationRequest):
    """Register a Slack or Discord formatted alert integration."""
    integ_id = generate_integration_id()
    integ = Integration(
        integration_id=integ_id,
        type=body.type,
        webhook_url=body.webhook_url,
        username=body.username,
        events=body.events,
    )
    async with app_state.lock:
        app_state.integrations.append(integ)
    return IntegrationResponse(
        integration_id=integ_id,
        type=body.type,
        webhook_url=body.webhook_url,
    )
