import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import respx

from app.services.cache import Cache, InMemoryCacheStore
from app.tools.base import Rates
from app.tools.currency import CurrencyTool, convert

FIXTURE = json.loads(
    (Path(__file__).parent.parent / "fixtures/tools/open_er_api_latest_cop.json").read_text()
)
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
URL = "https://open.er-api.com/v6/latest/COP"


def make_tool(client: httpx.AsyncClient) -> CurrencyTool:
    return CurrencyTool(Cache(InMemoryCacheStore(), clock=lambda: NOW), client, clock=lambda: NOW)


@respx.mock
async def test_parses_rates() -> None:
    respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        res = await make_tool(client).get_rates("cop")
    assert res.source == "open.er-api.com"
    assert not res.degraded and not res.from_cache
    assert res.data is not None
    assert res.data.base == "COP"
    assert res.data.rates["USD"] == 0.000256
    assert res.fetched_at == datetime.fromtimestamp(FIXTURE["time_last_update_unix"], UTC)


@respx.mock
async def test_second_call_served_from_cache() -> None:
    route = respx.get(URL).respond(200, json=FIXTURE)
    async with httpx.AsyncClient() as client:
        tool = make_tool(client)
        first = await tool.get_rates("COP")
        second = await tool.get_rates("COP")
    assert route.call_count == 1
    assert not first.from_cache and second.from_cache
    assert second.data == first.data


@respx.mock
async def test_http_failure_degrades_and_is_not_cached() -> None:
    route = respx.get(URL).respond(500)
    async with httpx.AsyncClient() as client:
        tool = make_tool(client)
        res = await tool.get_rates("COP")
        await tool.get_rates("COP")
    assert res.data is None and res.degraded and res.warning
    assert route.call_count == 2


@respx.mock
async def test_error_result_degrades() -> None:
    respx.get(URL).respond(200, json={"result": "error", "error-type": "unsupported-code"})
    async with httpx.AsyncClient() as client:
        res = await make_tool(client).get_rates("COP")
    assert res.data is None and res.degraded


def test_convert() -> None:
    rates = Rates(base="COP", rates={"COP": 1, "USD": 0.00025, "EUR": 0.0002}, fetched_at=NOW)
    assert convert(1_000_000, "COP", "USD", rates) == 250
    assert convert(250, "usd", "cop", rates) == 1_000_000
    assert abs(convert(100, "USD", "EUR", rates) - 80) < 1e-9
    assert convert(5, "USD", "USD", rates) == 5
    assert convert(5, "USD", "XXX", rates) is None
