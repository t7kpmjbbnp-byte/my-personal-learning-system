---
name: sach-troi-maintainer
description: Safely inspect, improve, test, and document the SÁCH TRỜI application and repository without corrupting learning records or deploying production services without approval.
---

# SÁCH TRỜI Maintainer Skill

## Before changing anything
1. Read root `AGENTS.md`, `00_SYSTEM/AI_ASSISTANT_CONTRACT.md`, and `SYSTEM_RECOVERY.md`.
2. Inspect the current default branch, relevant files, recent commits/PRs, workflows, and tests.
3. Identify whether the request is read-only, a code change, a data write, or a production deployment.
4. Check for existing implementations before adding dependencies or duplicating features.

## Implementation
- Prefer the smallest free solution using existing GitHub, Notion, Dropbox, and Cloudflare resources.
- Do not add paid APIs, telemetry, or dependencies without explicit approval.
- Keep secrets server-side. Do not expose tokens or temporary signed download URLs.
- Preserve original sources and learning history. Never create synthetic learner progress.
- Use a feature branch, focused commits, and a pull request. Do not push directly to main.
- Add/update tests for changed behavior. Keep deployment manual where the project requires it.

## Verification and reporting
- Run the narrowest relevant tests, then broader checks if practical.
- Verify changed files and resulting commit/PR state from GitHub.
- Distinguish source merged, CI passed, deployed, and tested on the user's device.
- State blockers and remaining manual checks explicitly.
- Do not claim a task is complete based only on a successful API call that created a branch or file.
