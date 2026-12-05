"""Refinement logic (post-result). No graph re-run: reuses the checkpointed state."""

import asyncio
from datetime import date
from typing import Any

from pydantic import BaseModel

from app.graph import prompts
from app.graph.assemble import add_extra_to_plan
from app.graph.budget import Selection, compute_budget
from app.graph.llm_schemas import RefineIntent
from app.graph.nodes.budget_node import reselect
from app.graph.nodes.common import collect_result
from app.graph.nodes.itinerary import build_plan
from app.graph.nodes.search import flight_queries, lodging_query
from app.graph.state import TripState
from app.llm.base import StructuredLLM
from app.schemas import DestinationInfo, Extra, PlanWarning, SourceRecord, TripPlan, TripRequest
from app.tools.base import Tools


class ExtrasDraft(BaseModel):
    extras: list[Extra]


async def interpret(llm: StructuredLLM, message: str, plan: TripPlan) -> RefineIntent:
    user = f"Viaje a {plan.destination.city}. Mensaje del usuario: {message}"
    return await llm.generate(RefineIntent, prompts.REFINE_SYSTEM, user)


async def apply_refine(
    tools: Tools, llm: StructuredLLM, state: TripState, intent: RefineIntent
) -> tuple[TripPlan, dict[str, Any]]:
    """Returns (new plan, state updates to persist). Warnings from new tool calls go on the plan."""
    request = TripRequest.model_validate(state["request"])
    plan = TripPlan.model_validate(state["plan"])
    updates: dict[str, Any] = {}
    new_warn: list[dict[str, Any]] = []
    new_src: list[dict[str, Any]] = []
    st: TripState = dict(state)  # type: ignore[assignment]
    start, end = date.fromisoformat(state["start"]), date.fromisoformat(state["end"])

    if intent.target == "extras":
        n_days = len(plan.days)
        user = prompts.extras_user(
            request,
            DestinationInfo.model_validate(state["destination"]),
            n_days,
            intent.instructions,
        )
        out = await llm.generate(ExtrasDraft, prompts.EXTRAS_SYSTEM, user)
        kept = [e for e in plan.extras if e.added]
        ids = {e.id for e in kept}
        fresh = [e for e in out.extras[:5] if e.id not in ids]
        new = plan.model_copy(update={"extras": [*kept, *fresh]})
        new = new.model_copy(update={"budget": compute_budget(request, new)})
        return new, {"plan": new.model_dump(mode="json")}

    if intent.target == "lodging":
        try:
            res = await tools.search_lodging(
                lodging_query(request, state, start, end, intent.lodging_hint)
            )
        except Exception:
            res = None
            new_warn.append(
                {"kind": "tool_failure", "message": "No pudimos buscar otro hospedaje."}
            )
        collect_result("lodging", "hospedaje", res, new_warn, new_src, emit=False)
        if res and res.data:
            st["lodging_options"] = [o.model_dump(mode="json") for o in res.data]
            updates["lodging_options"] = st["lodging_options"]
    elif intent.target == "flights":
        origin = (state.get("origin_airports") or [{}])[0].get("iata")
        dest = (state.get("dest_airports") or [{}])[0].get("iata")
        if origin and dest:
            out_q, back_q = flight_queries(
                request, origin, dest, start, end, prefer_direct=bool(intent.prefer_direct)
            )
            results = await asyncio.gather(
                tools.search_flights(out_q), tools.search_flights(back_q), return_exceptions=True
            )
            for key, field, label, r in zip(
                ("outbound_options", "inbound_options"),
                ("flights.outbound", "flights.inbound"),
                ("vuelos de ida", "vuelos de regreso"),
                results,
                strict=True,
            ):
                if isinstance(r, BaseException):
                    new_warn.append(
                        {"kind": "tool_failure", "message": f"No pudimos buscar {label}."}
                    )
                    continue
                collect_result(field, label, r, new_warn, new_src, emit=False)
                if r.data:
                    st[key] = [o.model_dump(mode="json") for o in r.data]  # type: ignore[literal-required]
                    updates[key] = st[key]  # type: ignore[literal-required]

    # "itinerary" (no tools) or re-synthesis after new flights/lodging
    selection: Selection
    if intent.target in ("lodging", "flights"):
        selection = reselect(st)
        updates["selection"] = selection.model_dump(mode="json")
    else:
        selection = Selection.model_validate(state["selection"])
    new = await build_plan(
        llm,
        st,
        selection=selection,
        note=intent.instructions,
        extra_warnings=[PlanWarning.model_validate(w) for w in new_warn],
        extra_sources=[SourceRecord.model_validate(s) for s in new_src],
    )
    # keep extras the user already added
    added = {e.id for e in plan.extras if e.added}
    if added:
        new = new.model_copy(
            update={"extras": [e.model_copy(update={"added": e.id in added}) for e in new.extras]}
        )
        new = new.model_copy(update={"budget": compute_budget(request, new)})
    updates["plan"] = new.model_dump(mode="json")
    return new, updates


def add_extra(state: TripState, extra_id: str) -> TripPlan | None:
    """Deterministic (0 tokens). None when the extra does not exist."""
    request = TripRequest.model_validate(state["request"])
    plan = TripPlan.model_validate(state["plan"])
    if extra_id not in {e.id for e in plan.extras}:
        return None
    return add_extra_to_plan(plan, request, extra_id)
