"""Dependencies resolved from app.state (set by create_app / lifespan; overridable in tests)."""

from fastapi import Request

from app.api.rate_limit import RateLimiter
from app.db.trips import TripRepo
from app.graph.runner import TripRunner, get_runner
from app.tools.base import Tools
from app.tools.registry import get_tools


def trip_repo(request: Request) -> TripRepo:
    return request.app.state.trip_repo


def runner(request: Request) -> TripRunner:
    state = request.app.state
    if getattr(state, "runner", None) is None:
        state.runner = get_runner()
    return state.runner


def tools(request: Request) -> Tools:
    state = request.app.state
    if getattr(state, "tools", None) is None:
        state.tools = get_tools()
    return state.tools


def trips_limiter(request: Request) -> RateLimiter:
    return request.app.state.trips_limiter
