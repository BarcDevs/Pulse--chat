# Git Rules

Adapted for Python from the Pulse server rules.

## Before Committing
1. `ruff format --check .`
2. `ruff check .`
3. `mypy .`
4. `pytest`
5. Env vars via the config module only - never direct `os.environ` access
6. No commented-out code

## Commit Rules
- **NEVER run `git reset --hard`, ever, in any session or situation** (Bar, 2026-12-01; hard deny in settings, D-2026-12-05). It discards commits with no way back. To tidy a diverged branch, back it up first and use a new branch from the target plus `cherry-pick`, or a rebase. If it seems unavoidable, hand Bar the command to run himself.
- **ALWAYS ask before committing** - never auto-commit
- **Exception - records (user decision 2026-09-21):** a commit that ONLY records a correction or decision (`corrections/`, `decisions/` and their `index.md` rows) is made in the same turn as the correction, as a `docs` commit, without asking and without waiting for a "commit" instruction. Every session, not just this one. It does not extend to any other change.
- Don't run /commit skill on small fixes, formatting or docs changing
- Always ask before invoking /commit
- Never jump ahead to commit without being asked
- Commit messages: imperative, present tense, describe what was **implemented** not just what changed
- Generate messages with /caveman-commit skill
- **Never claim commit succeeded without running actual `git commit`** - /caveman-commit is drafting only
- When committing after review fixes: include original work scope, not just the fix
- Use branches for features/fixes
- **Every separate piece of work gets its own branch.** At the start of any new piece of work, check `git branch --show-current`; if it is not a branch for that work, create one (`rfc/<topic>`, `feat/<topic>`, `fix/<topic>` etc.) before the first commit, without waiting to be asked. Never pile unrelated work onto whatever branch happens to be checked out.
- Conventional commits: `feat`, `fix`, `docs`, `style`, `rfc`, `test`, `chore`. Breaking changes: `feat!:`
- Think on what the current commit job is before deciding if it either `feat`, `rfc`, `fix`, etc and REPORT BACK your reasoning - Don't just mechanically label as `feat` for everything.
- *IMPORTANT:* refactor job - always name `rfc` instead of `refactor`!
- If you're not sure, read `"C:\Users\66bar\OneDrive\documents\Programming\conventional-commits-cheatsheet.md"` for more info
- **Always push tags** - whenever pushing a branch, also push tags (`git push origin --tags`). The version-bump hook tags every bumped commit locally; unpushed tags leave the remote's versions stale.
- Atomic commits - one change or fix per commit
- Claude's plans must never be committed
- Use /commit skill only when user explicitly invokes it - never on plain "commit"

## Hooks
`.githooks/` holds the git hooks. Enable once per clone: `git config core.hooksPath .githooks`.
- `pre-commit`: `ruff format --check` and `ruff check` on staged Python files.
- `post-commit`: version bump in `pyproject.toml` per commit type (see the header of the script).
