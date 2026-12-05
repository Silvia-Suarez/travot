"""Trips repository: in-memory (tests / no DB) and Postgres (psycopg async pool)."""

import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Protocol

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

# status values: pending | running | awaiting_destination | destination_chosen | done | failed
UPDATABLE = {"status", "plan", "destination_options", "chosen_option_id", "share_id"}


@dataclass
class TripRecord:
    id: str
    request: dict
    status: str = "pending"
    plan: dict | None = None
    destination_options: list | None = None
    chosen_option_id: str | None = None
    share_id: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class TripRepo(Protocol):
    async def create(self, request: dict) -> TripRecord: ...

    async def get(self, trip_id: str) -> TripRecord | None: ...

    async def get_by_share_id(self, share_id: str) -> TripRecord | None: ...

    async def update(self, trip_id: str, **fields: Any) -> None: ...

    async def set_share_id_if_missing(self, trip_id: str, share_id: str) -> str:
        """Atomically set share_id unless one exists; return the effective share_id."""
        ...


def _valid_uuid(trip_id: str) -> bool:
    try:
        uuid.UUID(trip_id)
    except (ValueError, AttributeError, TypeError):
        return False
    return True


def _check_fields(fields: dict) -> None:
    unknown = set(fields) - UPDATABLE
    if unknown:
        raise ValueError(f"cannot update fields: {unknown}")


class InMemoryTripRepo:
    def __init__(self) -> None:
        self._trips: dict[str, TripRecord] = {}

    async def create(self, request: dict) -> TripRecord:
        rec = TripRecord(id=str(uuid.uuid4()), request=request)
        self._trips[rec.id] = rec
        return replace(rec)

    async def get(self, trip_id: str) -> TripRecord | None:
        rec = self._trips.get(trip_id)
        return replace(rec) if rec else None

    async def get_by_share_id(self, share_id: str) -> TripRecord | None:
        rec = next((t for t in self._trips.values() if t.share_id == share_id), None)
        return replace(rec) if rec else None

    async def update(self, trip_id: str, **fields: Any) -> None:
        _check_fields(fields)
        rec = self._trips[trip_id]
        self._trips[trip_id] = replace(rec, **fields, updated_at=datetime.now(UTC))

    async def set_share_id_if_missing(self, trip_id: str, share_id: str) -> str:
        rec = self._trips[trip_id]
        if rec.share_id is None:
            await self.update(trip_id, share_id=share_id)
            return share_id
        return rec.share_id


_COLS = (
    "id::text AS id, request, status, plan, destination_options, chosen_option_id, share_id, "
    "created_at, updated_at"
)


def _row(row: dict | None) -> TripRecord | None:
    return TripRecord(**row) if row else None


def _jsonb(value: Any) -> Any:
    return Jsonb(value) if isinstance(value, dict | list) else value


class PostgresTripRepo:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self.pool = pool

    async def create(self, request: dict) -> TripRecord:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                f"INSERT INTO trips (id, request) VALUES (%s, %s) RETURNING {_COLS}",
                (uuid.uuid4(), Jsonb(request)),
            )
            rec = _row(await cur.fetchone())
        assert rec is not None
        return rec

    async def get(self, trip_id: str) -> TripRecord | None:
        if not _valid_uuid(trip_id):
            return None
        async with self.pool.connection() as conn:
            cur = await conn.execute(f"SELECT {_COLS} FROM trips WHERE id = %s", (trip_id,))
            return _row(await cur.fetchone())

    async def get_by_share_id(self, share_id: str) -> TripRecord | None:
        async with self.pool.connection() as conn:
            cur = await conn.execute(f"SELECT {_COLS} FROM trips WHERE share_id = %s", (share_id,))
            return _row(await cur.fetchone())

    async def update(self, trip_id: str, **fields: Any) -> None:
        _check_fields(fields)
        if not fields:
            return
        sets = ", ".join(f"{k} = %s" for k in fields)  # keys whitelisted above
        values = [_jsonb(v) for v in fields.values()]
        async with self.pool.connection() as conn:
            await conn.execute(
                f"UPDATE trips SET {sets}, updated_at = now() WHERE id = %s", (*values, trip_id)
            )

    async def set_share_id_if_missing(self, trip_id: str, share_id: str) -> str:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "UPDATE trips SET share_id = COALESCE(share_id, %s), updated_at = now() "
                "WHERE id = %s RETURNING share_id",
                (share_id, trip_id),
            )
            row = await cur.fetchone()
        assert row is not None
        return row["share_id"]
