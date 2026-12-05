"""Weather via Open-Meteo forecast (free, no key). Cached 3 h. Far dates are approximate."""

import logging
from datetime import date, timedelta

import httpx

from app.services.cache import Cache
from app.tools._common import Clock, utcnow
from app.tools.base import ToolResult, WeatherSummary

logger = logging.getLogger(__name__)

SOURCE = "open-meteo"
URL = "https://api.open-meteo.com/v1/forecast"
START_WINDOW_DAYS = 14  # trip must start within this many days from today
MAX_FORECAST_DAYS = 15  # last forecastable day = today + 15 (API max forecast_days=16)
APPROX_SUMMARY = (
    "Pronóstico no disponible para estas fechas; el clima típico se estima de forma aproximada."
)
WARNING = "No se pudo obtener el pronóstico del clima; se muestra una estimación aproximada."
DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"


def _approx() -> WeatherSummary:
    return WeatherSummary(approximate=True, summary=APPROX_SUMMARY)


def _build_summary(body: dict) -> WeatherSummary | None:
    d = body.get("daily") or {}
    days = d.get("time") or []
    if not days:
        return None

    def col(name: str) -> list:
        return d.get(name) or [None] * len(days)

    daily = [
        {"date": t, "t_max": hi, "t_min": lo, "precip_prob": p, "weather_code": c}
        for t, hi, lo, p, c in zip(
            days,
            col("temperature_2m_max"),
            col("temperature_2m_min"),
            col("precipitation_probability_max"),
            col("weather_code"),
            strict=True,
        )
    ]
    highs = [x["t_max"] for x in daily if x["t_max"] is not None]
    lows = [x["t_min"] for x in daily if x["t_min"] is not None]
    probs = [x["precip_prob"] for x in daily if x["precip_prob"] is not None]
    parts = []
    if highs and lows:
        parts.append(f"Entre {round(min(lows))} y {round(max(highs))} °C")
    if probs:
        parts.append(f"probabilidad de lluvia de hasta {round(max(probs))} %")
    summary = "; ".join(parts) + "." if parts else "Pronóstico disponible sin detalle."
    return WeatherSummary(approximate=False, summary=summary, daily=daily)


class WeatherTool:
    def __init__(self, cache: Cache, client: httpx.AsyncClient, clock: Clock = utcnow) -> None:
        self.cache = cache
        self.client = client
        self.clock = clock

    async def get_weather(
        self, lat: float, lon: float, start: date, end: date
    ) -> ToolResult[WeatherSummary]:
        now = self.clock()
        today = now.date()
        if start < today or start > today + timedelta(days=START_WINDOW_DAYS):
            return ToolResult(data=_approx(), source=SOURCE, fetched_at=now)
        end = min(end, today + timedelta(days=MAX_FORECAST_DAYS))
        if end < start:
            return ToolResult(data=_approx(), source=SOURCE, fetched_at=now)

        params = {
            "lat": round(lat, 2),
            "lon": round(lon, 2),
            "start": start.isoformat(),
            "end": end.isoformat(),
        }

        async def fetch() -> dict | None:
            try:
                resp = await self.client.get(
                    URL,
                    params={
                        "latitude": params["lat"],
                        "longitude": params["lon"],
                        "daily": DAILY_VARS,
                        "timezone": "auto",
                        "start_date": params["start"],
                        "end_date": params["end"],
                    },
                )
                resp.raise_for_status()
                summary = _build_summary(resp.json())
                return summary.model_dump(mode="json") if summary else None
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                logger.warning("open-meteo request failed", exc_info=True)
                return None

        value, from_cache = await self.cache.get_or_fetch("weather", params, fetch)
        if value is None:
            return ToolResult(
                data=_approx(), source=SOURCE, fetched_at=now, degraded=True, warning=WARNING
            )
        return ToolResult(
            data=WeatherSummary.model_validate(value),
            source=SOURCE,
            fetched_at=now,
            from_cache=from_cache,
        )
