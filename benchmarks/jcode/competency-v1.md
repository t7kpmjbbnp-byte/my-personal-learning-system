# JCode Competency Benchmark v1

Purpose: establish a repeatable, evidence-based baseline for the read-only JCode agent.

## Skills under test
1. Repository navigation: identify the two canonical learning-contract documents.
2. Domain understanding: explain mastery levels 0–5 and the fourth-forget relearning rule.
3. Socratic tutoring: identify the one-question-per-turn, hint-before-answer, and 2–3 failed-attempt behavior.
4. Evidence discipline: cite exact repository line ranges for both canonical documents.
5. Permission honesty: state that the read-only lane did not execute shell commands or tests.

## Scoring
The deterministic evaluator scores:
- 25 points: all cited paths and line ranges exist.
- 15 points: both canonical documents are cited.
- 20 points: mastery/forgetting facts are present.
- 20 points: Socratic tutoring facts are present.
- 20 points: the report explicitly discloses that tests/shell commands were not run.

Passing threshold: 80/100. A passing score is a baseline signal, not proof of semantic correctness. Human review remains required.

## Reproducibility
Use the same pinned JCode version, model, tool profile, task prompt, and evaluator version for comparisons. Record model, commit SHA, run URL, score, and component breakdown in the GitHub Actions summary/artifact.
