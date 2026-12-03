import unittest

from scorer_context import JEFF_CONTEXT_MAX_CHARS, next_scorer_failure, shorten_jeff_question


class ScorerContextTests(unittest.TestCase):
    def test_keeps_the_latest_jeff_question_and_ignores_prior_claims(self):
        self.assertEqual(
            shorten_jeff_question("Millet packs cost ₹55. What price did your office buyer accept?"),
            "What price did your office buyer accept?",
        )

    def test_returns_empty_context_when_jeff_did_not_ask_a_question(self):
        self.assertEqual(shorten_jeff_question("Try a small paid pilot next week."), "")

    def test_shortens_long_questions(self):
        question = "What " + ("specific customer evidence " * 30) + "would change your plan?"
        result = shorten_jeff_question(question)
        self.assertLessEqual(len(result), JEFF_CONTEXT_MAX_CHARS)
        self.assertTrue(result.endswith("..."))

    def test_failure_counter_skips_only_on_the_third_attempt(self):
        self.assertEqual(next_scorer_failure(0), (1, False, 1))
        self.assertEqual(next_scorer_failure(1), (2, False, 2))
        self.assertEqual(next_scorer_failure(2), (0, True, 3))


if __name__ == "__main__":
    unittest.main()
