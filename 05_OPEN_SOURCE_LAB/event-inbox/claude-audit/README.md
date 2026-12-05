# Claude PR #288 Audit Handoff

This folder is a read-only audit handoff packet for the exact PR #288 snapshot:

- Repository: `t7kpmjbbnp-byte/my-personal-learning-system`
- PR: https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/288
- Reviewed commit: `0e366433134d4fdeb8a3e72928e0a5e59301c0ff`

## Documents

1. [Audit packet and scope](./CLAUDE_AUDIT_PACKET.md)
2. [Copy-ready Claude audit prompt](./CLAUDE_AUDIT_PROMPT.md)
3. [Claude API bridge design](./CLAUDE_API_BRIDGE_DESIGN.md)
4. [Machine-readable result schema](./CLAUDE_AUDIT_RESULT.schema.json)

## Status

- Audit handoff documents and a static packet builder are maintained on a separate review branch; the packet builder refuses any PR head other than the pinned snapshot.
- PR #288 source files were not changed by this packet.
- A dedicated GitHub Actions WIF token-exchange check was added on `main` and completed successfully on 2026-12-05: HTTP 200, 599-second token lifetime.
- The workflow did not call the Anthropic Messages API; no Claude inference was run and no inference charge was incurred by that check.
- WIF issuer, federation rule and service account were configured for the dedicated token-exchange test. The configured OAuth scope is `workspace:developer`; WIF authentication alone does not enforce read-only API behavior.
- A separate Stage A workflow is being prepared to build a pinned static packet using GitHub read-only permissions only. It does not request an Anthropic token or call an AI API.
- No external provider or production SÁCH TRỜI access was granted.
- No PR #288 comment, review, merge or deployment was performed.

## Current gate

1. Stage A: build and inspect a static packet for the exact pinned commit. This is non-billable and does not call Anthropic.
2. Stage B: credentialed synthetic Messages API dry-run. **Not authorized or executed.** Requires explicit budget approval because inference is separately billed.
3. Stage C: real PR #288 audit. **Not authorized or executed.** Requires explicit approval after the synthetic dry-run and cost estimate.
4. Any result remains advisory; human review is required and production status remains NOT APPROVED.
