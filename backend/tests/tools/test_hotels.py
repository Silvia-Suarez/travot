from datetime import date

import httpx
import respx

from app.services.quota import InMemoryUsageStore, Quota, month_period
from app.tools.base import LodgingQuery
from app.tools.hotels import HotelsTool
from app.tools.serpapi import SERPAPI_URL

from .conftest import load_fixture

QUERY = LodgingQuery(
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
FIXTURE = load_fixture("serpapi_google_hotels_cartagena.json")


@respx.mock
async def test_parses_and_caches(cache, quota, usage, clock):
    route = respx.get(SERPAPI_URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        tool = HotelsTool(cache, quota, client, "k", clock=clock)
        res = await tool.search_lodging(QUERY)
        again = await tool.search_lodging(QUERY)

    params = route.calls[0].request.url.params
    assert params["engine"] == "google_hotels" and params["currency"] == "COP"
    assert params["check_in_date"] == "2027-03-10" and "vacation_rentals" not in params
    assert len(res.data) == 3 and res.source == "serpapi"
    first = res.data[0]
    assert first.booking_url == "https://www.hotelcasasanagustin.com/"
    assert first.price_per_night == 1_250_000 and first.price_total == 5_000_000
    assert first.check_in_time == "15:00" and first.check_out_time == "12:00"
    assert first.thumbnail.startswith("https://")
    no_link = res.data[1]
    assert no_link.booking_url.startswith("https://www.google.com/travel/hotels/")
    assert no_link.price_total == 280_000 * 4  # derived from nightly rate
    assert no_link.check_in_time == "14:00" and no_link.check_out_time == "11:00"
    assert res.data[2].type == "alquiler_vacacional"

    assert again.from_cache and route.call_count == 1
    assert usage.counts[("serpapi", month_period(clock.now))] == 1


@respx.mock
async def test_vacation_rentals_filter(cache, quota, clock):
    route = respx.get(SERPAPI_URL).respond(200, json=FIXTURE)
    q = QUERY.model_copy(update={"lodging_types": ["alquiler_vacacional"]})
    async with httpx.AsyncClient() as client:
        await HotelsTool(cache, quota, client, "k", clock=clock).search_lodging(q)
    assert route.calls[0].request.url.params["vacation_rentals"] == "true"


@respx.mock
async def test_no_quota_returns_link_and_warning(cache, clock):
    usage = InMemoryUsageStore()
    usage.counts[("serpapi", month_period(clock.now))] = 240
    quota = Quota(usage, monthly_limit=250, hourly_limit=50, clock=clock)
    route = respx.get(SERPAPI_URL)
    async with httpx.AsyncClient() as client:
        res = await HotelsTool(cache, quota, client, "k", clock=clock).search_lodging(QUERY)
    assert res.degraded and res.data == [] and "límite" in res.warning
    assert res.fallback_url.startswith("https://www.google.com/travel/hotels/Cartagena")
    assert not route.called


@respx.mock
async def test_serpapi_error_payload_degrades(cache, quota, clock):
    respx.get(SERPAPI_URL).respond(200, json={"error": "Invalid API key."})
    async with httpx.AsyncClient() as client:
        res = await HotelsTool(cache, quota, client, "k", clock=clock).search_lodging(QUERY)
    assert res.degraded and res.fallback_url
