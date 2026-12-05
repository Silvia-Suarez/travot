from app.graph.sample_plan import sample_plan
from app.graph.validators import validate_plan
from app.schemas import Block
from tests.graph._helpers import flight, make_request


def _has(errors, text):
    return any(text in e for e in errors)


def test_sample_plan_is_valid():
    assert validate_plan(sample_plan(), make_request()) == []


def test_wrong_day_count():
    plan = sample_plan()
    plan.days.pop()
    assert _has(validate_plan(plan, make_request()), "Expected 3 days")


def test_non_consecutive_dates():
    plan = sample_plan()
    plan.days[1].date = plan.days[2].date
    assert _has(validate_plan(plan, make_request()), "not consecutive")


def test_unsorted_and_overlap():
    plan = sample_plan()
    blocks = plan.days[1].blocks
    blocks[0], blocks[1] = blocks[1], blocks[0]
    assert _has(validate_plan(plan, make_request()), "not sorted")
    plan = sample_plan()
    plan.days[1].blocks[1].start = "08:30"  # overlaps the breakfast
    assert _has(validate_plan(plan, make_request()), "overlaps")


def test_meals_per_full_day_only():
    plan = sample_plan()
    plan.days[1].blocks = [b for b in plan.days[1].blocks if b.title != "Cena"]
    assert _has(validate_plan(plan, make_request()), "has 2 meals")
    # first/last days are exempt
    plan = sample_plan()
    plan.days[0].blocks = [b for b in plan.days[0].blocks if b.kind != "meal"]
    assert validate_plan(plan, make_request()) == []


def test_meal_duration():
    plan = sample_plan()
    plan.days[1].blocks[0].end = "08:45"
    assert _has(validate_plan(plan, make_request()), "must be exactly 60")


def test_tranquilo_rules():
    req = make_request(travel_styles=["tranquilo"])
    plan = sample_plan()
    assert _has(validate_plan(plan, req), "09:00 or later")  # sample starts at 08:00
    plan.days[1].blocks[0].start = "09:00"
    plan.days[1].blocks[0].end = "10:00"
    plan.days[1].blocks[1].start = "10:00"
    assert validate_plan(plan, req) == []
    plan = sample_plan()
    plan.days[1].blocks.append(Block(start="20:30", end="21:00", kind="activity", title="a"))
    plan.days[1].blocks.append(Block(start="21:00", end="21:30", kind="activity", title="b"))
    assert _has(validate_plan(plan, req), "at most 3")


def test_return_airport_rule_domestic_and_international():
    plan = sample_plan()  # transfer ends 15:00, flight 20:00 -> fine
    assert validate_plan(plan, make_request()) == []
    plan.days[2].blocks[4].start = "18:30"
    plan.days[2].blocks[4].end = "18:30"
    assert _has(validate_plan(plan, make_request()), "at least 2 h")
    plan = sample_plan()
    plan.flights.inbound = flight(578_000, hour=20, day=12, intl=True)
    plan.days[2].blocks[4].start = "16:30"
    plan.days[2].blocks[4].end = "17:30"  # 2.5 h before: ok domestic, not international
    assert _has(validate_plan(plan, make_request()), "at least 3 h")


def test_departure_day_airport_rule():
    plan = sample_plan()
    plan.flights.outbound = flight(578_000, hour=8, day=10)
    plan.days[0].blocks.insert(
        0, Block(start="06:00", end="07:30", kind="transfer", title="Traslado al aeropuerto")
    )
    assert _has(validate_plan(plan, make_request()), "Departure day")
    plan.days[0].blocks[0].end = "06:00"
    plan.days[0].blocks[0].start = "05:30"
    assert not _has(validate_plan(plan, make_request()), "Departure day")


def test_checkin_and_checkout_times():
    plan = sample_plan()
    plan.days[0].blocks[3].start = "14:00"
    plan.days[0].blocks[3].end = "14:30"
    assert _has(validate_plan(plan, make_request()), "check-in")
    plan = sample_plan()
    plan.days[2].blocks[2].start = "12:30"  # check-out after 12:00
    plan.days[2].blocks[2].end = "13:00"
    assert _has(validate_plan(plan, make_request()), "check-out")


def test_budget_sum_and_missing_flights():
    plan = sample_plan()
    plan.budget.total += 5_000
    assert _has(validate_plan(plan, make_request()), "Budget lines sum")
    plan = sample_plan()
    plan.flights.outbound = plan.flights.inbound = None
    plan.lodging.main = None
    assert validate_plan(plan, make_request()) == []
