# Capability: native-speckit-integration

## Purpose
Provide native Spec Kit agent skills, managed templates, and Windows helper scripts for SÁCH TRỜI engineering while retaining one canonical OpenSpec change record.

## ADDED Requirements

### Requirement: Native Spec Kit tooling is reproducible
The repository SHALL pin a released Spec Kit CLI version and validate its native Codex integration in an isolated CI environment.

#### Scenario: Native scaffold is generated
- GIVEN the repository contains the SÁCH TRỜI engineering constitution
- WHEN CI installs the pinned Spec Kit CLI and initializes the Codex integration
- THEN all nine core Spec Kit skills, templates, and PowerShell helper scripts are generated
- AND the CLI reports the pinned version and integration status is OK

### Requirement: Existing project principles are preserved
The native Spec Kit initialization SHALL preserve the existing SÁCH TRỜI constitution byte-for-byte.

#### Scenario: Existing constitution is present
- GIVEN .specify/memory/constitution.md contains the accepted SÁCH TRỜI engineering principles
- WHEN native Spec Kit initialization runs
- THEN the resulting constitution has the same content hash as the original
- AND no authoritative project contract is replaced

### Requirement: OpenSpec remains the only canonical change ledger
The native Spec Kit workflow SHALL NOT create a parallel top-level feature/task tree for the same SÁCH TRỜI change.

#### Scenario: A SÁCH TRỜI feature is specified
- GIVEN an active change folder exists under openspec/changes/<change-id>/
- WHEN a contributor invokes Spec Kit skills for that change
- THEN the feature directory is explicitly set to that existing OpenSpec change folder
- AND accepted requirements, design, checklist, analysis, and tasks are reconciled into the canonical OpenSpec artifacts
- AND only one authoritative task list is maintained

### Requirement: Native scaffold commits are branch-scoped
The CI workflow SHALL commit generated native scaffold files only to the dedicated same-repository feature branch after validation.

#### Scenario: Native scaffold validation passes
- GIVEN the native Spec Kit generation and integration checks pass
- WHEN CI copies generated files into the repository checkout
- THEN it may push the generated scaffold only to the designated feature branch
- AND it SHALL NOT push to main, alter production data, or deploy the Worker

### Requirement: Device acceptance is reported separately
CI validation SHALL NOT be represented as proof of local Windows installation or Codex skill discovery.

#### Scenario: CI succeeds without the user's laptop
- GIVEN native Spec Kit generation passes on GitHub Actions
- WHEN the completion report is prepared
- THEN CLI/skill generation and CI status are reported as verified
- AND physical Windows installation and local Codex discovery remain explicitly unverified
