import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import install_error_handlers
from app.api.rate_limit import RateLimiter
from app.api.trips import router as trips_router
from app.config import get_settings
from app.db.trips import TripRepo
from app.graph.runner import TripRunner
from app.tools.base import Tools


def create_app(
    *,
    trip_repo: TripRepo | None = None,
    runner: TripRunner | None = None,
    tools: Tools | None = None,
) -> FastAPI:
    """Build the app. Injected dependencies (tests) skip the DB; otherwise Postgres is used."""
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if app.state.trip_repo is not None:
            yield
            return
        from app.db.pool import close_pool, open_pool
        from app.db.trips import PostgresTripRepo

        pool = await open_pool()
        app.state.trip_repo = PostgresTripRepo(pool)
        if app.state.runner is None and settings.RUNNER_MODE == "graph":
            from app.graph.runner import get_runner_async

            # Builds GraphRunner + AsyncPostgresSaver (S2) and runs checkpointer setup().
            app.state.runner = await get_runner_async()
        try:
            yield
        finally:
            await close_pool()

    app = FastAPI(title="Travot API", version="0.1.0", lifespan=lifespan)
    app.state.trip_repo = trip_repo
    app.state.runner = runner
    app.state.tools = tools
    app.state.trips_limiter = RateLimiter(settings.RATE_LIMIT_TRIPS_PER_HOUR, 3600)

    origins = [o.strip() for o in settings.FRONTEND_ORIGIN.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept", "Cache-Control"],
    )
    install_error_handlers(app)
    app.include_router(trips_router)
    return app


app = create_app()
