from datetime import date

from langgraph.checkpoint.memory import InMemorySaver

from app.graph.graph_runner import GraphRunner
from app.graph.llm_schemas import DestinationSuggestions, ItineraryDraft, RefineIntent
from app.graph.nodes.refine import ExtrasDraft
from app.graph.sample_plan import (
    sample_plan,
    sample_request,
    sample_request_by_type,
)
from app.schemas import Extra, TripPlan
from app.tools.base import FlightQuery
from app.tools.fakes import FakeTools
from scripts.plan_trip import make_fake_llm


class SpyTools:
    def __init__(self, fail: set[str] | None = None) -> None:
        self.inner = FakeTools()
        self.calls: list[tuple[str, object]] = []
        self.fail = fail or set()

    def __getattr__(self, name):
        attr = getattr(self.inner, name)
        if not callable(attr):
            return attr
        if not name.startswith(("search_", "get_", "geocode", "nearest")):
            return attr

        async def wrapper(*a, **kw):
            self.calls.append((name, a[0] if a else None))
            if name in self.fail:
                raise RuntimeError("boom")
            return await attr(*a, **kw)

        return wrapper

    def count(self, name: str) -> int:
        return sum(1 for n, _ in self.calls if n == name)


def make(request=None, fail=None, extra_responses=None):
    request = request or sample_request()
    tools = SpyTools(fail)
    llm = make_fake_llm(request, date(2027, 2, 10), date(2027, 2, 12))
    llm.responses.update(extra_responses or {})
    return GraphRunner(tools=tools, llm=llm, checkpointer=InMemorySaver()), tools, llm


async def collect(stream):
    return [e async for e in stream]


def types(events):
    return [e.type for e in events]


async def test_fixed_run_yields_valid_plan():
    runner, tools, llm = make()
    events = await collect(runner.start_trip("t1", sample_request()))
    t = types(events)
    assert t[0] == "progress" and t[-2:] == ["result", "done"]
    assert "error" not in t
    steps = {e.step for e in events if e.type == "progress"}
    assert {"airports", "flights", "lodging", "context", "budget", "itinerary"} <= steps
    plan = TripPlan.model_validate(events[-2].plan.model_dump(mode="json"))
    assert plan.destination.city == "Cartagena" and plan.flights.outbound
    assert tools.count("search_flights") == 2 and tools.count("search_lodging") == 1


async def test_thinking_only_for_itinerary():
    runner, _, llm = make()
    await collect(runner.start_trip("t2", sample_request()))
    assert llm.calls
    for schema, thinking in llm.calls:
        assert thinking == (schema is ItineraryDraft)


async def test_type_mode_choose_then_resume():
    req = sample_request_by_type()
    runner, tools, llm = make(req)
    events = await collect(runner.start_trip("t3", req))
    assert events[-1].type == "choose_destination"
    assert len(events[-1].options) == 3
    assert tools.count("search_flights") == 0
    events = await collect(runner.resume_with_destination("t3", "opt-ctg"))
    assert types(events)[-2:] == ["result", "done"]
    assert events[-2].plan.destination.city == "Cartagena"
    # resume must not repeat the destinations LLM call
    assert [s for s, _ in llm.calls].count(DestinationSuggestions) == 1


async def test_invalid_option():
    req = sample_request_by_type()
    runner, _, _ = make(req)
    await collect(runner.start_trip("t4", req))
    events = await collect(runner.resume_with_destination("t4", "nope"))
    assert types(events) == ["error"] and events[0].code == "invalid_option"


async def test_refine_itinerary_no_searches():
    runner, tools, llm = make(
        extra_responses={
            RefineIntent: RefineIntent(target="itinerary", instructions="Más tiempo libre")
        }
    )
    await collect(runner.start_trip("t5", sample_request()))
    flights, lodging = tools.count("search_flights"), tools.count("search_lodging")
    events = await collect(runner.refine("t5", "más tiempo libre"))
    assert types(events)[-2:] == ["result", "done"]
    assert tools.count("search_flights") == flights and tools.count("search_lodging") == lodging
    assert (RefineIntent, False) in llm.calls


