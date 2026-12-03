# Decisions — Client Chat Ui

⚠️ Load only when following a link from [[decisions/index]] for a specific entry, or scanning for a lesson in this topic — not routinely.

---

## 03/12/2026 — Small fixed-screen chat fix merges before the redesign

**Decision:** In pulse--client, fix/chat-fixed-screen goes in before feat/ai-elements-chat. The redesign is adapted to it afterwards, after its new package is scanned. This sets the order only and does not approve a merge.

**Why over alternatives:** Both branches solve the jumping chat input in different ways. The small fix was checked on desktop; the redesign only in Chromium with a mocked API, and @shadcn/react has not been through dep-scanner.

**Rejected:** Going straight to the redesign; merging neither until both are checked on a phone.

**Source:** Bar, 2026-12-03, chat-validate session

## 03/12/2026 — Close chat: merge and ship all chat work to production

**Decision:** All pending chat work in pulse--chat, pulse--server and pulse--client is merged, pushed and deployed to production, server before client. The new client package is scanned before its merge, and ship-ok on the server PR is added only by Bar.

**Why over alternatives:** Bar wants the chat topic closed completely.

**Rejected:** Stopping at development; merging locally only.

**Source:** Bar, 2026-12-03, chat-validate session
