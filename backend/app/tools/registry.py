from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from typing import Any

import httpx

from app.config import Settings, get_settings
from app.schemas.trip_plan import FlightOption, LodgingOption
from app.services.cache import Cache, CacheStore, PostgresCacheStore, utcnow
from app.services.quota import PostgresUsageStore, Quota, UsageStore
from app.tools import links
from app.tools._common import make_http_client
from app.tools.airports import AirportsTool
from app.tools.base import (
    Airport,
    BookingOption,
    FlightQuery,
    LodgingQuery,
    Place,
    Rates,
    SearchSnippet,
    ToolResult,
    Tools,
    WeatherSummary,
)
from app.tools.currency import CurrencyTool
from app.tools.fakes import FakeTools
from app.tools.flights import FlightsTool
from app.tools.geocoding import GeocodingTool
from app.tools.hotels import HotelsTool
from app.tools.weather import WeatherTool
from app.tools.web_search import WebSearchTool


class LazyPool:
    """psycopg AsyncConnectionPool opened on first use (get_tools() is sync)."""

    def __init__(self, database_url: str) -> None:
        self._url = database_url.replace("postgresql+psycopg://", "postgresql://")
        self._pool: Any = None

    @asynccontextmanager
    async def connection(self):
        if self._pool is None:
            from psycopg_pool import AsyncConnectionPool

            pool = AsyncConnectionPool(
                self._url, min_size=0, max_size=3, open=False, kwargs={"autocommit": True}
            )
            await pool.open(wait=False)
            self._pool = pool
        async with self._pool.connection() as conn:
            yield conn


class RealTools:
    def __init__(
        self,
        settings: Settings,
        *,
        cache_store: CacheStore,
        usage_store: UsageStore,
        client: httpx.AsyncClient | None = None,
        clock=utcnow,
    ) -> None:
        self.cache = Cache(cache_store, clock=clock)
        self.quota = Quota(
            usage_store,
            monthly_limit=settings.SERPAPI_MONTHLY_LIMIT,
            hourly_limit=settings.SERPAPI_HOURLY_LIMIT,
            degrade_ratio=settings.QUOTA_DEGRADE_RATIO,
            clock=clock,
        )
        self.client = client or make_http_client()
        self.clock = clock
        key = settings.SERPAPI_API_KEY
        self._geo = GeocodingTool(self.cache, self.client)
        self._airports = AirportsTool()
        self._flights = FlightsTool(self.cache, self.quota, self.client, key, clock=clock)
        self._hotels = HotelsTool(self.cache, self.quota, self.client, key, clock=clock)
        self._currency = CurrencyTool(self.cache, self.client, clock=clock)
        self._weather = WeatherTool(self.cache, self.client, clock=clock)
        self._web = WebSearchTool(
            self.cache,
            self.client,
            settings.DEEPSEEK_API_KEY,
            base_url=settings.DEEPSEEK_BASE_URL,
            clock=clock,
        )

    async def geocode(self, q: str, count: int = 5) -> list[Place]:
        return await self._geo.geocode(q, count)

    async def nearest_airports(self, lat: float, lon: float, limit: int = 3) -> list[Airport]:
        return await self._airports.nearest_airports(lat, lon, limit)

    async def search_flights(self, query: FlightQuery) -> ToolResult[list[FlightOption]]:
        return await self._flights.search_flights(query)

    async def search_lodging(self, query: LodgingQuery) -> ToolResult[list[LodgingOption]]:
        return await self._hotels.search_lodging(query)

    async def get_rates(self, base: str) -> ToolResult[Rates]:
        return await self._currency.get_rates(base)

    async def get_weather(
        self, lat: float, lon: float, start: date, end: date
    ) -> ToolResult[WeatherSummary]:
        return await self._weather.get_weather(lat, lon, start, end)

    async def web_search(self, query: str) -> ToolResult[list[SearchSnippet]]:
        return await self._web.web_search(query)

    async def flight_booking_options(
        self, booking_token: str, currency: str
    ) -> ToolResult[list[BookingOption]]:
        return await self._flights.flight_booking_options(booking_token, currency)

    async def lodging_details(
        self, property_token: str, query: LodgingQuery
    ) -> ToolResult[LodgingOption]:
        return await self._hotels.lodging_details(property_token, query)

    def flight_search_url(
        self,
        origin_iata: str,
        destination_iata: str,
        depart: date,
        ret: date | None,
        travelers: int,
    ) -> str:
        return links.flight_search_url(origin_iata, destination_iata, depart, ret, travelers)

    def hotel_search_url(self, query: str, check_in: date, check_out: date, travelers: int) -> str:
        return links.hotel_search_url(query, check_in, check_out, travelers)


_real: RealTools | None = None


def build_real_tools(settings: Settings) -> RealTools:
    pool = LazyPool(settings.DATABASE_URL)
    return RealTools(
        settings, cache_store=PostgresCacheStore(pool), usage_store=PostgresUsageStore(pool)
    )


def get_tools() -> Tools:
    global _real
    settings = get_settings()
    if settings.TOOLS_MODE == "fake":
        return FakeTools()
    if _real is None:
        _real = build_real_tools(settings)
    return _real
