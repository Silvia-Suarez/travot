"""Nearest commercial airports from the local airportsdata dataset (no network)."""

import math
from functools import lru_cache

import airportsdata

from app.tools.base import Airport

MAX_LIMIT = 5
_EXCLUDED = ("air base", "heliport", "military", "air force", "base aérea", "base aerea")
_EARTH_RADIUS_KM = 6371.0088


@lru_cache(maxsize=1)
def _load() -> dict[str, dict]:
    data = airportsdata.load("IATA")
    return {
        code: entry
        for code, entry in data.items()
        if len(code) == 3 and not any(bad in (entry.get("name") or "").lower() for bad in _EXCLUDED)
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _to_airport(code: str, entry: dict, distance_km: float) -> Airport:
    return Airport(
        iata=code,
        name=entry["name"],
        city=entry.get("city") or "",
        country_code=entry.get("country") or "",
        lat=entry["lat"],
        lon=entry["lon"],
        distance_km=round(distance_km, 1),
    )


def airport_by_iata(code: str) -> Airport | None:
    code = (code or "").strip().upper()
    entry = _load().get(code)
    return _to_airport(code, entry, 0.0) if entry else None


def is_international(origin_iata: str, dest_iata: str) -> bool:
    """True if the airports are in different countries; unknown airports count as international."""
    a, b = airport_by_iata(origin_iata), airport_by_iata(dest_iata)
    if a is None or b is None or not a.country_code or not b.country_code:
        return True
    return a.country_code != b.country_code


class AirportsTool:
    async def nearest_airports(self, lat: float, lon: float, limit: int = 3) -> list[Airport]:
        limit = max(1, min(limit, MAX_LIMIT))
        ranked = sorted(
            ((haversine_km(lat, lon, e["lat"], e["lon"]), c) for c, e in _load().items()),
        )
        return [_to_airport(c, _load()[c], d) for d, c in ranked[:limit]]
