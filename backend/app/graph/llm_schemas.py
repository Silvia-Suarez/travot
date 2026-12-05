"""Compact shapes that the LLM fills in (kept small on purpose to save tokens)."""

from typing import Literal

from pydantic import BaseModel

from app.schemas import DayPlan, DestinationOption, Extra, PlanWarning


class ItineraryDraft(BaseModel):
    """Final itinerary synthesis. Block.cost_estimate is the total for the whole group."""

    days: list[DayPlan]
    extras: list[Extra] = []  # 3-5 only if request.include_extras, else []
    warnings: list[PlanWarning] = []  # allergen tips, risky activities, etc.
    weather_summary: str | None = None


class DestinationSuggestions(BaseModel):
    options: list[DestinationOption]  # 2-3; lat/lon may be None (filled by geocoding)


class RefineIntent(BaseModel):
    target: Literal["flights", "lodging", "itinerary", "extras"]
    instructions: str  # restated change, in Spanish
    prefer_direct: bool | None = None
    lodging_hint: str | None = None  # e.g. "más céntrico"
