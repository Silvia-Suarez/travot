"""Trip routes (see docs/API.md). The graph runs inside the SSE stream; state lives in `trips`."""

import logging
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sse_starlette import EventSourceResponse

from app.api import deps
from app.api.errors import APIError
from app.api.rate_limit import RateLimiter, client_ip
from app.db.trips import TripRecord, TripRepo
from app.graph.runner import TripRunner
from app.schemas import (
    ChooseDestinationEvent,
    DestinationOption,
    DoneEvent,
    ErrorEvent,
    Event,
    ResultEvent,
    TripPlan,
    TripRequest,
    to_sse,
)
from app.tools.base import Place, Tools

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

# A trip stuck in "running" longer than this (client left, server restarted) may be restarted.
STALE_RUNNING = timedelta(minutes=2)

Repo = Annotated[TripRepo, Depends(deps.trip_repo)]
Runner = Annotated[TripRunner, Depends(deps.runner)]


class CreatedTrip(BaseModel):
    trip_id: str


class DestinationChoice(BaseModel):
    option_id: str = Field(min_length=1, max_length=100)


class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class ShareOut(BaseModel):
    share_id: str
    url: str


async def _get_trip(repo: TripRepo, trip_id: str) -> TripRecord:
    trip = await repo.get(trip_id)
    if trip is None:
        raise APIError(404, "trip_not_found", "No encontramos ese viaje.")
    return trip


def _sse(gen: AsyncIterator[dict]) -> EventSourceResponse:
    return EventSourceResponse(gen, ping=15, headers={"X-Accel-Buffering": "no"})


async def _single(*events: Event) -> AsyncIterator[dict]:
    for ev in events:
        yield to_sse(ev)


async def _pipe(
    repo: TripRepo, trip_id: str, events: AsyncIterator[Event], *, fail_status: str | None
) -> AsyncIterator[dict]:
    """Forward runner events as SSE and persist state transitions.

    fail_status: status to store when the runner emits an error/crashes (None keeps the current
    one, e.g. a failed refine must not lose an already generated plan).
    """
    try:
        async for ev in events:
            if isinstance(ev, ChooseDestinationEvent):
                await repo.update(
                    trip_id,
                    status="awaiting_destination",
                    destination_options=[o.model_dump(mode="json") for o in ev.options],
                )
            elif isinstance(ev, ResultEvent):
                plan = ev.plan.model_copy(update={"trip_id": trip_id})
                await repo.update(trip_id, status="done", plan=plan.model_dump(mode="json"))
                ev = ResultEvent(plan=plan)
            elif isinstance(ev, ErrorEvent) and fail_status:
                await repo.update(trip_id, status=fail_status)
            yield to_sse(ev)
    except Exception:
        log.exception("Runner failed for trip %s", trip_id)
        if fail_status:
            await repo.update(trip_id, status=fail_status)
        yield to_sse(
            ErrorEvent(
                code="generation_failed",
                message="No pudimos generar tu viaje. Intenta de nuevo en unos minutos.",
            )
        )
        yield to_sse(DoneEvent())


@router.post("/trips", status_code=201, response_model=CreatedTrip)
async def create_trip(
    body: TripRequest,
    request: Request,
    repo: Repo,
    limiter: Annotated[RateLimiter, Depends(deps.trips_limiter)],
) -> CreatedTrip:
    retry = limiter.hit(client_ip(request))
    if retry is not None:
        raise APIError(
            429,
            "rate_limited",
            "Alcanzaste el límite de itinerarios por hora. Intenta de nuevo más tarde.",
            headers={"Retry-After": str(int(retry) + 1)},
        )
    trip = await repo.create(body.model_dump(mode="json"))
    return CreatedTrip(trip_id=trip.id)


