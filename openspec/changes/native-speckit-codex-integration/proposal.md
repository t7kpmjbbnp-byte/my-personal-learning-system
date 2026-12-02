# Proposal: native-speckit-codex-integration

## Problem
SÁCH TRỜI has a Spec Kit-compatible constitution and a hybrid OpenSpec schema, but it lacks the native Spec Kit CLI-managed templates, scripts, and Codex skills. The previous pilot therefore proved selected Spec Kit-inspired quality practices, not a complete native integration.

## Desired outcome
Install and validate the pinned native GitHub Spec Kit v1.4.6 Codex integration and Windows PowerShell helper scripts while retaining OpenSpec as the only canonical change/task ledger.

## Acceptance criteria
- Native Spec Kit v1.4.6 CLI installs and reports its version in CI.
- Native Codex integration generates all nine core skills: constitution, specify, clarify, plan, checklist, tasks, analyze, implement, and converge.
- PowerShell helper scripts and Spec Kit templates are generated.
- The existing SÁCH TRỜI constitution is preserved byte-for-byte.
- The native scaffold is committed only to the feature branch after CI validation.
- No parallel top-level specs/ feature tree is introduced for the same SÁCH TRỜI change.
- No application code, learner records, source files, secrets, Notion records, Worker configuration, or production service is changed.

## Scope
### In scope
- Pinned native Spec Kit CLI installation in GitHub Actions.
- Isolated generation and validation of the Codex skills integration.
- Commit of generated skills/templates/PowerShell scripts to this PR branch.
- Documentation mapping Spec Kit commands to the existing OpenSpec change ledger.

### Out of scope
- Installing the CLI on the user's physical Windows laptop (not currently available).
- Deploying the Worker or changing application runtime.
- Replacing OpenSpec or creating a second canonical task ledger.
- Adding paid services, API usage, or runtime dependencies.

## Impact
- Affected areas: .agents/skills/, .specify/, CI workflow, engineering documentation, and this OpenSpec change folder.
- Protected data: Topic State, Event Log, mastery/brightness, learning history, source provenance, Notion records, and Cloudflare sync remain untouched.
- External services: GitHub Actions uses read-only validation until the narrowly scoped branch-only scaffold commit step.
- Compatibility: Windows PowerShell scripts are generated; actual laptop/Codex discovery remains a separate device acceptance test.

## Risks and rollback
- Native Spec Kit commands default to a separate specs/ directory. SÁCH TRỜI must set SPECIFY_FEATURE_DIRECTORY to the existing OpenSpec change folder and reconcile artifacts into the canonical OpenSpec names.
- The CI workflow is restricted to one same-repository feature branch and must never push to main.
- Rollback: revert the native scaffold and workflow commits on this feature branch; no runtime or learner-data migration exists.
