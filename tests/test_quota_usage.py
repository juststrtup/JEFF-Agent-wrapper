import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import dotenv

with patch.object(dotenv, "load_dotenv", return_value=False), patch.dict(
    os.environ, {"DATABASE_URL": "postgresql+asyncpg://local:local@127.0.0.1/test"}
):
    from main import record_token_usage

from db.models import AgentUsage, TokenUsage


class QuotaUsageTests(unittest.IsolatedAsyncioTestCase):
    async def record(self, input_tokens, output_tokens, total_tokens, usage):
        db = SimpleNamespace(add=Mock())
        await record_token_usage(
            db, "quota-test-user", input_tokens, output_tokens, total_tokens,
            session_id="quota-test-session", mode="general", correlation_id="quota-test-turn", usage=usage,
        )
        return [call.args[0] for call in db.add.call_args_list]

    async def test_discounts_cached_reads_without_changing_raw_usage_or_cost(self):
        usage = {
            "inputTokens": 16000, "outputTokens": 1000, "cachedInputTokens": 10000,
            "cacheWriteTokens": 2000, "reasoningTokens": 200, "webSearchCalls": 1,
            "providerCostUsd": 0.013, "usageAvailable": True, "outputCapHit": False,
        }
        quota, raw = await self.record(16000, 1000, 17000, usage)
        self.assertIsInstance(quota, TokenUsage)
        self.assertEqual(quota.tokens, 8000)
        self.assertIsInstance(raw, AgentUsage)
        self.assertEqual(raw.input_tokens, 16000)
        self.assertEqual(raw.output_tokens, 1000)
        self.assertEqual(raw.cached_input_tokens, 10000)
        self.assertEqual(raw.cache_write_tokens, 2000)
        self.assertEqual(raw.reasoning_tokens, 200)
        self.assertEqual(raw.web_search_calls, 1)
        self.assertEqual(raw.provider_cost_usd, 0.013)

    async def test_rounds_the_cached_charge_up_and_preserves_unattributed_total(self):
        for cached, total, expected in [(11, 110, 101), (1, 110, 110), (100, 110, 20), (11, 1000, 991)]:
            with self.subTest(cached=cached, total=total):
                quota, _ = await self.record(100, 10, total, {
                    "cachedInputTokens": cached, "cacheWriteTokens": 0,
                })
                self.assertEqual(quota.tokens, expected)

    async def test_missing_or_invalid_cache_details_do_not_discount_usage(self):
        for usage in [
            {},
            {"cachedInputTokens": None, "cacheWriteTokens": None},
            {"cachedInputTokens": 50},
            {"cachedInputTokens": -1, "cacheWriteTokens": 0},
            {"cachedInputTokens": True, "cacheWriteTokens": 0},
            {"cachedInputTokens": "50", "cacheWriteTokens": 0},
            {"cachedInputTokens": 101, "cacheWriteTokens": 0},
            {"cachedInputTokens": 50, "cacheWriteTokens": 51},
            {"cachedInputTokens": 50, "cacheWriteTokens": 0, "cacheUsageBreakdownInvalid": True},
        ]:
            with self.subTest(usage=usage):
                quota, _ = await self.record(100, 10, 110, usage)
                self.assertEqual(quota.tokens, 110)

    async def test_raw_total_fallback_is_not_discounted_without_input_breakdown(self):
        quota, _ = await self.record(0, 0, 500, {"cachedInputTokens": 100, "cacheWriteTokens": 0})
        self.assertEqual(quota.tokens, 500)

    async def test_zero_usage_records_only_unavailable_telemetry(self):
        rows = await self.record(0, 0, 0, {"usageAvailable": False})
        self.assertEqual(len(rows), 1)
        self.assertIsInstance(rows[0], AgentUsage)
        self.assertFalse(rows[0].usage_available)


if __name__ == "__main__":
    unittest.main()
