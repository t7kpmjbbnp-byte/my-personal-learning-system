# SÁCH TRỜI — Engineering Constitution

This file is the Spec Kit-compatible constitution for engineering work in this repository. It is a concise index of project principles, not a replacement for the authoritative repository contract.

## Authority

Read and obey, in order:
1. The user's latest explicit instruction for the task.
2. `AGENTS.md` and `00_SYSTEM/AI_ASSISTANT_CONTRACT.md`.
3. `SYSTEM_RECOVERY.md` and the relevant domain rules, source maps, data contracts, and tests.

If this constitution conflicts with those documents, the authoritative contract wins. Never silently rewrite learning history to reconcile documentation.

## Product and learner principles

- The learner chooses topics freely; never force a curriculum sequence.
- Preserve learning progress, achievements, Event Log history, and source provenance.
- Never fabricate learning data, OCR verification, medical facts, citations, test results, deployments, or device acceptance.
- Keep the five-level mastery model, Socratic teaching rules, one-MCQ-per-turn default, and forgetting/re-study rules intact.
- New subjects default to independent star systems; connect them only with explicit instruction or a clearly justified strong relationship.
- Keep the experience usable on iPhone and Windows laptop; prefer accessible, low-complexity interfaces.

## Engineering principles

- Inspect repository state, existing architecture, tests, and workflows before changing code.
- Make small, reversible changes on a feature branch and open a pull request; do not push directly to `main`.
- Prefer existing dependencies and free GitHub Actions. Explain and obtain approval before adding paid services, production dependencies, or API usage.
- Preserve backwards compatibility and existing data unless a migration is explicitly approved and backed up.
- Separate source facts, interpretations, and unknowns. Medical/source-derived content requires traceable provenance.
- Test the smallest affected surface first, then relevant integration checks.
- Report implementation, CI, deployment, and device verification as separate states.

## Safety and authorization

- Do not deploy the Cloudflare Worker, change secrets/authentication, mutate production learning records, or delete/overwrite user data without explicit approval for that exact action.
- Do not treat a passing test or merged PR as proof of production behavior.
- Stop and ask when an irreversible action, unclear data migration, or material architecture choice lacks authorization.

## Definition of done

A change is complete only when:
1. Its accepted requirements are traceable to tests or explicit verification evidence.
2. Relevant checks have actually passed.
3. Existing learning data and protected services remain untouched unless specifically authorized.
4. The PR records changed files, test results, known limitations, and remaining work.
5. Any unverified runtime or device behavior is clearly identified.
