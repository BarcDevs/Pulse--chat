# Chat service contract (Node <-> Python)

Status: **draft v0**, written 2026-11-24 by the Python chat session. Both the Node and the Python
sessions read this one file. Change it here first, then code. Items marked **[proposed]** are this
session's choice, not yet approved by Bar; everything else comes from a recorded decision.

## Decided (sources)

| Topic | Decision | Source |
|---|---|---|
| Scope | FastAPI service is an AI assistant first; user-to-user chat may be added later to the same service | `pulse--server/decisions/deployment-and-infra.md`, 15/11/2026 |
| Who owns what | Node: user auth, main DB, the browser WebSocket. Python: chat logic, LLM calls, chat history | same + Bar, 2026-11-24 (history in Python, separate DB) |
| Sync calls | REST/OpenAPI 3.1, Node -> Python | 15/11/2026 |
| Realtime | Python publishes to Redis Pub/Sub, Node pushes to the browser over its WebSocket | 15/11/2026 |
| Service auth | M2M key plus `X-User-ID`; Python trusts the user id only when the key is valid | 15/11/2026 |
| Queue | Chat is **not** a queue worker; only Node publishes and consumes jobs (RabbitMQ). Chat never publishes to or consumes from RabbitMQ | `pulse--server/docs/RABBITMQ-JOB-QUEUE.md` |
| Model auth | Provider API key, no AWS credentials in chat. Bedrock stays Node-only | `decisions/ai-and-rag.md`, 18/11/2026 |
| Chat context | Chat sees a check-in **summary** only, never raw check-ins | 18/11/2026 |
| Guardrails | Stay on topic, no forbidden medical advice (at least the bar of check-in AI) | 18/11/2026 |

The browser never talks to Python. Python is never public: private network only.

## Transport and auth

- Base URL (env on Node): `CHAT_SERVICE_URL`, for example `http://chat:8080` (name per the compose network).
- Port: **8080** (matches the Dockerfile and `scripts/deploy/ec2-redeploy.sh`).
- Every request except `/health` carries:
  - `X-Internal-API-Key: <shared secret>` - mandatory, constant-time compare, no default value.
  - `X-User-ID: <uuid>` - the authenticated Pulse user. Mandatory on every chat route.
  - `X-Request-ID: <uuid>` - echoed in logs and error bodies.
  - `traceparent` - W3C trace context, passed through.
- Missing or wrong key: `401`, no body detail. Missing `X-User-ID`: `400`.
- Every query is scoped to `X-User-ID`; a conversation id of another user answers `404`.

## Environment variables (Python side)

| Name | Purpose |
|---|---|
| `PORT` | listen port, default `8080` |
| `CHAT_API_VERSION` | **required**, no default: the API version segment, so every chat route lives under `/api/<version>/chat` (Bar's rule, 2026-11-24: no API version is hardcoded anywhere, only the env holds it, and only the version, not a path). Node reads the same value as `CHAT_SERVICE_API_VERSION`; chat stays off on the Node side unless both `CHAT_SERVICE_URL` and `CHAT_SERVICE_API_VERSION` are set. In production it is set in the redeploy script (`API_VERSION`, the way the server's script sets `SERVER_API_VERSION`), not in Secrets Manager or Parameter Store. The chat's API version is its own, separate from the Node server's `SERVER_API_VERSION` (the chat may be at one version while the server is at another): never derive one from the other. |
| `CHAT_INTERNAL_API_KEY` | **required**, at least 16 characters; the shared secret above (Secrets Manager `pulse/app/CHAT_INTERNAL_API_KEY` **[proposed]**, same value on Node) |
| `DATABASE_URL` | chat's own Postgres database/schema on RDS, SSL required (see `docs/deploy/ec2-rds.md`) |
| `REDIS_URL`, `REDIS_PASSWORD` | Pub/Sub publishing |
| `LLM_PROVIDER` | `openai` in production (same model as the check-in AI, `gpt-6.2-sol`); `google` for local dev (free tier, `gemini-3.1-flash-lite`); `echo` for no model at all |
| `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_REASONING_EFFORT` | production provider key, model (default `gpt-6.2-sol`) and reasoning effort (default `low`), both confirmed by the chat audit of 24/12/2026 |
| `GOOGLE_FREE_API_KEY`, `GOOGLE_API_KEY` | Google keys. Outside production the free key is preferred; production never uses it |
| `LLM_MAX_OUTPUT_TOKENS`, `LLM_TEMPERATURE`, `LLM_TIMEOUT_SECONDS` | default 1000, 0.7, 60 (output tokens and temperature are the server's AI generation values; the temperature applies to Google only; the timeout is the longest silence httpx waits for the model, and is longer than the server's 15 because the first token of `gpt-6.1-sol` timed out at 15 on 2026-12-01) |
| `LLM_FALLBACK_PROVIDER`, `LLM_FIRST_TOKEN_TIMEOUT_SECONDS` | `google` in production (fallback model `GOOGLE_FALLBACK_MODEL`, default `gemini-4-hydrogen`, with `GOOGLE_FALLBACK_THINKING_LEVEL` `low` and `LLM_FALLBACK_MAX_OUTPUT_TOKENS` 2000, and the regular `GOOGLE_API_KEY`, never the free key: the service refuses to start in production without it); empty means no fallback (the default). The first-token timeout (default 20) is how long the main model has to start answering before the reply moves to the fallback; it applies only when a fallback is configured |
| `LOG_LEVEL` | default `INFO` |

