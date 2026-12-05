import asyncio
from datetime import date, timedelta
from typing import Any

from app.graph.nodes.common import add_warning, collect_result, progress
from app.graph.state import TripState
from app.schemas import FlightOption, TripRequest
from app.tools.base import FlightQuery, LodgingQuery, Tools

MAX_COMBOS = 3


def flight_queries(
    request: TripRequest,
    origin_iata: str,
    dest_iata: str,
    start: date,
    end: date,
    *,
    prefer_direct: bool | None = None,
    allow_paid_fallback: bool = True,
) -> tuple[FlightQuery, FlightQuery]:
    direct = request.spending == "premium" if prefer_direct is None else prefer_direct
    common = {
        "travelers": request.travelers,
        "currency": request.currency,
        "prefer_direct": direct,
        "allow_paid_fallback": allow_paid_fallback,
    }
    out = FlightQuery(origin_iata=origin_iata, destination_iata=dest_iata, date=start, **common)
    back = FlightQuery(origin_iata=dest_iata, destination_iata=origin_iata, date=end, **common)
    return out, back


def lodging_query(
    request: TripRequest, state: TripState, start: date, end: date, hint: str | None = None
) -> LodgingQuery:
    dest = state["destination"]
    query = dest["city"] + (f" {hint}" if hint else "")
    return LodgingQuery(
        query=query,
        lat=dest["lat"],
        lon=dest["lon"],
        check_in=start,
        check_out=end,
        travelers=request.travelers,
        currency=request.currency,
        lodging_types=list(request.lodging_types),
        spending=request.spending,
    )


def _cheapest(options: list[FlightOption] | None) -> float:
    prices = [o.price_total for o in options or [] if o.price_total is not None]
    return min(prices) if prices else float("inf")


def candidate_dates(request: TripRequest) -> list[tuple[date, date]]:
    d = request.dates
    assert d.mode == "flexible"
    span = max((d.window_end - d.window_start).days - d.duration_days, 0)
    n = min(MAX_COMBOS, span + 1)
    offsets = sorted({round(i * span / (n - 1)) for i in range(n)}) if n > 1 else [0]
    return [
        (d.window_start + timedelta(days=o), d.window_start + timedelta(days=o + d.duration_days))
        for o in offsets
    ]


def make_pick_dates(tools: Tools):
    async def pick_dates(state: TripState) -> dict[str, Any]:
        progress("flights", "Comparando fechas para encontrar el mejor precio…")
        request = TripRequest.model_validate(state["request"])
        combos = candidate_dates(request)
        warnings: list[dict[str, Any]] = []
        origin = (state.get("origin_airports") or [{}])[0].get("iata")
        dest = (state.get("dest_airports") or [{}])[0].get("iata")
        best = combos[0]
        if origin and dest:

            async def total(c: tuple[date, date]) -> float:
                out_q, back_q = flight_queries(
                    request, origin, dest, c[0], c[1], allow_paid_fallback=False
                )
                try:
                    out, back = await asyncio.gather(
                        tools.search_flights(out_q), tools.search_flights(back_q)
                    )
                except Exception:
                    return float("inf")
                return _cheapest(out.data) + _cheapest(back.data)

            totals = await asyncio.gather(*(total(c) for c in combos))
            if min(totals) == float("inf"):
                add_warning(
                    warnings,
                    "estimate",
                    "No pudimos comparar precios entre fechas; usamos las primeras de tu ventana.",
                )
            else:
                best = combos[totals.index(min(totals))]
        else:
            add_warning(warnings, "tool_failure", "Sin aeropuertos para comparar fechas.")
        progress("flights", f"Fechas elegidas: {best[0]} a {best[1]}", "done")
        return {"start": best[0].isoformat(), "end": best[1].isoformat(), "warnings": warnings}

    return pick_dates


def make_parallel_search(tools: Tools):
    async def parallel_search(state: TripState) -> dict[str, Any]:
        request = TripRequest.model_validate(state["request"])
        start, end = date.fromisoformat(state["start"]), date.fromisoformat(state["end"])
        dest = state["destination"]
        warnings: list[dict[str, Any]] = []
        sources: list[dict[str, Any]] = []
        origin = (state.get("origin_airports") or [{}])[0].get("iata")
        dest_iata = (state.get("dest_airports") or [{}])[0].get("iata")
        progress("flights", "Buscando vuelos…")
        progress("lodging", "Buscando hospedaje…")
        progress("context", "Consultando clima y contexto…")
        # TODO(P2): optional web search (max 1 per trip) is OFF in the MVP.

        async def safe(label: str, coro) -> Any:
            try:
                return await coro
            except Exception:
                add_warning(warnings, "tool_failure", f"No pudimos consultar {label}.")
                return None

        async def nothing() -> None:
            return None

        flights_ok = bool(origin and dest_iata)
        if flights_ok:
            out_q, back_q = flight_queries(request, origin, dest_iata, start, end)
        else:
            add_warning(warnings, "tool_failure", "Sin aeropuertos: no se buscaron vuelos.")
        # exactly 3 searchable calls (outbound, inbound, lodging) + free weather
        out_r, back_r, lodg_r, weather_r = await asyncio.gather(
            safe("los vuelos de ida", tools.search_flights(out_q)) if flights_ok else nothing(),
            safe("los vuelos de regreso", tools.search_flights(back_q))
            if flights_ok
            else nothing(),
            safe("el hospedaje", tools.search_lodging(lodging_query(request, state, start, end))),
            safe("el clima", tools.get_weather(dest["lat"], dest["lon"], start, end)),
        )
        collect_result("flights.outbound", "vuelos de ida", out_r, warnings, sources)
        collect_result("flights.inbound", "vuelos de regreso", back_r, warnings, sources)
        collect_result("lodging", "hospedaje", lodg_r, warnings, sources)
        collect_result("weather", "clima", weather_r, warnings, sources)
        progress("flights", "Vuelos listos", "done" if flights_ok else "failed")
        progress("lodging", "Hospedaje listo", "done" if lodg_r and lodg_r.data else "failed")
        progress("context", "Contexto listo", "done")

        flight_url = hotel_url = None
        if flights_ok:
            flight_url = tools.flight_search_url(origin, dest_iata, start, end, request.travelers)
        hotel_url = tools.hotel_search_url(dest["city"], start, end, request.travelers)
        dump = lambda r: [o.model_dump(mode="json") for o in (r.data if r and r.data else [])]  # noqa: E731
        return {
            "outbound_options": dump(out_r),
            "inbound_options": dump(back_r),
            "lodging_options": dump(lodg_r),
            "weather_summary": weather_r.data.summary if weather_r and weather_r.data else None,
            "flight_search_url": flight_url,
            "hotel_search_url": hotel_url,
            "warnings": warnings,
            "sources": sources,
        }

    return parallel_search
