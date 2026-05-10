"""
Shared test fixtures.

Provides an httpx.AsyncClient wired to the FastAPI app, with state reset
between tests. The background monitor is disabled during tests to allow
deterministic control of proxy state.
"""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.state import app_state


@pytest.fixture(autouse=True)
def reset_state():
    """Reset application state before every test."""
    app_state.reset()
    yield
    app_state.reset()


@pytest.fixture
async def client():
    """
    Async test client. Patches out the background monitor so tests
    control state deterministically.
    """
    async def noop_monitor(state):
        # Block forever (will be cancelled on shutdown)
        await asyncio.Event().wait()

    with patch("app.main.run_monitor", noop_monitor):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
