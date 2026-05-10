"""
Background proxy monitoring service.

Runs continuously on the cadence set by check_interval_seconds.
Probes every proxy in the pool via real HTTP GET requests.
Updates proxy status, fires/resolves alerts, and triggers webhook delivery.

Rules (from spec):
- 2xx within request_timeout_ms → up
- Timeout, connection failure, connection refusal, or any 5xx → down
- Monitoring runs in the background, not only when read endpoints are called
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.services.alerting import evaluate_alerts
from app.services.delivery import deliver_event
from app.state import AppState, ProxyEntry
from app.utils import utc_now

logger = logging.getLogger(__name__)


async def run_monitor(state: AppState) -> None:
    """
    Main monitoring loop. Runs until cancelled.
    Wakes up every check_interval_seconds, or immediately on config change.
    """
    while True:
        # Wait for the configured interval, but wake early on config change
        async with state.lock:
            interval = state.check_interval_seconds

        try:
            # Wait for either the interval to elapse or config_changed to fire
            state.config_changed.clear()
            await asyncio.wait_for(
                state.config_changed.wait(),
                timeout=interval,
            )
            # Config changed — restart the loop with new interval
            logger.info("Config changed — restarting monitor cycle")
        except asyncio.TimeoutError:
            # Normal interval elapsed — proceed with check
            pass

        # Snapshot proxies to check
        async with state.lock:
            to_check = list(state.proxies.values())
            timeout_ms = state.request_timeout_ms

        if not to_check:
            continue

        # Probe all proxies concurrently
        results = await _probe_all(to_check, timeout_ms)

        # Update state and evaluate alerts
        async with state.lock:
            for proxy_id, new_status in results.items():
                proxy = state.proxies.get(proxy_id)
                if proxy is None:
                    continue  # proxy was removed while we were checking

                now = utc_now()
                proxy.status = new_status
                proxy.last_checked_at = now
                proxy.total_checks += 1
                state.total_checks += 1

                if new_status == "up":
                    proxy.successful_checks += 1
                    proxy.consecutive_failures = 0
                else:  # down
                    proxy.consecutive_failures += 1

                proxy.history.append({
                    "checked_at": now,
                    "status": new_status,
                })

            # Evaluate alert lifecycle
            event_type, alert = evaluate_alerts(state)

        # Deliver webhook event outside the lock
        if event_type and alert:
            await deliver_event(state, event_type, alert)


async def _probe_all(
    proxies: list[ProxyEntry],
    timeout_ms: int,
) -> dict[str, str]:
    """
    Probe all proxies concurrently. Returns {proxy_id: "up"|"down"}.
    """
    timeout_sec = timeout_ms / 1000.0

    async def probe_one(proxy: ProxyEntry) -> tuple[str, str]:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(proxy.url, timeout=timeout_sec, follow_redirects=True)
                if 200 <= resp.status_code < 300:
                    return proxy.id, "up"
                elif resp.status_code >= 500:
                    return proxy.id, "down"
                else:
                    # 3xx/4xx: treat as up per spec (only 5xx is down)
                    return proxy.id, "up"
        except (httpx.RequestError, httpx.TimeoutException, Exception):
            return proxy.id, "down"

    tasks = [probe_one(p) for p in proxies]
    results_list = await asyncio.gather(*tasks, return_exceptions=True)

    results: dict[str, str] = {}
    for item in results_list:
        if isinstance(item, tuple):
            pid, status = item
            results[pid] = status
        else:
            # Unexpected exception from gather — shouldn't happen but be safe
            logger.error("Unexpected probe exception: %s", item)

    return results
