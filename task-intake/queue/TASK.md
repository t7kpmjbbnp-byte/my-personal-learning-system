JCODE-03A — STAGE 1A: VERIFY THE TWO CANONICAL LEARNING CONTRACTS

Perform a narrow, independent, read-only audit of the two canonical SÁCH TRỜI learning contracts. This stage intentionally excludes assessment framework, implementation, tests, Event Log, backup/restore, Worker, Notion, and sync. Those are separate stages after this report is accepted.

Read only these exact paths:
1. 00_SYSTEM/LEARNING_RULES.md
2. 00_SYSTEM/SOCRATIC_TUTOR.md

CRITICAL TOOL SEQUENCING:
- Never issue multiple read tool calls in the same assistant turn.
- First call read with JSON key file_path for 00_SYSTEM/LEARNING_RULES.md. Wait for and inspect its complete tool result before doing anything else.
- Then call read with JSON key file_path for 00_SYSTEM/SOCRATIC_TUTOR.md. Wait for and inspect its complete tool result.
- Do not batch, parallelize, or repeat a successful read.
- If a read fails, mark only that source NOT VERIFIED. Do not guess or substitute a path.

For each source, cite exact observed line ranges as `path/to/file:L10-L18`. Compare only documented rules:
- learner freely chooses any branch; no forced sequence;
- mastery lights 0–5, evidence needed to increase mastery;
- first three forget events vs fourth and later; relearning and history preservation;
- one Socratic question per turn, hints before answers, explanation after about 2–3 failed attempts;
- MCQ default and clinical/competency learning.

Return at most 250 words with exactly these sections:
A. VERIFIED — concise findings, each supported by a citation.
B. NOT VERIFIED — only facts that could not be checked.
C. NEXT — smallest next audit stage.
D. LIMITATIONS — state that no shell commands or tests were run.

Do not claim tests, shell commands, or other tools were run. Distinguish documented rules from implemented behavior. Do not invent paths, line numbers, defects, or outputs.

READ-ONLY: no edits, shell, test execution, commits, pushes, merges, deployments, secrets, external services, production data, patient data, or private learner records.
