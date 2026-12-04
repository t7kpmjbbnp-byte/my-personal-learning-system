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


## 2026-12-04 — DEC-ST-TEAM-003 — Deterministic Orchestrator with local JCode Swarm adapter

**Status:** approved by project owner.

- Keep JCode as the agent runtime; add a small typed public Swarm control API rather than replacing the runtime.
- Build a deterministic Orchestrator that owns task state, worker/session ID mapping, dependencies, wait/wake, retries, validation, authorization, and append-only events.
- AI models provide reasoning and task content; they do not own authoritative runtime state or self-certify completion.
- Zero-cost software/service constraint: local JCode, Ollama, SQLite, and free/open-source tooling only; no paid API, hosted GPU, paid database, or paid orchestration service.
- Test the control logic with a local simulator before any real JCode integration.
- No merge, deploy, production-data mutation, Notion change, or Cloudflare Worker change is implied by this approval.
