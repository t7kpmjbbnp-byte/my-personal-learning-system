# Proposal: spec-kit-openspec-pilot

## Problem
SÁCH TRỜI already contains a Spec Kit-compatible constitution and an OpenSpec custom schema that incorporates selected Spec Kit quality gates. The repository needs a small, verifiable trial to confirm these can operate as one workflow without creating duplicate specifications or task ledgers.

## Desired outcome
Demonstrate that one bounded engineering request can be represented by the SÁCH TRỜI hybrid schema, pass OpenSpec strict validation, and retain Spec Kit-style requirement quality, clarification, checklist, and consistency review in the same OpenSpec change folder.

## Acceptance criteria
- [ ] One change folder contains proposal, clarification, delta spec, design, checklist, analysis, and tasks.
- [ ] The delta spec uses observable Given/When/Then scenarios.
- [ ] The quality checklist and read-only analysis identify requirement gaps and contract conflicts.
- [ ] OpenSpec schema validation and strict validation pass in CI.
- [ ] No parallel Spec Kit feature/task tree is created for the same request.
- [ ] No application code, learning records, source files, secrets, Notion records, or Worker configuration are changed.

## Scope
### In scope
- Documentation-only pilot of the existing sach-troi-hybrid schema.
- Verify the mapping between OpenSpec artifacts and selected Spec Kit practices.
- Record what is and is not proven by this trial.

### Out of scope
- Installing Spec Kit or OpenSpec on the user's Windows laptop.
- Running real multi-agent orchestration or granting agents write access.
- Changing application behavior, dependencies, CI permissions, production data, or deployment.
- Claiming native Spec Kit CLI compatibility or full Spec Kit initialization.

## Impact
- Affected pages, modules, workflows, data contracts: one new OpenSpec change folder; existing SDD validation workflow runs on the PR.
- Existing user data or learning history: none.
- External services and permissions: GitHub Actions read-only validation only.
- Accessibility and iPhone/Windows behavior: not applicable to this documentation-only pilot.

## Risks and rollback
- Main risks: strict validation may reveal schema/artifact incompatibilities; this pilot may be mistaken for full Spec Kit installation.
- Safe disable/rollback: close/revert this documentation-only change; no runtime or data migration exists.
