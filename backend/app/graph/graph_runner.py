"""GraphRunner: implements TripRunner (app/graph/runner.py) on top of the LangGraph graph.

thread_id == trip_id. Tools/LLM/checkpointer are injected (tests: FakeTools + FakeStructuredLLM +
InMemorySaver; production: see runner.get_runner_async()).
"""

import logging
from collections.abc import AsyncIterator
from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command

from app.graph.builder import build_graph
from app.graph.nodes import refine as refine_mod
from app.llm.base import StructuredLLM
from app.schemas import (
    ChooseDestinationEvent,
    DestinationOption,
    DoneEvent,
    ErrorEvent,
    Event,
    ProgressEvent,
    ResultEvent,
    TripPlan,
    TripRequest,
    WarningEvent,
)
from app.tools.base import Tools

log = logging.getLogger(__name__)

_AGENT_ERROR = ErrorEvent(
    code="agent_error", message="Ocurrió un error inesperado al planear tu viaje. Intenta de nuevo."
)


def _progress(step: str, message: str, status: str = "started") -> ProgressEvent:
    return ProgressEvent(step=step, message=message, status=status)  # type: ignore[arg-type]


def _custom_to_event(chunk: dict[str, Any]) -> Event | None:
    if chunk.get("kind") == "progress":
        return ProgressEvent(step=chunk["step"], message=chunk["message"], status=chunk["status"])
    if chunk.get("kind") == "warning":
        return WarningEvent(message=chunk["message"])
    return None


class GraphRunner:
    def __init__(
        self, *, tools: Tools, llm: StructuredLLM, checkpointer: BaseCheckpointSaver
    ) -> None:
        self.tools = tools
        self.llm = llm
        self.graph = build_graph(tools, llm, checkpointer)

    @staticmethod
    def _config(trip_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": trip_id}}

    async def _run(self, trip_id: str, graph_input: Any) -> AsyncIterator[Event]:
        config = self._config(trip_id)
        try:
            async for mode, chunk in self.graph.astream(
                graph_input, config, stream_mode=["custom", "updates"]
            ):
                if mode == "custom":
                    ev = _custom_to_event(chunk)
                    if ev:
                        yield ev
                elif mode == "updates" and "__interrupt__" in chunk:
                    value = chunk["__interrupt__"][0].value
                    yield ChooseDestinationEvent(
                        options=[DestinationOption.model_validate(o) for o in value["options"]]
                    )
                    return
            snap = await self.graph.aget_state(config)
            plan = snap.values.get("plan")
            if not plan:
                yield _AGENT_ERROR
                return
            yield ResultEvent(plan=TripPlan.model_validate(plan))
            yield DoneEvent()
        except Exception:
            log.exception("trip %s failed", trip_id)
            yield _AGENT_ERROR

    async def start_trip(self, trip_id: str, request: TripRequest) -> AsyncIterator[Event]:
        state = {"trip_id": trip_id, "request": request.model_dump(mode="json")}
        async for ev in self._run(trip_id, state):
            yield ev

    async def resume_with_destination(self, trip_id: str, option_id: str) -> AsyncIterator[Event]:
        try:
            snap = await self.graph.aget_state(self._config(trip_id))
            options = snap.values.get("destination_options") or []
            if not snap.next or option_id not in {o["id"] for o in options}:
                yield ErrorEvent(
                    code="invalid_option", message="La opción de destino no es válida."
                )
                return
        except Exception:
            log.exception("resume %s failed", trip_id)
            yield _AGENT_ERROR
            return
        async for ev in self._run(trip_id, Command(resume=option_id)):
            yield ev

    async def _load(self, trip_id: str) -> dict[str, Any] | None:
        snap = await self.graph.aget_state(self._config(trip_id))
        return snap.values if snap.values.get("plan") else None

    async def _save(self, trip_id: str, updates: dict[str, Any]) -> None:
        await self.graph.aupdate_state(
            self._config(trip_id), updates, as_node="itinerary_synthesizer"
        )

    async def refine(self, trip_id: str, message: str) -> AsyncIterator[Event]:
        try:
            state = await self._load(trip_id)
            if state is None:
                yield ErrorEvent(code="trip_not_found", message="No encontramos ese viaje.")
                return
            yield _progress("refine", "Actualizando tu itinerario…")
            plan = TripPlan.model_validate(state["plan"])
            intent = await refine_mod.interpret(self.llm, message, plan)
            new_plan, updates = await refine_mod.apply_refine(self.tools, self.llm, state, intent)
            await self._save(trip_id, updates)
            known = {w.message for w in plan.warnings}
            for w in new_plan.warnings:
                if w.message not in known and w.kind in ("tool_failure", "quota"):
                    yield WarningEvent(message=w.message)
            yield _progress("refine", "Itinerario actualizado", "done")
            yield ResultEvent(plan=new_plan)
            yield DoneEvent()
        except Exception:
            log.exception("refine %s failed", trip_id)
            yield _AGENT_ERROR

    async def add_extra(self, trip_id: str, extra_id: str) -> AsyncIterator[Event]:
        try:
            state = await self._load(trip_id)
            if state is None:
                yield ErrorEvent(code="trip_not_found", message="No encontramos ese viaje.")
                return
            new_plan = refine_mod.add_extra(state, extra_id)
            if new_plan is None:
                yield ErrorEvent(code="extra_not_found", message="No encontramos ese extra.")
                return
            await self._save(trip_id, {"plan": new_plan.model_dump(mode="json")})
            yield _progress("refine", "Extra agregado", "done")
            yield ResultEvent(plan=new_plan)
            yield DoneEvent()
        except Exception:
            log.exception("add_extra %s failed", trip_id)
            yield _AGENT_ERROR
