"""POST /config and GET /config — Runtime configuration management."""

from fastapi import APIRouter

from app.models import ConfigRequest, ConfigResponse
from app.state import app_state

router = APIRouter()


@router.post("/config", response_model=ConfigResponse)
async def update_config(body: ConfigRequest):
    """Set the runtime monitoring configuration. Values apply immediately."""
    async with app_state.lock:
        app_state.check_interval_seconds = body.check_interval_seconds
        app_state.request_timeout_ms = body.request_timeout_ms
        # Wake the monitor loop so it picks up the new config
        app_state.config_changed.set()
        return ConfigResponse(
            check_interval_seconds=app_state.check_interval_seconds,
            request_timeout_ms=app_state.request_timeout_ms,
        )


@router.get("/config", response_model=ConfigResponse)
async def get_config():
    """Return the currently active runtime configuration."""
    async with app_state.lock:
        return ConfigResponse(
            check_interval_seconds=app_state.check_interval_seconds,
            request_timeout_ms=app_state.request_timeout_ms,
        )
