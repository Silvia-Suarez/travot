"""Exchange rates via open.er-api.com (free, no key). Cached 24 h."""

import logging
from datetime import UTC, datetime

import httpx

from app.services.cache import Cache
from app.tools._common import Clock, utcnow
from app.tools.base import Rates, ToolResult

logger = logging.getLogger(__name__)

SOURCE = "open.er-api.com"
URL = "https://open.er-api.com/v6/latest/{base}"
WARNING = "No se pudieron obtener las tasas de cambio; los montos se muestran sin convertir."


def convert(amount: float, from_cur: str, to_cur: str, rates: Rates) -> float | None:
    """Convert using rates relative to `rates.base`. None if a currency is unknown."""
    from_cur, to_cur = from_cur.upper(), to_cur.upper()
    if from_cur == to_cur:
        return amount
    table = {rates.base.upper(): 1.0, **{k.upper(): v for k, v in rates.rates.items()}}
    src, dst = table.get(from_cur), table.get(to_cur)
    if not src or dst is None:
        return None
    return amount / src * dst


class CurrencyTool:
    def __init__(self, cache: Cache, client: httpx.AsyncClient, clock: Clock = utcnow) -> None:
        self.cache = cache
        self.client = client
        self.clock = clock

    async def get_rates(self, base: str) -> ToolResult[Rates]:
        base = base.strip().upper()

        async def fetch() -> dict | None:
            try:
                resp = await self.client.get(URL.format(base=base))
                resp.raise_for_status()
                body = resp.json()
                if body.get("result") != "success" or not body.get("rates"):
                    logger.warning("open.er-api.com error: %s", body.get("error-type"))
                    return None
                ts = body.get("time_last_update_unix")
                fetched = datetime.fromtimestamp(ts, UTC) if ts else self.clock()
                return Rates(
                    base=body.get("base_code", base), rates=body["rates"], fetched_at=fetched
                ).model_dump(mode="json")
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                logger.warning("open.er-api.com request failed", exc_info=True)
                return None

        value, from_cache = await self.cache.get_or_fetch("rates", {"base": base}, fetch)
        if value is None:
            return ToolResult(
                data=None, source=SOURCE, fetched_at=self.clock(), degraded=True, warning=WARNING
            )
        rates = Rates.model_validate(value)
        return ToolResult(
            data=rates, source=SOURCE, fetched_at=rates.fetched_at, from_cache=from_cache
        )
