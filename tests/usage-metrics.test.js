const test = require('node:test');
const assert = require('node:assert/strict');
const { agentProviderCostUsd, cacheUsageBreakdown, webSearchCallCount } = require('../dist/usageMetrics.js');

test('uses aggregate cache-write tokens once when the TTL breakdown is also present', () => {
  const result = cacheUsageBreakdown(1090, [{
    cached_tokens: 0,
    cache_write_tokens: 1087,
    cache_write_tokens_details: { ttl_30m_tokens: 1087, ttl_12h_tokens: 0 },
  }]);

  assert.deepEqual(result, { cachedInputTokens: 0, cacheWriteTokens: 1087, invalid: false });
});

test('sums distinct request entries and chooses one alias per entry', () => {
  const result = cacheUsageBreakdown(100, [
    { cached_tokens: 2, cachedTokens: 2, cache_write_tokens: 20 },
    { cached_tokens: 3, cacheWriteTokens: 10 },
  ]);

  assert.deepEqual(result, { cachedInputTokens: 5, cacheWriteTokens: 30, invalid: false });
});

test('uses nested TTL details only when the aggregate is absent', () => {
  const result = cacheUsageBreakdown(50, [{
    cached_tokens: 0,
    cache_write_tokens_details: { ttl_30m_tokens: 15, ttl_12h_tokens: 10 },
  }]);

  assert.deepEqual(result, { cachedInputTokens: 0, cacheWriteTokens: 25, invalid: false });
});

test('marks an impossible cache breakdown unavailable instead of reporting it as usage', () => {
  const result = cacheUsageBreakdown(20, [{
    cached_tokens: 2,
    cache_write_tokens: 19,
    cache_write_tokens_details: { ttl_30m_tokens: 19 },
  }]);

  assert.deepEqual(result, { cachedInputTokens: null, cacheWriteTokens: null, invalid: true });
});

test('counts Responses API web search call items across model responses', () => {
  assert.equal(webSearchCallCount([
    { providerData: { output: [{ type: 'web_search_call', action: { type: 'search' } }, { type: 'message' }] } },
    { providerData: { output: [{ type: 'web_search_call', action: { type: 'open_page' } }] } },
    { providerData: { output: [{ type: 'web_search_call', action: { type: 'search' } }] } },
  ]), 2);
});

test('calculates token and web search costs, and leaves incomplete usage unavailable', () => {
  const cost = agentProviderCostUsd({
    inputTokens: 1_000_000,
    cachedInputTokens: 200_000,
    cacheWriteTokens: 100_000,
    outputTokens: 100_000,
    webSearchCalls: 2,
  }, { input: 1, cached: 0.05, cacheWrite: 1.25, output: 5, webSearch: 10 });
  assert.ok(Math.abs(cost - 1.355) < 1e-9);
  assert.equal(agentProviderCostUsd({ inputTokens: 10 }, { input: 1, cached: 0.05, cacheWrite: 1.25, output: 5, webSearch: 10 }), null);
});
