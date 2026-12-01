# Capability: hybrid-spec-workflow

## Purpose
Provide one traceable, reviewable engineering change workflow that combines OpenSpec change tracking with selected Spec Kit requirement-quality practices.

## Requirements

### Requirement: A single canonical change record
The repository SHALL keep proposal, clarification, delta requirements, design, checklist, analysis, and implementation tasks for one change in a single OpenSpec change folder.

#### Scenario: A new feature is proposed
- GIVEN a contributor starts a new SÁCH TRỜI engineering change
- WHEN the change is prepared for implementation
- THEN its active artifacts are stored under one openspec/changes/<change-name>/ folder
- AND a parallel Spec Kit feature/task tree for that same change is not created

### Requirement: Requirements are observable and testable
Each behavior-changing requirement SHALL define observable outcomes using Given/When/Then scenarios and identify compatibility constraints.

#### Scenario: A requirement is ready for planning
- GIVEN a proposed behavior change
- WHEN the delta specification is reviewed
- THEN it contains at least one success or failure scenario with observable expected behavior
- AND protected learning records, stable identifiers, and source provenance are addressed where relevant

### Requirement: Quality and consistency gates precede implementation
The workflow SHALL review requirement quality and cross-artifact consistency before tasks are applied.

#### Scenario: A change contains a blocking contradiction
- GIVEN proposal, specification, design, checklist, or repository contracts disagree
- WHEN the consistency analysis is performed
- THEN the analysis records the contradiction and selects NEEDS CLARIFICATION or BLOCKED
- AND implementation does not proceed until the blocking issue is resolved

### Requirement: Verification evidence is explicit
The workflow SHALL distinguish artifact validation, code tests, CI, deployment, and device acceptance.

#### Scenario: Documentation-only workflow validation passes
- GIVEN a change folder contains all required hybrid artifacts
- WHEN the pinned OpenSpec schema and strict validators run
- THEN CI reports artifact/schema validation results
- AND the result is not represented as proof of application behavior, deployment, or device acceptance

## Compatibility and preservation
This pilot changes no app behavior or learning records. Existing Topic State, Event Log, mastery/forgetting rules, source provenance, Notion records, and Cloudflare sync remain outside the pilot's write scope.
