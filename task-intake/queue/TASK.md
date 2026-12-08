JCODE-03A — STAGE 1A: VERIFY CANONICAL LEARNING CONTRACTS

Read-only audit of the two canonical learning contracts. Defer assessment framework, implementation, tests, Event Log, backup/restore, Worker, Notion, and sync to later stages.

A trusted workflow step generates a temporary .jcode-evidence.md containing the exact contents of:
1. 00_SYSTEM/LEARNING_RULES.md
2. 00_SYSTEM/SOCRATIC_TUTOR.md

CRITICAL RETRIEVAL CONTRACT:
- Make exactly ONE read-tool call with JSON key file_path and value .jcode-evidence.md.
- Wait for and inspect the complete returned evidence pack before reasoning.
- Do not call read again, do not batch calls, and do not guess or substitute paths.
- The pack includes original source paths, SHA-256 digests, and 1-based line numbers.

Cite only observed line ranges as `path/to/file:L10-L18`, using the original source paths (never cite .jcode-evidence.md). Verify:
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
