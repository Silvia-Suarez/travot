from datetime import date

import httpx
import pytest
import respx
from fast_flights.model import Airport as FFAirport
from fast_flights.model import CarbonEmission, Flights, SimpleDatetime, SingleFlight

from app.services.quota import InMemoryUsageStore, Quota, month_period
from app.tools import flights as flights_mod
from app.tools.base import FlightQuery
from app.tools.flights import FlightsTool
from app.tools.serpapi import SERPAPI_URL

from .conftest import Clock, load_fixture

QUERY = FlightQuery(
    origin_iata="BOG", destination_iata="CTG", date=date(2027, 3, 10), travelers=2, currency="COP"
)


def _ff_result(price: int, hour: int, stops: int = 0) -> Flights:
    segs = [
        SingleFlight(
            from_airport=FFAirport(name="El Dorado", code="BOG"),
            to_airport=FFAirport(name="Rafael Núñez", code="CTG"),
            departure=SimpleDatetime(date=(2027, 3, 10), time=(hour, 0)),
            arrival=SimpleDatetime(date=(2027, 3, 10), time=(hour + 1, 30)),
            duration=90,
            plane_type="A320",
        )
    ] * (stops + 1)
    return Flights(
        type="AV", price=price, airlines=["Avianca"], flights=segs, carbon=CarbonEmission(0, 0)
    )


@pytest.fixture
def ff_calls(monkeypatch):
    """Replace fast-flights network call; returns a list to configure results/errors."""
    state: dict = {"calls": 0, "result": [], "error": None}

    def fake_get_flights(q):
        state["calls"] += 1
        if state["error"]:
            raise state["error"]
        return state["result"]

    monkeypatch.setattr(flights_mod, "get_flights", fake_get_flights)
    return state


def make_tool(cache, quota, client, clock, key: str | None = "test-key") -> FlightsTool:
    return FlightsTool(cache, quota, client, key, clock=clock)


async def test_fast_flights_mapping_and_ranking(cache, quota, usage, clock: Clock, ff_calls):
    ff_calls["result"] = [_ff_result(300_000, 6), _ff_result(200_000, 9)]
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock).search_flights(QUERY)
    assert res.source == "fast-flights" and not res.degraded
    assert [o.price_total for o in res.data] == [200_000.0, 300_000.0]
    first = res.data[0]
    assert first.departure_airport == "BOG" and first.arrival_airport == "CTG"
    assert first.departure_time.utcoffset().total_seconds() == -5 * 3600  # America/Bogota
    assert first.duration_minutes == 90 and first.stops == 0
    assert first.is_international is False
    assert first.booking_url.startswith("https://www.google.com/travel/flights/search?tfs=")
    assert usage.counts == {}  # SerpApi never touched


async def test_second_call_served_from_cache(cache, quota, clock: Clock, ff_calls):
    ff_calls["result"] = [_ff_result(200_000, 9)]
    async with httpx.AsyncClient() as client:
        tool = make_tool(cache, quota, client, clock)
        await tool.search_flights(QUERY)
        res = await tool.search_flights(QUERY)
    assert res.from_cache and ff_calls["calls"] == 1
    assert res.data[0].price_total == 200_000.0


@respx.mock
async def test_fallback_to_serpapi_when_fast_flights_fails(cache, quota, usage, clock, ff_calls):
    ff_calls["error"] = RuntimeError("blocked")
    route = respx.get(SERPAPI_URL).respond(
        200, json=load_fixture("serpapi_google_flights_bog_ctg.json")
    )
    async with httpx.AsyncClient() as client:
        tool = make_tool(cache, quota, client, clock)
        res = await tool.search_flights(QUERY)
        again = await tool.search_flights(QUERY)

    assert res.source == "serpapi" and not res.degraded
    params = route.calls[0].request.url.params
    assert params["engine"] == "google_flights" and params["type"] == "2"
    assert params["departure_id"] == "BOG" and params["adults"] == "2"
    assert [o.price_total for o in res.data] == [189_000.0, 205_000.0, 312_000.0]
    layover = res.data[1]
    assert layover.stops == 1 and layover.flight_numbers == ["LA 4321", "LA 4380"]
    assert layover.duration_minutes == 225
    # Cache: second call neither scrapes nor spends quota.
    assert again.from_cache and route.call_count == 1 and ff_calls["calls"] == 1
    assert usage.counts[("serpapi", month_period(clock.now))] == 1


async def test_prefer_direct_ranks_nonstop_first(cache, quota, clock, ff_calls):
    ff_calls["result"] = [_ff_result(150_000, 6, stops=1), _ff_result(250_000, 9)]
    q = QUERY.model_copy(update={"prefer_direct": True})
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock).search_flights(q)
    assert [o.stops for o in res.data] == [0, 1]


@respx.mock
async def test_no_quota_degrades_to_link(cache, clock, ff_calls):
    ff_calls["result"] = []
    usage = InMemoryUsageStore()
    usage.counts[("serpapi", month_period(clock.now))] = 250
    quota = Quota(usage, monthly_limit=250, hourly_limit=50, clock=clock)
    route = respx.get(SERPAPI_URL)
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock).search_flights(QUERY)
    assert res.degraded and res.data == [] and res.warning
    assert res.fallback_url.startswith("https://www.google.com/travel/flights?")
    assert not route.called


@respx.mock
async def test_free_only_never_uses_serpapi(cache, quota, usage, clock, ff_calls):
    ff_calls["error"] = RuntimeError("blocked")
    route = respx.get(SERPAPI_URL)
    q = QUERY.model_copy(update={"allow_paid_fallback": False})
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock).search_flights(q)
    assert res.degraded and res.fallback_url and res.warning
    assert not route.called and usage.counts == {}


@respx.mock
async def test_serpapi_error_degrades_and_is_not_cached(cache, quota, clock, ff_calls):
    ff_calls["result"] = []
    respx.get(SERPAPI_URL).respond(500)
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock).search_flights(QUERY)
    assert res.degraded and res.fallback_url
    assert await cache.get("flights", flights_mod._cache_params(QUERY)) is None


async def test_missing_api_key_degrades(cache, quota, usage, clock, ff_calls):
    ff_calls["result"] = []
    async with httpx.AsyncClient() as client:
        res = await make_tool(cache, quota, client, clock, key=None).search_flights(QUERY)
    assert res.degraded and usage.counts == {}
