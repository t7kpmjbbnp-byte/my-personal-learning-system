# SÁCH TRỜI AI Team — Decisions

Append dated decisions. Distinguish proposed, approved, and superseded decisions.

## 2026-12-04 — DEC-ST-TEAM-001 — Root-coordinated native Swarm

**Status:** proposed for review.

- Use one root coordinator and up to five concurrent specialist workers.
- The pinned JCode v1.4.0 source documentation specifies root-only spawning and one-level fan-out. Do not assume nested worker spawning.
- Roles are selected per task; avoid agents that only produce audit/review reports. Each worker owns a tangible deliverable.
- The root owns planning, integration, and acceptance.
- No automatic merge, deployment, production-data mutation, credential changes, or permission escalation.

## 2026-12-04 — DEC-ST-TEAM-002 — Controlled continual improvement

**Status:** proposed for review.

- Improve through measured execution, diagnosis, proposals, regression tests, review, and reuse.
- Durable lessons are append-only repository records, not ephemeral runner memory.
- Prompt/self-development changes require a separate reviewed proposal.
- A failed task is never rewritten as success; preserve exact failure evidence and next experiment.
