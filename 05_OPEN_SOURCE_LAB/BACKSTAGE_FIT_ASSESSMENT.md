# Backstage fit assessment for SÁCH TRỜI

**Assessment date:** 2026-12-02  
**Status:** desk assessment of management fit; no Backstage instance installed or deployed.  
**Decision:** do not adopt as the operational control plane yet. Keep GitHub + Open Source Lab + OpenSpec as the source of truth; run a small isolated Backstage pilot only if the catalog becomes difficult to maintain.

## 1. What Backstage can manage well

Backstage is an extensible developer portal, not a replacement for GitHub or CI. Its strongest relevant capabilities are:

| Management need | Backstage capability | What it does not replace |
|---|---|---|
| Repository/tool catalog | Software Catalog entities, ownership, metadata, relations, lifecycle and tags | Git hosting, branches, PR review or source-of-truth files |
| Service/component map | Entity relations and dependency graph | Runtime observability unless integrations are configured |
| Documentation discovery | TechDocs and catalog links | Notion as the learning/knowledge record store |
| Project scaffolding | Software Templates / scaffolder actions | Reviewed engineering decisions and security approval |
| Extensibility | Plugins and APIs | A secure permission model by default for every custom action |
| Search | Search plugins/providers | Full code intelligence like Graphify/GitNexus |

## 2. Fit against current SÁCH TRỜI needs

Current requirements:
- Track candidate repository, pinned version/commit, license, maintenance, security status, Windows/iPhone compatibility, resource cost, benchmark evidence, adoption decision and rollback.
- Track PR, CI result, blockers, owner and next action.
- Keep one authoritative change ledger and avoid duplicate plans.
- Work from ChatGPT/iPhone without requiring a self-hosted portal to be always online.
- Preserve manual approval for writes, learner data, Notion and Worker deployment.

Backstage could provide a polished catalog UI and ownership/dependency navigation. However, it would still need integrations/custom plugins to ingest GitHub PR/Actions state, license/SBOM evidence, Open Source Lab benchmark artifacts, and OpenSpec change status. It does not automatically become a reliable project manager merely by installing it.

## 3. Operational cost and risks

- Requires a separately operated Node.js service, database, authentication/authorization configuration, upgrades, backups and monitoring.
- Plugin compatibility and maintenance become an additional engineering responsibility.
- A portal that is not kept synchronized can become a second stale source of truth.
- Self-hosting does not make hosting, database operations, upgrades or support free.
- It does not provide the user's requested ChatGPT write path by itself; that would still require a separately secured integration.
- Do not expose unrestricted scaffolder actions, arbitrary shell execution, secrets, learner data, Notion writes or Worker deployment.

## 4. Current lightweight control plane

Use the existing components first:

1. **GitHub repository + PRs:** code, review, branch history and issues.
2. **GitHub Actions:** reproducible validation, CI and evidence artifacts.
3. **05_OPEN_SOURCE_LAB candidate register:** version/license/security/benchmark/adoption status.
4. **OpenSpec change ledger + Spec Kit quality gates:** one change plan and acceptance checklist.
5. **Mobile operations dashboard:** read-only operational view; it must not claim telemetry that is not connected.
6. **ChatGPT connected GitHub workflow:** natural-language inspection and scoped repo operations where the connected tools permit them.

This is already closer to the user's current solo/small-project workflow and has lower operational overhead than a Backstage deployment.

## 5. Safe Backstage pilot — only if triggered

Do not install it in the SÁCH TRỜI runtime. If the catalog grows enough to justify a portal, run a separate synthetic pilot with:
- 5–8 synthetic catalog entities representing GitHub repo, OCR engine, code-intelligence tool, orchestration framework, and test suite.
- Software Catalog import from static YAML; no real secrets or private source metadata.
- One read-only GitHub integration for repository metadata and CI links.
- TechDocs for the Open Source Lab handbook.
- No Scaffolder write actions in the first pilot.
- No production database, Cloudflare Worker, Notion or learner-data connection.

Measure setup time, memory/CPU, upgrade complexity, catalog freshness, permission boundaries, mobile usability, and time saved to answer: “Which tools are approved, why, and what is blocked?”

## 6. Adoption gates

Backstage is worth adopting only if the pilot demonstrates all of the following:
1. One catalog entity can be traced to its exact repo/version/license and current PR/CI evidence.
2. Catalog freshness is automatic and failures are visible.
3. It does not duplicate the Open Source Lab or OpenSpec as another editable source of truth.
4. Read-only access is secure; write actions are disabled by default.
5. It works acceptably on iPhone and does not require constant manual maintenance.
6. Its operational cost is lower than the time saved.

If these gates are not met, keep the current GitHub/Open Source Lab/OpenSpec system and improve its existing dashboard instead.

## 7. Current verdict

**Backstage: evaluate-only / not installed.**  
**GitHub + Open Source Lab + OpenSpec: retain as the active management system.**

The highest-value next improvement is to make the existing candidate register and PR/CI evidence more authoritative and machine-readable, then expose a read-only mobile view. Do not add Backstage merely because it has a large plugin ecosystem.
