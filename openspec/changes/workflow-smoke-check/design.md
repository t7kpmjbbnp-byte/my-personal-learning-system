# Design: workflow-smoke-check

## Current-state evidence
- Inspected openspec/config.yaml and openspec/schemas/sach-troi-hybrid/schema.yaml.
- Inspected .github/workflows/sdd-hybrid-validation.yml.
- The workflow installs @fission-ai/openspec@2.2.0 and runs schema validation plus strict validation.
- Local Windows CLI installation remains unverified and is outside this smoke test.

## Proposed design
Create a complete, documentation-only change directory on a temporary branch. Open a draft PR so the repository's existing CI executes the real pinned CLI.

## Data flow and contracts
GitHub PR path filter -> GitHub Actions checkout -> pinned OpenSpec CLI -> custom schema validation -> strict validation of all change artifacts. No runtime or learning data is read or written.

## Security, privacy, and accessibility
No secrets, credentials, personal data, or public application pages are involved. CI retains contents:read permissions.

## Migration and backward compatibility
No migration or schema change is required.

## Test strategy
- Validate custom schema using the existing CI command.
- Validate all change artifacts in strict mode.
- Inspect changed-file list to confirm documentation-only scope.

## Rollback
Close the draft PR and delete the temporary branch. No production data or services require rollback.
