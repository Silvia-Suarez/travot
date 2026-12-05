import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.graph.runner import StubRunner, TripRunner
from app.graph.sample_plan import sample_plan, sample_request, sample_request_by_type
from app.main import app
from app.schemas import (
    ChooseDestinationEvent,
    DoneEvent,
    ProgressEvent,
    ResultEvent,
    TripPlan,
    TripRequest,
    to_sse,
)
from app.tools.base import FlightQuery, LodgingQuery, Tools
from app.tools.fakes import FakeTools
from app.tools.registry import get_tools


def test_health():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_trip_request_valid_roundtrip():
    req = sample_request()
    assert TripRequest.model_validate(json.loads(req.model_dump_json())) == req
    assert sample_request_by_type().destination.mode == "type"


def test_return_before_departure_fails():
    data = json.loads(sample_request().model_dump_json())
    data["dates"]["return_date"] = "2027-02-01"
    with pytest.raises(ValidationError):
        TripRequest.model_validate(data)


def test_more_than_two_styles_fails():
    data = json.loads(sample_request().model_dump_json())
    data["travel_styles"] = ["tranquilo", "aventurero", "turista"]
    with pytest.raises(ValidationError):
        TripRequest.model_validate(data)


def test_sample_plan_valid_and_budget_sums():
    plan = sample_plan()
    TripPlan.model_validate(json.loads(plan.model_dump_json()))
    assert sum(line.amount for line in plan.budget.lines) == plan.budget.total
    assert plan.budget.difference == plan.budget.budget_total - plan.budget.total
    assert len(plan.days) == 3 and len(plan.extras) == 3


def test_block_validation():
    from app.schemas import Block

    with pytest.raises(ValidationError):
        Block(start="9:00", end="10:00", kind="free", title="x")
    with pytest.raises(ValidationError):
        Block(start="10:00", end="09:00", kind="free", title="x")


async def collect(gen):
    return [e async for e in gen]


async def test_stub_fixed_mode():
    runner: TripRunner = StubRunner(delay=0)
    events = await collect(runner.start_trip("t1", sample_request()))
    assert isinstance(events[0], ProgressEvent)
    assert any(isinstance(e, ResultEvent) for e in events)
    assert isinstance(events[-1], DoneEvent)


async def test_stub_type_mode_then_resume_and_extra():
    runner = StubRunner(delay=0)
    events = await collect(runner.start_trip("t2", sample_request_by_type()))
    assert isinstance(events[-1], ChooseDestinationEvent)
    opt = events[-1].options[0]
    resumed = await collect(runner.resume_with_destination("t2", opt.id))
    assert any(isinstance(e, ResultEvent) for e in resumed)
    extra = await collect(runner.add_extra("t2", "ex-islas"))
    plan = next(e for e in extra if isinstance(e, ResultEvent)).plan
    assert plan.extras[0].added
    assert any(line.category == "extras" for line in plan.budget.lines)
    assert plan.budget.total == sum(line.amount for line in plan.budget.lines)
    refined = await collect(runner.refine("t2", "más tranquilo"))
    assert isinstance(refined[-1], DoneEvent)


async def test_fake_tools_protocol():
    tools = get_tools()
    assert isinstance(tools, Tools) and isinstance(tools, FakeTools)
    req = sample_request()
    fl = await tools.search_flights(
        FlightQuery(
            origin_iata="BOG",
            destination_iata="CTG",
            date=req.dates.departure_date,
            travelers=2,
            currency="COP",
        )
    )
    assert fl.data and len(fl.data) <= 5
    lo = await tools.search_lodging(
        LodgingQuery(
            query="Cartagena",
            lat=10.39,
            lon=-75.48,
            check_in=req.dates.departure_date,
            check_out=req.dates.return_date,
            travelers=2,
            currency="COP",
            lodging_types=["hotel"],
            spending="balanceado",
        )
    )
    assert lo.data and len(lo.data) <= 5
    assert "google.com/travel" in lo.data[0].booking_url
    assert len(await tools.geocode("Cartagena")) <= 5
    assert (await tools.nearest_airports(10.39, -75.48))[0].iata == "CTG"


def test_to_sse_shapes():
    p = to_sse(ProgressEvent(step="flights", message="x", status="started"))
    assert p["event"] == "progress"
    assert json.loads(p["data"]) == {"step": "flights", "message": "x", "status": "started"}
    assert to_sse(DoneEvent()) == {"event": "done", "data": "{}"}
    r = to_sse(ResultEvent(plan=sample_plan()))
    assert r["event"] == "result" and "plan" not in json.loads(r["data"])
    assert json.loads(r["data"])["currency"] == "COP"
