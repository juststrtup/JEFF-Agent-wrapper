"""Keep chat history: tag messages with their chat id and stop cascade deletes.

Before this revision, deleting a `sessions` row (2-hour idle expiry or /clear)
cascaded to every message for that user and mode. This revision:

- adds `messages.session_id`, backfilled from the current `sessions` row, so
  each chat keeps its own history under its own id;
- adds `messages.archived`, which /clear now sets instead of deleting;
- replaces the ON DELETE CASCADE foreign key with ON DELETE RESTRICT, so a
  stray session delete fails loudly instead of wiping messages.

No existing message is changed or removed.

Revision ID: 0004_keep_chat_history
Revises: 0003_async_scorer_usage
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op


revision: str = "0004_keep_chat_history"
down_revision: Union[str, Sequence[str], None] = "0003_async_scorer_usage"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Plain SQL so the exact statements can be exercised against a scratch Postgres.
_DROP_SESSION_FKS = """
DO $$
DECLARE fk record;
BEGIN
    FOR fk IN
        SELECT conname FROM pg_constraint
        WHERE conrelid = 'messages'::regclass
          AND contype = 'f'
          AND confrelid = 'sessions'::regclass
    LOOP
        EXECUTE format('ALTER TABLE messages DROP CONSTRAINT %I', fk.conname);
    END LOOP;
END $$
"""

UPGRADE_SQL = (
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS session_id TEXT",
    "ALTER TABLE messages ADD COLUMN IF NOT EXISTS archived BOOLEAN NOT NULL DEFAULT false",
    """
    UPDATE messages AS m
    SET session_id = s.session_id
    FROM sessions AS s
    WHERE s.user_id = m.user_id
      AND s.mode = m.mode
      AND m.session_id IS NULL
    """,
    _DROP_SESSION_FKS,
    """
    ALTER TABLE messages
    ADD CONSTRAINT messages_user_id_mode_fkey
    FOREIGN KEY (user_id, mode) REFERENCES sessions (user_id, mode)
    ON DELETE RESTRICT
    """,
    "CREATE INDEX IF NOT EXISTS ix_messages_user_id_session_id ON messages (user_id, session_id)",
)

DOWNGRADE_SQL = (
    "DROP INDEX IF EXISTS ix_messages_user_id_session_id",
    _DROP_SESSION_FKS,
    """
    ALTER TABLE messages
    ADD CONSTRAINT messages_user_id_mode_fkey
    FOREIGN KEY (user_id, mode) REFERENCES sessions (user_id, mode)
    ON DELETE CASCADE
    """,
    "ALTER TABLE messages DROP COLUMN IF EXISTS archived",
    "ALTER TABLE messages DROP COLUMN IF EXISTS session_id",
)


def upgrade() -> None:
    for statement in UPGRADE_SQL:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE_SQL:
        op.execute(statement)
