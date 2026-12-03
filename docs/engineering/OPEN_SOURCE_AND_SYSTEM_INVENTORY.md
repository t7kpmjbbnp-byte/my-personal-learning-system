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
