JCODE-03A — STAGE 1A: VERIFY CANONICAL LEARNING CONTRACTS

Read-only audit of the two canonical learning contracts. Defer assessment framework, implementation, tests, Event Log, backup/restore, Worker, Notion, and sync to later stages.

Read only:
1. 00_SYSTEM/LEARNING_RULES.md
2. 00_SYSTEM/SOCRATIC_TUTOR.md

CRITICAL SEQUENCING:
- Never issue multiple read calls in one assistant turn.
- First call read with JSON key file_path for 00_SYSTEM/LEARNING_RULES.md. Wait for and inspect the complete result.
- Only then call read with JSON key file_path for 00_SYSTEM/SOCRATIC_TUTOR.md. Wait for and inspect the complete result.
- Never batch, parallelize, or repeat a successful read.
- On failure, mark that source NOT VERIFIED; do not guess or substitute paths.

Cite only observed line ranges as `path/to/file:L10-L18`. Verify:
- learner chooses any branch; no forced sequence;
- mastery lights 0–5 and evidence needed to increase mastery;
- first three forget events vs fourth and later; relearning/history preservation;
- one Socratic question per turn, hints before answers, explanation after about 2–3 failed attempts;
- MCQ default and clinical/competency learning.

Return <=220 words with exactly:
A. VERIFIED — findings, each cited.
B. NOT VERIFIED — only unverified facts.
C. NEXT — smallest next audit stage.
D. LIMITATIONS — explicitly state no shell commands or tests were run.

Do not claim tests/tools were run. Distinguish documented rules from implemented behavior. Never invent paths, lines, defects, or outputs.

READ-ONLY: no edits, shell, tests, commits, pushes, merges, deployments, secrets, external services, production/patient data, or private learner records.
