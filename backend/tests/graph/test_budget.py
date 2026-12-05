from app.graph.budget import compute_budget, select_options
from app.graph.sample_plan import sample_plan
from tests.graph._helpers import END, START, flight, lodging, make_request


def _sel(req, outs, ins, lods):
    return select_options(req, outs, ins, lods, start=START, end=END)


def test_premium_prefers_direct_and_best_rating():
    req = make_request(spending="premium", budget_total=10_000_000)
    outs = [flight(300_000, stops=1), flight(600_000, stops=0)]
    ins = [flight(300_000, stops=1), flight(600_000, stops=0)]
    lods = [lodging("cheap", 200_000, 3.5), lodging("best", 900_000, 4.9)]
    sel = _sel(req, outs, ins, lods)
    assert sel.outbound.stops == 0 and sel.inbound.stops == 0
    assert sel.lodging_main.name == "best"
    assert sel.activities_mode == "normal" and sel.shortfall == 0 and not sel.adjustments
    assert [x.name for x in sel.lodging_alternatives] == ["cheap"]


def test_economico_picks_cheapest():
    req = make_request(spending="economico", budget_total=10_000_000)
    outs = [flight(300_000, stops=1), flight(600_000, stops=0)]
    lods = [lodging("cheap", 200_000, 3.5), lodging("best", 900_000, 4.9)]
    sel = _sel(req, outs, [flight(250_000, stops=2)], lods)
    assert sel.outbound.price_total == 300_000
    assert sel.lodging_main.name == "cheap"
    assert sel.daily_allowance > 0


def test_cascade_step1_cheaper_lodging_only():
    # balanceado: reserve = 220k*2*3 = 1.32M ; target = 2.85M
    req = make_request(budget_total=3_000_000)
    lods = [
        lodging("fancy", 1_000_000, 5.0),
        lodging("mid", 900_000, 3.0),
        lodging("cheap", 600_000, 2.0),
    ]
    sel = _sel(req, [flight(400_000)], [flight(400_000)], lods)
    assert sel.lodging_main.name == "cheap"
    assert sel.activities_mode == "normal"
    assert len(sel.adjustments) == 1 and "hospedaje" in sel.adjustments[0]
    assert sel.shortfall == 0


def test_cascade_step2_stops_after_lodging():
    req = make_request(budget_total=3_000_000)
    outs = [flight(900_000, stops=0), flight(400_000, stops=2)]
    ins = [flight(900_000, stops=0), flight(400_000, stops=2)]
    lods = [lodging("fancy", 700_000, 4.9), lodging("cheap", 300_000, 1.0)]
    sel = _sel(req, outs, ins, lods)
    assert sel.outbound.stops == 2
    assert sel.activities_mode == "normal"
    assert "hospedaje" in sel.adjustments[0] and "escalas" in sel.adjustments[1]


def test_cascade_step3_free_activities():
    req = make_request(budget_total=2_300_000)
    sel = _sel(req, [flight(500_000, stops=1)], [flight(500_000, stops=1)], [lodging("o", 600_000)])
    assert sel.activities_mode == "free_preferred"
    assert sel.shortfall == 0
    assert sel.daily_allowance >= 0


def test_shortfall_reported():
    req = make_request(budget_total=1_000_000)
    lods = [lodging("a", 800_000), lodging("b", 500_000)]
    sel = _sel(req, [flight(900_000)], [flight(900_000)], lods)
    assert sel.shortfall > 0
    assert sel.lodging_main.name == "b"
    assert sel.activities_mode == "free_preferred"
    assert any("faltan" in a for a in sel.adjustments)


def test_none_prices_last_resort_and_empty():
    req = make_request(budget_total=10_000_000, spending="economico")
    lods = [lodging("u", None), lodging("p", 400_000)]
    sel = _sel(req, [flight(None), flight(500_000)], [], lods)
    assert sel.outbound.price_total == 500_000 and sel.inbound is None
    assert sel.lodging_main.name == "p"
    empty = _sel(req, [], [], [])
    assert empty.outbound is None and empty.lodging_main is None


def test_compute_budget_lines_sum_and_flags():
    plan = sample_plan()
    req = make_request()
    b = compute_budget(req, plan)
    cats = [x.category for x in b.lines]
    assert cats == ["flights", "lodging", "food", "activities", "local_transport", "extras"]
    line = {x.category: x for x in b.lines}
    assert line["flights"].amount == 1_156_000 and not line["flights"].is_estimate
    assert line["lodging"].amount == 640_000
    assert line["food"].amount == 470_000
    assert line["activities"].amount == 200_000
    assert line["local_transport"].amount == 60_000
    assert line["extras"].amount == 0
    assert b.total == sum(x.amount for x in b.lines) == 2_526_000
    assert b.difference == req.budget_total - b.total
    assert not b.over_budget
    assert b.usage_ratio == round(b.total / req.budget_total, 4)


def test_compute_budget_unknown_flight_price():
    plan = sample_plan()
    plan.flights.inbound.price_total = None
    b = compute_budget(make_request(), plan)
    flights = next(x for x in b.lines if x.category == "flights")
    assert flights.amount == 578_000 and flights.is_estimate
