"""DeepSeek Search API (standalone endpoint, not the chat `deepseek_web_search` tool).

POST https://api.deepseek.com/v1/tools/search · $0.75 / 1000 successful requests.
Max 1 per trip (enforced by the graph); max 5 results; cached 24 h.
"""

from __future__ import annotations

import logging
from datetime import datetime

import httpx

from app.services.cache import Cache, utcnow
from app.tools._common import MAX_RESULTS, Clock
from app.tools.base import SearchSnippet, ToolResult

logger = logging.getLogger(__name__)

SOURCE = "deepseek-search"
WARN_UNAVAILABLE = "La búsqueda web no está disponible en este momento."


class WebSearchTool:
    def __init__(
        self,
        cache: Cache,
        client: httpx.AsyncClient,
        api_key: str | None,
        base_url: str = "https://api.deepseek.com",
        clock: Clock = utcnow,
    ) -> None:
        self.cache = cache
        self.client = client
        self.api_key = api_key
        self.url = base_url.rstrip("/") + "/v1/tools/search"
        self.clock = clock

    def _degraded(self) -> ToolResult[list[SearchSnippet]]:
        return ToolResult[list[SearchSnippet]](
            data=[], source=SOURCE, fetched_at=self.clock(), degraded=True, warning=WARN_UNAVAILABLE
        )

    async def web_search(self, query: str) -> ToolResult[list[SearchSnippet]]:
        query = query.strip()[:128]
        if not query or not self.api_key:
            return self._degraded()
        params = {"query": query}
        cached = await self.cache.get("web_search", params)
        if cached is not None:
            return ToolResult[list[SearchSnippet]](
                data=[SearchSnippet.model_validate(x) for x in cached["items"]],
                source=SOURCE,
                fetched_at=datetime.fromisoformat(cached["fetched_at"]),
                from_cache=True,
            )
        try:
            resp = await self.client.post(
                self.url,
                json={"query": query, "count": MAX_RESULTS},
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            resp.raise_for_status()
            results = resp.json().get("results") or []
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            logger.warning("DeepSeek search failed: %s", type(exc).__name__)
            return self._degraded()

        items = [
            SearchSnippet(
                title=r["title"], url=r["url"], snippet=r.get("snippet") or r.get("summary") or ""
            )
            for r in results
            if isinstance(r, dict) and r.get("title") and r.get("url")
        ][:MAX_RESULTS]
        if not items:
            return self._degraded()
        fetched_at = self.clock()
        await self.cache.set(
            "web_search",
            params,
            {"fetched_at": fetched_at.isoformat(), "items": [i.model_dump() for i in items]},
        )
        return ToolResult[list[SearchSnippet]](data=items, source=SOURCE, fetched_at=fetched_at)
