# JEFF Agent Wrapper

The **JEFF Agent Wrapper** is a FastAPI gateway proxy designed to interface with a persistent Node.js agent execution sidecar. It manages cross-origin access (CORS), handles sliding-session memory, enforces rolling token caps, and parses structured data to generate downloadable PDF and Excel reports.

- **Production API Playground**: [https://jeff-agent-wrapper.onrender.com/](https://jeff-agent-wrapper.onrender.com/)

---

## Mechanism & Architecture

The application uses a **FastAPI Proxy + Node.js Sidecar** design pattern:
1. **Client Request**: The client sends a `POST /chat` request to the FastAPI app (Port 8000).
2. **FastAPI Layer**: FastAPI verifies the user's rolling 24-hour token quota and loads the conversation history from PostgreSQL using SQLAlchemy Async. It compiles the request and calls the internal Node.js sidecar (Port 3000) over local HTTP. 
3. **Node.js Sidecar**: The Express sidecar processes the user query using the `@openai/agents` SDK, first passing the prompt through `@openai/guardrails` to check for PII, NSFW, and prompt injection. If guardrails are triggered, it routes the message to the restricted Informer agent; otherwise, it queries the main Jeff agent.
4. **Streaming Response**: The sidecar streams NDJSON tokens to FastAPI, which forwards the streamed response to the client. Upon completion, the sidecar returns the final token usage statistics to update the quota ledger stored in PostgreSQL. Cached input consumes 10% of its token count, rounded up per turn; uncached input, cache writes, and output consume their full counts. Missing or invalid cache details receive no discount. Depending on the deployment platform, proxy buffering may affect how streaming is observed by the client.
---

## Model Configuration

Agent model IDs are configured through environment variables.

Render config selects GPT-6.1 Terra at medium effort for Jeff and GPT-6 Luna at low effort for scoring. Jeff’s output limit is 1,500 tokens by default and is configurable with `JEFF_MAX_OUTPUT_TOKENS`; cap hits are recorded from the provider completion state. `agent.ts` retains a legacy `gpt-3.5-turbo` fallback if either Jeff or Informer model settings are missing, so production must keep both model variables configured. Render also configures the GPT-6.1 Terra token and web-search rates used for internal per-turn cost records. These rates follow the [OpenAI API pricing page](https://developers.openai.com/api/docs/pricing) and need updating if the model or price tier changes.

--- 

## Database

- PostgreSQL
- SQLAlchemy Async
- Alembic migrations

The existing `sessions`, `messages`, and `token_usage` tables store per-mode chat history and the rolling customer quota. The startup-understanding foundation adds:

- `slot_states`: one row per user for the latest slot scores, vision stages, thinnest slot, and aggregate percentages.
- `understanding_history`: per-user, per-mode readings used to restore the latest 24 graph points.

`token_usage.tokens` stores the charged quota units; `agent_usage` preserves full provider token counts, cache details, and provider cost for internal reporting. The cached-input discount applies to new turns; existing quota entries retain their original charges. The 150,000-unit limit and rolling 24-hour window remain active, and scorer usage remains outside the customer quota.

Migrations `0002_understanding_state` and `0003_async_scorer_usage` create the scoring state, checkpoints, graph history, and internal scorer usage records. `0004_scorer_failure_count` and `0004_keep_chat_history` are parallel revisions from `0003_async_scorer_usage`; `0005_turn_usage_breakdown` continues the scorer/usage branch, and `0006_merge_heads` merges both branches. `0006_merge_heads` is the single current Alembic head.

Chat history is never deleted. Each message carries the chat id (`session_id`) it was sent under, `sessions` holds the current chat id per user and mode, and `/clear` sets `messages.archived` instead of deleting. Idle time no longer expires a chat; Jeff's prompt gets the last `JEFF_CONTEXT_MESSAGES` messages (default 20) of the current chat. Migration `0004_keep_chat_history` adds and backfills `session_id`, adds `archived`, and replaces the `ON DELETE CASCADE` foreign key with `ON DELETE RESTRICT`. The database engine uses `pool_pre_ping` and recycles connections after `DB_POOL_RECYCLE_SECONDS` (default 300), because Neon drops connections when its compute suspends. Fixed slot and stage weights and percentage calculations live in `understanding.py`.

---

## Authentication

G2 authenticates protected API calls with a signed WordPress JWT.

- `REQUIRE_AUTH=true`: protected endpoints require `Authorization: Bearer <jwt>`.
- `REQUIRE_AUTH=false`: local development preserves the legacy behavior by allowing the request's user_id to be used when no JWT is supplied.
- `WP_JWT_SECRET`: shared secret used to verify WordPress JWT signatures.

Authenticated WordPress JWTs must contain `jeff_allowed_modes` with all six paid modes. Missing, malformed, or partial mode claims are rejected with HTTP 403. Free V2 users receive the upgrade prompt and are not issued a chat token. Local development with `REQUIRE_AUTH=false` retains its user-ID fallback.

Authenticated endpoints:

- `POST /chat`
- `POST /clear`
- `GET /history/{session_id}`
- `POST /export/xlsx`
- `POST /export/pdf`
- `POST /export/campaign`
Public endpoints:

- `GET /`
- `GET /health`

Additional authenticated endpoints:

- `GET /usage` — current user’s remaining Jeff tokens and reset time.
- `GET /understanding` — aggregate scores, slot and stage details, and recent graph readings.
- `GET /quota` — compatibility endpoint for quota values.

Generate a local test token:

```bash
python scripts/generate_test_jwt.py 123
```

When `REQUIRE_AUTH=true`, quota, sessions, and messages are keyed by the authenticated WordPress user id, not by client-supplied `user_id`.

---

## Agent Capabilities

Jeff selects OpenAI hosted tools by mode:

| Mode | Tools |
| --- | --- |
| General | None |
| Investor, Customer, Campaign Builder | Web Search |
| Business Model, Financial | Web Search, Code Interpreter |

Each chat request uses a copy of Jeff with the selected tools, preserving its configured prompt, model, effort, and output cap. The legacy `runWorkflow()` path uses the tool-free General agent.

Tool availability depends on the configured model and OpenAI account permissions.

---

## Frontend Integration

`agent_chat_final.html` is a standalone design and behavior prototype. The V2 plugin served through `[jeff_pro_v2]` is included in `wordpress-plugin/jeff-pro-v2/`. See the [plugin README](wordpress-plugin/README.md) for local setup. It is deployed to WordPress separately from the Render API.

The UI maps six personas to backend modes: `orb` → `general`, `investor`, `customer`, `business` → `business_model`, `campaign` → `campaign_builder`, and `financial`. General uses Jeff’s base instructions and has an independent per-user history. The V2 frontend requests history by mode and adopts the server’s current session ID, allowing the same authenticated account to restore that mode’s active chat on another device. Logged-in free users see the Premium upgrade prompt instead of the chat UI; paid and eligible grace-period users receive access to all six modes. The wrapper enforces the signed mode allowance for chat, history, and clear requests. The first-load target is below 400 KB. Render deploys the API; WordPress plugin updates are deployed separately.

## Startup Insights

Startup understanding is shared across a user’s modes and is based only on founder statements. The GPT-6 Luna scorer runs asynchronously after every three founder messages and must not delay a Jeff reply. It carries prior scores forward, can lower scores and vision stages when evidence changes, and leaves prior readings intact on failure.

The scorer uses 11 fixed startup slots and the weighted rubric, and the vision metric uses the fixed seven-stage ladder. `slot_states` stores the latest per-user slot and stage state; `understanding_history` stores per-user, per-mode readings for graph history. Live scoring runs asynchronously after three founder messages, receives preceding Jeff questions as `jeffContext`, and skips a failed batch after three attempts. The authenticated `GET /understanding` endpoint and the V2 sidebar/graphs are implemented. `/chat` also passes the persisted thinnest slot to Jeff as follow-up guidance when scorer state exists.

---

## How to Test

### 1. Verification Commands

#### A. Health Check
```bash
curl -X GET https://jeff-agent-wrapper.onrender.com/health
```
*Expected Response:*
```json
{
  "status": "ok",
  "service": "Jeff AI Agent",
  "sidecar": "ok"
}
``` 

#### B. Conversation History (GET /history/{session_id})
```bash
curl -X GET https://jeff-agent-wrapper.onrender.com/history/<session_id> \
  -H "Authorization: Bearer <jwt>"
``` 
*Expected Response:*
```json
{
  "session_id": "...",
  "message_count": 4,
  "messages": [
    ...
  ]
}
``` 

#### C. Streaming Chat Request (POST /chat)
**Gold Input:** `"I want to launch a SaaS startup, give me a quick campaign hook."`
```bash
curl -X POST https://jeff-agent-wrapper.onrender.com/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{"message": "I want to launch a SaaS startup, give me a quick campaign hook.", "mode": "campaign_builder"}'
```
*Expected Behavior:* Response body streams markdown text chunk-by-chunk while returning `X-Tokens-Remaining` headers.

#### D. Spreadsheet Export (POST /export/xlsx)
```bash
curl -X POST https://jeff-agent-wrapper.onrender.com/export/xlsx \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{"payload": {"summary": "Q1 Financial Projection", "rows": [{"month": "Jan", "revenue": 10000, "burn": 4000}]}, "filename": "projection"}' \
  --output projection.xlsx
```

#### E. PDF Report Export (POST /export/pdf)
```bash
curl -X POST https://jeff-agent-wrapper.onrender.com/export/pdf \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{"payload": {"title": "Campaign Launch Plan", "sections": [{"header": "Audience", "text": "Tech builders."}]}, "filename": "plan"}' \
  --output plan.pdf
```

#### F. Direct GET Fallback Error Check
```bash
curl -X GET https://jeff-agent-wrapper.onrender.com/chat
```
*Expected Response:* Returns a helpful JSON body explaining the required `POST` JSON format.

--- 

#### G. Campaign Registration Export (POST /export/campaign)

```bash
curl -X POST https://jeff-agent-wrapper.onrender.com/export/campaign \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <jwt>" \
  -d '{
    "payload": {
      "short_description": "AI task planner for students.",
      "long_description": "An AI-powered productivity platform that helps students plan coursework and prepare for placements.",
      "narrative": "Students struggle to stay consistent. Our platform combines planning, coaching, and accountability into one experience.",
      "funding": {
        "min_funds": 500000,
        "funding_goal": 1000000,
        "max_funds": 2000000,
        "currency": "INR"
      },
      "tags": [
        "edtech",
        "student-productivity",
        "india"
      ]
    },
    "filename": "campaign"
  }' \
  --output campaign.json
```

#### H. Startup Insight Formula Checks

Run the focused weighted-formula tests:

```bash
.venv/bin/python -m unittest discover -s tests -p test_understanding.py -v
```

Check the applied schema revision in the configured test database:

```bash
.venv/bin/alembic current
```

Check that the migration graph has one head:

```bash
.venv/bin/alembic heads
```

Expected: `0006_merge_heads (head)`.

#### I. Authorization, scorer, and usage checks

Run the focused Python checks, including cached-input quota charging and missing/partial mode-claim rejection, and the JWT test script:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
.venv/bin/python tests/test_auth.py
```

Build the sidecar and check cache/token cost parsing:

```bash
npm run build
node tests/usage-metrics.test.js
node tests/agent-tools.test.js
```

#### J. WordPress V2 Test Page

On the hidden V2 page, verify logged-out users get the login prompt, free members get the Premium upgrade prompt without the chat UI, and paid/grace users receive a signed all-six-mode token. Verify all six modes stream and restore separate histories, including the same account on a second browser/device. After clearing a chat, verify that archived messages do not reappear. A token without the complete `jeff_allowed_modes` claim should receive HTTP 403 from protected endpoints.

---

## Project Status

### What's Done
- **Dual-Process Daemon**: Setup `start.sh` and updated `render.yaml` to ensure both FastAPI and the Express sidecar launch automatically in production.
- **NDJSON Stream Piping**: Replaced simulated streaming with native `StreamedRunResult` token piping.
- **Quotas & Memory**: Implemented a configurable rolling token window (active setting: 24 hours), `/usage`, a live development token chip, persistent per-mode session tracking backed by PostgreSQL.
- **Export Pipeline**: Server-side Excel (`openpyxl`) and PDF (`reportlab`) file generation are fully active.
- **Campaign Builder Rename**: Updated the frontend and backend modes from `pitch_deck` to `campaign_builder`.
- **Database Migrations**: Introduced Alembic for version-controlled schema management and database migrations. 
- **PostgreSQL Persistence**: Replaced in-memory session history and token usage storage with PostgreSQL using SQLAlchemy Async.
- **Persistent Per-Mode Sessions**: Session IDs are persisted per interaction mode in the frontend and synchronized with PostgreSQL, maintaining independent conversation histories for each Jeff mode.
- **JWT Authentication**: Feature-flagged WordPress JWT verification with authenticated user isolation, protected API endpoints, and local JWT generation utility for development.
- **Campaign Builder**: Added cross-mode context retrieval, uploaded input overrides, Campaign Registration JSON validation, and downloadable JSON export.
- **Frontend History Restoration**: The wrapper resolves the authenticated user’s current session by mode; V2 adopts the returned session ID so active history can restore across devices. Browser refresh, mode-specific histories, JWT retry, and the mode-specific welcome message for empty sessions remain supported.
- **Startup Understanding & Vision**: Added persistent founder-only scores and vision stages, asynchronous GPT-6 Luna scoring, shortened `jeffContext`, three-attempt batch skipping, `/understanding`, slot details, vision ladder, and persisted graph history. Jeff receives the persisted thinnest slot as follow-up context when a score exists.
- **Turn Usage Reporting**: Migration `0005_turn_usage_breakdown` adds per-turn model, session, token/cache breakdown, reasoning, web-search calls, cap-hit state, and nullable provider cost records. Jeff’s cost includes GPT-6.1 Terra token rates and web-search call charges when usage and configured rates are available. Search counts use provider billable counts when available, otherwise search actions from SDK output items, including streamed responses. Scorer usage remains in `scorer_usage`; missing Jeff usage is recorded with cost unavailable.
- **V2 Mode Authorization Support**: The wrapper requires a signed, complete all-six-mode claim for authenticated tokens and rejects missing or partial claims. The V2 plugin gates the whole chat behind paid membership and shows an upgrade prompt to free users; its source is included in `wordpress-plugin/jeff-pro-v2/` and deployed separately to WordPress.

### What's Pending & Known Limitations
- **Single-instance limits**: Multi-instance coordination is out of scope for the current one-instance Render deployment. Concurrent quota updates are not transactionally serialized.

### Known-Broken
- No known implementation failures are recorded.

### What We Tested & How
- **Health Checks**: Verified that `/health` resolves with both FastAPI and sidecar active.
- **Chat Endpoints**: Confirmed stream responses, CORS origin rules, and header returns locally and on the live Render environment.
- **Quota Enforcements**: Validated `429` status responses and header balance deductions.
- **File Exports**: Checked downloaded `.xlsx` and `.pdf` files locally to ensure columns and styles compile correctly.
- **Hosted Agent Tools**: Verified automatic hosted tool invocation (e.g., Web Search) using the configured production model.
- **Session Persistence & History Restoration**: Existing checks cover browser refresh, separate mode histories, and retrieval after logout/login. Focused tests cover resolving a mode’s server session for another device and keeping archived messages hidden after clear; run the live device-to-device check on the V2 Test page.
- **Campaign Builder**: Verified cross-mode context retrieval, uploaded input overrides, Campaign Registration JSON validation, and downloadable `.json` export through the `/export/campaign` endpoint.
- **Startup Insight Foundation**: The focused weighted-formula tests passed. Alembic applied `0002_understanding_state` to the configured test database and reported it as the current revision. A local health check with the configured sidecar returned `sidecar: ok` on port 8011 because port 8010 was occupied.
- **Scorer, JWT, and history checks**: Python unit tests cover scorer retries/context, all-six-mode authorization, missing/partial/malformed claims, and resolving the current per-mode chat from another device without resurfacing archived history. The JWT authentication script passes.
- **Build and usage checks**: The TypeScript build, usage-metric tests, PHP syntax check, V2 JavaScript syntax check, Python compilation, and Alembic single-head check passed.
