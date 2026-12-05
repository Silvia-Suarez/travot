"""CONTRACT between S1 (real tools), S2 (graph) and the fakes. Changes must be additive only.

Cost rules (see CLAUDE.md): every flight/lodging/rates/geocode call goes through the Postgres
cache (flights/lodging 6 h, rates 24 h, geocode 30 d); SerpApi is quota-limited and degrades to
a prefilled search URL (ToolResult.degraded=True, fallback_url set); at most 5 results are
returned per search; per trip: max 3 SerpApi calls and 1 web search.
"""

from datetime import date, datetime
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from app.schemas.common import CityRef
from app.schemas.trip_plan import FlightOption, LodgingOption


class Place(CityRef):
    population: int | None = None


class Airport(BaseModel):
    iata: str
    name: str
    city: str
    country_code: str
    lat: float
    lon: float
    distance_km: float


class FlightQuery(BaseModel):
    origin_iata: str
    destination_iata: str
    date: date
    travelers: int
    currency: str
    prefer_direct: bool = False
    # False = never fall back to SerpApi (paid quota); used by flexible-date exploration.
    allow_paid_fallback: bool = True


class LodgingQuery(BaseModel):
    query: str
    lat: float
    lon: float
    check_in: date
    check_out: date
    travelers: int
    currency: str
    lodging_types: list[str]
    spending: str


class Rates(BaseModel):
    base: str
    rates: dict[str, float]
    fetched_at: datetime


class WeatherSummary(BaseModel):
    approximate: bool
    summary: str
    daily: list[dict] = []


class SearchSnippet(BaseModel):
    title: str
    url: str
    snippet: str


class BookingOption(BaseModel):
    """One seller for a flight (SerpApi booking_options). If `post_data` is set, the client
    must POST it to `url` (form submit); otherwise a plain GET link."""

    book_with: str
    price: float | None = None
    currency: str
    url: str | None = None
    post_data: str | None = None


class ToolResult[T](BaseModel):
    data: T | None = None
    source: str
    fetched_at: datetime
    from_cache: bool = False
    degraded: bool = False
    warning: str | None = None
    fallback_url: str | None = None


@runtime_checkable
class Tools(Protocol):
    async def geocode(self, q: str, count: int = 5) -> list[Place]:
        """Geocode a free-text place. Cached 30 days. Max `count` (<=5) results."""
        ...

    async def nearest_airports(self, lat: float, lon: float, limit: int = 3) -> list[Airport]:
        """Nearest commercial airports (local airportsdata + haversine). No network."""
        ...

    async def search_flights(self, query: FlightQuery) -> ToolResult[list[FlightOption]]:
        """One-way flights, max 5 results. Cache 6 h; SerpApi quota-aware (degrades to URL)."""
        ...

    async def search_lodging(self, query: LodgingQuery) -> ToolResult[list[LodgingOption]]:
        """Lodging, max 5 results. Cache 6 h; SerpApi quota-aware (degrades to URL)."""
        ...

    async def get_rates(self, base: str) -> ToolResult[Rates]:
        """Exchange rates for `base`. Cache 24 h."""
        ...

    async def get_weather(
        self, lat: float, lon: float, start: date, end: date
    ) -> ToolResult[WeatherSummary]:
        """Forecast, or climatological approximation (approximate=True) if out of range."""
        ...

    async def web_search(self, query: str) -> ToolResult[list[SearchSnippet]]:
        """Optional web search. Max 1 per trip, max 5 results."""
        ...

    def flight_search_url(
        self,
        origin_iata: str,
        destination_iata: str,
        depart: date,
        ret: date | None,
        travelers: int,
    ) -> str:
        """Prefilled flight search URL (no cost, no network)."""
        ...

    def hotel_search_url(self, query: str, check_in: date, check_out: date, travelers: int) -> str:
        """Prefilled hotel search URL (no cost, no network)."""
        ...


@runtime_checkable
class OnDemandTools(Protocol):
    """Extra SerpApi lookups, ONLY on explicit user click (each costs 1 search)."""

    async def flight_booking_options(
        self, booking_token: str, currency: str
    ) -> ToolResult[list[BookingOption]]: ...

    async def lodging_details(
        self, property_token: str, query: LodgingQuery
    ) -> ToolResult[LodgingOption]: ...
