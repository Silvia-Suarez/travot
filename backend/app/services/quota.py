"""SerpApi quota guard backed by `api_usage(provider, period, count)`.

Periods: monthly 'YYYY-MM' and hourly 'YYYY-MM-DDTHH' (UTC). Free plan: 250/month, 50/hour.
Once usage reaches `degrade_ratio` of either limit, `try_acquire` returns False and callers
degrade to a prefilled search link + warning.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Protocol

from app.services.cache import Clock, utcnow

SERPAPI = "serpapi"


def month_period(now: datetime) -> str:
    return now.strftime("%Y-%m")


def hour_period(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H")


class UsageStore(Protocol):
    async def get(self, provider: str, period: str) -> int: ...

    async def incr(self, provider: str, periods: list[str]) -> None: ...


class InMemoryUsageStore:
    def __init__(self) -> None:
        self.counts: dict[tuple[str, str], int] = {}

    async def get(self, provider: str, period: str) -> int:
        return self.counts.get((provider, period), 0)

    async def incr(self, provider: str, periods: list[str]) -> None:
        for p in periods:
            self.counts[(provider, p)] = self.counts.get((provider, p), 0) + 1


class PostgresUsageStore:
    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def get(self, provider: str, period: str) -> int:
        async with self._pool.connection() as conn:
            cur = await conn.execute(
                "SELECT count FROM api_usage WHERE provider = %s AND period = %s",
                (provider, period),
            )
            row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def incr(self, provider: str, periods: list[str]) -> None:
        async with self._pool.connection() as conn:
            for p in periods:
                await conn.execute(
                    """
                    INSERT INTO api_usage (provider, period, count) VALUES (%s, %s, 1)
                    ON CONFLICT (provider, period) DO UPDATE SET count = api_usage.count + 1
                    """,
                    (provider, p),
                )


class Quota:
    def __init__(
        self,
        store: UsageStore,
        *,
        monthly_limit: int,
        hourly_limit: int,
        degrade_ratio: float = 0.9,
        clock: Clock = utcnow,
    ) -> None:
        self.store = store
        self.monthly_cap = math.floor(monthly_limit * degrade_ratio)
        self.hourly_cap = math.floor(hourly_limit * degrade_ratio)
        self.clock = clock

    async def available(self, provider: str = SERPAPI) -> bool:
        try:
            now = self.clock()
            month = await self.store.get(provider, month_period(now))
            hour = await self.store.get(provider, hour_period(now))
        except Exception:
            return False  # unknown usage -> be safe, don't spend
        return month < self.monthly_cap and hour < self.hourly_cap

    async def record(self, provider: str = SERPAPI) -> None:
        now = self.clock()
        await self.store.incr(provider, [month_period(now), hour_period(now)])

    async def try_acquire(self, provider: str = SERPAPI) -> bool:
        """Check the quota and, if available, count one search *before* calling the API
        (conservative: a failed call still counts)."""
        if not await self.available(provider):
            return False
        try:
            await self.record(provider)
        except Exception:
            return False
        return True
