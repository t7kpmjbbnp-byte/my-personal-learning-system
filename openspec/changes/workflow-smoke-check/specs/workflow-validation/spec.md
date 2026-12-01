# Capability: workflow-validation

## Purpose
Ensure a complete SÁCH TRỜI change record can be validated before implementation begins.

## Requirements

### Requirement: Complete change artifact validation
The repository SHALL accept a change record containing proposal, clarification, specifications, design, checklist, analysis, and tasks when each artifact follows the configured schema.

#### Scenario: Valid documentation-only smoke test
- GIVEN a change directory containing every required artifact
- WHEN the pinned OpenSpec CLI validates the custom schema and all changes in strict mode
- THEN both validation commands SHALL exit successfully.

### Requirement: Production data isolation
The smoke test SHALL NOT modify application behavior, learning history, Notion records, secrets, or Cloudflare Worker configuration.

#### Scenario: Isolated validation
- GIVEN the smoke test is performed on a temporary branch
- WHEN the PR validation workflow runs
- THEN only OpenSpec documentation files SHALL be changed.

## Compatibility and preservation
No application behavior, stable IDs, learning records, source links, or external service configuration is changed.
