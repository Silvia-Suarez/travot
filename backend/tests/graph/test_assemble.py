import pytest

from app.graph.assemble import add_extra_to_plan, assemble_plan, trip_dates
from app.graph.budget import Selection, compute_budget
from app.graph.llm_schemas import ItineraryDraft
from app.graph.sample_plan import sample_plan
from app.graph.validators import validate_plan
from app.schemas import FlexibleDates, PlanWarning
from tests.graph._helpers import END, START, flight, lodging, make_request


def _assemble(req, base, selection=None, extra_warnings=()):
    sel = selection or Selection(
        outbound=base.flights.outbound,
        inbound=base.flights.inbound,
        lodging_main=base.lodging.main,
        lodging_alternatives=base.lodging.alternatives,
    )
    draft = ItineraryDraft(
        days=base.days,
        extras=base.extras,
        warnings=[PlanWarning(kind="allergen", message="tip mariscos")],
        weather_summary="Cálido",
    )
    return assemble_plan(
        trip_id="t1",
        request=req,
        start=START,
        end=END,
        destination=base.destination,
        selection=sel,
        draft=draft,
        flight_search_url="https://f",
        hotel_search_url="https://h",
        extra_warnings=list(extra_warnings),
        sources=base.sources,
    )


def test_trip_dates():
    assert trip_dates(make_request()) == (START, END)
    flex = make_request(
        dates=FlexibleDates(window_start=START, window_end=END, duration_days=3).model_dump()
    )
    with pytest.raises(ValueError):
        trip_dates(flex)


def test_assemble_warnings_and_fields():
    req = make_request()
    plan = _assemble(req, sample_plan())
    kinds = [w.kind for w in plan.warnings]
    assert kinds.count("allergen") == 2  # draft tip + disclaimer
    assert any("no garantiza" in w.message for w in plan.warnings)
    assert "estimate" in kinds
    assert not any("excede" in w.message for w in plan.warnings)
    assert plan.trip_id == "t1" and plan.flights.search_url == "https://f"
    assert plan.lodging.search_url == "https://h" and plan.generated_at.tzinfo is not None
    assert plan.budget.total == compute_budget(req, plan).total
    assert validate_plan(plan, req) == []


def test_assemble_adjustments_and_over_budget():
    req = make_request(budget_total=1_000_000)
    base = sample_plan()
    sel = Selection(
        outbound=base.flights.outbound,
        inbound=base.flights.inbound,
        lodging_main=base.lodging.main,
        adjustments=["Se eligió un hospedaje más económico."],
    )
    plan = _assemble(req, base, sel, [PlanWarning(kind="quota", message="cuota")])
    assert plan.budget.over_budget
    msgs = [w.message for w in plan.warnings]
    assert any(m.startswith("El plan excede tu presupuesto en 1.526.000 COP") for m in msgs)
    assert any("hospedaje" in m for m in msgs) and "cuota" in msgs
    assert plan.lodging.alternatives == []


def test_assemble_drops_extras_when_not_requested():
    req = make_request(include_extras=False)
    assert _assemble(req, sample_plan()).extras == []


def test_add_extra_places_block_and_recomputes():
    req = make_request()
    plan = _assemble(req, sample_plan())
    new = add_extra_to_plan(plan, req, "ex-chiva")
    assert next(e for e in new.extras if e.id == "ex-chiva").added
    assert not next(e for e in plan.extras if e.id == "ex-chiva").added  # input untouched
    day2 = new.days[1]
    blk = next(b for b in day2.blocks if b.title == "Chiva rumbera nocturna")
    assert blk.note == "Extra fuera de presupuesto" and blk.cost_estimate == 90_000
    line = {x.category: x.amount for x in new.budget.lines}
    assert line["extras"] == 90_000
    assert line["activities"] == next(
        x.amount for x in plan.budget.lines if x.category == "activities"
    )
    assert new.budget.total == plan.budget.total + 90_000
    assert validate_plan(new, req) == []  # no overlaps, order kept


def test_add_extra_over_budget_warns_and_unknown_id():
    req = make_request(budget_total=2_600_000)
    plan = _assemble(req, sample_plan())
    new = add_extra_to_plan(plan, req, "ex-islas")
    assert new.budget.over_budget
    assert sum(w.message.startswith("El plan excede") for w in new.warnings) == 1
    with pytest.raises(ValueError):
        add_extra_to_plan(plan, req, "nope")


def test_add_extra_on_last_day_stays_before_airport():
    req = make_request()
    plan = _assemble(req, sample_plan())
    new = add_extra_to_plan(plan, req, "ex-islas")  # suggested day 3 (last day)
    for d in new.days:
        starts = [b.start for b in d.blocks]
        assert starts == sorted(starts)
    last = new.days[2].blocks
    blk = next((b for b in last if b.title == "Tour a Islas del Rosario"), None)
    if blk:
        assert blk.end <= "14:00"
    assert validate_plan(new, req) == []


def test_unused_helpers_importable():
    assert flight(1).price_total == 1 and lodging("x", 2).price_total == 2
