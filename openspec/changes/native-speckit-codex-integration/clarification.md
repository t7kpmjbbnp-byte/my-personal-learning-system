# Clarification: native-speckit-codex-integration

## Blocking questions
No blocking questions. The user explicitly requested completing the Spec Kit integration; the existing repository decision to retain OpenSpec as the single change ledger remains binding.

## Decisions
- Pin GitHub Spec Kit v1.4.6, the stable release available on 2026-12-02.
- Use the native Codex integration because the target local development environment is the user's Windows laptop and Codex supports project-local skills.
- Generate PowerShell scripts for Windows.
- Preserve the current constitution; do not replace it with the upstream default.
- Keep OpenSpec as the canonical feature/change/task ledger. Spec Kit skills are the agent-facing workflow and quality layer.
- Use an isolated CI fixture for generation, then copy only the reviewed generated files into the feature branch.
- Do not merge the PR or deploy production services as part of this change.

## Assumptions
| Assumption | Evidence | Risk if wrong | Verification |
|---|---|---|---|
| Codex is the intended local coding-agent integration | SÁCH TRỜI's planned ChatGPT/Codex engineering workflow | Skills may not be discovered by another agent | Verify on the user's Windows laptop when available |
| PowerShell is the intended script type | User develops on Windows | Scripts may need a different shell | Inspect generated path and run later on Windows |
| OpenSpec remains the canonical change ledger | Existing hybrid workflow guide and user-approved architecture | Duplicate feature/task trees | Check PR changed paths and repository tree |
| Native CLI can generate the scaffold in CI | Official Spec Kit release and CI setup | Upstream CLI incompatibility | Run pinned v1.4.6 init and integration status |
