# Clarification: workflow-smoke-check

## Blocking questions
No blocking questions; assumptions are explicit below.

## Decisions
- This is a documentation-only test and will not be merged into the production branch.
- The repository's existing hybrid schema and pinned OpenSpec CLI are the source of truth for validation.

## Assumptions
| Assumption | Evidence | Risk if wrong | How to verify |
|---|---|---|---|
| A complete change directory is sufficient to exercise the custom schema. | openspec/config.yaml and schema.yaml | CLI may require additional metadata or naming conventions. | Run the actual pinned CLI in GitHub Actions. |
| A draft PR can safely trigger the existing validation workflow. | .github/workflows/sdd-hybrid-validation.yml | Workflow may not trigger or may fail for unrelated reasons. | Inspect the PR checks and workflow logs. |
