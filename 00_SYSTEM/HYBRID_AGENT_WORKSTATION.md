# SÁCH TRỜI — Hybrid Agent Workstation (Laptop + Cloud)

**Status:** proposed operating design; local/mobile acceptance is still pending.  
**Decision:** laptop-first execution, iPhone control, GitHub as the asynchronous cloud coordination and verification layer.  
**Cost target:** $0 recurring cost; no paid model/API, hosted agent, Codespaces, or always-on server by default.

## 1. Target architecture

```text
iPhone (review / task control)
  ├─ OpenCode Mobile or browser client (client choice must be verified)
  └─ Private route: same trusted Wi-Fi first; Tailscale only when remote access is needed
        |
        v
Windows laptop — primary execution host
  ├─ Existing OpenCode V2
  ├─ Superpowers plugin (after local load verification)
  ├─ Existing local model/provider configuration
  ├─ Repository worktree + tests
  └─ Human approval before sensitive actions
        |
        v
GitHub — cloud coordination and evidence
  ├─ feature branches + pull requests
  ├─ GitHub Actions for deterministic CI / smoke tests
  ├─ review, diff, commit and artifact history
  └─ no persistent agent or secret-bearing public endpoint
```

The Cloudflare Worker remains the SÁCH TRỜI progress-sync service only. It is not an agent host, remote terminal, or code-execution gateway.

## 2. Responsibilities

| Layer | Responsibility | Explicitly not responsible for |
|---|---|---|
| Windows laptop | Run the coding agent, edit files, execute local tests, create commits | Production deployment without approval |
| iPhone | Submit tasks, observe sessions, inspect diffs, approve/reject changes | Hosting models or storing repository secrets |
| GitHub | Branches, PRs, code review, deterministic Actions checks | Acting as a permanently running interactive agent |
| Optional Tailscale | Private device-to-device network when away from home | Replacing OpenCode authentication |
| Notion | Canonical source/knowledge and learning records | Storing code execution credentials |

## 3. Network and authentication policy

1. First test on the same trusted Wi-Fi. Do not install a tunnel just to test a local connection.
2. If access is needed away from home, prefer Tailscale Personal over a public tunnel. Add it only to the laptop and the user's iPhone.
3. Keep OpenCode authentication enabled even inside a private VPN.
4. Do not use router port-forwarding, public unauthenticated endpoints, or bind OpenCode to `0.0.0.0` as a convenience shortcut.
5. Do not publish pairing QR codes, one-time pairing links, server passwords, tokens, or connection screenshots in GitHub issues, PRs, Notion, or chat.
6. Pair only after the phone can reach the server. Pairing authenticates a connection; it does not create a network route.
7. If the phone is lost or access is suspected compromised, revoke/rotate the OpenCode service credential and remove the device from the private network.

## 4. Agent operating boundaries

- Use the existing OpenCode V2 + pinned Superpowers integration; do not add another orchestration framework unless a measured gap cannot be solved by the existing stack.
- Superpowers is a skill/workflow layer, not a new model and not an independent cloud agent.
- Use one task, one feature branch, one focused PR. Avoid parallel agents editing the same worktree.
- Require a plan before multi-file changes; use tests before/after changes and verify the final diff.
- Read `AGENTS.md`, `00_SYSTEM/AI_ASSISTANT_CONTRACT.md`, and `SYSTEM_RECOVERY.md` before repository work.
- Agent may inspect, propose, edit a feature branch, run non-destructive tests, and open a PR.
- Human approval is required before merge, deploy, production data writes, Notion learning-record mutation, auth/security changes, secret rotation, destructive actions, or paid services.
- Never let a mobile session auto-approve shell commands or broad filesystem access. Review the active project and requested permissions before approving.
- Never put API keys or credentials in prompts, committed files, workflow logs, artifacts, or screenshots.

## 5. Cloud use and cost policy

Use GitHub-hosted Actions for reproducible CI only. The repository is public, so standard GitHub-hosted runner usage for public repositories is currently free under GitHub's published policy. Do not treat this as an unlimited interactive compute host.

Do not enable Codespaces, paid cloud runners, hosted model APIs, managed agent services, Cloud Link subscriptions, or a 24/7 VPS by default. Any such option requires a cost estimate and explicit approval first.

When the laptop is offline, the cloud fallback is asynchronous: create/update an issue or PR, inspect existing CI results, and queue a task for the next laptop session. Do not create a second, always-on cloud agent just to imitate a local terminal.

## 6. Minimal rollout

### Phase 0 — repository integration (in progress)
- Keep the pinned `opencode.json` change in PR #252.
- Do not merge until local OpenCode V2 plugin loading and skill discovery are verified.
- Do not add application dependencies or modify learning data.

### Phase 1 — laptop smoke test (required)
On the Windows laptop, open this repository in OpenCode V2, restart the session, and use the native skill listing/discovery action to confirm Superpowers skills load. Run a harmless read-only task first. Confirm the local model/provider is available without adding a paid API.

Record the OpenCode version, plugin load result, and any error. Do not paste secrets or full environment dumps into the PR.

### Phase 2 — iPhone connection
- Start with same-Wi-Fi access and the supported OpenCode pairing/client route.
- Confirm that the chosen iOS client is the intended, maintained project before installing it; do not assume a similarly named app is official.
- Test read-only repository browsing first, then a disposable branch edit and diff review.
- If same-Wi-Fi access is insufficient, add Tailscale to both personal devices and restrict access to the user's own tailnet. Keep OpenCode authentication enabled.

### Phase 3 — cloud verification
- Confirm PR checks run on the intended branch and do not require secrets for ordinary tests.
- Keep Actions permissions minimal (`contents: read` for test-only workflows); use `persist-credentials: false` where checkout does not need write access.
- Retain artifacts only when they provide useful debugging evidence; avoid duplicate scheduled benchmarks and unnecessary dependency installs.
- Review cloud workflows before enabling any schedule or write permission.

### Phase 4 — acceptance
The hybrid setup is accepted only when all are true:
1. Superpowers skill discovery succeeds on the laptop.
2. iPhone can connect through a private route with authentication.
3. A read-only task and a disposable-branch edit both work from the phone.
4. PR diff and CI results are visible and reviewable.
5. No learning records, secrets, production data, or deployments were changed during the test.
6. The user confirms usability on their devices.

## 7. Current limitations and open checks

- PR #252 is a Draft and has not been merged.
- A GitHub config commit does not install or run the plugin on the Windows laptop.
- No iPhone client installation, pairing, private network, or remote execution has been verified.
- No local test has been run from the phone.
- Existing experimental agent benchmark workflows must be audited separately before disabling or consolidating them; this plan does not delete or rewrite them.
- This document does not authorize deployment, data migration, secret changes, or new paid services.

## 8. References

- OpenCode Mobile remote access and security: https://getopencode.app/docs/remote-access/
- OpenCode Mobile remote access security model: https://getopencode.app/docs/guides/remote-access-security/
- Tailscale Personal plan: https://tailscale.com/pricing
- GitHub Actions billing and usage: https://docs.github.com/en/actions/concepts/billing-and-usage