Node side: `CHAT_SERVICE_URL`, `CHAT_INTERNAL_API_KEY`.

## Endpoints **[proposed]**

Paths below are written as `/api/<version>/chat/...`; `<version>` is whatever `CHAT_API_VERSION` says
(`/health` is not versioned). `docs/openapi.json` is generated with a placeholder version as an argument:
`python -m app.openapi_schema <version>`.

All JSON, UTF-8. Routes live under `/api/<version>/chat`. OpenAPI 3.1 is generated by FastAPI at `/openapi.json`
(disabled in production; Node generates its client from the committed copy `docs/openapi.json`
once the first endpoints exist).

### `GET /health` (no auth)
`200 {"status":"ok"}`. Checks the DB. Used by the deploy script and the container healthcheck.

### `POST /api/<version>/chat/messages`
Send a user message. Returns immediately; the answer streams over Redis Pub/Sub.

Request:
```json
{
  "conversation_id": "uuid | null",
  "content": "string",
  "context": {
    "checkin_summary": "string | null",
    "locale": "he | en",
    "location": "string | null",
    "country": "string | null",
    "profile": {
      "first_name": "string | null",
      "age": "integer | null",
      "recovery_type": "string | null",
      "health_interests": ["string"],
      "activity_preferences": ["string"],
      "bio": "string | null",
      "location": "string | null"
    }
  }
}
```
- `conversation_id: null` starts a new conversation.
- `context.checkin_summary` is built by Node (Python never reads the main DB).
- `context.profile` (optional object or `null`, every key optional or `null`). Never sent: email, last name, username, image, date of birth, care provider. Long values are cut, not rejected: text 200 characters, `bio` 1000, lists 20 items; `age` outside 0 to 150 is `422`. The whole profile goes to the LLM provider inside the system prompt, health details included, so Node does not send it before the privacy wording is approved (Bar, 2026-12-03). `first_name` also chooses the Hebrew grammatical gender.
- **Crisis resources and country (final 2026-11-24, relayed from Bar by the Node session).** Node sends the raw profile location as `context.location` (free text exactly as the user wrote it, `null` or empty when none, at most 200 characters, else `422`). Node maps nothing. Python decides the country:
  1. `context.country` (optional two-letter ISO 3166-1 alpha-2 code, any case, `422` if malformed) is an override; when present it wins and no model call is made. Node does not send it today.
  2. `location` null or empty: `IL` (Pulse is an Israeli product).
  3. Otherwise the model resolves the country from the text (for example "Tel Aviv" is `IL`, "Chicago, IL" is `US`, "Paris" is `FR`). The answer is accepted only as a two-letter code, cached per location text, and any failure or "cannot tell" counts as unknown.
  4. A resolved country with an entry in the vetted table (`app/constants/crisis_resources.py`, now `IL` and `US`) gets that entry. Anything else (no entry, unknown, failure) gets the GLOBAL set: a helpline directory plus the local emergency number, never "no numbers".
  The model resolving the country only yields a code; it never sees or writes numbers except from the vetted table, so a wrong or hostile `location` text cannot add a number. Privacy: the location text goes to the LLM provider as part of the request (the country resolution call), and the chat prompt itself receives only the resolved country's resources.
