# Design: native-speckit-codex-integration

## Current-state evidence
- .specify/memory/constitution.md already contains SÁCH TRỜI engineering principles.
- OpenSpec v2.2.0 and the sach-troi-hybrid schema remain the canonical change ledger.
- The existing hybrid workflow guide explicitly prohibits a duplicate active Spec Kit feature/task tree.
- Native Spec Kit v1.4.6 can generate Codex skills under .agents/skills/, templates under .specify/templates/, and PowerShell scripts under .specify/scripts/powershell/.

## Proposed design
1. Install Spec Kit v1.4.6 from its official GitHub release tag in GitHub Actions.
2. Create an isolated temporary fixture and copy in the accepted SÁCH TRỜI constitution.
3. Run specify init --here --force --non-interactive --ignore-agent-tools --integration codex --script ps.
4. Verify the nine core skills, template directory, PowerShell scripts, integration status, and byte-for-byte constitution preservation.
5. Copy only generated agent skills, templates, PowerShell scripts, integration metadata, and managed ignore rules to the dedicated PR branch.
6. Keep the Spec Kit feature directory pointed at the existing OpenSpec change folder for SÁCH TRỜI changes; reconcile generated drafts into OpenSpec's canonical artifact names before strict validation.

## Data flow and contracts
User-approved change → OpenSpec proposal/change folder → Spec Kit skills for discovery/clarification/planning/quality review → canonical OpenSpec artifacts → approved tasks → implementation → tests/evidence → convergence.
No learning progress or source data flows through Spec Kit.

## Security and privacy
- CI uses a temporary isolated fixture for native initialization.
- The generated scaffold commit is restricted to one named same-repository feature branch.
- The workflow must not commit credentials, .agents runtime state, local feature pointers, or secrets.
- No application runtime dependency or paid API is introduced.

## Migration and backward compatibility
No application migration. Existing constitution, OpenSpec configuration, change history, learner records, and Worker behavior remain unchanged.

## Test strategy
- Verify Spec Kit CLI version and initialization.
- Verify all nine Codex skills are non-empty.
- Verify templates and PowerShell scripts exist.
- Verify specify integration status reports OK with no missing/modified managed files.
- Compare the constitution content hash before and after initialization.
- Review the PR changed-file list for absence of application and learner-data paths.
- Run existing OpenSpec schema/strict validation separately.

## Rollback
Revert the generated Spec Kit scaffold and workflow/documentation commits from the feature branch. No runtime disablement or data restoration is required.
