"""Export example payloads and JSON Schemas to docs/fixtures/.

Run: uv run python -m scripts.export_fixtures
"""

import json
from pathlib import Path

from app.graph.sample_plan import (
    sample_options,
    sample_plan,
    sample_request,
    sample_request_by_type,
)
from app.schemas import (
    ChooseDestinationEvent,
    DestinationOption,
    DoneEvent,
    ProgressEvent,
    ResultEvent,
    TripPlan,
    TripRequest,
    WarningEvent,
    to_sse,
)

OUT = Path(__file__).resolve().parents[2] / "docs" / "fixtures"


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def model_json(m) -> dict:
    return json.loads(m.model_dump_json())


def main() -> None:
    dump(OUT / "trip_request.example.json", model_json(sample_request()))
    dump(OUT / "trip_request_by_type.example.json", model_json(sample_request_by_type()))
    plan = sample_plan("00000000-0000-0000-0000-000000000001")
    dump(OUT / "trip_plan.example.json", model_json(plan))
    dump(OUT / "destination_options.example.json", [model_json(o) for o in sample_options()])
    events = [
        ProgressEvent(step="flights", message="Buscando vuelos…", status="started"),
        ProgressEvent(step="flights", message="Vuelos encontrados", status="done"),
        WarningEvent(message="Los precios de comidas y actividades son estimaciones."),
        ChooseDestinationEvent(options=sample_options()),
        ResultEvent(plan=plan),
        DoneEvent(),
    ]
    sse = []
    for e in events:
        item = to_sse(e)
        sse.append({"event": item["event"], "data": json.loads(item["data"])})
    dump(OUT / "sse_events.example.json", sse)
    for name, model in [
        ("TripRequest", TripRequest),
        ("TripPlan", TripPlan),
        ("DestinationOption", DestinationOption),
    ]:
        dump(OUT / "schemas" / f"{name}.schema.json", model.model_json_schema())


if __name__ == "__main__":
    main()