- `content` length cap lives in one constant in Python and is returned in the `422` error.

Response `202`:
```json
{ "conversation_id": "uuid", "message_id": "uuid", "status": "accepted" }
```

### Conversation language and `POST /api/<version>/chat/conversations/{conversation_id}/continue`
- A conversation stores the `locale` of its first message. Every reply uses it, whatever `context.locale` says later. Existing conversations are `he`. The conversation object returns `locale`.
- `continue` takes `{ "locale": "he | en" }` and returns `201` with a new conversation in that locale. Its title is the old title translated into it (at most 60 characters; the old title is kept if translating fails). Its first message is an assistant message with `is_summary: true` (every message has the key, default `false`): a summary of the last 20 completed messages, at most 1500 characters.
- Errors: `404` not the user's conversation, `502` the model gave no usable summary (nothing is created; each provider gets 20 seconds), `429` it shares the message rate limit.
`message_id` is the id of the **user** message. The assistant reply gets its own id in the events.

### `GET /api/<version>/chat/model`
Internal key only, no `X-User-ID`. The model the service runs now, for the Node server's model endpoint.
`200 { "primary": { "provider": "openai|google|echo", "model" }, "fallback": { "provider", "model" } | null }`

### `GET /api/<version>/chat/conversations?cursor=&limit=`
`200 { "items": [{ "id", "title", "updated_at" }], "next_cursor": "string | null" }`

### `GET /api/<version>/chat/conversations/{conversation_id}/messages?cursor=&limit=`
`200 { "items": [{ "id", "role": "user|assistant", "content", "status", "created_at", "suggestions", "fallback_used" }], "next_cursor": "string | null" }`
`status`: `complete | streaming | failed | blocked`. A `streaming` reply older than 3 minutes (its process died mid-reply: deploy, crash, OOM) is marked `failed` by a sweep that runs every minute. No `message.failed` event is published for it, so a client that polls the messages endpoint sees the status change.
`suggestions`: optional list of up to 3 short quick-reply strings in the reply language; only on assistant messages that are `complete`, otherwise `null`.
`fallback_used`: boolean, always present, `false` unless the main model failed and the fallback model wrote this reply (see "Fallback model" below). The client shows a note under such a reply.

### `PATCH /api/<version>/chat/conversations/{conversation_id}`
Body `{"title": string}` (trimmed, 1 to 60 characters, else `422`). `200` with the conversation (`id`, `title`, `updated_at`); `updated_at` does not change. `404` for a conversation that is not the user's.

