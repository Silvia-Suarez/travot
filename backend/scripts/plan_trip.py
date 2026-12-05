"""End-to-end CLI: uv run python -m scripts.plan_trip [--request PATH] [--choose N] [--fake-llm]

Uses GraphRunner with an in-memory checkpointer and tools from get_tools() (TOOLS_MODE).
--fake-llm needs no API key: the draft is derived from app.graph.sample_plan.
"""

import argparse
import asyncio
import json
import uuid
from datetime import timedelta
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from app.graph.graph_runner import GraphRunner
from app.graph.llm_schemas import DestinationSuggestions, ItineraryDraft
from app.graph.sample_plan import START, sample_options, sample_plan
from app.llm.base import StructuredLLM
from app.llm.fake import FakeStructuredLLM
from app.schemas import DayPlan, Event, TripPlan, TripRequest
from app.tools.registry import get_tools

DEFAULT_REQUEST = (
    Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "trip_request.example.json"
)


def fake_draft(request: TripRequest, start, end) -> ItineraryDraft:
    """ItineraryDraft from the sample plan, with dates shifted/cycled to the trip's dates."""
    sample = sample_plan()
    n = (end - start).days + 1
    days: list[DayPlan] = []
    for i in range(n):
        src = sample.days[0 if i == 0 else (len(sample.days) - 1 if i == n - 1 else 1)]
        days.append(src.model_copy(update={"day_number": i + 1, "date": start + timedelta(days=i)}))
    return ItineraryDraft(
        days=days,
        extras=sample.extras if request.include_extras else [],
        warnings=[w for w in sample.warnings if w.kind == "allergen"],
        weather_summary=sample.weather_summary,
    )


def make_fake_llm(request: TripRequest, start=None, end=None) -> FakeStructuredLLM:
    from app.graph.assemble import trip_dates

    if start is None or end is None:
        start, end = trip_dates(request) if request.dates.mode == "fixed" else (START, START)
    return FakeStructuredLLM(
        {
            ItineraryDraft: lambda system, user: fake_draft(request, start, end),
            DestinationSuggestions: DestinationSuggestions(options=sample_options()),
        }
    )


def _fmt(ev: Event) -> str:
    if ev.type == "progress":
        return f"[{ev.step}/{ev.status}] {ev.message}"
    if ev.type == "warning":
        return f"[warning] {ev.message}"
    if ev.type == "choose_destination":
        return "[choose_destination] " + ", ".join(f"{o.id}={o.city}" for o in ev.options)
    if ev.type == "error":
        return f"[error:{ev.code}] {ev.message}"
    return f"[{ev.type}]"


def summarize(plan: TripPlan) -> str:
    f, lo, b = plan.flights, plan.lodging.main, plan.budget
    lines = [
        "",
        f"Destino: {plan.destination.city}, {plan.destination.country} "
        f"({plan.start_date} a {plan.end_date})",
        "Vuelo ida: "
        + (f"{f.outbound.airline} {f.outbound.departure_time:%H:%M}" if f.outbound else "n/d"),
        "Vuelo regreso: "
        + (f"{f.inbound.airline} {f.inbound.departure_time:%H:%M}" if f.inbound else "n/d"),
        f"Hospedaje: {lo.name if lo else 'n/d'}",
        "Presupuesto:",
        *[f"  {ln.category}: {ln.amount:,.0f} {b.currency}" for ln in b.lines],
        f"  TOTAL {b.total:,.0f} / {b.budget_total:,.0f} {b.currency} (dif {b.difference:,.0f})",
        f"Avisos: {len(plan.warnings)}",
    ]
    return "\n".join(lines)


async def run(request_path: Path, choose: int, fake_llm: bool) -> None:
    request = TripRequest.model_validate(json.loads(request_path.read_text()))
    if fake_llm:
        llm: StructuredLLM = make_fake_llm(request)
    else:
        from app.llm.factory import get_structured_llm

        llm = get_structured_llm()
    runner = GraphRunner(tools=get_tools(), llm=llm, checkpointer=InMemorySaver())
    trip_id = f"cli-{uuid.uuid4().hex[:8]}"
    plan: TripPlan | None = None

    async def consume(stream) -> str | None:
        nonlocal plan
        options = None
        async for ev in stream:
            print(_fmt(ev))
            if ev.type == "choose_destination":
                options = ev.options
            elif ev.type == "result":
                plan = ev.plan
        return options[choose - 1].id if options else None

    option_id = await consume(runner.start_trip(trip_id, request))
    if option_id:
        print(f"-> eligiendo opción #{choose}: {option_id}")
        await consume(runner.resume_with_destination(trip_id, option_id))
    if plan:
        print(summarize(plan))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--request", type=Path, default=DEFAULT_REQUEST)
    ap.add_argument("--choose", type=int, default=1, help="1-based destination option")
    ap.add_argument("--fake-llm", action="store_true")
    args = ap.parse_args()
    asyncio.run(run(args.request, args.choose, args.fake_llm))


if __name__ == "__main__":
    main()
