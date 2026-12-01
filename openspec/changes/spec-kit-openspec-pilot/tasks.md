# Implementation tasks: spec-kit-openspec-pilot

- [x] T001 Inspect the existing Spec Kit constitution, OpenSpec schema/config, hybrid workflow guide, and validation workflow.
- [x] T002 Create one representative change folder using the existing hybrid artifact lifecycle.
- [ ] T003 Run OpenSpec schema validation and strict validation in GitHub Actions; record exact result.
- [ ] T004 Review the final diff to confirm documentation-only scope and no duplicate Spec Kit task tree.
- [ ] T005 Report what this pilot proves and what remains untested (native Spec Kit CLI, Windows installation, agent integration).

## Verification matrix
| Acceptance criterion | Test / check | Expected evidence |
|---|---|---|
| One folder contains all required artifacts | OpenSpec strict validation | All required artifacts recognized |
| Delta requirements are observable | Manual spec review | Given/When/Then scenarios present |
| Quality and consistency gates are present | Manual checklist/analysis review | No blocking findings; decision recorded |
| Hybrid workflow validation passes | GitHub Actions SDD workflow | Successful schema and strict validation |
| No parallel feature/task tree | Repository tree + diff review | No new .specify feature/task directory |
| No application or learner data changes | PR changed-files review | Only new OpenSpec documentation files |
