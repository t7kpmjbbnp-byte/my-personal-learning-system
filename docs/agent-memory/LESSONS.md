# SÁCH TRỜI AI Team — Verified Lessons

This file is append-only. Add a new dated entry; never rewrite an earlier run to make it look successful. Do not store secrets, private learner records, patient data, or raw sensitive logs.

## 2026-12-04 — ST-AGENT-TEAM-001 — JCode cloud Swarm smoke attempts

**Status:** verified observation; root cause unresolved.

- GitHub-hosted Ubuntu runner successfully installed Ollama and downloaded Qwen3 4B.
- Upstream JCode v1.4.0 installed successfully.
- Provider profile setup reported `status: ok` and `api_key_stored: true`.
- Provider model discovery still failed with HTTP 401: `Missing bearer authentication in header`.
- The Swarm execution step was skipped; no worker session IDs or spawn events exist.
- The checkout remained unchanged and the diagnostic artifact was uploaded.

**Lesson:** Do not infer provider readiness from installation, model download, or credential-storage success. Require an endpoint-level model-catalog check, a real chat completion, and a tool-call round trip before launching Swarm.

**Next experiment:** Compare a direct no-proxy request to the local Ollama `/v1/models` endpoint with JCode's provider-discovery request. Record only HTTP status and sanitized response; never print credentials.
