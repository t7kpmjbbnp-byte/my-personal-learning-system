# Design: spec-kit-openspec-pilot

## Current-state evidence
- AGENTS.md and .specify/memory/constitution.md define project and engineering principles.
- openspec/config.yaml selects the sach-troi-hybrid schema.
- openspec/schemas/sach-troi-hybrid/schema.yaml defines proposal, clarification, specs, design, checklist, analysis, and tasks.
- docs/engineering/SDD_HYBRID_WORKFLOW.md defines OpenSpec as the single change ledger and maps selected Spec Kit practices into that lifecycle.
- .github/workflows/sdd-hybrid-validation.yml installs pinned OpenSpec CLI v2.2.0 and runs schema plus strict validation.
- Repository inspection found a Spec Kit-compatible constitution but no full .specify feature/task template tree or evidence of a local Spec Kit CLI installation.

## Proposed design
Use the existing hybrid schema unchanged. This pilot adds only a representative OpenSpec change folder. The same OpenSpec artifacts carry Spec Kit-inspired clarification, checklist, and consistency-analysis content. No second task tree is generated.

## Data flow and contracts
User-approved request → proposal → clarification/assumptions → delta spec → design → checklist → read-only analysis → dependency-ordered tasks → CI validation.
All records are version-controlled documentation. No learner or source data is read or written.

## Security, privacy, and accessibility
- CI permissions remain contents: read.
- No secrets, private source PDFs, patient data, or learner progress are used.
- No new third-party dependency is introduced; the existing workflow uses the pinned OpenSpec CLI.
- No application UI is changed.

## Migration and backward compatibility
No migration. Existing project constitution, OpenSpec schema, current change folders, and application contracts remain unchanged.

## Test strategy
- Verify every artifact required by the schema exists.
- Run openspec schema validate sach-troi-hybrid.
- Run openspec validate --all --strict.
- Review the PR diff to confirm no application/runtime/data files changed.
- Treat successful validation as workflow-format evidence only, not as proof of native Spec Kit CLI interoperability.

## Rollback
Revert the pilot change folder. No runtime disablement or data restoration is required.
