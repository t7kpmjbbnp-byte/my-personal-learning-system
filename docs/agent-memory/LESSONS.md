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
## 2026-12-04 — ST-AGENT-TEAM-004 — Qwen3 0.6B exposed Swarm orchestration defects

**Status:** verified from cancelled Run #47277868272 logs; workflow fix committed, not yet re-tested.

- Ollama ran CPU-only; the direct local model endpoint worked and the JCode single-model smoke passed.
- The root coordinator made two malformed native `swarm` tool calls: first omitted `action`, then omitted required `label`. The third call successfully spawned only Worker B and returned a distinct session ID.
- No successful Worker A spawn was observed in the available log. The root then retained one incomplete todo and triggered three `auto_poke` retries over several minutes before stopping with `unchanged_todos`.
- The final text claimed both worker reports, but the event log did not prove Worker A existed. Therefore this run is **not** a two-worker Swarm pass.
- The run was cancelled by the user. No repository checkout mutation or production data change was authorized.

**Lesson:** The main delay was not just model size. A malformed tool-call loop and an uncompleted todo caused repeated model turns after only one worker spawned. Never accept coordinator prose as proof of worker execution.

**Fix committed:** make the prompt specify two separate `action="spawn"` calls with explicit labels and short prompts; prohibit todo/plan creation; cap the Swarm step at five minutes and the job at 15 minutes; cancel superseded smoke runs; validate two distinct successful spawn session IDs rather than searching log text for the words `swarm` and `spawn`.

**Next gate:** run the revised smoke and require two distinct successful spawn events plus a root completion. This validation is still a smoke-level gate; worker completion/lifecycle events must be inspected before claiming production-grade team readiness.


## 2026-12-04 — ST-AGENT-TEAM-004 — Qwen3 0.6B spawned incompletely; coordinator burned retries

**Status:** verified observation from cancelled Run #47277868272; not a Swarm pass.

- Ollama reported no NVIDIA/AMD GPU; inference ran CPU-only. Qwen3 0.6B and the JCode model-call preflight both succeeded.
- The root made two malformed Swarm tool calls (first missing `action`, second missing required `label`) before one valid spawn. Only one worker session was confirmed: `session_gorilla_1796364513871_a85ac506ad16a6aa`. No second worker spawn was observed.
- The root then spent three additional model turns on an unchanged incomplete todo. Its final text claimed both workers had read their files, but supplied none of the requested file facts or line references. Treat that final text as unsupported, not worker evidence.
- The previous Qwen3 4B run showed that the model could issue two valid spawn calls in one response, but then used status polling instead of the documented `await_members` action. It was also cancelled before worker completion was proven.
- Upstream JCode's pinned Swarm architecture says worker output is automatically forwarded to the owning coordinator, and the coordinator should use `await_members` rather than polling status. The `spawn` action requires both `action: "spawn"` and a non-empty `label`; `prompt` is extra context, not the todo lane itself.

**Lesson:** The bottleneck is not only CPU inference. Invalid tool arguments, status polling, and unchanged-todo auto-pokes multiply model calls. Use a compact `/no_think` prompt with the exact spawn schema, spawn both workers in one turn, call `await_members` once with the returned session IDs, and validate two distinct spawn IDs plus actual file facts and line references. A generic final summary is never proof of worker completion.

## 2026-12-04 — ST-AGENT-TEAM-006 — Read-only audit model still fabricates evidence

**Status:** verified from cloud Run #47287273961 (commit `5b64e6b7d9a4096e596401a4da6c1ffe998cc1e3`); not a competency pass.

- Cloud setup, Ollama model pull, JCode installation, model preflight, and read-only task execution all completed successfully.
- The main audit report failed evidence validation: it did not cite repository paths and line ranges; earlier output used placeholder paths such as `path/to/learning_rules.md`.
- The benchmark response also used fabricated placeholder citations (`path/to/learning_rules.md`, `path/to/socratic_rules.md`) and introduced an unsupported blockchain claim. It claimed an explanation was "verified by testing" while also stating that the read-only session did not run tests. This is a material grounding and consistency failure.
- The benchmark unit suite initially failed because its permission-disclosure regex did not allow a line break between "did not" and "run". The evaluator therefore produced no trustworthy numeric score on that run.
- The latest workspace-integrity check passed: no repository modifications were detected after the read-only run.

**Assessment:** cloud execution reliability is demonstrated; repository grounding, factual restraint, and evidence discipline are not. Do not enable write access or native multi-worker Swarm based on a successful workflow status alone.

**Corrective changes:** allow whitespace/newlines in the permission-disclosure matcher; add a regression test; make benchmark prompting retrieval-first and forbid placeholder citations or invented examples; run unit tests and evidence scoring independently so a test failure does not suppress the score artifact.

**Next gate:** obtain a complete run with all validator unit tests passing, an actual benchmark score of at least 90/100, both exact canonical document paths cited with valid line ranges, no unsupported claims, and a clean checkout. A human reviewer must still verify that cited lines semantically support the claims.
