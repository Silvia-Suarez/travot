"""LangGraph state. Pydantic models are stored as JSON-able dicts (model_dump(mode="json")) so
any checkpointer can serialize them; nodes re-hydrate them with model_validate when needed."""

import operator
from typing import Annotated, Any, TypedDict


class TripState(TypedDict, total=False):
    trip_id: str
    request: dict[str, Any]  # TripRequest
    start: str  # ISO date
    end: str  # ISO date
    origin_airports: list[dict[str, Any]]  # tools.base.Airport
    destination: dict[str, Any]  # DestinationInfo
    dest_airports: list[dict[str, Any]]  # AirportRef
    destination_options: list[dict[str, Any]]  # DestinationOption
    chosen_option_id: str
    is_international: bool
    outbound_options: list[dict[str, Any]]  # FlightOption
    inbound_options: list[dict[str, Any]]  # FlightOption
    lodging_options: list[dict[str, Any]]  # LodgingOption
    weather_summary: str | None
    flight_search_url: str | None
    hotel_search_url: str | None
    # reducers: nodes return only the new items
    warnings: Annotated[list[dict[str, Any]], operator.add]  # PlanWarning
    sources: Annotated[list[dict[str, Any]], operator.add]  # SourceRecord
    selection: dict[str, Any]  # budget.Selection
    plan: dict[str, Any]  # TripPlan
