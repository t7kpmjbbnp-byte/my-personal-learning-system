# Backstage fit assessment for SÁCH TRỜI

**Assessment date:** 2026-12-02  
**Status:** desk assessment; no Backstage instance installed or deployed.  
**Decision:** do not adopt as the operational control plane yet. Keep GitHub + Open Source Lab + OpenSpec as the source of truth; run a small isolated Backstage pilot only if the catalog becomes difficult to maintain.

## 1. What Backstage can manage well

Backstage is an extensible developer portal, not a replacement for GitHub or CI.

| Need | Backstage capability | Does not replace |
|---|---|---|
| Repository/tool catalog | Software Catalog entities, ownership, metadata, relations, lifecycle and tags | Git hosting, branches, PR review |
| Service/component map | Entity relations and dependency graph | Runtime observability without integrations |
| Documentation discovery | TechDocs and catalog links | Notion learning/knowledge records |
| Project scaffolding | Software Templates / Scaffolder actions | Reviewed engineering decisions |
| Extensibility | Plugins and APIs | Secure authorization for every custom action by default |
| Search | Search plugins/providers | Code intelligence like Graphify/GitNexus |

## 2. Fit against SÁCH TRỜI needs

The project needs to track candidate repository, pinned version/commit, license, maintenance, security, Windows/iPhone compatibility, resource cost, benchmark evidence, adoption decision, rollback, PR, CI, blockers and next action. It also needs one source of truth and a useful ChatGPT/iPhone workflow.

Backstage could provide a polished catalog UI and ownership/dependency navigation. It would still need custom integrations for GitHub PR/Actions, license/SBOM evidence, Open Source Lab benchmark artifacts and OpenSpec status. Installing it does not automatically make it a project manager.

## 3. Operational cost and risks

- Requires a separately operated Node.js service, database, authentication/authorization configuration, upgrades, backups and monitoring.
- Plugin compatibility and maintenance become additional engineering work.
- A portal that is not synchronized becomes a second stale source of truth.
- Self-hosting does not make hosting, database operations, upgrades or support free.
- It does not provide ChatGPT write access by itself; that requires a separately secured integration.
- Never expose unrestricted scaffolder actions, arbitrary shell execution, secrets, learner data, Notion writes or Worker deployment.

## 4. Current lightweight control plane

1. **GitHub:** code, PR review, branch history and issues.
2. **GitHub Actions:** reproducible validation and evidence artifacts.
3. **05_OPEN_SOURCE_LAB:** candidate register, license/security/benchmark/adoption status.
4. **OpenSpec + Spec Kit quality gates:** one change plan and acceptance checklist.
5. **Mobile operations dashboard:** read-only operational view; no invented telemetry.
6. **Connected GitHub workflow in ChatGPT:** natural-language inspection and scoped repo operations where supported.

This is closer to the current small-project workflow and has lower operational overhead than a Backstage deployment.

## 5. Safe Backstage pilot — only if triggered

Do not install it in the SÁCH TRỜI runtime. If the catalog grows enough, run a separate synthetic pilot with:
- 5–8 synthetic entities for GitHub repo, OCR engine, code-intelligence tool, orchestration framework and test suite.
- Static YAML catalog import; no secrets or private source metadata.
- One read-only GitHub integration for repository metadata and CI links.
- TechDocs for the Open Source Lab handbook.
- No Scaffolder write actions in the first pilot.
- No production database, Cloudflare Worker, Notion or learner-data connection.

Measure setup time, resource use, upgrade complexity, catalog freshness, permission boundaries, mobile usability and time saved answering “Which tools are approved, why, and what is blocked?”

## 6. Adoption gates

Adopt only if the pilot proves:
1. Every entity links to exact repo/version/license and current PR/CI evidence.
2. Catalog freshness is automatic and failures visible.
3. It does not duplicate Open Source Lab/OpenSpec as another editable source of truth.
4. Read-only access is secure; writes are disabled by default.
5. It works on iPhone and needs little manual maintenance.
6. Operational cost is lower than the time saved.

Otherwise retain GitHub/Open Source Lab/OpenSpec and improve the existing dashboard.

## 7. Verdict

**Backstage: evaluate-only / not installed.**  
**GitHub + Open Source Lab + OpenSpec: retain as active management system.**

The highest-value next step is to make the existing candidate register and PR/CI evidence authoritative and machine-readable, then expose a read-only mobile view. Do not add Backstage merely because it has a large plugin ecosystem.
