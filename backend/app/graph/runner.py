"""CONTRACT between the API (S3) and the agent (S2). Signature changes must be additive."""

import asyncio
from collections.abc import AsyncIterator
from typing import Protocol

from app.config import get_settings
from app.graph.sample_plan import recompute_budget, sample_options, sample_plan
from app.schemas import (
    ChooseDestinationEvent,
    DoneEvent,
    ErrorEvent,
    Event,
    ProgressEvent,
    ResultEvent,
    TripPlan,
    TripRequest,
    WarningEvent,
)


class TripRunner(Protocol):
    def start_trip(self, trip_id: str, request: TripRequest) -> AsyncIterator[Event]: ...

    def resume_with_destination(self, trip_id: str, option_id: str) -> AsyncIterator[Event]: ...

    def refine(self, trip_id: str, message: str) -> AsyncIterator[Event]: ...

    def add_extra(self, trip_id: str, extra_id: str) -> AsyncIterator[Event]: ...


def _p(step: str, message: str, status: str = "started") -> ProgressEvent:
    return ProgressEvent(step=step, message=message, status=status)  # type: ignore[arg-type]


class StubRunner:
    """Canned runner (RUNNER_MODE=stub). In-memory state; sleeps are configurable (0 in tests)."""

    def __init__(self, delay: float = 0.3) -> None:
        self.delay = delay
        self._requests: dict[str, TripRequest] = {}
        self._plans: dict[str, TripPlan] = {}

    async def _tick(self) -> None:
        await asyncio.sleep(self.delay)

    async def _build(self, trip_id: str) -> AsyncIterator[Event]:
        steps = [
            ("airports", "Buscando aeropuertos cercanos…", "Aeropuertos listos"),
            ("flights", "Buscando vuelos…", "Vuelos encontrados"),
            ("lodging", "Buscando hospedaje…", "Hospedaje encontrado"),
            ("context", "Consultando clima y contexto…", "Contexto listo"),
            ("budget", "Calculando presupuesto…", "Presupuesto listo"),
            ("itinerary", "Armando tu itinerario…", "Itinerario listo"),
        ]
        for step, start_msg, done_msg in steps:
            yield _p(step, start_msg)
            await self._tick()
            yield _p(step, done_msg, "done")
        yield WarningEvent(message="Los precios de comidas y actividades son estimaciones.")
        plan = sample_plan(trip_id)
        self._plans[trip_id] = plan
        yield ResultEvent(plan=plan)
        yield DoneEvent()

    async def start_trip(self, trip_id: str, request: TripRequest) -> AsyncIterator[Event]:
        self._requests[trip_id] = request
        if request.destination.mode == "type":
            yield _p("destinations", "Buscando destinos que encajen contigo…")
            await self._tick()
            yield _p("destinations", "Destinos encontrados", "done")
            yield ChooseDestinationEvent(options=sample_options())
            return
        async for ev in self._build(trip_id):
            yield ev

    async def resume_with_destination(self, trip_id: str, option_id: str) -> AsyncIterator[Event]:
        if option_id not in {o.id for o in sample_options()}:
            yield ErrorEvent(code="invalid_option", message="La opción de destino no es válida.")
            return
        async for ev in self._build(trip_id):
            yield ev

    async def _update(self, trip_id: str, plan: TripPlan | None) -> AsyncIterator[Event]:
        yield _p("refine", "Actualizando tu itinerario…")
        await self._tick()
        assert plan is not None
        self._plans[trip_id] = plan
        yield _p("refine", "Itinerario actualizado", "done")
        yield ResultEvent(plan=plan)
        yield DoneEvent()

    async def refine(self, trip_id: str, message: str) -> AsyncIterator[Event]:
        plan = self._plans.get(trip_id) or sample_plan(trip_id)
        warnings = [
            *plan.warnings,
            plan.warnings[0].model_copy(
                update={"kind": "other", "message": f"Ajuste aplicado (simulado): {message}"}
            ),
        ]
        async for ev in self._update(trip_id, plan.model_copy(update={"warnings": warnings})):
            yield ev

    async def add_extra(self, trip_id: str, extra_id: str) -> AsyncIterator[Event]:
        plan = self._plans.get(trip_id) or sample_plan(trip_id)
        if extra_id not in {e.id for e in plan.extras}:
            yield ErrorEvent(code="extra_not_found", message="No encontramos ese extra.")
            return
        extras = [
            e.model_copy(update={"added": True}) if e.id == extra_id else e for e in plan.extras
        ]
        plan = recompute_budget(plan.model_copy(update={"extras": extras}))
        async for ev in self._update(trip_id, plan):
            yield ev


_runner: TripRunner | None = None


def get_runner() -> TripRunner:
    global _runner
    if get_settings().RUNNER_MODE == "stub":
        if _runner is None:
            _runner = StubRunner()
        return _runner
    if _runner is not None:  # graph mode: created by get_runner_async() (needs an async pool)
        return _runner
    raise RuntimeError("RUNNER_MODE=graph: await get_runner_async() once at startup (S3 lifespan)")


async def get_runner_async() -> TripRunner:
    """Graph mode: lazily builds GraphRunner with the Postgres checkpointer (async pool).

    S3: call `await get_runner_async()` in the FastAPI lifespan; afterwards get_runner() works.
    """
    global _runner
    if get_settings().RUNNER_MODE == "stub" or _runner is not None:
        return get_runner()
    from app.graph.checkpoint import get_postgres_checkpointer
    from app.graph.graph_runner import GraphRunner
    from app.llm.factory import get_structured_llm
    from app.tools.registry import get_tools

    _runner = GraphRunner(
        tools=get_tools(), llm=get_structured_llm(), checkpointer=await get_postgres_checkpointer()
    )
    return _runner
