"""Rate-limiting configuration using slowapi.

Kept in its own module to avoid circular imports between main.py and routers.

Rate limiting is disabled by default for local development and testing.
Set ENABLE_RATE_LIMITING=true to re-enable in production.
"""

import os

from fastapi import Request
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import _rate_limit_exceeded_handler
from slowapi.util import get_remote_address


def _client_ip(request: Request) -> str:
    """Rate-limit key: direct client IP (not X-Forwarded-For, which is spoofable)."""
    return get_remote_address(request)


limiter = Limiter(key_func=_client_ip)


def install_rate_limiting(app):
    """Attach the limiter and its exception handler to a FastAPI app.

    Rate limiting is disabled unless ENABLE_RATE_LIMITING=true is set.
    """
    if os.getenv("ENABLE_RATE_LIMITING", "false").lower() != "true":
        limiter.enabled = False
        return

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
