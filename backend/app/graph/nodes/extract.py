from datetime import timedelta
from typing import Any

from app.graph.assemble import trip_dates
from app.graph.nodes.common import add_warning, progress
from app.graph.state import TripState
from app.schemas import AirportRef, TripRequest
from app.tools.base import Airport, Tools

NEAR_KM = 150.0


def pick_airports(airports: list[Airport]) -> list[Airport]:
    """Nearest airport always; the others only if reasonably close."""
    return [a for i, a in enumerate(airports) if i == 0 or a.distance_km <= NEAR_KM]


def to_ref(a: Airport) -> AirportRef:
    return AirportRef(iata=a.iata, name=a.name, city=a.city, distance_km=a.distance_km)


def make_extract(tools: Tools):
    async def extract_and_validate(state: TripState) -> dict[str, Any]:
        progress("airports", "Buscando aeropuertos cercanos…")
        request = TripRequest.model_validate(state["request"])
        if request.dates.mode == "fixed":
            start, end = trip_dates(request)
        else:  # placeholder until pick_dates chooses the real combo
            start = request.dates.window_start
            end = start + timedelta(days=request.dates.duration_days)
        warnings: list[dict[str, Any]] = []
        airports: list[Airport] = []
        try:
            airports = pick_airports(
                await tools.nearest_airports(request.origin.lat, request.origin.lon, limit=3)
            )
        except Exception:
            add_warning(warnings, "tool_failure", "No pudimos buscar aeropuertos de origen.")
        if not airports:
            add_warning(warnings, "tool_failure", "No hay aeropuertos cercanos al origen.")
        progress("airports", "Aeropuertos de origen listos", "done" if airports else "failed")
        return {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "origin_airports": [a.model_dump(mode="json") for a in airports],
            "warnings": warnings,
        }

    return extract_and_validate
