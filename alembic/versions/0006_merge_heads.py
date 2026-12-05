# Merge the keep-chat-history and scorer/usage migration branches into one head.
from typing import Sequence, Union

revision: str = "0006_merge_heads"
down_revision: Union[str, Sequence[str], None] = ("0004_keep_chat_history", "0005_turn_usage_breakdown")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None: pass


def downgrade() -> None: pass
  