async def test_refine_lodging_one_search():
    runner, tools, _ = make(
        extra_responses={
            RefineIntent: RefineIntent(
                target="lodging", instructions="Más céntrico", lodging_hint="más céntrico"
            )
        }
    )
    await collect(runner.start_trip("t6", sample_request()))
    before = tools.count("search_lodging")
    events = await collect(runner.refine("t6", "hospedaje más céntrico"))
    assert tools.count("search_lodging") == before + 1
    assert types(events)[-2:] == ["result", "done"]
    query = [q for n, q in tools.calls if n == "search_lodging"][-1]
    assert "céntrico" in query.query


async def test_refine_flights():
    runner, tools, _ = make(
        extra_responses={
            RefineIntent: RefineIntent(
                target="flights", instructions="Directos", prefer_direct=True
            )
        }
    )
    await collect(runner.start_trip("t6b", sample_request()))
    await collect(runner.refine("t6b", "solo vuelos directos"))
    last = [q for n, q in tools.calls if n == "search_flights"][-2:]
    assert all(q.prefer_direct for q in last)


async def test_refine_extras_nonthinking():
    new = [Extra(id="ex-new", name="Kayak", why="Aventura", cost_estimate=50_000, suggested_day=2)]
    runner, _, llm = make(
        extra_responses={
            RefineIntent: RefineIntent(target="extras", instructions="Otros extras"),
            ExtrasDraft: ExtrasDraft(extras=new),
        }
    )
    await collect(runner.start_trip("t7", sample_request()))
    events = await collect(runner.refine("t7", "otros extras"))
    assert [e.id for e in events[-2].plan.extras] == ["ex-new"]
    assert (ExtrasDraft, False) in llm.calls


async def test_add_extra_marks_added_and_recomputes_budget():
    runner, tools, llm = make()
    start = await collect(runner.start_trip("t8", sample_request()))
    plan = start[-2].plan
    extra_id = plan.extras[0].id
    calls_before = len(llm.calls)
    events = await collect(runner.add_extra("t8", extra_id))
    new = events[-2].plan
    assert next(e for e in new.extras if e.id == extra_id).added
    assert any(line.category == "extras" for line in new.budget.lines)
    assert new.budget.total > plan.budget.total
    assert len(llm.calls) == calls_before  # 0 tokens
    events = await collect(runner.add_extra("t8", "missing"))
    assert events[0].type == "error" and events[0].code == "extra_not_found"


async def test_flexible_dates_no_paid_fallback():
    from app.schemas import FlexibleDates

    req = sample_request().model_copy(
        update={
            "dates": FlexibleDates(
                window_start=date(2027, 2, 10), window_end=date(2027, 2, 28), duration_days=3
            )
        }
    )
    runner, tools, _ = make(req)
    events = await collect(runner.start_trip("t9", req))
    assert types(events)[-2:] == ["result", "done"]
    flights = [q for n, q in tools.calls if n == "search_flights"]
    explore = [q for q in flights if isinstance(q, FlightQuery) and not q.allow_paid_fallback]
    paid = [q for q in flights if q.allow_paid_fallback]
    assert 0 < len(explore) <= 6 and len({q.date for q in explore if q.origin_iata == "BOG"}) <= 3
    assert len(paid) == 2  # only the final outbound + inbound may use SerpApi
    assert tools.count("search_lodging") == 1


async def test_raising_tool_yields_warning_not_crash():
    runner, _, _ = make(fail={"search_lodging"})
    events = await collect(runner.start_trip("t10", sample_request()))
    assert types(events)[-2:] == ["result", "done"]
    assert any(e.type == "warning" for e in events)
    assert any(w.kind == "tool_failure" for w in events[-2].plan.warnings)


async def test_unexpected_error_becomes_error_event():
    runner, _, _ = make()
    runner.llm.responses.pop(ItineraryDraft)
    events = await collect(runner.start_trip("t11", sample_request()))
    assert events[-1].type == "error" and events[-1].code == "agent_error"
    assert sample_plan  # keep import used
