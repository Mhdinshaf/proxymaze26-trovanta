"""POST /webhooks — Webhook registration endpoint."""

from fastapi import APIRouter

from app.models import WebhookRequest, WebhookResponse
from app.state import Webhook, app_state
from app.utils import generate_webhook_id

router = APIRouter()


@router.post("/webhooks", status_code=201, response_model=WebhookResponse)
async def register_webhook(body: WebhookRequest):
    """Register a URL to receive alert webhook notifications."""
    wh_id = generate_webhook_id()
    wh = Webhook(webhook_id=wh_id, url=body.url)
    async with app_state.lock:
        app_state.webhooks.append(wh)
    return WebhookResponse(webhook_id=wh_id, url=body.url)
