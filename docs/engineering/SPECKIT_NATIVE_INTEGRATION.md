# SÁCH TRỜI — Native GitHub Spec Kit integration

**Target CLI:** GitHub Spec Kit v1.4.6 (pinned release, 2026-12-01).
**Agent integration:** Codex skills under `.agents/skills/`.
**Script target:** PowerShell, for the user's Windows laptop.
**Status:** native scaffold is generated and validated in isolated GitHub Actions; the PR workflow selectively commits the generated Codex skills and PowerShell tooling to this feature branch after validation.

## Why this is a separate completion step

The repository already has:
- a Spec Kit-compatible engineering constitution at `.specify/memory/constitution.md`;
- an OpenSpec `sach-troi-hybrid` schema;
- a hybrid workflow guide and strict OpenSpec validation.

That is not equivalent to a native Spec Kit installation. Native Spec Kit also supplies its CLI, managed templates/scripts, agent skills, integration metadata, and commands for specify, clarify, plan, checklist, tasks, analyze, implement, and converge.

## Single source of truth

SÁCH TRỜI deliberately retains **OpenSpec as the only canonical change ledger**. Spec Kit is the native agent command/tooling layer and quality workflow, not a second feature database.

For every SÁCH TRỜI change:
1. Create one change folder under `openspec/changes/<change-id>/`.
2. Keep the authoritative proposal, clarifications, delta requirements, design, checklist, consistency analysis, and tasks in that folder.
3. Do not maintain a second copy of the same feature under a separate top-level `specs/` tree.
4. Use Spec Kit skills to improve requirement discovery, clarify ambiguity, produce/review a plan, quality-check requirements, inspect consistency, implement approved tasks, and converge against the code.
5. Transfer accepted outputs back into the matching OpenSpec artifacts before implementation or archive. The OpenSpec strict validator remains the gate for the canonical change record.
6. Never allow an agent to mark tasks complete without executing the associated test and recording evidence.

## Native command map

| Spec Kit skill | SÁCH TRỜI canonical artifact / action |
|---|---|
| `$speckit-constitution` | Review/update `.specify/memory/constitution.md`; authoritative contracts still take precedence |
| `$speckit-specify` | `proposal.md` + delta files under `specs/` |
| `$speckit-clarify` | `clarification.md` |
| `$speckit-plan` | `design.md` |
| `$speckit-checklist` | `checklist.md` |
| `$speckit-tasks` | `tasks.md` |
| `$speckit-analyze` | Read-only `analysis.md` |
| `$speckit-implement` | Execute approved OpenSpec tasks in dependency order |
| `$speckit-converge` | Compare code/tests to OpenSpec artifacts; append only evidence-backed remaining tasks |

The upstream skills are agent instructions, not standalone terminal commands. Invoke them from Codex chat after the Codex integration has been installed in the repository.

## Installation and verification

The workflow `.github/workflows/speckit-native-validation.yml`:
- installs the pinned upstream release v1.4.6 with uv;
- initializes an isolated fixture using the Codex integration and PowerShell scripts;
- verifies all nine core skills exist;
- verifies the existing project constitution survives initialization unchanged;
- checks integration status; and
- uploads the generated native scaffold as a review artifact.

The workflow writes only the reviewed generated scaffold to this PR's dedicated feature branch; it never writes to `main`. It does not install tools on the user's laptop, alter application code, modify learner data, or deploy the Cloudflare Worker.

For each change, set the Spec Kit feature directory to the existing OpenSpec change folder before invoking the native skills. This keeps the Spec Kit draft artifacts inside the same change folder instead of creating a parallel top-level `specs/` tree. For example, in PowerShell:

```powershell
$env:SPECIFY_FEATURE_DIRECTORY = "openspec/changes/<change-id>"
```

Use `$speckit-specify`, `$speckit-clarify`, `$speckit-plan`, `$speckit-checklist`, `$speckit-tasks`, `$speckit-analyze`, `$speckit-implement`, and `$speckit-converge` in Codex chat. Before OpenSpec validation, reconcile the resulting Spec Kit draft files into the canonical OpenSpec names and delta-spec structure; do not maintain duplicate task ledgers. `tasks.md` remains the single task list.

On the Windows laptop, after the reviewed native scaffold has been committed:
```powershell
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.4.6
specify version
specify check
specify integration status
```

If the CLI is already installed, check its version before reinstalling. Do not run `specify init --here --force` against the production checkout until its diff has been reviewed; the repository constitution and custom OpenSpec configuration must be preserved.

## Generated scaffold manifest

The native v1.4.6 CLI generated and CI verified the following project files:
- Nine Codex skills: constitution, specify, clarify, plan, checklist, tasks, analyze, implement, and converge.
- Five managed templates: constitution, spec, plan, tasks, and checklist.
- Seven PowerShell helper scripts for the Windows development environment.
- Codex integration metadata and Spec Kit-managed ignore rules.

The generation job also verified `specify integration status` reports `OK`, with zero modified/missing managed files, and that the existing SÁCH TRỜI constitution is byte-for-byte preserved. Initial CI evidence: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46793188629 .

## Acceptance criteria

- [ ] Native Spec Kit v1.4.6 CLI installs and reports its version in CI.
- [ ] Native Codex integration generates all nine core skills.
- [ ] PowerShell templates/scripts are generated for Windows.
- [ ] Existing SÁCH TRỜI constitution is preserved byte-for-byte.
- [ ] Generated native scaffold is committed to the feature branch after CI validation.
- [ ] The OpenSpec strict validator still passes.
- [ ] No duplicate canonical feature/task tree is introduced.
- [ ] Windows laptop installation and Codex skill discovery are verified separately when the laptop is available.

## Safety boundaries

No Worker deployment, production learning-data write, secrets/authentication change, or application runtime dependency is part of this integration. Native Spec Kit is a development-time toolchain.
