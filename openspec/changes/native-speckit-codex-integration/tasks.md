# Implementation tasks: native-speckit-codex-integration

- [x] T001 Inspect the existing constitution, OpenSpec schema, hybrid workflow, and native Spec Kit release.
- [x] T002 Add a CI workflow pinned to Spec Kit v1.4.6 and generate Codex skills in an isolated fixture.
- [x] T003 Verify all nine core skills, templates, PowerShell scripts, and integration status.
- [x] T004 Verify the existing constitution is preserved byte-for-byte.
- [x] T005 Commit the generated native scaffold only to the dedicated feature branch.
- [x] T006 Document the native skill inventory, Windows setup, and OpenSpec single-ledger mapping.
- [x] T007 Run final OpenSpec schema and strict validation after all change artifacts are committed (CI run #46793385572 passed).
- [ ] T008 Verify local Spec Kit CLI and Codex skill discovery on the user's Windows laptop when available.

## Verification evidence
- Native Spec Kit v1.4.6 installation and init: passed in GitHub Actions.
- Nine core Codex skills: generated and verified.
- PowerShell helper scripts and templates: generated and verified.
- specify integration status: OK; zero modified managed files, zero missing managed files, zero invalid manifest paths, zero unchecked manifests.
- Constitution hash: unchanged.
- Generated scaffold was committed to the dedicated PR branch by the scoped CI job.
- Local Windows installation and Codex discovery: not yet verified; user's laptop is not currently available.
