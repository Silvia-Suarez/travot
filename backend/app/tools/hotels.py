"""Lodging search: cache -> SerpApi google_hotels (quota) -> prefilled Google Hotels link.

One SerpApi call per search. `alquiler_vacacional` only -> `vacation_rentals=true`.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx

from app.schemas.trip_plan import LodgingOption
from app.services.cache import Cache, utcnow
from app.services.quota import SERPAPI, Quota
from app.tools._common import MAX_RESULTS, Clock
from app.tools.base import LodgingQuery, ToolResult
from app.tools.links import hotel_search_url
from app.tools.serpapi import SerpApiError, serpapi_search

logger = logging.getLogger(__name__)

WARN_NO_QUOTA = (
    "Alcanzamos el límite de búsquedas de hospedaje por ahora; usa el enlace de búsqueda "
    "prellenado para ver opciones y precios."
)
WARN_PROVIDER_ERROR = "El proveedor de hospedaje no respondió; usa el enlace de búsqueda."
WARN_NO_DETAILS = "No pudimos traer la ficha del hospedaje ahora; usa su enlace."
WARN_NO_RESULTS = "No encontramos hospedaje con estos filtros; usa el enlace de búsqueda."

# Google Hotels sort_by: 3 = lowest price, 8 = highest rating.
_SPENDING_PARAMS: dict[str, dict[str, Any]] = {
    "economico": {"sort_by": 3},
    "balanceado": {"rating": 8},  # 4.0+
    "premium": {"sort_by": 8},
}
_QUERY_SUFFIX = {"hostal": "hostal", "all_inclusive": "todo incluido"}


def _is_rental_search(q: LodgingQuery) -> bool:
    return set(q.lodging_types) == {"alquiler_vacacional"}


def _search_text(q: LodgingQuery) -> str:
    types = set(q.lodging_types)
    if len(types) == 1 and (suffix := _QUERY_SUFFIX.get(next(iter(types)))):
        return f"{q.query} {suffix}"
    return q.query


def _serp_params(q: LodgingQuery) -> dict[str, Any]:
    params: dict[str, Any] = {
        "engine": "google_hotels",
        "q": _search_text(q),
        "check_in_date": q.check_in.isoformat(),
        "check_out_date": q.check_out.isoformat(),
        "adults": q.travelers,
        "currency": q.currency,
        "hl": "es",
    }
    if _is_rental_search(q):
        params["vacation_rentals"] = "true"
    else:
        params.update(_SPENDING_PARAMS.get(q.spending, {}))
    return params


def _cache_params(q: LodgingQuery) -> dict[str, Any]:
    p = _serp_params(q)
    p.pop("engine")
    return p


def _to_24h(value: str | None, default: str) -> str:
    if not value:
        return default
    for fmt in ("%I:%M %p", "%I %p", "%H:%M"):
        try:
            return datetime.strptime(value.strip().upper(), fmt).strftime("%H:%M")
        except ValueError:
            continue
    return default


def _lodging_type(raw: str | None, q: LodgingQuery) -> str:
    if raw and "vacation" in raw.lower():
        return "alquiler_vacacional"
    types = [t for t in q.lodging_types if t != "alquiler_vacacional"]
    return types[0] if len(types) == 1 else "hotel"


def _to_option(p: dict[str, Any], q: LodgingQuery) -> LodgingOption | None:
    name = p.get("name")
    if not name:
        return None
    nights = max((q.check_out - q.check_in).days, 1)
    per_night = (p.get("rate_per_night") or {}).get("extracted_lowest")
    total = (p.get("total_rate") or {}).get("extracted_lowest")
    if total is None and per_night is not None:
        total = per_night * nights
    gps = p.get("gps_coordinates") or {}
    images = p.get("images") or []
    return LodgingOption(
        name=name,
        type=_lodging_type(p.get("type"), q),
        rating=p.get("overall_rating"),
        reviews=p.get("reviews"),
        price_per_night=float(per_night) if per_night is not None else None,
        price_total=float(total) if total is not None else None,
        currency=q.currency,
        lat=gps.get("latitude"),
        lon=gps.get("longitude"),
        area=p.get("address"),
        check_in_time=_to_24h(p.get("check_in_time"), "15:00"),
        check_out_time=_to_24h(p.get("check_out_time"), "12:00"),
        booking_url=p.get("link")
        or hotel_search_url(q.query, q.check_in, q.check_out, q.travelers, q.currency),
        thumbnail=images[0].get("thumbnail") if images else None,
        source="serpapi",
        property_token=p.get("property_token"),
    )


def parse_serpapi_hotels(data: dict[str, Any], q: LodgingQuery) -> list[LodgingOption]:
    options = (_to_option(p, q) for p in data.get("properties") or [])
    return [o for o in options if o is not None]


class HotelsTool:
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

    def _degraded(self, q: LodgingQuery, warning: str) -> ToolResult[list[LodgingOption]]:
        return ToolResult[list[LodgingOption]](
            data=[],
            source="link",
            fetched_at=self.clock(),
            degraded=True,
            warning=warning,
            fallback_url=hotel_search_url(
                q.query, q.check_in, q.check_out, q.travelers, q.currency
            ),
        )

    async def search_lodging(self, query: LodgingQuery) -> ToolResult[list[LodgingOption]]:
        params = _cache_params(query)
        cached = await self.cache.get("lodging", params)
        if cached is not None:
            return ToolResult[list[LodgingOption]](
                data=[LodgingOption.model_validate(o) for o in cached["options"]][:MAX_RESULTS],
                source="serpapi",
                fetched_at=datetime.fromisoformat(cached["fetched_at"]),
                from_cache=True,
            )

        if not self.serpapi_key or not await self.quota.try_acquire(SERPAPI):
            return self._degraded(query, WARN_NO_QUOTA)
        try:
            data = await serpapi_search(self.client, self.serpapi_key, _serp_params(query))
        except SerpApiError as exc:
            logger.warning("SerpApi hotels failed: %s", exc)
            return self._degraded(query, WARN_PROVIDER_ERROR)

        options = parse_serpapi_hotels(data, query)[:MAX_RESULTS]
        if not options:
            return self._degraded(query, WARN_NO_RESULTS)
        fetched_at = self.clock()
        await self.cache.set(
            "lodging",
            params,
            {
                "fetched_at": fetched_at.isoformat(),
                "options": [o.model_dump(mode="json") for o in options],
            },
        )
        return ToolResult[list[LodgingOption]](
            data=options, source="serpapi", fetched_at=fetched_at
        )

    async def lodging_details(
        self, property_token: str, query: LodgingQuery
    ) -> ToolResult[LodgingOption]:
        """On explicit user click only: 1 SerpApi search (cached 6 h)."""
        params = {
            "engine": "google_hotels",
            "property_token": property_token,
            "check_in_date": query.check_in.isoformat(),
            "check_out_date": query.check_out.isoformat(),
            "adults": query.travelers,
            "currency": query.currency,
            "hl": "es",
        }
        cached = await self.cache.get("hotel_details", params)
        if cached is not None:
            return ToolResult[LodgingOption](
                data=LodgingOption.model_validate(cached["option"]),
                source="serpapi",
                fetched_at=datetime.fromisoformat(cached["fetched_at"]),
                from_cache=True,
            )

        def degraded() -> ToolResult[LodgingOption]:
            return ToolResult[LodgingOption](
                data=None,
                source="link",
                fetched_at=self.clock(),
                degraded=True,
                warning=WARN_NO_DETAILS,
                fallback_url=hotel_search_url(
                    query.query, query.check_in, query.check_out, query.travelers, query.currency
                ),
            )

        if not self.serpapi_key or not await self.quota.try_acquire(SERPAPI):
            return degraded()
        try:
            data = await serpapi_search(self.client, self.serpapi_key, params)
        except SerpApiError as exc:
            logger.warning("SerpApi hotel details failed: %s", exc)
            return degraded()
        option = _to_option({"property_token": property_token, **data}, query)
        if option is None:
            return degraded()
        fetched_at = self.clock()
        await self.cache.set(
            "hotel_details",
            params,
            {"fetched_at": fetched_at.isoformat(), "option": option.model_dump(mode="json")},
        )
        return ToolResult[LodgingOption](data=option, source="serpapi", fetched_at=fetched_at)
