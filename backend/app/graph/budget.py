"""Deterministic budget logic: option selection with the REQUIREMENTS §5 cascade, and totals.

Zero LLM tokens. Money is in the request currency; flight prices are group totals.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas import (
    Budget,
    BudgetLine,
    FlightOption,
    LodgingOption,
    TripPlan,
    TripRequest,
)

TARGET_RATIO = {"economico": 0.85, "balanceado": 0.95, "premium": 1.0}

# Estimated food + activities + local transport, per person per day, in COP.
DAILY_PP_COP = {"economico": 120_000, "balanceado": 220_000, "premium": 400_000}
# Rough COP value of 1 unit of each currency (static, only used to scale the daily estimate).
COP_PER_UNIT = {
    "COP": 1.0,
    "USD": 4_000.0,
    "EUR": 4_400.0,
    "GBP": 5_100.0,
    "MXN": 230.0,
    "ARS": 4.0,
    "CLP": 4.2,
    "PEN": 1_070.0,
    "BRL": 700.0,
    "CAD": 2_900.0,
}
# In "free_preferred" mode the daily reserve is cut to this fraction of the normal one.
FLOOR_FACTOR = 0.5
# Marker note of the activity block inserted by add_extra_to_plan (not counted twice).
EXTRA_NOTE = "Extra fuera de presupuesto"


class Selection(BaseModel):
    outbound: FlightOption | None = None
    inbound: FlightOption | None = None
    lodging_main: LodgingOption | None = None
    lodging_alternatives: list[LodgingOption] = Field(default=[], max_length=2)
    daily_allowance: float = 0  # budget left per day (whole group) for food+activities+transport
    activities_mode: Literal["normal", "free_preferred"] = "normal"
    adjustments: list[str] = []  # Spanish notes about the cascade applied
    shortfall: float = 0  # > 0 if even the cheapest combination exceeds the budget


def daily_reserve_per_person(spending: str, currency: str) -> float:
    """Daily per-person estimate converted to `currency` (unknown: assume ~1 USD)."""
    base = DAILY_PP_COP[spending]
    rate = COP_PER_UNIT.get(currency)
    if rate is None:
        rate = 4_000.0  # unknown currency: assume it is worth about 1 USD
    return base / rate


def _fmt(x: float, cur: str) -> str:
    return f"{x:,.0f} {cur}".replace(",", ".")


def _fprice(f: FlightOption | None) -> float | None:
    return None if f is None else f.price_total


def _lcost(lo: LodgingOption, nights: int) -> float | None:
    if lo.price_total is not None:
        return lo.price_total
    if lo.price_per_night is not None:
        return lo.price_per_night * nights
    return None


def _flight_key(f: FlightOption, mode: str) -> tuple:
    p = f.price_total
    unknown = p is None
    if mode == "premium":
        return (unknown, f.stops, p or 0, f.duration_minutes)
    if mode == "balanceado":
        return (unknown, f.stops > 1, p or 0, f.stops)
    return (unknown, p or 0, f.stops)  # cheapest


def _lodging_key(lo: LodgingOption, mode: str, nights: int) -> tuple:
    cost = _lcost(lo, nights)
    unknown = cost is None
    rating = lo.rating or 0.0
    if mode == "premium":
        return (unknown, -rating, cost or 0)
    if mode == "balanceado":
        return (unknown, -(rating / max(cost or 1.0, 1.0)), cost or 0)
    return (unknown, cost or 0, -rating)  # cheapest


def _best_flight(flights: list[FlightOption], mode: str) -> FlightOption | None:
    return min(flights, key=lambda f: _flight_key(f, mode)) if flights else None


def select_options(
    request: TripRequest,
    outbound: list[FlightOption],
    inbound: list[FlightOption],
    lodgings: list[LodgingOption],
    *,
    start: date,
    end: date,
) -> Selection:
    """Pick flights and lodging within budget, applying the §5 cascade in order:
    (1) cheaper lodging, (2) flights with stops (cheapest), (3) free-preferred activities
    and a reduced daily reserve. If it still exceeds the budget, return the cheapest
    combination with `shortfall` > 0.
    """
    nights = max((end - start).days, 1)
    days = nights + 1
    cur = request.currency
    budget = request.budget_total
    pref = request.spending
    target = budget * TARGET_RATIO[pref]
    reserve = daily_reserve_per_person(pref, cur) * request.travelers * days

    def lodging_pick(mode: str, fit: float | None = None) -> LodgingOption | None:
        ranked = sorted(lodgings, key=lambda lo: _lodging_key(lo, mode, nights))
        if fit is not None:
            for lo in ranked:
                c = _lcost(lo, nights)
                if c is not None and c <= fit:
                    return lo
            return None
        return ranked[0] if ranked else None

    def cost(o: FlightOption | None, i: FlightOption | None, lo: LodgingOption | None) -> float:
        return (_fprice(o) or 0) + (_fprice(i) or 0) + ((_lcost(lo, nights) or 0) if lo else 0)

    out, inn = _best_flight(outbound, pref), _best_flight(inbound, pref)
    lo = lodging_pick(pref)
    rank_mode = pref
    adjustments: list[str] = []
    activities_mode: Literal["normal", "free_preferred"] = "normal"
    used_reserve = reserve

    if cost(out, inn, lo) + reserve > target:
        # Stage 1: cheaper lodging (best-ranked one that still fits, else the cheapest).
        flights_cost = (_fprice(out) or 0) + (_fprice(inn) or 0)
        new_lo = lodging_pick(pref, target - reserve - flights_cost) or lodging_pick("economico")
        rank_mode = "economico" if new_lo is not lo else pref
        if new_lo is not lo and new_lo is not None and lo is not None:
            adjustments.append(
                f"Se eligió un hospedaje más económico ({new_lo.name}) para ajustar el presupuesto."
            )
        lo = new_lo
    if cost(out, inn, lo) + reserve > target:
        # Stage 2: accept flights with stops (cheapest).
        new_out, new_inn = _best_flight(outbound, "economico"), _best_flight(inbound, "economico")
        if (new_out, new_inn) != (out, inn):
            adjustments.append(
                "Se aceptaron vuelos con escalas (los más baratos) para ajustarse al presupuesto."
            )
        out, inn = new_out, new_inn
    if cost(out, inn, lo) + reserve > target:
        # Stage 3: free activities preferred + reduced daily reserve.
        activities_mode = "free_preferred"
        used_reserve = reserve * FLOOR_FACTOR
        adjustments.append(
            "Se priorizaron actividades gratuitas y se redujo el gasto diario estimado."
        )
        if cost(out, inn, lo) + used_reserve > budget and lodgings:
            # Last resort: cheapest of everything.
            lo = lodging_pick("economico")
            rank_mode = "economico"

    base = cost(out, inn, lo)
    total_estimate = base + used_reserve
    shortfall = max(0.0, total_estimate - budget)
    if shortfall > 0:
        adjustments.append(
            f"Aun con la combinación más barata faltan {_fmt(shortfall, cur)} para tu presupuesto."
        )
    remaining = target - base
    if remaining < used_reserve:
        remaining = budget - base
    allowance = max(0.0, remaining) / days

    alternatives = sorted(
        (x for x in lodgings if x is not lo),
        key=lambda x: _lodging_key(x, rank_mode, nights),
    )[:2]
    return Selection(
        outbound=out,
        inbound=inn,
        lodging_main=lo,
        lodging_alternatives=alternatives,
        daily_allowance=round(allowance, 2),
        activities_mode=activities_mode,
        adjustments=adjustments,
        shortfall=round(shortfall, 2),
    )


def compute_budget(request: TripRequest, plan: TripPlan) -> Budget:
    """Rebuild the 6 budget lines from the plan's real prices and block estimates."""
    out, inn = plan.flights.outbound, plan.flights.inbound
    flights = (out.price_total or 0 if out else 0) + (inn.price_total or 0 if inn else 0)
    flights_known = bool(
        out and inn and out.price_total is not None and inn.price_total is not None
    )
    nights = max((plan.end_date - plan.start_date).days, 1)
    main = plan.lodging.main
    lodging = (_lcost(main, nights) or 0) if main else 0
    lodging_known = bool(main and _lcost(main, nights) is not None)

    food = activities = transport = 0.0
    for day in plan.days:
        for b in day.blocks:
            if b.kind == "meal":
                food += b.cost_estimate
            elif b.kind in ("activity", "free", "rest"):
                if b.note == EXTRA_NOTE:
                    continue  # counted in the extras line
                activities += b.cost_estimate
            elif b.kind == "transfer":
                transport += b.cost_estimate
    extras = sum(e.cost_estimate for e in plan.extras if e.added)

    lines = [
        BudgetLine(category="flights", amount=round(flights, 2), is_estimate=not flights_known),
        BudgetLine(category="lodging", amount=round(lodging, 2), is_estimate=not lodging_known),
        BudgetLine(category="food", amount=round(food, 2), is_estimate=True),
        BudgetLine(category="activities", amount=round(activities, 2), is_estimate=True),
        BudgetLine(category="local_transport", amount=round(transport, 2), is_estimate=True),
        BudgetLine(category="extras", amount=round(extras, 2), is_estimate=True),
    ]
    total = round(sum(line.amount for line in lines), 2)
    return Budget(
        currency=request.currency,
        budget_total=request.budget_total,
        lines=lines,
        total=total,
        difference=round(request.budget_total - total, 2),
        over_budget=total > request.budget_total,
        usage_ratio=round(total / request.budget_total, 4),
    )
