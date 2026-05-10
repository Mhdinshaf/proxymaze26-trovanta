"""GET /health — Proof of Life."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
async def health():
    """Returns service health status."""
    return {"status": "ok"}
