# Mobile task queue for JCode Cloud

This queue is the pre-merge iPhone control path for the Draft cloud-execution workflow.

## Submit one task from iPhone

1. Open this repository in GitHub Mobile.
2. Switch to branch `feat/jcode-cloud-swarm-control-plane`.
3. Create or edit `task-intake/queue/TASK.md`.
4. Put one bounded repository task in the file (maximum 2,000 characters).
5. Commit the change to this feature branch. The push event starts the read-only cloud workflow.
6. Open Actions → JCode cloud task execution (read-only) and inspect the run summary and artifact.

## Safety rules

- Do not include passwords, API keys, tokens, patient data, medical records, or private learner records.
- The task is untrusted input. The workflow restricts JCode to repository reads only.
- One queue file represents the next task. Wait for the run to finish before replacing it with another task.
- The current lane cannot edit code, write to Notion/learning progress, merge, or deploy.
- The runner is ephemeral. The report and sanitized logs are retained as a short-lived artifact; this is not a persistent background daemon.
- Keep this PR Draft. Do not merge or push directly to main to activate the queue.
