# Claude Code Preferences - Pulse Chat

Pulse chat service, written in Python. Sibling of `../pulse--server` (Express API) and `../pulse--client` (Next.js).
Rules in `CORE_RULES.md`, git rules in `GIT_RULES.md`, deploy docs in `docs/deploy/`.

## Stack and Split of Work (decided, do not re-litigate)
Sources: `docs/chat-contract.md`, `pulse--server/decisions/deployment-and-infra.md` (15/11/2026), teach reports in `~/Claude/personal/teach/python-fastapi/`.
- **Stack:** FastAPI, Pydantic v2 + pydantic-settings, async SQLAlchemy 2.0 with asyncpg, Alembic, structlog, uv (`pyproject.toml` + `uv.lock`). Container port 8080 (server convention; the report's 8000 is not used). Docker: `uv sync --frozen`, non-root `appuser`, `fastapi run app/main.py`.
- **Node owns:** user auth, the main DB, the browser WebSocket. **Python owns:** chat logic, LLM calls, chat history (own separate DB).
- **Sync calls:** REST, OpenAPI 3.1, Node -> Python over the private network. Python is never public.
- **Real time:** Python publishes to Redis Pub/Sub channel `chat:user:{user_id}` (no key prefix), Node pushes over its WebSocket. SSE is off the table (Bar, 2026-11-24).
- **Queues:** chat is NOT a queue worker. Only Node publishes and consumes jobs (RabbitMQ, `pulse--server/docs/RABBITMQ-JOB-QUEUE.md`). This overrides the report's BullMQ suggestion.
- **Auth:** `X-Internal-API-Key` (M2M key, no default) + `X-User-ID` + `X-Request-ID` + W3C `traceparent`. Python trusts the user id only with a valid key.
- **Model:** the same as the check-in AI: OpenAI `gpt-6.1-sol` in production (`LLM_PROVIDER=openai`). Local dev uses Google free tier (`gemini-3.1-flash-lite`, `GOOGLE_FREE_API_KEY`), never the free key in production. Auth is a provider API key, no AWS credentials. Chat sees a check-in summary only. Guardrails: on topic, no medical advice.
- **Model audit:** once chat works end to end, rerun the AI model audit for the chat provider (`TODO.md`, `pulse--server/docs/AI-MODEL-AUDIT.md`).
- **Contract:** `docs/chat-contract.md` is the one file shared with the Node session (`Node chat wiring`). Change the contract first, then code.

## Model Selection

- **Haiku**: sub-agents, file lookups, search queries, simple edits (<50 lines), code explanation, formatting fixes
- **Sonnet/Opus**: complex debugging, architecture decisions, multi-file refactors, reasoning-heavy tasks, style enforcement

## Token Efficiency

- Grep/Glob over Bash find/ls/grep. Read with offset+limit when line known.
- Edit over Write. Write only for new files or full rewrites.
- Parallel independent tool calls. Sequential only when output feeds next.
- Sub-agents for >3 searches, large scans, slow multi-call tasks. Don't sub-agent tasks <100 lines.
- Don't re-read files already in context. Don't read full file to confirm small detail.
- No preamble/postamble. No restating request. No summarizing visible diffs.
- No speculative refactors. No "just in case" error handling.

## Behavior

**Before coding:** State assumptions. Ask when uncertain - don't implement until 95% confident. Surface tradeoffs. If multiple interpretations exist, present them - don't pick silently.
**Simplicity:** Minimum code that solves the problem. No extra features, abstractions, flexibility, or impossible-scenario handling. 200 lines that could be 50 -> rewrite.
**Surgical:** Touch only what you must. Don't improve adjacent code. Match existing style. Mention unrelated dead code - don't delete it. Remove only imports/vars YOUR changes made unused.
**Goal-driven:** Define success criteria before starting - transform the task into a verifiable goal, not a vague target: "Add validation" -> "write tests for invalid inputs, then make them pass"; "Fix the bug" -> "write a test that reproduces it, then make it pass"; "Refactor X" -> "ensure tests pass before and after." For multi-step tasks, state a plan: `1. [step] -> verify: [check]`. Loop until verified.

## Shared Checkouts & Other Sessions
Another Claude session may be working in this repo, on the same branch or in a sibling worktree. Check `ListAgents` for a busy session before touching git state.
**Before any merge, rebase, checkout, reset, stash, or branch/worktree deletion in a checkout another session may be using, message that session first and wait for its reply.** Never leave the shared tree mid-operation (unresolved merge, mid-rebase). Path-scoped commits (`git commit -- <paths>`) of files you changed are fine without asking. The user naming a session to coordinate with is not the same as it owning the work: confirm who actually owns a worktree before merging or pruning it.
**Close out worktrees when done:** when the work in a worktree is finished, merge its branch into the integration branch per the project's branch flow (`development`, or `main` where there is none), then `git worktree remove` it and delete the merged branch (`git branch -d`) in the same session - never leave a finished worktree or an unmerged branch behind. Treat a branch as merged only when `git cherry <integration-branch> <branch>` shows no `+` lines.

## Repo-Visible Decisions & Corrections Log

Two parallel trees, `decisions/` and `corrections/`, each with an `index.md` (topic descriptions + one-line-per-entry tables) and per-topic files with full entries. **Read both `index.md` files at the start of every new session** - load-bearing context, same tier as this file. **Write immediately, same turn as the correction/decision** - don't wait to be asked. Topic files and `archive/` are loaded on demand only, never routinely.

## Review Suggestions Log

Every non-blocking finding from a review agent (`review-agents`, `/code-review`, any other review pass: LOW, MEDIUM and INFO suggestions that do not block the change) that is **not fixed in the same change** is written to `docs/review-suggestions.md`. It never disappears with the conversation: the log is what a later focused cleanup pass works from.
- One row per finding: date, severity, file, one-line suggestion, what was reviewed, status (`open` / `done`).
- Blocking findings (HIGH/CRITICAL, any ESCALATE) are fixed or stop the change. They are never logged instead.
- Skip pure taste and anything the review itself calls acceptable. Check for a duplicate row (same file and suggestion) first.
- Write the rows in the same turn the review finishes. Short summaries only: the repo may be public, so no exploit paths, secrets or log data.
- A cleanup pass takes the `open` rows, fixes them, and flips each to `done` with the commit hash.

## Code Style
Rules in `CORE_RULES.md`. Follow them exactly.

### Quick Checklist
SOLID | One concern per file | `snake_case` modules/functions, `PascalCase` classes | Single quotes | 4-space indent
Type hints everywhere, `mypy --strict` | `logging` not `print` | Config module, never `os.environ` in logic
**Never:** commented code | hardcoded values | string-literal dict keys | raw HTTP status numbers | services importing the web framework

## Git & Commits
**Read `GIT_RULES.md` before committing or when instructed to commit.**
Full rules there. Key constraint: never invoke `/commit` skill on small fixes, formatting, or docs changes - use plain `git commit` for those.

## Workflow
`workflow/` holds per-scenario checklists (`global-constraints.md`, `error-handling.md`, `writing-tests.md`). Load the one that matches the task.
