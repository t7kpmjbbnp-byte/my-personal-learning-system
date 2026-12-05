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

- Documents prepared on a separate branch rooted at the pinned PR snapshot.
- PR #288 source files were not changed by this packet.
- No workflow was added or enabled.
- No Anthropic API request was made.
- No API key, WIF issuer, service account, federation rule, GitHub secret or environment was created.
- No external provider or production SÁCH TRỜI access was granted.
- No PR comment, review, merge or deployment was performed.

## Next gate

Before API activation, the owner must confirm Anthropic organization access and billing authority, choose a per-audit budget, and approve creation of a narrowly scoped GitHub Actions WIF trust rule (preferred) or an expiring workspace-scoped API key (fallback). A credentialed synthetic dry-run must pass before any source code from PR #288 is sent to Claude.
