import unittest

from fastapi import HTTPException

from auth import CurrentUser, enforce_mode_access


class ModeAccessTests(unittest.TestCase):
    def test_free_v2_token_can_use_general_but_not_specialist_modes(self):
        free_user = CurrentUser(user_id="42", claims={"jeff_allowed_modes": ["general"]})
        enforce_mode_access(free_user, "general")
        with self.assertRaises(HTTPException) as error:
            enforce_mode_access(free_user, "investor")
        self.assertEqual(error.exception.status_code, 403)

    def test_existing_tokens_without_mode_claim_keep_legacy_access(self):
        enforce_mode_access(CurrentUser(user_id="42", claims={"data": {"user": {"id": "42"}}}), "investor")

    def test_malformed_mode_claim_fails_closed(self):
        with self.assertRaises(HTTPException) as error:
            enforce_mode_access(CurrentUser(user_id="42", claims={"jeff_allowed_modes": "general"}), "general")
        self.assertEqual(error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
