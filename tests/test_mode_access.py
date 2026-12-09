import unittest
from unittest.mock import patch

from fastapi import HTTPException

from auth import JEFF_ALLOWED_MODES, CurrentUser, enforce_mode_access


class ModeAccessTests(unittest.TestCase):
    def test_paid_claim_allows_all_six_modes(self):
        paid_user = CurrentUser(user_id="42", claims={"jeff_allowed_modes": sorted(JEFF_ALLOWED_MODES)})
        enforce_mode_access(paid_user, "general")
        enforce_mode_access(paid_user, "financial")

    def test_missing_mode_claim_fails_closed(self):
        with self.assertRaises(HTTPException) as error:
            enforce_mode_access(CurrentUser(user_id="42", claims={"data": {"user": {"id": "42"}}}), "general")
        self.assertEqual(error.exception.status_code, 403)

    def test_partial_mode_claim_fails_closed(self):
        with self.assertRaises(HTTPException) as error:
            enforce_mode_access(CurrentUser(user_id="42", claims={"jeff_allowed_modes": ["general"]}), "general")
        self.assertEqual(error.exception.status_code, 403)

    def test_malformed_mode_claim_fails_closed(self):
        with self.assertRaises(HTTPException) as error:
            enforce_mode_access(CurrentUser(user_id="42", claims={"jeff_allowed_modes": "general"}), "general")
        self.assertEqual(error.exception.status_code, 403)

    def test_local_no_auth_mode_remains_available(self):
        with patch.dict("os.environ", {"REQUIRE_AUTH": "false"}):
            enforce_mode_access(CurrentUser(user_id=""), "general")


if __name__ == "__main__":
    unittest.main()
