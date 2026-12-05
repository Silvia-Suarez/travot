import json
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import respx

from app.services.cache import Cache, InMemoryCacheStore
from app.tools.weather import WeatherTool

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "fixtures/tools/open_meteo_forecast.json").read_text()
)
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
URL = "https://api.open-meteo.com/v1/forecast"
START, END = date(2026, 12, 10), date(2026, 12, 12)


def make_tool(client: httpx.AsyncClient) -> WeatherTool:
    return WeatherTool(Cache(InMemoryCacheStore(), clock=lambda: NOW), client, clock=lambda: NOW)


@respx.mock
async def test_parses_forecast() -> None:
    route = respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        res = await make_tool(client).get_weather(10.391, -75.4794, START, END)
    assert res.data is not None and not res.data.approximate
    assert res.data.summary == "Entre 22 y 31 °C; probabilidad de lluvia de hasta 60 %."
    assert res.data.daily[1] == {
        "date": "2026-12-11",
        "t_max": 31.2,
        "t_min": 22.4,
        "precip_prob": 60,
        "weather_code": 61,
    }
    q = route.calls[0].request.url.params
    assert q["timezone"] == "auto"
    assert q["start_date"] == "2026-12-10" and q["end_date"] == "2026-12-12"
    assert "precipitation_probability_max" in q["daily"]


@respx.mock
async def test_end_clipped_to_forecast_horizon() -> None:
    route = respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        await make_tool(client).get_weather(1.0, 2.0, START, date(2027, 1, 30))
    assert route.calls[0].request.url.params["end_date"] == "2026-12-20"


@respx.mock
async def test_second_call_served_from_cache() -> None:
    route = respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        tool = make_tool(client)
        first = await tool.get_weather(10.391, -75.4794, START, END)
        second = await tool.get_weather(10.391, -75.4794, START, END)
    assert route.call_count == 1
    assert not first.from_cache and second.from_cache
    assert second.data == first.data


@respx.mock
async def test_far_future_is_approximate_without_network() -> None:
    route = respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        res = await make_tool(client).get_weather(10.0, -75.0, date(2027, 3, 1), date(2027, 3, 8))
    assert route.call_count == 0
    assert res.data is not None and res.data.approximate
    assert not res.degraded and res.source == "open-meteo"


@respx.mock
async def test_http_failure_degrades_and_is_not_cached() -> None:
    route = respx.get(URL).respond(503)
    async with httpx.AsyncClient() as client:
        tool = make_tool(client)
        res = await tool.get_weather(10.0, -75.0, START, END)
        await tool.get_weather(10.0, -75.0, START, END)
    assert res.degraded and res.warning
    assert res.data is not None and res.data.approximate
    assert route.call_count == 2
