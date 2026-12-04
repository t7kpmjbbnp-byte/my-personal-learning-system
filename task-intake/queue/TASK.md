JCODE-03 — STAGE 1: VERIFY LEARNING CONTRACT AND TUTOR EVIDENCE

Perform a narrow, independent, read-only audit of SÁCH TRỜI learning rules and Socratic teaching. This stage is intentionally limited; do not attempt the Event Log, backup/restore, Worker, Notion, or sync audit yet.

Read only these exact repository paths using the read tool with JSON key `file_path`:
1. 00_SYSTEM/LEARNING_RULES.md
2. 00_SYSTEM/SOCRATIC_TUTOR.md
3. 00_SYSTEM/ASSESSMENT_FRAMEWORK.md
4. sync-worker/test/mastery-forgetting.test.js

Do not guess or substitute paths. If a read fails, mark that source NOT VERIFIED. Do not read files outside this allowlist.

For each source, cite only exact line ranges returned by the read tool, formatted `path/to/file:L10-L18`. Compare documented rules with tests where relevant:
- learner-selected branches and no forced sequence;
- light levels 0–5 and evidence required to increase mastery;
- first three forget events vs fourth and later; relearning and preservation of history;
- one Socratic question per turn, hints before answers, explanation after about 2–3 failed attempts;
- MCQ default and competency-based clinical learning.

Return at most 450 words: (A) verified findings with citations; (B) discrepancies or missing test coverage; (C) NOT VERIFIED items; (D) smallest next step and confidence. Do not claim shell commands or tests were run. Distinguish documentation from test evidence. Do not invent paths, line numbers, defects, or implementation behavior.

READ-ONLY: no edits, shell, test execution, commits, pushes, merges, deployments, secrets, external services, production data, patient data, or private learner records.