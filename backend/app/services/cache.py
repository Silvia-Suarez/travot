"""Mandatory response cache for every external call (see CLAUDE.md "costo mínimo").

Key = sha256(provider + normalized params). Values must be JSON-serializable (tools store
`model_dump(mode="json")` output). Two stores: in-memory (tests / no DB) and Postgres
(`api_cache` table created by S3's Alembic migration).
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

logger = logging.getLogger(__name__)

# TTL per cache namespace ("provider" in api_cache).
TTL: dict[str, timedelta] = {
    "flights": timedelta(hours=6),
    "lodging": timedelta(hours=6),
    "rates": timedelta(hours=24),
    "geocode": timedelta(days=30),
    "weather": timedelta(hours=3),
    "web_search": timedelta(hours=24),
    "flight_booking": timedelta(hours=6),
    "hotel_details": timedelta(hours=6),
}
DEFAULT_TTL = timedelta(hours=6)

Clock = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(UTC)


def _normalize(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip().lower()
    if isinstance(value, dict):
        return {str(k): _normalize(v) for k, v in value.items() if v is not None}
    if isinstance(value, list | tuple | set):
        items = [_normalize(v) for v in value]
        return sorted(items, key=repr) if isinstance(value, set) else items
    if isinstance(value, float):
        return round(value, 4)
    return value


def make_key(provider: str, params: dict[str, Any]) -> str:
    payload = json.dumps(_normalize(params), sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(f"{provider}|{payload}".encode()).hexdigest()


class CacheStore(Protocol):
    async def get(self, key: str, now: datetime) -> Any | None: ...

    async def set(self, key: str, provider: str, value: Any, expires_at: datetime) -> None: ...


class InMemoryCacheStore:
    def __init__(self) -> None:
        self._data: dict[str, tuple[Any, datetime]] = {}

    async def get(self, key: str, now: datetime) -> Any | None:
        hit = self._data.get(key)
        if hit is None:
            return None
        value, expires_at = hit
        if expires_at <= now:
            self._data.pop(key, None)
            return None
        return value

    async def set(self, key: str, provider: str, value: Any, expires_at: datetime) -> None:
        self._data[key] = (value, expires_at)


class PostgresCacheStore:
    """Uses the `api_cache` table. `pool` is a psycopg_pool.AsyncConnectionPool."""

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def get(self, key: str, now: datetime) -> Any | None:
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                "SELECT response FROM api_cache WHERE key = %s AND expires_at > %s", (key, now)
            )
            row = await cur.fetchone()
        return row[0] if row else None

    async def set(self, key: str, provider: str, value: Any, expires_at: datetime) -> None:
        from psycopg.types.json import Jsonb

        async with self._pool.connection() as conn:
            await conn.execute(
                """
                INSERT INTO api_cache (key, provider, response, expires_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (key) DO UPDATE
                SET response = EXCLUDED.response, expires_at = EXCLUDED.expires_at,
                    created_at = now()
                """,
                (key, provider, Jsonb(value), expires_at),
            )


class Cache:
    def __init__(self, store: CacheStore, clock: Clock = utcnow) -> None:
        self.store = store
        self.clock = clock

    async def get(self, provider: str, params: dict[str, Any]) -> Any | None:
        try:
            return await self.store.get(make_key(provider, params), self.clock())
        except Exception:  # cache must never break a search
            logger.warning("cache read failed for %s", provider, exc_info=True)
            return None

    async def set(
        self, provider: str, params: dict[str, Any], value: Any, ttl: timedelta | None = None
    ) -> None:
        expires_at = self.clock() + (ttl or TTL.get(provider, DEFAULT_TTL))
        try:
            await self.store.set(make_key(provider, params), provider, value, expires_at)
        except Exception:
            logger.warning("cache write failed for %s", provider, exc_info=True)

    async def get_or_fetch(
        self,
        provider: str,
        params: dict[str, Any],
        fetch: Callable[[], Awaitable[Any]],
        ttl: timedelta | None = None,
    ) -> tuple[Any, bool]:
        """Return (value, from_cache). `fetch` result is stored only if not None."""
        cached = await self.get(provider, params)
        if cached is not None:
            return cached, True
        value = await fetch()
        if value is not None:
            await self.set(provider, params, value, ttl)
        return value, False
