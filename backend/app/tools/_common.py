"""Shared helpers for real tool implementations."""

from collections.abc import Callable
from datetime import datetime

import httpx

from app.services.cache import utcnow

HTTP_TIMEOUT = httpx.Timeout(15.0, connect=5.0)
MAX_RESULTS = 5

Clock = Callable[[], datetime]


def make_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=HTTP_TIMEOUT, headers={"User-Agent": "travot/0.1"})


__all__ = ["HTTP_TIMEOUT", "MAX_RESULTS", "Clock", "make_http_client", "utcnow"]
