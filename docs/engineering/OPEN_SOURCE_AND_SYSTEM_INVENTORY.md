# SÁCH TRỜI — Open-source & system inventory

- **Reviewed:** 2026-12-03
- **Snapshot:** 56 records — 39 external tools/repos and 17 internal components
- **Canonical structured data:** [`OPEN_SOURCE_AND_SYSTEM_INVENTORY.v1.json`](./OPEN_SOURCE_AND_SYSTEM_INVENTORY.v1.json)
- **Existing interactive registry:** [Repository Registry](../../03_KNOWLEDGE_GRAPH/repository-registry.html)
- **Tool evaluation:** [Tool Evaluation](../../03_KNOWLEDGE_GRAPH/tool-evaluation.html)

## Purpose

This document establishes a traceable inventory for future SÁCH TRỜI maintenance and coding agents. It records what is researched, tested, piloted, active, held, disabled, or retired, while separating evidence from assumptions.

## Governance rules

1. **Zero-cost constraint:** do not assume paid APIs, subscriptions, hosted inference, cloud credits, or payment cards. “Free/open source” software may still require paid model inference, hosting, storage, compute, or exceed free-tier quotas.
2. **Evidence before status changes:** CI and benchmarks prove only the test scope recorded; they do not prove production readiness, real-device acceptance, clinical correctness, or installation on the user's laptop.
3. **No guessed versions:** null/unknown versions must be checked against the exact upstream repository and commit before installation or upgrade.
4. **Research is not integration:** `tested`, `pilot`, and `candidate` are not production runtime approvals.
5. **Protect learner data:** no agent may write Topic State or Event Log directly, fabricate learning events, reset history, or deploy the Worker based solely on this inventory.
6. **Preserve Core Registry distinction:** a tool may be benchmarked in the Repository Registry while remaining unapproved/unintegrated in the stricter Core Registry.

## Status meanings

| Status | Meaning |
|---|---|
| `runtime` | Recorded as referenced/used in app or infrastructure; not proof that every feature is accepted |
| `pilot` | Isolated pilot; not production runtime |
| `tested` | CI/benchmark evidence exists; integration is not implied |
| `hold` | Adoption paused pending failed/incomplete gate |
| `eval` | Assessed but not selected/approved |
| `candidate` | Researched/proposed; adoption gates remain |
| `internal` | Internal component; inspect evidence and limits before assuming active operation |
| `retired` | Retired from current workflow, retained for traceability |
| `disabled` | Intentionally disabled; remains off until separately approved |

## Inventory fields

The JSON record for every item contains: identity, type, category, status, upstream/source URL, role, recorded result/benchmark, limitations, declared license, cost notes, platform, current decision, evidence/PR references, known links, version-verification state, installation-verification state, and integration interpretation.

## Scope and known caveats

- This snapshot covers the **56 records already present** in the repository's current Repository Registry. It is not a complete scan of all repositories accessible to the GitHub account.
- Ambiguous upstream placeholders (including SenOCR-Vi, OpenTutor, GitNexus search placeholder, and OpenSpace) are explicitly not treated as confirmed upstream identities.
- The separate Core Registry currently records REA Agents, Graphify, and GitNexus. Graphify/GitNexus have benchmark evidence in the Repository Registry but remain candidates in the Core Registry; this is a governance distinction, not an automatic contradiction.
- Notion, Dropbox, GitHub, and Cloudflare are proprietary services/platforms with plan and quota limits. Their use must be checked against the strict zero-cost requirement before expanding workloads.
- The Dropbox source-revision registration workflow had a failed run recorded on 2026-12-03. It remains unresolved until a fresh run confirms a fix.

## Update procedure

1. Inspect upstream repository, exact commit/release, license, dependency tree, Windows compatibility, resource requirements, and any external service/API requirement.
2. Reproduce benchmark/tests on the supported platform and record the exact command, environment, result, and CI run/PR.
3. Update the JSON record and this document in a reviewable PR.
4. Keep installation, integration, approval, and runtime status separate.
5. Never merge, deploy, enable a disabled workflow, or alter learner data as a side effect of an inventory update.

## Sources

- [Repository Registry source](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/blob/main/03_KNOWLEDGE_GRAPH/repository-registry.html)
- [Tool Evaluation source](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/blob/main/03_KNOWLEDGE_GRAPH/tool-evaluation.html)
- [Core Registry source](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/blob/main/05_OPEN_SOURCE_LAB/core-registry/cores.json)

## Repository coverage beyond the 56 Registry records

A GitHub repository search scoped to `user:t7kpmjbbnp-byte` returned two public repositories on 2026-12-03:

| Repository | Role | Assessment |
|---|---|---|
| [my-personal-learning-system](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system) | Main SÁCH TRỜI project | Contains the app, sync/data architecture, governance, and the 56 records catalogued above |
| [agent_skills](https://github.com/t7kpmjbbnp-byte/agent_skills) | Separate agent-skill collection | Contains `socratic-tutor/SKILL.md`; preserve as a reference asset, not proof of runtime integration |

### `agent_skills` / Socratic Tutor findings

The checked `master` branch README says skills are installed by copying the skill directory into a compatible agent's skill folder, or by pasting the skill into a plain chatbot prompt. This is a manual integration path; it does not prove SÁCH TRỜI currently loads the skill automatically.

The checked `socratic-tutor/SKILL.md` is broadly aligned with the current internal Socratic method, but the project has unresolved product-contract gaps:

- Both the external skill and current `00_SYSTEM/SOCRATIC_TUTOR.md` describe skill levels 0–5 (six values). The user's approved product requirement describes five light/mastery levels. The mapping is unresolved.
- The current internal learning/Socratic contracts do not explicitly encode the user's requested multiple-choice-by-default rule for medical learning.
- The current contracts do not explicitly encode unrestricted learner choice of branch without a forced topic order.
- The user's forgetting rule (brightness reduction and more than three forgets triggering re-study) and permanent achievement/history protection are not fully specified in the checked Socratic Tutor file.

**Decision:** preserve `agent_skills` as a reference/template. It is not proof of runtime integration. Do not overwrite internal contracts or silently resolve the mismatch in this inventory PR. Reconcile the level model and encode the missing approved product rules through a separate reviewed change.

A root `LICENSE` file was not found in the checked `agent_skills` branch. Do not assume redistribution/adaptation rights; verify provenance and applicable terms before copying or publishing modified content.

### Coverage limitations

The owner-scoped repository search returned two public repositories. The connected `list_repositories` endpoint returned only `my-personal-learning-system`, while repository search also found `agent_skills`. This discrepancy is recorded rather than treating one listing endpoint as exhaustive. The search does not prove there are no private, inaccessible, archived, or differently owned repositories.
