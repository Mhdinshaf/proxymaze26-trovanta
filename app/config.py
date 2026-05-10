"""
Application settings loaded from environment variables with sensible defaults.
"""

import os


# Server port (Railway injects PORT)
PORT: int = int(os.environ.get("PORT", "8000"))

# Default monitoring configuration
DEFAULT_CHECK_INTERVAL_SECONDS: int = 30
DEFAULT_REQUEST_TIMEOUT_MS: int = 5000

# Alert threshold (fixed by spec)
ALERT_THRESHOLD: float = 0.20

# Webhook retry settings
WEBHOOK_MAX_RETRY_SECONDS: int = 55  # stay under the 60s delivery window
WEBHOOK_INITIAL_BACKOFF_SECONDS: float = 1.0
WEBHOOK_BACKOFF_MULTIPLIER: float = 2.0

# Retryable HTTP status codes
RETRYABLE_STATUS_CODES: set[int] = {500, 502, 503, 504}
