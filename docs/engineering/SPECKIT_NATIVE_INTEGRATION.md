# SÁCH TRỜI — Native GitHub Spec Kit integration

**Target CLI:** GitHub Spec Kit v1.4.6 (pinned release, 2026-12-01).
**Agent integration:** Codex skills under `.agents/skills/`.
**Script target:** PowerShell, for the user's Windows laptop.
**Status:** native scaffold generation is exercised in isolated GitHub Actions; repository installation is not complete until the generated artifact is reviewed and committed.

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

The workflow does not write to `main`, install tools on the user's laptop, alter application code, modify learner data, or deploy the Cloudflare Worker.

On the Windows laptop, after the reviewed native scaffold has been committed:
```powershell
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@v1.4.6
specify version
specify check
specify integration status
```

If the CLI is already installed, check its version before reinstalling. Do not run `specify init --here --force` against the production checkout until its diff has been reviewed; the repository constitution and custom OpenSpec configuration must be preserved.

## Acceptance criteria

- [ ] Native Spec Kit v1.4.6 CLI installs and reports its version in CI.
- [ ] Native Codex integration generates all nine core skills.
- [ ] PowerShell templates/scripts are generated for Windows.
- [ ] Existing SÁCH TRỜI constitution is preserved byte-for-byte.
- [ ] Generated native scaffold is reviewed and selectively committed.
- [ ] The OpenSpec strict validator still passes.
- [ ] No duplicate canonical feature/task tree is introduced.
- [ ] Windows laptop installation and Codex skill discovery are verified separately when the laptop is available.

## Safety boundaries

No Worker deployment, production learning-data write, secrets/authentication change, or application runtime dependency is part of this integration. Native Spec Kit is a development-time toolchain.
