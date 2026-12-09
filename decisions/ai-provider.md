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

## 02/12/2026 - Chat service gets a fallback model, with a note to the user

**Decision:** The chat service must have a fallback model, the same one as the Node server's production fallback: `gemini-3.1-flash-lite`, using the regular Google key (`GOOGLE_AI_API_KEY`), never the free key. When the primary `gpt-6.1-sol` fails and the fallback answers, the user sees a note under that reply saying the main model failed and a weaker model is answering.

**Why:** Chat ran `gpt-6.1-sol` only, with no fallback and a 60 s timeout, so an OpenAI outage meant no chat at all. The owner called it a serious hole.

**Rejected:** staying single-provider; silently switching models without telling the user.

**How to apply:** The Python chat session plans and builds it (failure mid-stream, a shorter primary timeout, the `fallback_used` flag on the message and stream events); the client shows the note; the Node server forwards the flag. The model audit for chat (run 02-03/12/2026, now including `gpt-6.2-sol`) may change which model is primary or fallback.

**Source:** Bar, 2026-12-02, Pulse client session (auto-recorded, moved here from the client repo).

---

## 02/12/2026 — Chat fallback deployed before the client shows the note

**Decision:** The chat fallback model was deployed before Node forwards fallback_used and before the client shows the note; both follow later. Until then a fallback reply appears without a note.

**Why over alternatives:** The client already replaces streamed text with message.complete.text, so a fallback reply displays correctly; only the note is missing.

**Rejected:** Waiting for Node and client before deploying the chat service.

**Source:** Bar, 2026-12-02, chat-validate session

## 03/12/2026 — Hebrew gender is detected from the user's first name

**Decision:** The chat prompt receives the user's first name and uses the feminine for a common female name. When gender cannot be detected it keeps using the masculine.

**Why over alternatives:** Bar: "כולל זיהוי מין היוזר לפי השם אם אפשר. אם המין לא מזוהה נמשיך להשתמש בזכר".

**Source:** Bar, AskUserQuestion answer, 2026-12-03


## 03/12/2026 — Chat model gets the profile; deploy waits for privacy wording

**Decision:** pulse--chat accepts the profile without identifiers (first name, age, recovery type, health interests, activity preferences, location, bio) and puts it in the system prompt. It is deployed only after the privacy wording is approved.

**Why over alternatives:** The profile, health details included, goes to the LLM provider.

**Rejected:** Deploying without waiting for the wording; sending only the first name.

**Source:** Bar, AskUserQuestion answer, 2026-12-03

## 03/12/2026 — User memory starts with a plan for approval

**Decision:** The chat memory feature (the model stores and uses memories about the user, management screen later) gets a plan covering what is stored, deletion with the account and with delete-all, and consent, before any code.

**Source:** Bar, AskUserQuestion answer, 2026-12-03

## 03/12/2026 — Chat memory needs explicit user consent

**Decision:** Chat memory is off until the user explicitly approves it; this needs a toggle in the client and a field on the server.

**Why over alternatives:** Memories hold health information and the first version has no screen to view or delete a single memory.

**Rejected:** A notice in the privacy wording only; deciding later.

**Source:** Bar, AskUserQuestion answer, 2026-12-03

## 03/12/2026 — Hebrew gender fix shipped to production on its own

**Decision:** The slash-form fix with first-name gender detection was deployed alone (PR 10, Deploy run 47143948327), without the profile or the language switch.

**Source:** Bar, AskUserQuestion answer, 2026-12-03

## 09/12/2026 — Chat default model gpt-6.2-sol until the chat audit

**Decision:** The default OPENAI_MODEL of the chat service is gpt-6.2-sol, the same as the check-in AI after its 09/12/2026 audit. It stays until the separate chat audit decides.

**Why over alternatives:** Check-in audit showed a quality tie with gpt-6.1-sol at about half the cost; Bar asked to move chat too and audit it separately. No OPENAI_MODEL secret exists in AWS, so the code default is what runs.

**Source:** Bar, interactive session, 2026-12-09
