import json

import httpx
import pytest

from app.db.trips import InMemoryTripRepo
from app.graph.runner import StubRunner
from app.main import create_app
from app.tools.fakes import FakeTools


def pytest_configure(config):
    config.addinivalue_line("markers", "db: needs a real Postgres (DATABASE_URL)")


@pytest.fixture
def repo():
    return InMemoryTripRepo()


@pytest.fixture
def app(repo):
    return create_app(trip_repo=repo, runner=StubRunner(delay=0), tools=FakeTools())


@pytest.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def parse_sse(text: str) -> list[tuple[str, dict]]:
    """Parse an SSE body into [(event, data)], skipping comments/pings."""
    events = []
    for chunk in text.replace("\r\n", "\n").split("\n\n"):
        name, data = None, []
        for line in chunk.split("\n"):
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].strip())
        if name:
            events.append((name, json.loads("\n".join(data)) if data else {}))
    return events
