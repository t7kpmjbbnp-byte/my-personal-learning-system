# Orchestrator simulator

Standard-library-only Python simulator for the SÁCH TRỜI deterministic orchestration design.

## Run

```bash
python -m unittest -v
```

No network access, API key, Ollama model, paid service, or real JCode process is used.

## Scope

The simulator exercises SQLite persistence, state transitions, project isolation, dependency gating, idempotent worker registration, wait completion/timeout, evidence-gated completion, retry limits, and append-only events.

It deliberately does **not** claim to implement the JCode adapter or prove real Swarm integration. The upstream JCode API contract is specified in `docs/architecture/JCODE_SWARM_CONTROL_API_V1.md`.
