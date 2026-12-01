# Implementation tasks: spec-kit-openspec-pilot

- [x] T001 Inspect the existing Spec Kit constitution, OpenSpec schema/config, hybrid workflow guide, and validation workflow.
- [x] T002 Create one representative change folder using the existing hybrid artifact lifecycle.
- [x] T003 Run OpenSpec schema validation and strict validation in GitHub Actions; record exact result.
- [x] T004 Review the final diff to confirm documentation-only scope and no duplicate Spec Kit task tree.
- [x] T005 Report what this pilot proves and what remains untested (native Spec Kit CLI, Windows installation, agent integration).

## Verification evidence
- OpenSpec CLI: pinned v2.2.0 in GitHub Actions.
- Schema validation: passed, schema sach-troi-hybrid is valid.
- Strict validation: passed, 2 changes passed, 0 failed. Run #46692591412: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46692591412
- Spec Kit-compatible constitution and hybrid workflow guide: both present and non-empty.
- Open Source Lab validation: passed, run #46692591459.
- Diff review: documentation-only additions under 05_OPEN_SOURCE_LAB and openspec/changes/spec-kit-openspec-pilot; no app code, learner records, source files, secrets, Notion data, Worker config, or deployment changes.
- Limitation: this validates the OpenSpec hybrid workflow and Spec Kit-inspired quality artifacts. It does not install or execute the native Spec Kit CLI, verify a coding-agent extension, or test local Windows integration.

## Verification matrix
| Acceptance criterion | Test / check | Result |
|---|---|---|
| One folder contains all required artifacts | OpenSpec strict validation | Passed |
| Delta requirements are observable | Manual spec review | Passed; ADDED Requirements with Given/When/Then |
| Quality and consistency gates are present | Checklist/analysis review | Passed; READY FOR TASKS |
| Hybrid workflow validation passes | GitHub Actions SDD workflow | Passed |
| No parallel feature/task tree | Repository tree + diff review | Passed |
| No application or learner data changes | PR changed-files review | Passed |
