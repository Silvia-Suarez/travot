from datetime import date

import httpx
import respx

from app.config import Settings
from app.services.cache import InMemoryCacheStore
from app.services.quota import InMemoryUsageStore, Quota, month_period
from app.tools.base import LodgingQuery, OnDemandTools
from app.tools.fakes import FakeTools
from app.tools.flights import FlightsTool
from app.tools.hotels import HotelsTool
from app.tools.registry import RealTools
from app.tools.serpapi import SERPAPI_URL
from app.tools.web_search import WebSearchTool

from .conftest import load_fixture

BOOKING = {
    "selected_flights": [],
    "booking_options": [
        {
            "together": {
                "book_with": "Avianca",
                "price": 312000,
                "booking_request": {
                    "url": "https://www.google.com/travel/clk/f",
                    "post_data": "u=abc123",
                },
            }
        },
        {
            "together": {
                "book_with": "Despegar",
                "price": 305000,
                "booking_request": {"url": "https://www.google.com/travel/clk/f?x=1"},
            }
        },
    ],
}
DETAILS = {
    "type": "hotel",
    "name": "Hotel Casa San Agustín",
    "link": "https://www.hotelcasasanagustin.com/",
    "address": "Cl. de la Universidad #36-44, Centro Histórico, Cartagena",
    "check_in_time": "3:00 PM",
    "check_out_time": "12:00 PM",
    "rate_per_night": {"extracted_lowest": 1250000},
    "overall_rating": 4.7,
    "reviews": 812,
}
LQ = LodgingQuery(
    query="Cartagena",
    lat=10.39,
    lon=-75.48,
    check_in=date(2027, 3, 10),
    check_out=date(2027, 3, 14),
    travelers=2,
    currency="COP",
    lodging_types=["hotel"],
    spending="balanceado",
)
SEARCH_URL = "https://api.deepseek.com/v1/tools/search"


def test_tokens_parsed_from_search_results() -> None:
    from app.tools.base import FlightQuery
    from app.tools.flights import parse_serpapi_flights
    from app.tools.hotels import parse_serpapi_hotels

    q = FlightQuery(
        origin_iata="BOG", destination_iata="CTG", date=date(2027, 3, 10), travelers=1,
        currency="COP",
    )  # fmt: skip
    flights = parse_serpapi_flights(load_fixture("serpapi_google_flights_bog_ctg.json"), q)
    assert flights[0].booking_token == "WyJDalJJ...fixture1"
    hotels = parse_serpapi_hotels(load_fixture("serpapi_google_hotels_cartagena.json"), LQ)
    assert hotels[0].property_token == "ChcIfixture1"


@respx.mock
async def test_booking_options_on_demand_cached(cache, quota, usage, clock) -> None:
    route = respx.get(SERPAPI_URL).respond(200, json=BOOKING)
    async with httpx.AsyncClient() as client:
        tool = FlightsTool(cache, quota, client, "k", clock=clock)
        res = await tool.flight_booking_options("tok", "COP")
        again = await tool.flight_booking_options("tok", "COP")
    assert route.calls[0].request.url.params["booking_token"] == "tok"
    assert [o.book_with for o in res.data] == ["Avianca", "Despegar"]
    assert res.data[0].post_data == "u=abc123" and res.data[1].post_data is None
    assert again.from_cache and route.call_count == 1
    assert usage.counts[("serpapi", month_period(clock.now))] == 1


@respx.mock
async def test_booking_options_without_quota(cache, clock) -> None:
    usage = InMemoryUsageStore()
    usage.counts[("serpapi", month_period(clock.now))] = 250
    quota = Quota(usage, monthly_limit=250, hourly_limit=50, clock=clock)
    route = respx.get(SERPAPI_URL)
    async with httpx.AsyncClient() as client:
        res = await FlightsTool(cache, quota, client, "k", clock=clock).flight_booking_options(
            "tok", "COP"
        )
    assert res.degraded and res.warning and not route.called


@respx.mock
async def test_lodging_details(cache, quota, clock) -> None:
    route = respx.get(SERPAPI_URL).respond(200, json=DETAILS)
    async with httpx.AsyncClient() as client:
        tool = HotelsTool(cache, quota, client, "k", clock=clock)
        res = await tool.lodging_details("ChcIfixture1", LQ)
        again = await tool.lodging_details("ChcIfixture1", LQ)
    assert route.calls[0].request.url.params["property_token"] == "ChcIfixture1"
    assert res.data.area.startswith("Cl. de la Universidad")
    assert res.data.price_total == 1_250_000 * 4 and res.data.property_token == "ChcIfixture1"
    assert again.from_cache and route.call_count == 1


@respx.mock
async def test_web_search(cache, clock) -> None:
    route = respx.post(SEARCH_URL).respond(
        200,
        json={
            "results": [
                {
                    "title": "Qué hacer en Cartagena",
                    "url": "https://ex.com/a",
                    "snippet": "Murallas",
                },
                {"title": "Sin url"},
            ]
        },
    )
    async with httpx.AsyncClient() as client:
        tool = WebSearchTool(cache, client, "sk-test", clock=clock)
        res = await tool.web_search("  Cartagena qué hacer ")
        again = await tool.web_search("Cartagena qué hacer")
    req = route.calls[0].request
    assert req.headers["Authorization"] == "Bearer sk-test"
    assert [i.url for i in res.data] == ["https://ex.com/a"]
    assert again.from_cache and route.call_count == 1


@respx.mock
async def test_web_search_failure_or_no_key(cache, clock) -> None:
    respx.post(SEARCH_URL).respond(500)
    async with httpx.AsyncClient() as client:
        assert (await WebSearchTool(cache, client, "k", clock=clock).web_search("x")).degraded
        assert (await WebSearchTool(cache, client, None, clock=clock).web_search("x")).degraded


def test_on_demand_protocol() -> None:
    real = RealTools(
        Settings(TOOLS_MODE="real"),
        cache_store=InMemoryCacheStore(),
        usage_store=InMemoryUsageStore(),
    )
    assert isinstance(real, OnDemandTools) and isinstance(FakeTools(), OnDemandTools)
