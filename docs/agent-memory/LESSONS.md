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

- 2026-12-04 — The no-auth Ollama endpoint returned HTTP 200 and exposed one model; JCode provider configuration also succeeded. JCode's first chat request failed with HTTP 400 because the generated prompt was 11,441 tokens while Ollama was serving a 4,096-token context. This is a context-window mismatch, not an authentication or endpoint-connectivity failure. Next experiment: raise `OLLAMA_CONTEXT_LENGTH` to 32,768, repeat the JCode chat round-trip, then verify native worker spawn events and distinct worker outputs before claiming Swarm readiness.


## 2026-12-04 — ST-AGENT-TEAM-002 — CPU-only prompt prefill is the current bottleneck

**Status:** verified observation; compact-prompt retry queued by commit.

- Run #47274275489 verified the unauthenticated Ollama `/v1/models` endpoint returned HTTP 200 and exposed the Qwen3 4B model.
- JCode v1.4.0 successfully started the local model server and submitted a chat completion with 11,639 prompt tokens.
- The CPU-only hosted runner processed about 8,192 prompt tokens over roughly five minutes before the JCode smoke step hit its timeout (exit 124). Ollama logged HTTP 500 after the client timeout; this is not evidence of a worker-spawn or Swarm failure.
- No Swarm step ran and no worker sessions were created. The repository checkout remained unchanged.
- The next experiment installs a minimal, runner-local `~/.jcode/system-prompt.md` override (per upstream configuration documentation), reduces Ollama context to 16,384, and extends the JCode round-trip timeout to eight minutes. This override is ephemeral and does not change repository or user configuration.

**Lesson:** Raising context capacity alone does not solve CPU prefill latency. Reduce the assembled base prompt in the isolated smoke environment, then verify an actual JCode completion before attempting Swarm. Do not lower the model quality or claim Swarm readiness merely to make the smoke test green.


## 2026-12-04 — ST-AGENT-TEAM-003 — Tool schemas dominate JCode smoke prompt

**Status:** verified observation; scoped-tool retry committed.

- Run #47275884310 confirmed the runner-local 484-byte base prompt override was loaded, but the assembled JCode request still contained 11,539 tokens.
- Ollama logs show the request was still pre-filling tool-rich context; it reached 7,168 processed tokens before a client timeout, then retried with cached prefix and reached 8,192 before the five-minute command timeout. This confirms reducing only the base system prompt did not sufficiently reduce the assembled request.
- The workflow's intended eight-minute timeout edit had not matched the YAML and the actual command remained at five minutes. This was corrected explicitly.
- Upstream pinned JCode CLI exposes `--tool-profile none`, `--disable-base-tools`, and `--tools`. Upstream tool registry confirms the native coordinator tool is named `swarm` and the file reader is `read`.
- Next smoke isolates model connectivity with no tools, then limits the native Swarm test to `swarm,read`, explicitly requests `/effort swarm`, and retains a longer bounded timeout. This tests whether prompt token reduction makes local inference practical without weakening the production team design.

**Lesson:** The assembled tool schema, not just the base system prompt, is a major context and CPU-prefill cost. Measure and scope tool exposure per task; do not expose every tool to a tiny smoke test.
