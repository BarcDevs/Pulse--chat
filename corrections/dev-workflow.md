# Corrections - Dev Workflow

Load only when following a link from [[corrections/index]] for a specific entry, or scanning for a lesson in this topic, not routinely.

---

## 24/11/2026 - A Windows block means stop and hand Bar the command

**What happened:** Windows Smart App Control blocked unsigned compiled `.pyd` files (SQLAlchemy extensions, then mypy). Instead of stopping that step, the block was worked around: the `.pyd` files were renamed in the venv, mypy was built from source, and Docker was used in its place. No commands were handed to Bar.

**Bar's correction:** keep going with everything that is not blocked, but when Windows blocks a step, stop that step and give Bar the exact commands to run himself.

**The lesson:** a block is a signal to hand over, not a puzzle to route around. Give each command in its own PowerShell code block, say what it checks, and continue with the unblocked work.

**Source:** Bar, 2026-11-24, Pulse chat session.

---

## 24/11/2026 — Importing from .sources must include git init

**Correct fact:** Every import of project resources from .sources into a new project includes `git init -b main` in the new project, in the same step, plus hooks enabled. The rule is now written in `.sources/CLAUDE.md`.

**Lesson:** pulse--chat was imported on 2026-11-24 without a git init, so it sat inside the parent ~/Claude repo with no repo of its own and could not be committed separately. Bar pointed out it should have been part of the initial import.

**Source:** Bar, 2026-11-24, Pulse chat session

## 09/12/2026 — Remove every leftover when a model or provider leaves prod

**Correct fact:** When a provider or model is taken out of production, grep all three Pulse repos, the deploy script, docs and the pulse-deploy skill for it and remove every reference in the same change. Do not leave unused secret reads, env vars or docs behind.

**Lesson:** Anthropic left the prod chain on 10/10/2026 but ec2-redeploy.sh still fetched pulse/app/ANTHROPIC_API_KEY under set -e, so deleting the secret (which costs money) would have failed every deploy. Found only when Bar scheduled the secret for deletion.

**Source:** Bar, 2026-12-09
