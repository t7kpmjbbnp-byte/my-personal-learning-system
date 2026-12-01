# SÁCH TRỜI — Hybrid Spec-Driven Development

**Status:** repository-level integration scaffold. CLI initialization and local agent installation remain pending a Windows-machine session.

## Upstream projects

- [OpenSpec](https://github.com/Fission-AI/OpenSpec) — MIT. Baseline reviewed: v2.2.0.
- [GitHub Spec Kit](https://github.com/github/spec-kit) — MIT. Baseline reviewed: v1.4.5.

Do not vendor either upstream repository or copy their implementation code into SÁCH TRỜI. Use their supported CLI/skills and this repository's version-controlled configuration. Re-check upstream releases before installing or upgrading.

## Why combine them?

OpenSpec provides a lightweight, change-oriented record: current capability specs, one folder per proposed change, delta requirements, implementation tasks, and an archive. Spec Kit contributes stronger requirement-quality gates: constitution, clarification, checklist, consistency analysis, and convergence against implementation.

SÁCH TRỜI uses **OpenSpec as the single change ledger** and a project schema that incorporates selected Spec Kit quality gates. This avoids two competing feature directories, duplicated task lists, and conflicting sources of truth.

## Authority and canonical storage

1. `AGENTS.md`, `00_SYSTEM/AI_ASSISTANT_CONTRACT.md`, `SYSTEM_RECOVERY.md`, and relevant domain contracts remain authoritative.
2. `.specify/memory/constitution.md` is the Spec Kit-compatible engineering constitution. It summarizes, but does not override, the authoritative contracts.
3. `openspec/specs/` is the current, accepted capability specification.
4. `openspec/changes/<change>/` is the only active change record: proposal, clarifications, delta specs, design, checklist, analysis, and tasks.
5. `openspec/changes/archive/` preserves completed change history. Never delete learning records or source archives as part of engineering cleanup.

Do not create a second active feature specification/task tree under `.specify/specs/`. Do not independently run a Spec Kit workflow that creates parallel tasks for the same change. Use the OpenSpec schema below as the unified workflow.

## Unified lifecycle

```text
Explore
  → Proposal
  → Clarify
  → Delta Specs + Design
  → Requirements Checklist
  → Consistency/Safety Analysis
  → Tasks
  → Implement
  → Verify / Converge
  → Archive
```

| Stage | Primary source | Gate |
|---|---|---|
| Project principles | Spec Kit constitution format + existing SÁCH TRỜI contracts | Contract precedence checked |
| Explore/propose | OpenSpec | User outcome and scope agreed |
| Clarify | Spec Kit clarification practice, stored in OpenSpec change | No blocking ambiguity |
| Specify | OpenSpec delta specs | Observable Given/When/Then scenarios |
| Plan | OpenSpec design | Data, security, mobile, migration and rollback considered |
| Checklist | Spec Kit quality checklist, stored in OpenSpec change | Requirement quality reviewed |
| Analyze | Spec Kit consistency analysis, stored in OpenSpec change | No blocking conflict/gap |
| Tasks | OpenSpec | Dependency-ordered, verifiable tasks |
| Implement | OpenSpec apply | Authorization boundaries respected |
| Verify | OpenSpec verify + Spec Kit convergence principles | Code and tests satisfy accepted requirements |
| Archive | OpenSpec | Only after checks pass; preserve PR/evidence |

## Change-size policy

- **Small, isolated bug:** use a short proposal, focused acceptance criteria, targeted tests, and a verification note. Do not force a large planning ceremony.
- **Normal feature or subsystem change:** use the full hybrid lifecycle.
- **Cross-system/data-model change:** require explicit data-flow and migration review, backup/rollback plan, contract tests, and user approval before production mutation.
- **Research or tool evaluation:** use an evidence-backed assessment first; do not install a dependency just because it is popular.

## SÁCH TRỜI-specific safeguards

- Preserve Topic State, Event Log, mastery levels, source provenance, and historical achievements.
- Never fabricate learning activity, OCR verification, medical facts, citations, or completion status.
- Keep new learning subjects as separate star systems unless explicitly requested or strongly justified.
- Do not deploy Cloudflare Worker, change secrets/authentication, or write production learning data without explicit approval for that exact action.
- Keep GitHub Pages publication scope and public-data privacy in view.
- Prefer free tools and existing dependencies; explain costs before adding services.
- Report implementation, CI, deployment, and device acceptance separately.

## Local installation plan (Windows)

Do this later on the laptop, after reviewing this PR:

1. Install OpenSpec v2.2.0 using its official Windows standalone installer. Confirm the installer source and release checksum before execution.
2. From the repository root, run `openspec init --scope project`, select the coding-agent integration actually used, and preserve the committed `openspec/config.yaml` and custom schema. Review all generated files before committing.
3. Validate the project schema with `openspec schema validate sach-troi-hybrid`, then run `openspec validate --all --strict`.
4. Install Spec Kit v1.4.5 using the official `uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.4.5` instructions only if its native agent integration is needed. The constitution is already prepared at `.specify/memory/constitution.md`.
5. Do not initialize a parallel Spec Kit feature/task tree for the same change. Use its native commands only for independent idea assessment or when a deliberate migration to a separate workflow is approved.
6. Open a small trial change, verify all generated artifacts, and only then adopt the workflow for larger SÁCH TRỜI work.

Installation commands are instructions, not actions performed by this PR. No CLI, agent skill, API, paid service, or production runtime is installed or changed by this scaffold.
