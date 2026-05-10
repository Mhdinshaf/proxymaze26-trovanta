"""
ProxyMaze'26 — FastAPI application factory.

Starts the background monitoring loop on startup and cancels it on shutdown.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import alerts, config, health, integrations, metrics, proxies, webhooks
from app.services.monitor import run_monitor
from app.state import app_state

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Reference to the background monitor task
_monitor_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Start and stop the background monitoring loop."""
    global _monitor_task
    logger.info("Starting ProxyMaze background monitor...")
    _monitor_task = asyncio.create_task(run_monitor(app_state))
    yield
    logger.info("Stopping ProxyMaze background monitor...")
    _monitor_task.cancel()
    try:
        await _monitor_task
    except asyncio.CancelledError:
        pass
    logger.info("Monitor stopped.")


app = FastAPI(
    title="ProxyMaze'26",
    description="Real-Time Proxy Intelligence — Torch Labs Engineering Challenge",
    version="1.0.0",
    lifespan=lifespan,
)

# Register all routers
app.include_router(health.router)
app.include_router(config.router)
app.include_router(proxies.router)
app.include_router(alerts.router)
app.include_router(webhooks.router)
app.include_router(integrations.router)
app.include_router(metrics.router)
