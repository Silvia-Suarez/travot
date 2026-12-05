import json
from datetime import UTC, datetime, timedelta

import pytest

from app.graph.sample_plan import sample_request, sample_request_by_type
from app.schemas import TripPlan
from tests.api.conftest import parse_sse


def body(req=None) -> dict:
    return json.loads((req or sample_request()).model_dump_json())


async def create(client, req=None) -> str:
    r = await client.post("/api/trips", json=body(req))
    assert r.status_code == 201, r.text
    return r.json()["trip_id"]


async def stream(client, trip_id) -> list[tuple[str, dict]]:
    r = await client.get(f"/api/trips/{trip_id}/stream")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    return parse_sse(r.text)


async def test_health(client):
    r = await client.get("/api/health")
    assert r.json() == {"status": "ok"}


async def test_create_trip_stores_pending(client, repo):
    trip_id = await create(client)
    trip = await repo.get(trip_id)
    assert trip.status == "pending"
    assert trip.request["origin"]["name"] == "Bogotá"


async def test_create_trip_validation_error_in_spanish(client):
    data = body()
    data["travelers"] = 0
    r = await client.post("/api/trips", json=data)
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "validation_error"
    assert "viajeros" in err["message"]


async def test_fixed_flow_stream_saves_plan_and_replays(client, repo):
    trip_id = await create(client)
    events = await stream(client, trip_id)
    names = [e for e, _ in events]
    assert names[0] == "progress"
    assert names[-2:] == ["result", "done"]
    plan = TripPlan.model_validate(events[-2][1])
    assert plan.trip_id == trip_id

    trip = await repo.get(trip_id)
    assert trip.status == "done" and trip.plan["trip_id"] == trip_id

    # Re-opening the stream does not re-run the graph.
    again = await stream(client, trip_id)
    assert [e for e, _ in again] == ["result", "done"]


