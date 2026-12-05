import json
from pathlib import Path

import httpx
import respx

from app.services.cache import Cache, InMemoryCacheStore
from app.tools.geocoding import GEOCODING_URL, GeocodingTool

FIXTURE = Path(__file__).parent.parent / "fixtures/tools/open_meteo_geocoding_cartagena.json"


def _tool(client: httpx.AsyncClient) -> GeocodingTool:
    return GeocodingTool(Cache(InMemoryCacheStore()), client)


@respx.mock
async def test_mapping_and_params():
    route = respx.get(GEOCODING_URL).mock(
        return_value=httpx.Response(200, json=json.loads(FIXTURE.read_text(encoding="utf-8")))
    )
    async with httpx.AsyncClient() as client:
        places = await _tool(client).geocode("Cartagena", count=10)
    assert [p.country_code for p in places] == ["CO", "ES", "CL"]
    first = places[0]
    assert (first.name, first.country, first.admin1) == ("Cartagena", "Colombia", "Bolívar")
    assert (first.lat, first.lon) == (10.39972, -75.51444)
    assert first.timezone == "America/Bogota"
    assert first.population == 892545
    params = route.calls.last.request.url.params
    assert params["name"] == "Cartagena"
    assert params["count"] == "5"
    assert params["language"] == "es"


@respx.mock
async def test_second_call_hits_cache():
    route = respx.get(GEOCODING_URL).mock(
        return_value=httpx.Response(200, json=json.loads(FIXTURE.read_text(encoding="utf-8")))
    )
    async with httpx.AsyncClient() as client:
        tool = _tool(client)
        first = await tool.geocode("Cartagena")
        second = await tool.geocode("Cartagena")
    assert route.call_count == 1
    assert first == second


@respx.mock
async def test_http_error_returns_empty_and_is_not_cached():
    route = respx.get(GEOCODING_URL).mock(return_value=httpx.Response(500))
    async with httpx.AsyncClient() as client:
        tool = _tool(client)
        assert await tool.geocode("Cartagena") == []
        assert await tool.geocode("Cartagena") == []
    assert route.call_count == 2


@respx.mock
async def test_blank_query_and_missing_results():
    route = respx.get(GEOCODING_URL).mock(return_value=httpx.Response(200, json={}))
    async with httpx.AsyncClient() as client:
        tool = _tool(client)
        assert await tool.geocode("   ") == []
        assert route.call_count == 0
        assert await tool.geocode("zzzz") == []


@respx.mock
async def test_skips_results_without_country():
    payload = {"results": [{"name": "X", "latitude": 1.0, "longitude": 2.0}]}
    respx.get(GEOCODING_URL).mock(return_value=httpx.Response(200, json=payload))
    async with httpx.AsyncClient() as client:
        assert await _tool(client).geocode("X") == []
