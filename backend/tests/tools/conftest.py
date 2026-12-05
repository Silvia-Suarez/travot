import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.services.cache import Cache, InMemoryCacheStore
from app.services.quota import InMemoryUsageStore, Quota

FIXTURES = Path(__file__).parent.parent / "fixtures" / "tools"
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def cache(clock: Clock) -> Cache:
    return Cache(InMemoryCacheStore(), clock=clock)


@pytest.fixture
def usage() -> InMemoryUsageStore:
    return InMemoryUsageStore()


@pytest.fixture
def quota(usage: InMemoryUsageStore, clock: Clock) -> Quota:
    return Quota(usage, monthly_limit=250, hourly_limit=50, degrade_ratio=0.9, clock=clock)