async def test_type_flow_choose_destination_then_resume(client, repo):
    trip_id = await create(client, sample_request_by_type())
    events = await stream(client, trip_id)
    assert events[-1][0] == "choose_destination"
    options = events[-1][1]["options"]
    assert 2 <= len(options) <= 3
    assert (await repo.get(trip_id)).status == "awaiting_destination"

    # Reconnecting re-emits the options.
    again = await stream(client, trip_id)
    assert [e for e, _ in again] == ["choose_destination"]

    r = await client.post(f"/api/trips/{trip_id}/destination", json={"option_id": "nope"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_option"

    r = await client.post(f"/api/trips/{trip_id}/destination", json={"option_id": options[0]["id"]})
    assert r.status_code == 202
    assert (await repo.get(trip_id)).status == "destination_chosen"

    resumed = await stream(client, trip_id)
    assert [e for e, _ in resumed][-2:] == ["result", "done"]
    assert (await repo.get(trip_id)).status == "done"


async def test_destination_on_wrong_state_is_409(client):
    trip_id = await create(client)
    r = await client.post(f"/api/trips/{trip_id}/destination", json={"option_id": "x"})
    assert r.status_code == 409


@pytest.mark.parametrize("trip_id", ["00000000-0000-0000-0000-000000000000", "not-a-uuid"])
async def test_unknown_trip_404(client, trip_id):
    r = await client.get(f"/api/trips/{trip_id}/stream")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "trip_not_found"


async def test_running_trip_is_not_started_twice(client, repo):
    trip_id = await create(client)
    await repo.update(trip_id, status="running")
    events = await stream(client, trip_id)
    assert events[0] == (
        "error",
        {"code": "trip_in_progress", "message": events[0][1]["message"]},
    )


async def test_stale_running_trip_restarts(client, repo):
    trip_id = await create(client)
    await repo.update(trip_id, status="running")
    repo._trips[trip_id].updated_at = datetime.now(UTC) - timedelta(minutes=5)
    events = await stream(client, trip_id)
    assert [e for e, _ in events][-2:] == ["result", "done"]


async def test_runner_crash_emits_spanish_error_and_marks_failed(app, client, repo):
    class Boom:
        async def start_trip(self, trip_id, request):
            raise RuntimeError("kaboom")
            yield  # pragma: no cover

    app.state.runner = Boom()
    trip_id = await create(client)
    events = await stream(client, trip_id)
    assert [e for e, _ in events] == ["error", "done"]
    assert events[0][1]["code"] == "generation_failed"
    assert "kaboom" not in events[0][1]["message"]
    assert (await repo.get(trip_id)).status == "failed"


async def test_rate_limit_10_per_hour_per_ip(client):
    headers = {"x-forwarded-for": "1.2.3.4"}
    for _ in range(10):
        r = await client.post("/api/trips", json=body(), headers=headers)
        assert r.status_code == 201
    r = await client.post("/api/trips", json=body(), headers=headers)
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"
    assert int(r.headers["retry-after"]) > 0
    # Other IPs are not affected.
    r = await client.post("/api/trips", json=body(), headers={"x-forwarded-for": "5.6.7.8"})
    assert r.status_code == 201


async def test_share_is_idempotent_and_public(client):
    trip_id = await create(client)
    r = await client.post(f"/api/trips/{trip_id}/share")
    assert r.status_code == 409  # plan not ready yet

    await stream(client, trip_id)
    r1 = (await client.post(f"/api/trips/{trip_id}/share")).json()
    r2 = (await client.post(f"/api/trips/{trip_id}/share")).json()
    assert r1 == r2
    assert len(r1["share_id"]) >= 10
    assert r1["url"] == f"/t/{r1['share_id']}"

    r = await client.get(f"/api/shared/{r1['share_id']}")
    assert r.status_code == 200
    assert r.json()["trip_id"] == trip_id

    r = await client.get("/api/shared/doesnotexist123")
    assert r.status_code == 404 and r.json()["error"]["code"] == "shared_not_found"


async def test_messages_and_extras_stream(client, repo):
    trip_id = await create(client)
    r = await client.post(f"/api/trips/{trip_id}/messages", json={"message": "más playa"})
    assert r.status_code == 409

    events = await stream(client, trip_id)
    extra_id = events[-2][1]["extras"][0]["id"]

    r = await client.post(f"/api/trips/{trip_id}/messages", json={"message": "más tranquilo"})
    assert r.status_code == 200
    assert [e for e, _ in parse_sse(r.text)][-2:] == ["result", "done"]

    r = await client.post(f"/api/trips/{trip_id}/extras/{extra_id}/add")
    assert r.status_code == 200
    plan = next(d for e, d in parse_sse(r.text) if e == "result")
    assert next(x for x in plan["extras"] if x["id"] == extra_id)["added"] is True
    saved = (await repo.get(trip_id)).plan
    assert next(x for x in saved["extras"] if x["id"] == extra_id)["added"] is True

    r = await client.post(f"/api/trips/{trip_id}/extras/nope/add")
    assert r.status_code == 404


async def test_geocode(client):
    r = await client.get("/api/geocode", params={"q": "Cartagena"})
    assert r.status_code == 200
    assert 1 <= len(r.json()) <= 5
    r = await client.get("/api/geocode", params={"q": "a"})
    assert r.status_code == 422


async def test_geocode_failure_is_502(app, client):
    class Broken:
        async def geocode(self, q, count=5):
            raise RuntimeError("down")

    app.state.tools = Broken()
    r = await client.get("/api/geocode", params={"q": "Cartagena"})
    assert r.status_code == 502 and r.json()["error"]["code"] == "geocode_failed"


async def test_cors_only_frontend_origin(client):
    ok = await client.options(
        "/api/trips",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"},
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = await client.options(
        "/api/trips",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in bad.headers


async def test_unknown_route_spanish_404(client):
    r = await client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
