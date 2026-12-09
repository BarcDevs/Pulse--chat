# Corrections - index

**Why this file exists:** a correction written inline where it happened turns a working file into
patches on patches, and a file that explains what's wrong pollutes context exactly when it needs
to be clean.

**The rule:** the source-of-truth files (code, docs, whatever this project's "current state"
lives in) contain only what's currently true, no correction history. What was wrong goes here,
dated, with the lesson.

**Load on demand.** This is a log of past mistakes, grouped by topic so a session only opens
the one file it actually needs, not every dated entry ever written.

## Dev Workflow - [[corrections/dev-workflow]]
How to run, check and hand over work during development sessions.

| Date | Entry |
|---|---|
| 24/11/2026 | A Windows block means stop that step and hand Bar the exact commands, never work around it |
| 24/11/2026 | Importing from .sources must include git init |
| 09/12/2026 | Remove every leftover when a model or provider leaves prod |

## Aws Resources — [[corrections/aws-resources]]
Auto-recorded corrections.

| Date | Entry |
|---|---|
| 24/11/2026 | Do not put non-secret config in AWS Secrets Manager |
| 24/11/2026 | Chat API version is set in the Docker build, not Parameter Store |

## Session Coordination — [[corrections/session-coordination]]
Auto-recorded corrections.

| Date | Entry |
|---|---|
| 02/12/2026 | Client chat tasks go to the session building the chat |

## Hebrew Copy — [[corrections/hebrew-copy]]
Auto-recorded corrections.

| Date | Entry |
|---|---|
| 03/12/2026 | Chat replies never use slash gender forms in Hebrew |
