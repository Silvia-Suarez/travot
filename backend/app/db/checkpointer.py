"""LangGraph checkpointer for S2. Usage: `saver = get_checkpointer()`; `thread_id = trip_id`.

The API calls `setup_checkpointer()` once at startup (only with RUNNER_MODE=graph); it creates the
checkpoint tables (they are NOT managed by Alembic).
"""

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.db.pool import get_pool

_saver: AsyncPostgresSaver | None = None


def get_checkpointer() -> AsyncPostgresSaver:
    global _saver
    if _saver is None:
        _saver = AsyncPostgresSaver(get_pool())
    return _saver


async def setup_checkpointer() -> None:
    await get_checkpointer().setup()


def reset_checkpointer() -> None:
    global _saver
    _saver = None
