# Decisions — index

Architecture/technical decisions made during sessions in this repo, grouped by topic so a session
only opens the file it actually needs — not every dated entry ever written. **This index is the
session-start read**; topic files below are loaded on demand only.

<!-- One section per topic. Add a new topic heading + table the first time a decision needs one. -->

## AI Provider — [[decisions/ai-provider]]
Which model the chat service runs, and how it is audited.

| Date | Entry |
|---|---|
| 24/11/2026 | Chat uses the check-in model (gpt-6.1-sol in production, Google free in local dev); rerun the model audit once chat works |
| 02/12/2026 | Chat service gets a fallback model (gemini-3.1-flash-lite, regular Google key) with a note to the user when it answers |
| 02/12/2026 | Chat fallback deployed before the client shows the note |
| 03/12/2026 | Hebrew gender is detected from the user's first name |

| 03/12/2026 | Chat model gets the profile; deploy waits for privacy wording |
| 03/12/2026 | User memory starts with a plan for approval |
| 03/12/2026 | Chat memory needs explicit user consent |
| 03/12/2026 | Hebrew gender fix shipped to production on its own |
| 09/12/2026 | Chat default model gpt-6.2-sol until the chat audit |

## Chat Country — [[decisions/chat-country]]
Which country's hotline numbers the chat quotes, and who decides it.

| Date | Entry |
|---|---|
| 24/11/2026 | Chat service resolves the country from raw `context.location`; none = IL; unknown = GLOBAL set; hotline table needs owner confirmation |

## Dev Workflow — [[decisions/dev-workflow]]
Auto-recorded decisions.

| Date | Entry |
|---|---|
| 24/11/2026 | Every session import comes with git init |
| 09/12/2026 | Claude may add ship-ok in interactive sessions after green checks |

## Client Chat Ui — [[decisions/client-chat-ui]]
Auto-recorded decisions.

| Date | Entry |
|---|---|
| 03/12/2026 | Small fixed-screen chat fix merges before the redesign |
| 03/12/2026 | Close chat: merge and ship all chat work to production |
