"""Thin SerpApi client. Callers MUST acquire quota (services/quota.py) before calling."""

from typing import Any

import httpx

SERPAPI_URL = "https://serpapi.com/search"


class SerpApiError(Exception):
    pass


async def serpapi_search(
    client: httpx.AsyncClient, api_key: str, params: dict[str, Any]
) -> dict[str, Any]:
    query = {k: v for k, v in params.items() if v is not None}
    query["api_key"] = api_key
    query.setdefault("output", "json")
    try:
        resp = await client.get(SERPAPI_URL, params=query)
        resp.raise_for_status()
        data = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise SerpApiError(f"SerpApi request failed: {type(exc).__name__}") from exc
    if not isinstance(data, dict) or data.get("error"):
        raise SerpApiError(f"SerpApi error: {data.get('error') if isinstance(data, dict) else ''}")
    return data
