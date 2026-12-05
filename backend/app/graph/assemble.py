"""Deterministic assembly of the final TripPlan (zero tokens)."""

from datetime import UTC, date, datetime

from app.graph.budget import EXTRA_NOTE, Selection, compute_budget
from app.graph.llm_schemas import ItineraryDraft
from app.graph.validators import is_airport_transfer, minutes
from app.schemas import (
    Block,
    Budget,
    DayPlan,
    DestinationInfo,
    FixedDates,
    FlightsSection,
    LodgingSection,
    PlanWarning,
    SourceRecord,
    TripPlan,
    TripRequest,
)

ALLERGEN_DISCLAIMER = (
    "El agente no garantiza la ausencia de alérgenos en ningún lugar; "
    "confirma siempre con cada establecimiento antes de consumir o participar."
)
ESTIMATE_NOTICE = (
    "Comidas, actividades y transporte local son estimaciones; "
    "los precios de vuelos y hospedaje provienen de las fuentes consultadas."
)
EXCESS_PREFIX = "El plan excede tu presupuesto en "
WINDOW_START, WINDOW_END = 9 * 60, 21 * 60
EXTRA_MIN_FULL, EXTRA_MIN_SHORT = 120, 60


def _money(x: float, cur: str) -> str:
    return f"{x:,.0f} {cur}".replace(",", ".")


def trip_dates(request: TripRequest) -> tuple[date, date]:
    """Start/end dates for fixed-date requests; ValueError for flexible dates."""
    if not isinstance(request.dates, FixedDates):
        raise ValueError("trip_dates requires fixed dates; flexible dates must be resolved first")
    return request.dates.departure_date, request.dates.return_date


def _excess_warning(amount: float, cur: str) -> PlanWarning:
    return PlanWarning(kind="other", message=f"{EXCESS_PREFIX}{_money(amount, cur)}.")


def assemble_plan(
    *,
    trip_id: str,
    request: TripRequest,
    start: date,
    end: date,
    destination: DestinationInfo,
    selection: Selection,
    draft: ItineraryDraft,
    flight_search_url: str | None,
    hotel_search_url: str | None,
    extra_warnings: list[PlanWarning],
    sources: list[SourceRecord],
) -> TripPlan:
    warnings = [*draft.warnings, *extra_warnings]
    warnings.append(PlanWarning(kind="allergen", message=ALLERGEN_DISCLAIMER))
    warnings.append(PlanWarning(kind="estimate", message=ESTIMATE_NOTICE))
    if selection.adjustments:
        warnings.append(PlanWarning(kind="other", message=" ".join(selection.adjustments)))
    plan = TripPlan(
        trip_id=trip_id,
        currency=request.currency,
        travelers=request.travelers,
        start_date=start,
        end_date=end,
        destination=destination,
        flights=FlightsSection(
            outbound=selection.outbound,
            inbound=selection.inbound,
            search_url=flight_search_url,
        ),
        lodging=LodgingSection(
            main=selection.lodging_main,
            alternatives=selection.lodging_alternatives[:2],
            search_url=hotel_search_url,
        ),
        days=draft.days,
        budget=_empty_budget(request),
        extras=draft.extras if request.include_extras else [],
        warnings=warnings,
        sources=sources,
        weather_summary=draft.weather_summary,
        generated_at=datetime.now(UTC),
    )
    plan.budget = compute_budget(request, plan)
    if plan.budget.over_budget:
        plan.warnings.append(_excess_warning(-plan.budget.difference, request.currency))
    return plan


def _empty_budget(request: TripRequest) -> Budget:
    return Budget(
        currency=request.currency,
        budget_total=request.budget_total,
        lines=[],
        total=0,
        difference=request.budget_total,
        over_budget=False,
        usage_ratio=0,
    )


def _free_gaps(day: DayPlan, is_first: bool, is_last: bool) -> list[tuple[int, int]]:
    lo, hi = WINDOW_START, WINDOW_END
    if is_first:
        flights = [minutes(b.end) for b in day.blocks if b.kind == "flight"]
        if flights:
            lo = max(lo, max(flights))
    if is_last:
        stops = [
            minutes(b.start)
            for b in day.blocks
            if b.kind == "flight" or (b.kind == "transfer" and is_airport_transfer(b))
        ]
        if stops:
            hi = min(hi, min(stops))
    gaps: list[tuple[int, int]] = []
    cur = lo
    for b in sorted(day.blocks, key=lambda b: minutes(b.start)):
        s, e = minutes(b.start), minutes(b.end)
        if s > cur and s <= hi:
            gaps.append((cur, min(s, hi)))
        cur = max(cur, e)
    if cur < hi:
        gaps.append((cur, hi))
    return [(a, b) for a, b in gaps if b > a]


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _place(day: DayPlan, is_first: bool, is_last: bool) -> tuple[int, int] | None:
    gaps = _free_gaps(day, is_first, is_last)
    for a, b in gaps:
        if b - a >= EXTRA_MIN_FULL:
            return a, a + EXTRA_MIN_FULL
    ok = [g for g in gaps if g[1] - g[0] >= EXTRA_MIN_SHORT]
    if ok:
        a, b = max(ok, key=lambda g: g[1] - g[0])
        return a, b
    if day.blocks and not is_last:
        end = max(minutes(b.end) for b in day.blocks)
        if end < 22 * 60:
            return end, min(end + EXTRA_MIN_SHORT, 23 * 60 + 59)
    return None


def add_extra_to_plan(plan: TripPlan, request: TripRequest, extra_id: str) -> TripPlan:
    """Mark an extra as added, slot it into the day's schedule, and recompute the budget."""
    extra = next((e for e in plan.extras if e.id == extra_id), None)
    if extra is None:
        raise ValueError(f"Unknown extra id: {extra_id}")
    if extra.added:
        return plan
    n = len(plan.days)
    free = {
        i: sum(b - a for a, b in _free_gaps(d, i == 0, i == n - 1)) for i, d in enumerate(plan.days)
    }
    order = [i for i, d in enumerate(plan.days) if d.day_number == extra.suggested_day]
    full = sorted((i for i in range(1, n - 1)), key=lambda i: -free[i])
    rest = sorted((i for i in range(n) if i not in full), key=lambda i: -free[i])
    for i in dict.fromkeys([*order, *full, *rest]):
        slot = _place(plan.days[i], i == 0, i == n - 1)
        if slot:
            break
    else:
        i, slot = -1, None

    new_days = [d.model_copy(deep=True) for d in plan.days]
    new_extras = [
        e.model_copy(update={"added": True}) if e.id == extra_id else e for e in plan.extras
    ]
    warnings = [w for w in plan.warnings if not w.message.startswith(EXCESS_PREFIX)]
    if slot is not None:
        block = Block(
            start=_hhmm(slot[0]),
            end=_hhmm(slot[1]),
            kind="activity",
            title=extra.name,
            cost_estimate=extra.cost_estimate,
            cost_is_estimate=True,
            note=EXTRA_NOTE,
        )
        day = new_days[i]
        day.blocks = sorted([*day.blocks, block], key=lambda b: (minutes(b.start), minutes(b.end)))
    else:
        warnings.append(
            PlanWarning(
                kind="other",
                message=f"No se encontró un hueco en el itinerario para «{extra.name}»; "
                "se sumó al presupuesto pero no al horario.",
            )
        )
    new = plan.model_copy(update={"days": new_days, "extras": new_extras, "warnings": warnings})
    new.budget = compute_budget(request, new)
    if new.budget.over_budget:
        new.warnings.append(_excess_warning(-new.budget.difference, request.currency))
    return new
