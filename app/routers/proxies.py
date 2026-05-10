"""
Proxy pool management endpoints.

POST   /proxies           — Load/replace proxy pool
GET    /proxies           — Pool summary
GET    /proxies/{id}      — Single proxy detail
GET    /proxies/{id}/history — Check history
DELETE /proxies           — Clear pool (preserve alerts)
"""

from fastapi import APIRouter, HTTPException, Response

from app.models import (
    CheckRecord,
    ProxiesAcceptedResponse,
    ProxiesListResponse,
    ProxiesRequest,
    ProxyAccepted,
    ProxyDetail,
    ProxySummary,
)
from app.state import ProxyEntry, app_state
from app.utils import calculate_failure_rate, extract_proxy_id

router = APIRouter()


@router.post("/proxies", status_code=201, response_model=ProxiesAcceptedResponse)
async def load_proxies(body: ProxiesRequest):
    """Load proxy URLs into the monitoring pool."""
    async with app_state.lock:
        if body.replace:
            app_state.proxies.clear()

        accepted = []
        for url in body.proxies:
            pid = extract_proxy_id(url)
            if pid not in app_state.proxies:
                app_state.proxies[pid] = ProxyEntry(id=pid, url=url)
            else:
                # Already exists — update URL but keep state if not replacing
                app_state.proxies[pid].url = url
                if body.replace:
                    app_state.proxies[pid].status = "pending"

            accepted.append(ProxyAccepted(id=pid, url=url, status=app_state.proxies[pid].status))

        # Wake the monitor so new proxies are checked immediately
        app_state.config_changed.set()
        return ProxiesAcceptedResponse(accepted=len(accepted), proxies=accepted)


@router.get("/proxies", response_model=ProxiesListResponse)
async def get_proxies():
    """Return live pool summary and per-proxy state."""
    async with app_state.lock:
        proxies = list(app_state.proxies.values())
        total = len(proxies)
        up_count = sum(1 for p in proxies if p.status == "up")
        down_count = sum(1 for p in proxies if p.status == "down")
        failure_rate = calculate_failure_rate(down_count, total)

        proxy_list = [
            ProxySummary(
                id=p.id,
                url=p.url,
                status=p.status,
                last_checked_at=p.last_checked_at,
                consecutive_failures=p.consecutive_failures,
            )
            for p in proxies
        ]

        return ProxiesListResponse(
            total=total,
            up=up_count,
            down=down_count,
            failure_rate=failure_rate,
            proxies=proxy_list,
        )


@router.get("/proxies/{proxy_id}", response_model=ProxyDetail)
async def get_proxy(proxy_id: str):
    """Return details for a single proxy. 404 for unknown IDs."""
    async with app_state.lock:
        proxy = app_state.proxies.get(proxy_id)
        if proxy is None:
            raise HTTPException(status_code=404, detail="Proxy not found")

        uptime_pct = 0.0
        if proxy.total_checks > 0:
            uptime_pct = round((proxy.successful_checks / proxy.total_checks) * 100, 1)

        return ProxyDetail(
            id=proxy.id,
            url=proxy.url,
            status=proxy.status,
            last_checked_at=proxy.last_checked_at,
            consecutive_failures=proxy.consecutive_failures,
            total_checks=proxy.total_checks,
            uptime_percentage=uptime_pct,
            history=[
                CheckRecord(checked_at=h["checked_at"], status=h["status"])
                for h in proxy.history
            ],
        )


@router.get("/proxies/{proxy_id}/history")
async def get_proxy_history(proxy_id: str):
    """Return check history for a single proxy as a JSON array."""
    async with app_state.lock:
        proxy = app_state.proxies.get(proxy_id)
        if proxy is None:
            raise HTTPException(status_code=404, detail="Proxy not found")

        return [
            {"checked_at": h["checked_at"], "status": h["status"]}
            for h in proxy.history
        ]


@router.delete("/proxies", status_code=204)
async def delete_proxies():
    """Clear the proxy pool. Alerts are preserved."""
    async with app_state.lock:
        app_state.proxies.clear()
        # Wake the monitor so alert resolution happens promptly
        app_state.config_changed.set()
    return Response(status_code=204)
