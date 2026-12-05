"""Track failed scorer batch attempts."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0004_scorer_failure_count"
down_revision: Union[str, Sequence[str], None] = "0003_async_scorer_usage"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "slot_states",
        sa.Column("scorer_failure_count", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("slot_states", "scorer_failure_count")
