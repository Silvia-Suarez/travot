import logging
from datetime import date
from typing import Any

from app.graph import prompts
from app.graph.assemble import assemble_plan
from app.graph.budget import Selection
from app.graph.llm_schemas import ItineraryDraft
from app.graph.nodes.common import progress
from app.graph.state import TripState
from app.graph.validators import validate_plan
from app.llm.base import StructuredLLM
from app.schemas import (
    DestinationInfo,
    PlanWarning,
    SourceRecord,
    TripPlan,
    TripRequest,
)

log = logging.getLogger(__name__)


async def build_plan(
    llm: StructuredLLM,
    state: TripState,
    *,
    selection: Selection,
    note: str | None = None,
    extra_warnings: list[PlanWarning] | None = None,
    extra_sources: list[SourceRecord] | None = None,
) -> TripPlan:
    """Thinking LLM -> ItineraryDraft -> assemble -> validate (one retry). Never fails the trip."""
    request = TripRequest.model_validate(state["request"])
    start, end = date.fromisoformat(state["start"]), date.fromisoformat(state["end"])
    destination = DestinationInfo.model_validate(state["destination"])
    weather = state.get("weather_summary")
    intl = bool(state.get("is_international"))

    warnings = [PlanWarning.model_validate(w) for w in state.get("warnings", [])]
    warnings += extra_warnings or []
    # selection adjustments, allergen/estimate notices and the budget-excess warning are added
    # by assemble_plan itself.
    sources = [SourceRecord.model_validate(s) for s in state.get("sources", [])]
    sources += extra_sources or []

    async def attempt(errors: list[str] | None) -> TripPlan:
        user = prompts.synthesis_user(
            request, start, end, destination, selection, weather, intl, note=note, errors=errors
        )
        draft = await llm.generate(ItineraryDraft, prompts.SYNTH_SYSTEM, user, thinking=True)
        if not draft.weather_summary and weather:
            draft = draft.model_copy(update={"weather_summary": weather})
        return assemble_plan(
            trip_id=state["trip_id"],
            request=request,
            start=start,
            end=end,
            destination=destination,
            selection=selection,
            draft=draft,
            flight_search_url=state.get("flight_search_url"),
            hotel_search_url=state.get("hotel_search_url"),
            extra_warnings=warnings,
            sources=sources,
        )

    plan = await attempt(None)
    errors = validate_plan(plan, request)
    if errors:
        try:
            retry = await attempt(errors)
            retry_errors = validate_plan(retry, request)
            plan, errors = (
                (retry, retry_errors) if len(retry_errors) <= len(errors) else (plan, errors)
            )
        except Exception:
            log.exception("itinerary retry failed")
    if errors:
        log.warning("plan still invalid: %s", errors)
        plan = plan.model_copy(
            update={
                "warnings": [
                    *plan.warnings,
                    PlanWarning(
                        kind="other",
                        message="El itinerario puede tener inconsistencias; revisa horarios.",
                    ),
                ]
            }
        )
    return plan


def make_itinerary(llm: StructuredLLM):
    async def itinerary_synthesizer(state: TripState) -> dict[str, Any]:
        progress("itinerary", "Armando tu itinerario…")
        selection = Selection.model_validate(state["selection"])
        plan = await build_plan(llm, state, selection=selection)
        progress("itinerary", "Itinerario listo", "done")
        return {"plan": plan.model_dump(mode="json")}

    return itinerary_synthesizer
