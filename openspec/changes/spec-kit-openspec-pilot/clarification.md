# Clarification: spec-kit-openspec-pilot

## Blocking questions
No blocking questions; the user approved a trial of combining OpenSpec and GitHub Spec Kit.

## Decisions
- Use the existing OpenSpec custom schema as the single change ledger.
- Keep the Spec Kit-compatible constitution as project principles, not as a second source of feature tasks.
- Reuse the current SÁCH TRỜI contracts and do not install tools or modify production services during this trial.

## Assumptions
| Assumption | Evidence | Risk if wrong | How to verify |
|---|---|---|---|
| The existing custom schema is the intended hybrid workflow | openspec/config.yaml selects sach-troi-hybrid | Workflow could diverge from current CLI behavior | Run schema validation and strict validation in CI |
| The Spec Kit contribution is quality gates, not a second change ledger | Hybrid workflow guide | Duplicate tasks/specs could become inconsistent | Review repository tree for parallel active feature trees |
| The pilot should be documentation-only | User asked to trial the combination, not install or deploy | Unapproved runtime changes | Review PR diff and CI workflow permissions |
