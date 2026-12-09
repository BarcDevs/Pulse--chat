# Decisions — Dev Workflow

⚠️ Load only when following a link from [[decisions/index]] for a specific entry, or scanning for a lesson in this topic — not routinely.

---

## 24/11/2026 — Every session import comes with git init

**Decision:** Each session import should come with a git init, and this rule goes into the CloudMD file in the resources directory so later sessions follow it.

**Source:** user, auto-recorded: "Add to the resources directory uh, CloudMD that every session import should come with the git init too."

## 09/12/2026 — Claude may add ship-ok in interactive sessions after green checks

**Decision:** The ship-ok label exists to let the owner review changes that routines push on their own. When Bar works with Claude interactively on the change, Claude may add ship-ok to the PR, but only after the other checks (Integration, Typecheck/Lint/Unit) have finished green. Never for a routine-authored PR.

**Why over alternatives:** Bar, 09/12/2026: ship-ok is meant for routines pushing fixes alone; in an interactive session Bar already sees the change, so it is not a separate review. Not green means not ship-ok.

**Source:** Bar, interactive session, 2026-12-09
