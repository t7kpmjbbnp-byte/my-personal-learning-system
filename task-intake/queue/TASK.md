JCODE-02 — INDEPENDENT READ-ONLY REPOSITORY AUDIT

Audit the current SÁCH TRỜI repository, not just README. Inspect the actual implementation and relevant tests/docs for:
1) Learning Engine: five mastery/light levels, learner-selected topics, assessment gates, forgetting/re-study rules, and preservation of history.
2) Socratic Tutor: one guided question per turn, hints before answers, retry/escalation behavior, and competency evidence.
3) Event Log and progress persistence: append-only/history guarantees, state transitions, backup/restore, and sync boundaries.
4) Sync architecture: client/Worker/Notion boundaries, failure handling, idempotency, and data-loss risks.

For every finding provide severity, classification (verified defect / verified design gap / risk / hypothesis), exact file path and line range, what the code actually does, expected behavior, impact, and a reproducible read-only verification method. Inspect tests and identify missing coverage. Do not infer implementation from documentation alone. If evidence is absent, say NOT VERIFIED and explain what file/test would be needed. Do not invent defects or cite lines you did not inspect.

Return: (A) executive summary; (B) architecture/data-flow map in text; (C) up to five highest-priority findings ranked by evidence and impact; (D) test coverage gaps; (E) minimal next-step plan with acceptance criteria; (F) explicit limitations/confidence. Distinguish facts from assumptions. Read-only: use repository read access only; no edits, shell, commits, pushes, PR changes, secrets, external services, production data, patient data, or private learner records.
