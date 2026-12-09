import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID

import dotenv

dotenv.load_dotenv = lambda *args, **kwargs: False
os.environ["DATABASE_URL"] = "postgresql+asyncpg://local:local@127.0.0.1/test"

from main import _resolve_mode_history


class FakeDatabase:
    def __init__(self, session):
        self.session = session
        self.looked_up = None
        self.committed = False

    async def get(self, model, key):
        self.looked_up = (model.__name__, key)
        return self.session

    async def commit(self):
        self.committed = True


class ModeHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_uses_the_server_session_for_a_new_device(self):
        db = FakeDatabase(SimpleNamespace(session_id="desktop-session"))
        messages = [SimpleNamespace(role="user", content="Earlier message")]
        with patch("main.active_mode_messages", new=AsyncMock(return_value=messages)):
            session_id, history = await _resolve_mode_history(db, "42", "general", "phone-session")

        self.assertEqual(db.looked_up, ("Session", {"user_id": "42", "mode": "general"}))
        self.assertTrue(db.committed)
        self.assertEqual(session_id, "desktop-session")
        self.assertEqual(history, messages)

    async def test_does_not_resurface_archived_history_after_clear(self):
        db = FakeDatabase(SimpleNamespace(session_id="archived-session"))
        with patch("main.active_mode_messages", new=AsyncMock(return_value=[])):
            session_id, history = await _resolve_mode_history(db, "42", "general", "phone-session")

        UUID(session_id)
        self.assertEqual(history, [])
        self.assertFalse(db.committed)


if __name__ == "__main__":
    unittest.main()
