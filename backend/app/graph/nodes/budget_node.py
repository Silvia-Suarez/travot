from datetime import date
from typing import Any

from app.graph import budget
from app.graph.nodes.common import progress
from app.graph.state import TripState
from app.schemas import FlightOption, LodgingOption, TripRequest


def reselect(state: TripState) -> budget.Selection:
    """Deterministic selection from the options stored in state (no tool calls)."""
    request = TripRequest.model_validate(state["request"])
    return budget.select_options(
        request,
        [FlightOption.model_validate(o) for o in state.get("outbound_options", [])],
        [FlightOption.model_validate(o) for o in state.get("inbound_options", [])],
        [LodgingOption.model_validate(o) for o in state.get("lodging_options", [])],
        start=date.fromisoformat(state["start"]),
        end=date.fromisoformat(state["end"]),
    )


async def budget_allocator(state: TripState) -> dict[str, Any]:
    progress("budget", "Calculando presupuesto…")
    selection = reselect(state)
    progress("budget", "Presupuesto listo", "done")
    return {"selection": selection.model_dump(mode="json")}
