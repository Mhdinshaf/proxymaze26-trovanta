"""
Utility functions: ID generation, timestamps, proxy-ID extraction.
"""

import uuid
from datetime import datetime, timezone


def utc_now() -> str:
    """Return current UTC time in ISO 8601 format with Z suffix."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_now_dt() -> datetime:
    """Return current UTC datetime object."""
    return datetime.now(timezone.utc)


def unix_epoch(iso_str: str) -> int:
    """Convert ISO 8601 UTC string to Unix epoch integer."""
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    return int(dt.timestamp())


def calculate_failure_rate(down_count: int, total: int) -> float:
    """Return failure rate rounded to 4 decimals."""
    if total <= 0:
        return 0.0
    return round(down_count / total, 4)


def generate_alert_id() -> str:
    """Generate a unique alert ID."""
    return f"alert-{uuid.uuid4().hex[:8]}"


def generate_webhook_id() -> str:
    """Generate a unique webhook ID."""
    return f"wh-{uuid.uuid4().hex[:8]}"


def generate_integration_id() -> str:
    """Generate a unique integration ID."""
    return f"int-{uuid.uuid4().hex[:8]}"


def extract_proxy_id(url: str) -> str:
    """
    Extract proxy ID from URL: last path segment.
    https://proxy-provider.example/proxy/px-101  →  px-101
    """
    return url.rstrip("/").split("/")[-1]
