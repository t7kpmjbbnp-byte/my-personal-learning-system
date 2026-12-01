# Implementation tasks: workflow-smoke-check

Tasks are dependency-ordered. Keep them small and reviewable.

- [x] T001 Inspect the existing schema, templates, and validation workflow.
- [x] T002 Create a complete documentation-only smoke-test change record on a temporary branch.
- [ ] T003 Run the pinned OpenSpec schema and strict validation commands in GitHub Actions.
- [ ] T004 Review changed files and CI results for scope isolation.
- [ ] T005 Close the draft PR after recording results; do not merge test artifacts.

## Verification matrix
| Acceptance criterion | Test / check | Expected evidence |
|---|---|---|
| Required artifacts recognized | OpenSpec strict validation | Successful exit code |
| Schema valid | openspec schema validate sach-troi-hybrid | Successful exit code |
| No production data changed | PR changed-file list | Only openspec/changes/workflow-smoke-check/** |