@router.get("/trips/{trip_id}/stream")
async def stream_trip(trip_id: str, repo: Repo, runner: Runner) -> EventSourceResponse:
    trip = await _get_trip(repo, trip_id)
    status = trip.status

    if status == "done" and trip.plan is not None:
        return _sse(_single(ResultEvent(plan=TripPlan.model_validate(trip.plan)), DoneEvent()))

    if status == "awaiting_destination":
        options = [DestinationOption.model_validate(o) for o in trip.destination_options or []]
        return _sse(_single(ChooseDestinationEvent(options=options)))

    if status == "running" and datetime.now(UTC) - trip.updated_at < STALE_RUNNING:
        return _sse(
            _single(
                ErrorEvent(
                    code="trip_in_progress",
                    message="Tu viaje ya se está generando. Espera un momento y recarga.",
                ),
                DoneEvent(),
            )
        )

    if status == "destination_chosen" and trip.chosen_option_id:
        await repo.update(trip_id, status="running")
        events = runner.resume_with_destination(trip_id, trip.chosen_option_id)
        return _sse(_pipe(repo, trip_id, events, fail_status="awaiting_destination"))

    # pending, failed, stale running (or inconsistent state): (re)start from the request.
    await repo.update(trip_id, status="running")
    events = runner.start_trip(trip_id, TripRequest.model_validate(trip.request))
    return _sse(_pipe(repo, trip_id, events, fail_status="failed"))


@router.post("/trips/{trip_id}/destination", status_code=202)
async def choose_destination(trip_id: str, body: DestinationChoice, repo: Repo) -> dict:
    trip = await _get_trip(repo, trip_id)
    if trip.status != "awaiting_destination":
        raise APIError(409, "not_awaiting_destination", "Este viaje no está esperando un destino.")
    ids = {o.get("id") for o in trip.destination_options or []}
    if body.option_id not in ids:
        raise APIError(422, "invalid_option", "La opción de destino no es válida.")
    await repo.update(trip_id, status="destination_chosen", chosen_option_id=body.option_id)
    return {"status": "accepted"}


async def _require_plan(repo: TripRepo, trip_id: str) -> TripRecord:
    trip = await _get_trip(repo, trip_id)
    if trip.status != "done" or trip.plan is None:
        raise APIError(409, "plan_not_ready", "Tu itinerario aún no está listo.")
    return trip


@router.post("/trips/{trip_id}/messages")
async def send_message(trip_id: str, body: MessageIn, repo: Repo, runner: Runner):
    await _require_plan(repo, trip_id)
    events = runner.refine(trip_id, body.message.strip())
    return _sse(_pipe(repo, trip_id, events, fail_status=None))


@router.post("/trips/{trip_id}/extras/{extra_id}/add")
async def add_extra(trip_id: str, extra_id: str, repo: Repo, runner: Runner):
    trip = await _require_plan(repo, trip_id)
    if extra_id not in {e.get("id") for e in (trip.plan or {}).get("extras", [])}:
        raise APIError(404, "extra_not_found", "No encontramos ese extra.")
    events = runner.add_extra(trip_id, extra_id)
    return _sse(_pipe(repo, trip_id, events, fail_status=None))


@router.post("/trips/{trip_id}/share", response_model=ShareOut)
async def share_trip(trip_id: str, repo: Repo) -> ShareOut:
    trip = await _require_plan(repo, trip_id)
    share_id = trip.share_id or await repo.set_share_id_if_missing(
        trip_id,
        secrets.token_urlsafe(12),  # 16 chars, ~96 bits
    )
    return ShareOut(share_id=share_id, url=f"/t/{share_id}")


@router.get("/shared/{share_id}", response_model=TripPlan)
async def get_shared(share_id: str, repo: Repo) -> TripPlan:
    trip = await repo.get_by_share_id(share_id) if 10 <= len(share_id) <= 64 else None
    if trip is None or trip.plan is None:
        raise APIError(404, "shared_not_found", "Este enlace no existe o ya no está disponible.")
    return TripPlan.model_validate(trip.plan)


@router.get("/geocode", response_model=list[Place])
async def geocode(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    tools: Annotated[Tools, Depends(deps.tools)],
) -> list[Place]:
    try:
        places = await tools.geocode(q.strip(), count=5)
    except Exception:
        log.exception("Geocoding failed for %r", q)
        raise APIError(
            502, "geocode_failed", "No pudimos buscar ciudades en este momento."
        ) from None
    return places[:5]


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
