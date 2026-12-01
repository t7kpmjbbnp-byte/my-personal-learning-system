# Proposal: workflow-smoke-check

## Problem
The hybrid OpenSpec schema has passed its configuration validation, but its complete change-artifact lifecycle has not yet been exercised on a real pull request.

## Desired outcome
Verify that a small, isolated change containing every required artifact is accepted by the pinned OpenSpec CLI and repository CI.

## Acceptance criteria
- [ ] All required artifacts are present and recognized by the configured schema.
- [ ] `openspec schema validate sach-troi-hybrid` exits successfully.
- [ ] `openspec validate --all --strict` exits successfully on the test branch.
- [ ] No application code, learning records, Notion content, secrets, or Worker settings are changed.

## Scope
### In scope
A documentation-only workflow smoke test on a temporary branch and draft pull request.

### Out of scope
Installing tools on the user's laptop, implementing application features, merging the test artifacts, or deploying services.

## Impact
- Affected pages, modules, workflows, data contracts: OpenSpec change documentation and existing SDD validation workflow only.
- Existing user data or learning history: None.
- External services and permissions: GitHub repository and existing read-only CI permissions.
- Accessibility and iPhone/Windows behavior: No runtime UI changes.

## Risks and rollback
- Main risks: CI may expose gaps in schema conventions or artifact naming.
- Safe disable/rollback: Close the draft PR and delete the temporary branch; no production state is touched.
