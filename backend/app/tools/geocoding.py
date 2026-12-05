"""Open-Meteo geocoding (free, no key). Cached 30 days."""

import logging

import httpx

from app.services.cache import Cache
from app.tools.base import Place

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
MAX_COUNT = 5


class GeocodingTool:
    def __init__(self, cache: Cache, client: httpx.AsyncClient) -> None:
        self._cache = cache
        self._client = client

    async def geocode(self, q: str, count: int = 5) -> list[Place]:
        q = (q or "").strip()
        if not q:
            return []
        count = max(1, min(count, MAX_COUNT))

        async def fetch() -> list[dict] | None:
            try:
                resp = await self._client.get(
                    GEOCODING_URL,
                    params={"name": q, "count": count, "language": "es", "format": "json"},
                )
                resp.raise_for_status()
                payload = resp.json()
            except (httpx.HTTPError, ValueError):
                logger.warning("geocoding request failed for %r", q, exc_info=True)
                return None
            places = [p for p in map(_to_place, payload.get("results") or []) if p is not None]
            # Never cache empty results (None => not stored).
            return [p.model_dump(mode="json") for p in places] or None

        value, _ = await self._cache.get_or_fetch("geocode", {"q": q, "count": count}, fetch)
        return [Place.model_validate(v) for v in value or []]


def _to_place(item: dict) -> Place | None:
    country = item.get("country")
    code = item.get("country_code")
    if not country or not code:
        return None
    try:
        return Place(
            name=item["name"],
            country=country,
            country_code=code.upper(),
            admin1=item.get("admin1") or None,
            lat=item["latitude"],
            lon=item["longitude"],
            timezone=item.get("timezone"),
            population=item.get("population"),
        )
    except (KeyError, ValueError):
        return None
