"""Rate-limiting configuration using slowapi.

Kept in its own module to avoid circular imports between main.py and routers.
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

    Rate limiting is disabled when the TESTING environment variable is set,
    so that test clients sharing one IP do not trip limits during test runs.
    """
    if os.getenv("TESTING", "false").lower() == "true":
        limiter.enabled = False
        return

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