### `DELETE /api/<version>/chat/conversations/{conversation_id}`
`204`. Hard-deletes the conversation and its messages (the user's right to delete).

### Added 2026-11-24 (final)

- **`Idempotency-Key` header on `POST /messages`** (optional, at most 64 characters, else `422`). Same user and same key within 24 hours: the first response is returned again (`202`, same `conversation_id` and `message_id`) and no second message or reply is created. Keys are per user. Send the same key on a retry of the same message; send a new key for a new message.
- **`DELETE /conversations`** (no id): deletes every conversation, message and idempotency key of `X-User-ID`; `204`, also when there was nothing to delete. Node calls it when the user's account is deleted.
- **Rate limit on `POST /messages`:** per user, fixed window, shared through Redis (`RATE_LIMIT_MESSAGES` and `RATE_LIMIT_WINDOW_SECONDS`, defaults 20 per 60 seconds; these numbers are the chat session's choice, not the owner's). Over the limit: `429` with a `Retry-After` header in seconds. If Redis is down the request is let through. Reads are not limited.
- **`traceparent`:** a valid W3C `traceparent` header is read, its trace id is added to every log line of the request, and the header is echoed in the response. It is not forwarded to the LLM vendors.
- **Jobs after chat (summary, RAG ingest, topic pickup):** Node reads a conversation with `GET /conversations/{id}/messages` (paged, oldest first); no extra endpoint is needed.
- **`docs/openapi.json`** is committed and a test fails when it is stale.

## Realtime events (Redis Pub/Sub) **[proposed]**

- Channel: `chat:user:{user_id}` (one per user). Node subscribes while the user has a WebSocket.
- Payload, JSON:
```json
{
  "type": "message.delta | message.complete | message.failed | message.blocked",
  "conversation_id": "uuid",
  "message_id": "uuid",
  "request_id": "uuid",
  "seq": 0,
  "data": { "text": "..." }
}
```
- `message.delta`: `data.text` is a chunk; `seq` increases by 1 per chunk so Node can order/dedupe.
- `message.complete`: `data.text` is the full reply. This is also what is stored. `data.suggestions` is optional: up to 3 short quick-reply strings in the reply language (at most 60 characters each), present only when there are some. They come from a second, short model call made after the reply, so `message.complete` arrives a little later (at most 8 seconds more; if the call fails or times out the event is sent without `suggestions`). Every suggestion goes through the same reply guardrail as the text; one that fails it is dropped. They are stored with the message and returned by the messages endpoint.
- `message.complete` also carries `data.fallback_used` (boolean, always present). When it is `true` the fallback model wrote the reply, and `data.text` is the whole reply from the fallback: if `message.delta` chunks of the main model were already sent before it failed, the client **replaces** the text it showed with `data.text`. The flag is only on `message.complete` and the messages endpoint, not on deltas.
- `message.failed`: `data.code` is an error code below.
- `message.blocked`: guardrails refused the reply; `data.reason` is `off_topic | medical_advice`, `data.text` is the safe replacement text to show.
- **No key prefix.** The Python Redis client adds none: the channel name is exactly `chat:user:{user_id}`. Node uses a separate subscriber connection without `keyPrefix`, so both sides use the same literal channel name.
- Pub/Sub is at-most-once. A client that missed events reads the final state with the messages endpoint.

## Fallback model

Decided by Bar, 2026-12-02. When `LLM_FALLBACK_PROVIDER` is set, a reply the main model cannot finish is written by the fallback model (`gemini-4-hydrogen` since the audit of 24/12/2026) and flagged `fallback_used: true`.

- **What counts as a failure of the main model:** an HTTP error (including 429 and 5xx), a connection error, a timeout, an empty reply, a reply cut off at the token limit, or no first token within `LLM_FIRST_TOKEN_TIMEOUT_SECONDS` (default 20).
- **Not a failure:** a guardrail block. A blocked reply stays `message.blocked` and is never retried on the fallback.
- **Failure before any text was sent:** the fallback answers, nothing else changes.
- **Failure after some `message.delta` chunks were sent:** the reply restarts on the fallback from the beginning; `seq` keeps increasing, and the final `message.complete.text` is the fallback's whole reply (the client replaces what it showed).
- If the fallback fails too, the reply ends as `message.failed` with `llm_error`, as without a fallback.
- The quick-reply `suggestions` call uses the model that wrote the reply.
- **What Node forwards:** `fallback_used` from the messages endpoint and from `message.complete.data`, so the client can show a note under the reply that the main model failed and a weaker one answered.

## Guardrail counts

Every user message and every finished model reply is checked, and each result is one `guardrail_checked` log line and one row in `guardrail_checks`: day, `check_type` (`user_text` or `reply`), `outcome` (`passed` or `failed`), `rule` (our phrase or pattern that matched), `fallback_used` and `suspicion`. Rows are anonymous: no user, conversation, text or time of day, so they stay when a user deletes their chats.

`GET /api/<version>/chat/guardrail-stats?days=` (internal key, no user id; `days` 1 to 365, default 7) returns the totals and the matched rules. Node exposes it to the monitoring routines only.

`failed` means a keyword rule matched. A refusal that names what it refuses ("I can't give a diagnosis", "אי אפשר לדעת אם בטוח לקחת") is not a match; a claim or an instruction always is. `rule` shows which rule to fix. Suggestions and summaries are not counted.

A bad reply that no rule catches counts as `passed`. To point at those, a passed reply gets a `suspicion` score from 0 to 3, by rules only (no model call, no text stored): one point each for a medical term in the reply, a medication or dose in the reply, and a user message about either. `passed_reply_suspicion` counts replies per score. High means worth a look, not wrong; a bad reply without any known word still scores 0.

## Errors

Shape, for every non-2xx:
```json
{ "error": { "code": "string", "message": "string", "request_id": "uuid" } }
```
| HTTP | `code` | When |
|---|---|---|
| 400 | `missing_user` | no `X-User-ID` |
| 401 | `unauthorized` | bad or missing key |
| 404 | `not_found` | unknown conversation, or not this user's |
| 422 | `validation_error` | body/query invalid (details in `message`) |
| 429 | `rate_limited` | per-user limit (value set later); `Retry-After` header |
| 503 | `unavailable` | DB or Redis down |
| 500 | `internal` | anything else |

## Node-side behavior (agreed 2026-11-24)

- `X-User-ID` is set by Node only, from the authenticated cookie session; the browser never sends it.
- Node exposes its own `/api/chat/*` routes (cookie auth, CSRF, rate limit) and maps Python errors: `401` and `400` become `502` for the browser (a config bug, not the user's fault); `404`, `422`, `429` pass through; `503` stays `503`.
- Node keeps a copy of Python's OpenAPI at `pulse--server/docs/openapi.json` for its types; until it exists Node hand-writes zod schemas from this file.

## Storage

Python owns chat history in its own database (separate from the Pulse main DB; one connection
pool of 5, per the budget in `pulse--server/docs/DEPLOYMENT.md`). Node must not read or write it.
Tables, migrations (Alembic) and retention are specified in the Python repo.

## Implementation status (2026-11-24)

Verified in Docker against real Postgres 16 and Redis 7: migration, health, send, history, and events on `chat:user:{user_id}`. mypy strict, ruff and 38 tests pass.

- **Reply source:** real streaming providers, the same model as the check-in AI. Production: OpenAI `gpt-6.2-sol`. Local dev: Google free tier `gemini-3.1-flash-lite`. Unit-tested against mocked HTTP; one live call to the Google free model was made on 2026-11-24 (migrate, send, four `message.delta` events and one `message.complete` on real Postgres and Redis). OpenAI has not been called live. `LLM_PROVIDER=echo` keeps the old echo reply.
- **Model audit:** the chat model must be audited again once chat works end to end (see `TODO.md`).
- **Guardrails** (`message.blocked`): keyword based only.
  - The user's text is checked before the model is called; the reply is checked on every chunk and streaming stops at the first violation.
  - The phrase lists mirror the server's check-in AI lists (English) plus a few Hebrew and English medical-request phrases.
  - `off_topic` is defined but never produced yet; it needs a model-based check.
  - On `message.blocked` after some `message.delta` events, the client must replace the text it already showed with `data.text`.
- **Not built:** rate limiting (`429`), `context.checkin_summary` use, prompt caching.

## Open questions

1. ~~Streaming path~~ Closed 2026-11-24: Bar chose Redis Pub/Sub plus Node WebSocket. SSE is off the table.
2. **Auth key vs signed JWT.** Bar's decision says "M2M key", and the report offers RS256 JWT + JWKS as the stronger option. Starting with the key.
3. **Same box.** The service shares the app box (decision 15/11); compose service name, internal IP on `pulse_internal` and the ECR repo `pulse-chat-app` still have to be created on the server side.
4. **Rate limit values, message length cap, conversation title rule.**
5. **Post-chat jobs** (chat summary, RAG ingest, topic pickup): Node runs them. Python needs a read endpoint for a conversation summary source; add when that milestone starts.
