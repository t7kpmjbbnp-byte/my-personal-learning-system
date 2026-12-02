# Consistency analysis: native-speckit-codex-integration

## Findings
| Severity | Finding | Evidence | Required resolution |
|---|---|---|---|
| INFO | Native Spec Kit generation is now separate from the earlier Spec Kit-inspired OpenSpec pilot | CI run #46793188629 and generated scaffold paths | Keep both records distinct; do not claim local Windows installation |
| INFO | Spec Kit skills default to a top-level specs/ tree unless an explicit feature directory is provided | Native speckit-specify skill instructions | Set SPECIFY_FEATURE_DIRECTORY to openspec/changes/<change-id> and reconcile artifacts before validation |
| INFO | Codex skills are generated and integration metadata reports OK in CI | Native Spec Kit validation workflow | Verify local Codex discovery when laptop is available |
| INFO | OpenSpec remains the canonical change/task ledger | docs/engineering/SDD_HYBRID_WORKFLOW.md | Maintain one tasks.md and no duplicate active feature tree |

## Cross-artifact consistency
- Proposal scope matches the native generation workflow and the nine-skill manifest.
- Requirements map to the isolated CI generation, constitution hash check, branch-only scaffold commit, and separate device acceptance.
- Design preserves the existing OpenSpec configuration and learner data plane.
- Tasks are ordered after native scaffold generation and validation.
- Checklist covers security, provenance, rollback, and Windows behavior.

## Repository contract conflicts
No conflict identified with the existing constitution or hybrid workflow. The native Spec Kit skill output must be directed into the existing OpenSpec change folder to avoid a second canonical feature/task ledger.

## Safety review
- Learner data impact: none.
- Source document impact: none.
- Secrets/authentication impact: none.
- Worker deployment: none.
- Application runtime: none.
- Branch mutation: generated files are committed only to the dedicated feature branch after CI checks.

## Decision
READY FOR TASKS. Local Windows/Codex acceptance remains pending.
