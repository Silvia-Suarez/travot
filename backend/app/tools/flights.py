"""One-way flight search: cache -> fast-flights (free) -> SerpApi google_flights (quota) ->
prefilled Google Flights link + warning.

`FlightQuery.allow_paid_fallback=False` (flexible-date exploration) never touches SerpApi.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

import airportsdata
import httpx
from fast_flights import FlightQuery as FFQuery
from fast_flights import Passengers, create_query, get_flights

from app.schemas.trip_plan import FlightOption
from app.services.cache import Cache, utcnow
from app.services.quota import SERPAPI, Quota
from app.tools._common import MAX_RESULTS, Clock
from app.tools.airports import is_international
from app.tools.base import BookingOption, FlightQuery, ToolResult
from app.tools.links import flight_search_url
from app.tools.serpapi import SerpApiError, serpapi_search

logger = logging.getLogger(__name__)

WARN_NO_RESULTS = (
    "No encontramos vuelos para esta ruta y fecha; usa el enlace de búsqueda para verlos."
)
WARN_FREE_ONLY = "La búsqueda gratuita de vuelos no devolvió resultados; usa el enlace de búsqueda."
WARN_NO_QUOTA = (
    "Alcanzamos el límite de búsquedas de vuelos por ahora; usa el enlace de búsqueda "
    "prellenado para ver precios actualizados."
)
WARN_NO_BOOKING = (
    "No pudimos traer las opciones de reserva ahora; usa el enlace del vuelo para reservar."
)
WARN_PROVIDER_ERROR = "El proveedor de vuelos no respondió; usa el enlace de búsqueda prellenado."


@lru_cache(maxsize=1)
def _airports() -> dict[str, dict]:
    return airportsdata.load("IATA")


def _tz(iata: str) -> ZoneInfo | None:
    info = _airports().get(iata.upper())
    try:
        return ZoneInfo(info["tz"]) if info and info.get("tz") else None
    except Exception:
        return None


def _local_dt(value: datetime, iata: str) -> datetime:
    tz = _tz(iata)
    return value.replace(tzinfo=tz) if tz else value


def _cache_params(q: FlightQuery) -> dict[str, Any]:
    return {
        "origin": q.origin_iata,
        "destination": q.destination_iata,
        "date": q.date.isoformat(),
        "travelers": q.travelers,
        "currency": q.currency,
    }


def _rank(options: list[FlightOption], prefer_direct: bool) -> list[FlightOption]:
    def key(o: FlightOption):
        price = o.price_total if o.price_total is not None else float("inf")
        return (o.stops, price) if prefer_direct else (price, o.stops)

    return sorted(options, key=key)[:MAX_RESULTS]


# --- fast-flights -------------------------------------------------------------------------


def _ff_query(q: FlightQuery):
    return create_query(
        flights=[
            FFQuery(
                date=q.date.isoformat(), from_airport=q.origin_iata, to_airport=q.destination_iata
            )
        ],
        trip="one-way",
        passengers=Passengers(adults=q.travelers),
        language="es",
        currency=q.currency,
    )


def fast_flights_search(q: FlightQuery) -> list[FlightOption]:
    """Blocking scrape (run in a thread). Raises on failure."""
    ff_query = _ff_query(q)
    results = get_flights(ff_query)
    url = ff_query.url()
    intl = is_international(q.origin_iata, q.destination_iata)
    out: list[FlightOption] = []
    for r in results:
        segs = list(getattr(r, "flights", None) or [])
        if not segs:
            continue
        first, last = segs[0], segs[-1]
        dep = _local_dt(
            datetime(*first.departure.date, *first.departure.time), first.from_airport.code
        )
        arr = _local_dt(datetime(*last.arrival.date, *last.arrival.time), last.to_airport.code)
        if dep.tzinfo and arr.tzinfo:
            duration = int((arr - dep).total_seconds() // 60)
        else:
            duration = sum(int(s.duration or 0) for s in segs)
        price = float(r.price) if getattr(r, "price", None) else None
        out.append(
            FlightOption(
                airline=", ".join(dict.fromkeys(r.airlines)) if r.airlines else "Varias",
                flight_numbers=[],
                departure_airport=first.from_airport.code,
                arrival_airport=last.to_airport.code,
                departure_time=dep,
                arrival_time=arr,
                duration_minutes=duration,
                stops=len(segs) - 1,
                price_total=price,
                currency=q.currency,
                booking_url=url,
                is_international=intl,
                source="fast-flights",
            )
        )
    return out


# --- SerpApi ------------------------------------------------------------------------------


def _serp_params(q: FlightQuery) -> dict[str, Any]:
    return {
        "engine": "google_flights",
        "type": 2,  # one way
        "departure_id": q.origin_iata,
        "arrival_id": q.destination_iata,
        "outbound_date": q.date.isoformat(),
        "adults": q.travelers,
        "currency": q.currency,
        "hl": "es",
    }


def parse_serpapi_flights(data: dict[str, Any], q: FlightQuery) -> list[FlightOption]:
    fallback = flight_search_url(
        q.origin_iata, q.destination_iata, q.date, None, q.travelers, q.currency
    )
    intl = is_international(q.origin_iata, q.destination_iata)
    out: list[FlightOption] = []
    for item in [*(data.get("best_flights") or []), *(data.get("other_flights") or [])]:
        segs = item.get("flights") or []
        if not segs:
            continue
        try:
            first, last = segs[0], segs[-1]
            dep_code = first["departure_airport"]["id"]
            arr_code = last["arrival_airport"]["id"]
            dep = _local_dt(
                datetime.strptime(first["departure_airport"]["time"], "%Y-%m-%d %H:%M"), dep_code
            )
            arr = _local_dt(
                datetime.strptime(last["arrival_airport"]["time"], "%Y-%m-%d %H:%M"), arr_code
            )
        except (KeyError, TypeError, ValueError):
            continue
        airlines = [s.get("airline") for s in segs if s.get("airline")]
        price = item.get("price")
        out.append(
            FlightOption(
                airline=", ".join(dict.fromkeys(airlines)) or "Varias",
                flight_numbers=[s["flight_number"] for s in segs if s.get("flight_number")],
                departure_airport=dep_code,
                arrival_airport=arr_code,
                departure_time=dep,
                arrival_time=arr,
                duration_minutes=int(
                    item.get("total_duration") or sum(int(s.get("duration") or 0) for s in segs)
                ),
                stops=len(segs) - 1,
                price_total=float(price) if isinstance(price, int | float) else None,
                currency=q.currency,
                booking_url=fallback,
                is_international=intl,
                source="serpapi",
                booking_token=item.get("booking_token"),
            )
        )
    return out


# --- Tool ---------------------------------------------------------------------------------


class FlightsTool:
    def __init__(
        self,
        cache: Cache,
        quota: Quota,
        client: httpx.AsyncClient,
        serpapi_key: str | None,
        clock: Clock = utcnow,
    ) -> None:
        self.cache = cache
        self.quota = quota
        self.client = client
        self.serpapi_key = serpapi_key
        self.clock = clock

    def _result(self, data: list[FlightOption] | None, source: str, **kw) -> ToolResult:
        return ToolResult[list[FlightOption]](
            data=data, source=source, fetched_at=self.clock(), **kw
        )

    def _degraded(self, q: FlightQuery, warning: str) -> ToolResult[list[FlightOption]]:
        url = flight_search_url(
            q.origin_iata, q.destination_iata, q.date, None, q.travelers, q.currency
        )
        return self._result([], "link", degraded=True, warning=warning, fallback_url=url)

    async def search_flights(self, query: FlightQuery) -> ToolResult[list[FlightOption]]:
        params = _cache_params(query)
        cached = await self.cache.get("flights", params)
        if cached is not None:
            data = [FlightOption.model_validate(o) for o in cached["options"]]
            return ToolResult[list[FlightOption]](
                data=_rank(data, query.prefer_direct),
                source=cached["source"],
                fetched_at=datetime.fromisoformat(cached["fetched_at"]),
                from_cache=True,
            )

        options: list[FlightOption] = []
        source = "fast-flights"
        try:
            options = await asyncio.to_thread(fast_flights_search, query)
        except Exception as exc:  # scraping is fragile: any failure -> fallback
            logger.info("fast-flights failed (%s); considering SerpApi", type(exc).__name__)

        if not options:
            if not query.allow_paid_fallback:
                return self._degraded(query, WARN_FREE_ONLY)
            if not self.serpapi_key or not await self.quota.try_acquire(SERPAPI):
                return self._degraded(query, WARN_NO_QUOTA)
            try:
                data = await serpapi_search(self.client, self.serpapi_key, _serp_params(query))
            except SerpApiError as exc:
                logger.warning("SerpApi flights failed: %s", exc)
                return self._degraded(query, WARN_PROVIDER_ERROR)
            options = parse_serpapi_flights(data, query)
            source = "serpapi"
            if not options:
                return self._degraded(query, WARN_NO_RESULTS)

        fetched_at = self.clock()
        await self.cache.set(
            "flights",
            params,
            {
                "source": source,
                "fetched_at": fetched_at.isoformat(),
                "options": [o.model_dump(mode="json") for o in options[:20]],
            },
        )
        return self._result(_rank(options, query.prefer_direct), source)

    async def flight_booking_options(
        self, booking_token: str, currency: str
    ) -> ToolResult[list[BookingOption]]:
        """On explicit user click only: 1 SerpApi search (cached 6 h)."""
        params = {"booking_token": booking_token, "currency": currency}
        cached = await self.cache.get("flight_booking", params)
        if cached is not None:
            return ToolResult[list[BookingOption]](
                data=[BookingOption.model_validate(o) for o in cached["options"]],
                source="serpapi",
                fetched_at=datetime.fromisoformat(cached["fetched_at"]),
                from_cache=True,
            )

        def degraded() -> ToolResult[list[BookingOption]]:
            return ToolResult[list[BookingOption]](
                data=[],
                source="link",
                fetched_at=self.clock(),
                degraded=True,
                warning=WARN_NO_BOOKING,
            )

        if not self.serpapi_key or not await self.quota.try_acquire(SERPAPI):
            return degraded()
        try:
            data = await serpapi_search(
                self.client,
                self.serpapi_key,
                {**params, "engine": "google_flights", "hl": "es"},
            )
        except SerpApiError as exc:
            logger.warning("SerpApi booking options failed: %s", exc)
            return degraded()
        options = parse_booking_options(data, currency)
        if not options:
            return degraded()
        fetched_at = self.clock()
        await self.cache.set(
            "flight_booking",
            params,
            {
                "fetched_at": fetched_at.isoformat(),
                "options": [o.model_dump(mode="json") for o in options],
            },
        )
        return ToolResult[list[BookingOption]](
            data=options, source="serpapi", fetched_at=fetched_at
        )


def parse_booking_options(data: dict[str, Any], currency: str) -> list[BookingOption]:
    out: list[BookingOption] = []
    for item in data.get("booking_options") or []:
        part = item.get("together") or item.get("departing")
        if not part or not part.get("book_with"):
            continue
        req = part.get("booking_request") or {}
        price = part.get("price")
        out.append(
            BookingOption(
                book_with=part["book_with"],
                price=float(price) if isinstance(price, int | float) else None,
                currency=currency,
                url=req.get("url"),
                post_data=req.get("post_data"),
            )
        )
    return out[:MAX_RESULTS]
