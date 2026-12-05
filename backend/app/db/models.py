"""SQLAlchemy models. LangGraph checkpointer tables are created by PostgresSaver.setup(),
NOT by Alembic."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, PrimaryKeyConstraint, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# status values: pending | running | awaiting_destination | destination_chosen | done | failed


class Base(DeclarativeBase):
    pass


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    request: Mapped[dict] = mapped_column(JSONB, nullable=False)
    plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    destination_options: Mapped[dict | list | None] = mapped_column(JSONB, nullable=True)
    chosen_option_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    share_id: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)


class ApiCache(Base):
    __tablename__ = "api_cache"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[dict | list] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_api_cache_expires_at", "expires_at"),)


class ApiUsage(Base):
    __tablename__ = "api_usage"

    provider: Mapped[str] = mapped_column(Text, nullable=False)
    period: Mapped[str] = mapped_column(Text, nullable=False)  # 'YYYY-MM' or 'YYYY-MM-DDTHH'
    count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    __table_args__ = (PrimaryKeyConstraint("provider", "period"),)
