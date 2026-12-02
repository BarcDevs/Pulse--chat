# Decisions - AI Provider

Load only when following a link from [[decisions/index]] or when the task touches the chat model.

---

## 24/11/2026 - Chat uses the check-in model; local dev uses Google free; audit again later

**Decision:** The chat service runs the same model as the check-in AI: OpenAI `gpt-6.1-sol` in production (`LLM_PROVIDER=openai`). Local development uses the Google free tier (`gemini-3.1-flash-lite` with `GOOGLE_FREE_API_KEY`); the free key is never used in production. A task is added to rerun the AI model audit for the chat provider once the chat service is done and working.

**Why:** The check-in model won the 10/10/2026 audit (`pulse--server/decisions/ai-and-rag.md`) and reusing it avoids a second vendor setup. The free Google key keeps local dev at no cost and off production's paid quota, the same rule as the server's `ProviderFactory`. The audit had no chat scenario, so the choice needs checking against chat itself.

**Rejected:** a new model chosen without an audit; the Anthropic provider (out of the server chain since 10/10/2026).

**How to apply:** `TODO.md` holds the audit task. Do not change the production model before that audit.

**Source:** Bar, 2026-11-24, Pulse chat session.

---

## 02/12/2026 — Chat fallback deployed before the client shows the note

**Decision:** The chat fallback model was deployed before Node forwards fallback_used and before the client shows the note; both follow later. Until then a fallback reply appears without a note.

**Why over alternatives:** The client already replaces streamed text with message.complete.text, so a fallback reply displays correctly; only the note is missing.

**Rejected:** Waiting for Node and client before deploying the chat service.

**Source:** Bar, 2026-12-02, chat-validate session
