"""Shared psycopg async connection pool (trips repo + LangGraph checkpointer).

Works with local Postgres and Supabase. In Supabase use the *Session pooler* URL (IPv4) with
`?sslmode=require`; the Transaction pooler breaks prepared statements used by PostgresSaver.
"""

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import get_settings

_pool: AsyncConnectionPool | None = None


def _conninfo(url: str) -> str:
    # SQLAlchemy-style URLs (used by Alembic) are not understood by libpq.
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


async def open_pool(url: str | None = None) -> AsyncConnectionPool:
    global _pool
    if _pool is None:
        _pool = AsyncConnectionPool(
            conninfo=_conninfo(url or get_settings().DATABASE_URL),
            min_size=1,
            max_size=5,  # Supabase free tier has few pooler connections
            kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
            open=False,
        )
        await _pool.open(wait=True, timeout=30)
    return _pool


def get_pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("DB pool is not open; call open_pool() at startup")
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
