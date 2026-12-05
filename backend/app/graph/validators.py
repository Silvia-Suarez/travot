"""Deterministic itinerary validation. Messages are actionable (fed back to the LLM)."""

import re

from app.schemas import Block, TripPlan, TripRequest

DAY_START_TRANQUILO = 9 * 60
MAX_ACTIVITIES_TRANQUILO = 3
_TO_AIRPORT = re.compile(r"aeropuerto|airport", re.I)
_NOT_TO_AIRPORT = re.compile(r"\b(desde|del|from)\b", re.I)
_CHECKOUT = re.compile(r"check[- ]?out|salida del|late check", re.I)


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def is_airport_transfer(b: Block) -> bool:
    """Transfer block heading TO an airport (title mentions it and is not 'from/del aeropuerto')."""
    return (
        b.kind == "transfer"
        and bool(_TO_AIRPORT.search(b.title))
        and not _NOT_TO_AIRPORT.search(b.title)
    )


def is_checkout(b: Block) -> bool:
    return b.kind == "lodging" and bool(_CHECKOUT.search(b.title))


def _airport_rule(blocks: list[Block], flight, label: str, errors: list[str]) -> None:
    if flight is None:
        return
    transfers = [b for b in blocks if is_airport_transfer(b)]
    if not transfers:
        return
    buffer_h = 3 if flight.is_international else 2
    dep = flight.departure_time.hour * 60 + flight.departure_time.minute
    last = max(transfers, key=lambda b: minutes(b.end))
    if minutes(last.end) > dep - buffer_h * 60:
        errors.append(
            f"{label}: the airport transfer ends at {last.end} but must end at least {buffer_h} h "
            f"before the flight departs at {flight.departure_time:%H:%M}."
        )


def validate_plan(plan: TripPlan, request: TripRequest) -> list[str]:
    """Return a list of problems ([] = valid). Checks are skipped when data is missing."""
    errors: list[str] = []
    expected = (plan.end_date - plan.start_date).days + 1
    if len(plan.days) != expected:
        errors.append(
            f"Expected {expected} days (start to end inclusive) but got {len(plan.days)}."
        )
    for i, day in enumerate(plan.days):
        want = plan.start_date.toordinal() + i
        if day.date.toordinal() != want:
            errors.append(
                f"Day {day.day_number}: date {day.date} is not consecutive "
                f"(expected {plan.start_date.fromordinal(want)})."
            )

    styles = request.travel_styles
    n_days = len(plan.days)
    for i, day in enumerate(plan.days):
        tag = f"Day {day.day_number}"
        prev: Block | None = None
        for b in day.blocks:
            if prev is not None:
                if minutes(b.start) < minutes(prev.start):
                    errors.append(
                        f"{tag}: blocks are not sorted ('{b.title}' starts before '{prev.title}')."
                    )
                elif minutes(b.start) < minutes(prev.end):
                    errors.append(
                        f"{tag}: '{b.title}' ({b.start}) overlaps '{prev.title}' (ends {prev.end})."
                    )
            prev = b
        for b in day.blocks:
            if b.kind == "meal" and minutes(b.end) - minutes(b.start) != request.meals.duration_min:
                errors.append(
                    f"{tag}: meal '{b.title}' lasts {minutes(b.end) - minutes(b.start)} min; "
                    f"must be exactly {request.meals.duration_min} min."
                )
        full = 0 < i < n_days - 1
        if full:
            meals = sum(1 for b in day.blocks if b.kind == "meal")
            if meals != request.meals.per_day:
                errors.append(
                    f"{tag}: has {meals} meals; must have exactly {request.meals.per_day}."
                )
            if "tranquilo" in styles and day.blocks:
                first = min(minutes(b.start) for b in day.blocks)
                if first < DAY_START_TRANQUILO:
                    errors.append(
                        f"{tag}: 'tranquilo' style requires the first block at 09:00 or later."
                    )
                acts = sum(1 for b in day.blocks if b.kind == "activity")
                if acts > MAX_ACTIVITIES_TRANQUILO:
                    errors.append(
                        f"{tag}: 'tranquilo' style allows at most {MAX_ACTIVITIES_TRANQUILO} "
                        f"activities; found {acts}."
                    )

    if plan.days:
        first_day, last_day = plan.days[0], plan.days[-1]
        out, inn = plan.flights.outbound, plan.flights.inbound
        _airport_rule(first_day.blocks, out, "Departure day", errors)
        main = plan.lodging.main
        if main:
            cin = minutes(main.check_in_time)
            for b in first_day.blocks:
                if b.kind == "lodging" and not is_checkout(b) and minutes(b.start) < cin:
                    errors.append(
                        f"Day {first_day.day_number}: check-in at {b.start} is before the "
                        f"lodging check-in time {main.check_in_time}."
                    )
            cout = minutes(main.check_out_time)
            for b in last_day.blocks:
                if is_checkout(b) and minutes(b.start) > cout:
                    errors.append(
                        f"Day {last_day.day_number}: check-out at {b.start} is after the "
                        f"lodging check-out time {main.check_out_time}."
                    )
        if len(plan.days) > 1:
            _airport_rule(last_day.blocks, inn, "Return day", errors)

    s = round(sum(line.amount for line in plan.budget.lines), 2)
    if abs(s - plan.budget.total) > 1:
        errors.append(f"Budget lines sum to {s} but budget.total is {plan.budget.total}.")
    return errors
