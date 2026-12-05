"""Persist per-turn model usage for internal reporting."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_turn_usage_breakdown"
down_revision: Union[str, Sequence[str], None] = "0004_scorer_failure_count"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "agent_usage",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Text(), nullable=False),
        sa.Column("session_id", sa.Text(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("correlation_id", sa.Text(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("cached_input_tokens", sa.Integer(), nullable=True),
        sa.Column("cache_write_tokens", sa.Integer(), nullable=True),
        sa.Column("reasoning_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("web_search_calls", sa.Integer(), nullable=True),
        sa.Column("provider_cost_usd", sa.Float(), nullable=True),
        sa.Column("output_cap_hit", sa.Boolean(), nullable=True),
        sa.Column("usage_available", sa.Boolean(), nullable=False),
        sa.Column("cache_usage_breakdown_invalid", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_usage_user_id_created_at", "agent_usage", ["user_id", "created_at"])
    op.create_index("ix_agent_usage_session_id", "agent_usage", ["session_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_usage_session_id", table_name="agent_usage")
    op.drop_index("ix_agent_usage_user_id_created_at", table_name="agent_usage")
    op.drop_table("agent_usage")
