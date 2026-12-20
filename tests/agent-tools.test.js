const test = require('node:test');
const assert = require('node:assert/strict');

// Keep this configuration test offline and avoid loading local secrets.
require('dotenv').config = () => ({ parsed: {} });
process.env.OPENAI_API_KEY = 'test-key-not-a-real-credential';
process.env.JEFF_AGENT_MODEL = 'test-jeff-model';
process.env.JEFF_AGENT_REASONING_EFFORT = 'medium';
process.env.JEFF_MAX_OUTPUT_TOKENS = '1500';
process.env.JEFF_SCORER_MODEL = 'test-scorer-model';
process.env.JEFF_SCORER_SYSTEM_PROMPT = 'Test scorer instructions.';
process.env.JEFF_SCORER_REASONING_EFFORT = 'low';

const { jeff, jeffForMode, informer, startupScorer } = require('../dist/agent.js');
const toolNames = (agent) => agent.tools.map((tool) => tool.name);

test('General is tool-free, specialists can search, and Business Model and Financial can execute code', () => {
  assert.deepEqual(toolNames(jeffForMode('general')), []);
  for (const mode of ['investor', 'customer', 'campaign_builder']) {
    assert.deepEqual(toolNames(jeffForMode(mode)), ['web_search']);
  }
  for (const mode of ['business_model', 'financial']) {
    assert.deepEqual(toolNames(jeffForMode(mode)), ['web_search', 'code_interpreter']);
  }
  assert.deepEqual(toolNames(informer), []);
  assert.deepEqual(toolNames(startupScorer), []);
});

test('mode agents preserve Jeff instructions, model, reasoning effort, and reply cap', () => {
  const financial = jeffForMode('financial');
  assert.equal(financial.instructions, jeff.instructions);
  assert.equal(financial.model, jeff.model);
  assert.deepEqual(financial.modelSettings, jeff.modelSettings);
  assert.equal(financial.modelSettings.reasoning.effort, 'medium');
  assert.equal(financial.modelSettings.maxTokens, 1500);
});

test('mode selection never mutates a shared agent tool list', () => {
  const financial = jeffForMode('financial');
  financial.tools.pop();
  assert.deepEqual(toolNames(jeffForMode('financial')), ['web_search', 'code_interpreter']);
  assert.deepEqual(toolNames(jeffForMode('investor')), ['web_search']);
  assert.deepEqual(toolNames(jeffForMode('general')), []);
  assert.deepEqual(toolNames(jeff), []);
});

test('unknown modes cannot fall back to unrestricted tools', () => {
  for (const mode of ['unknown', '__proto__', 'constructor']) {
    assert.throws(() => jeffForMode(mode), /Invalid Jeff mode/);
  }
});
