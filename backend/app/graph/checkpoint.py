from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import get_settings


async def get_postgres_checkpointer() -> AsyncPostgresSaver:
    """Postgres checkpointer on a long-lived pool (call once at startup; the pool stays open)."""
    pool = AsyncConnectionPool(
        get_settings().DATABASE_URL,
        kwargs={"autocommit": True, "prepare_threshold": None, "row_factory": dict_row},
        open=False,
    )
    await pool.open()
    saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
    await saver.setup()
    return saver
