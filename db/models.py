from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKeyConstraint, Index, Integer, Text, false
from sqlalchemy.orm import Mapped, mapped_column

from db.database import Base


class Session(Base):
    """The current chat id for one user and mode. Rows are never deleted."""

    __tablename__ = "sessions"

    user_id: Mapped[str] = mapped_column(Text, primary_key=True)
    mode: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(Text, nullable=False)
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "mode"],
            ["sessions.user_id", "sessions.mode"],
            name="messages_user_id_mode_fkey",
            ondelete="RESTRICT",
        ),
        Index("ix_messages_user_id_mode_created_at", "user_id", "mode", "created_at"),
        Index("ix_messages_user_id_role_id", "user_id", "role", "id"),
        Index("ix_messages_user_id_session_id", "user_id", "session_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    # Chat id the message was sent under. NULL only for rows that predate 0004 with no session row.
    session_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Set by /clear instead of deleting, so a cleared chat stays retrievable by its chat id.
    archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())


class TokenUsage(Base):
    __tablename__ = "token_usage"
    __table_args__ = (
        Index("ix_token_usage_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AgentUsage(Base):
    __tablename__ = "agent_usage"
    __table_args__ = (
        Index("ix_agent_usage_user_id_created_at", "user_id", "created_at"),
        Index("ix_agent_usage_session_id", "session_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    session_id: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str | None] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[str] = mapped_column(Text, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cached_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cache_write_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasoning_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    web_search_calls: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    output_cap_hit: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    usage_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    cache_usage_breakdown_invalid: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SlotState(Base):
    __tablename__ = "slot_states"

    user_id: Mapped[str] = mapped_column(Text, primary_key=True)
    slots_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    stages_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    thinnest: Mapped[str] = mapped_column(Text, nullable=False, default="")
    understood: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    vision: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    last_scored_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    scorer_failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class UnderstandingHistory(Base):
    __tablename__ = "understanding_history"
    __table_args__ = (
        Index("ix_understanding_history_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    understood: Mapped[float] = mapped_column(Float, nullable=False)
    vision: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ScorerUsage(Base):
    __tablename__ = "scorer_usage"
    __table_args__ = (
        Index("ix_scorer_usage_user_id_created_at", "user_id", "created_at"),
        Index("ix_scorer_usage_session_id", "session_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(Text, nullable=False)
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    session_id: Mapped[str] = mapped_column(Text, nullable=False)
    first_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cached_input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cache_write_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reasoning_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
