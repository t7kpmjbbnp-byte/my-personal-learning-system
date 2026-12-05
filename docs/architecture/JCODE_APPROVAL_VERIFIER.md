# Approval Verifier — local reference implementation

## Security boundary

`tools/orchestrator-v2/approval_verifier.py` implements a fail-closed, standard-library HMAC-SHA256 receipt verifier for the adapter's injected approval-verifier interface.

The receipt binds:
- trusted issuer and intended audience;
- key ID for controlled key rotation;
- unique JTI and approval ID;
- exact action, coordinator session and swarm;
- issued-at and expiry timestamps.

The verifier enforces a short maximum lifetime, clock-skew policy, constant-time signature comparison and a durable SQLite one-use replay ledger. The unique issuer/JTI key and `BEGIN IMMEDIATE` transaction make concurrent replay attempts single-use. The adapter must receive the verifier as its `approval_verifier` dependency; without it, Stop remains disabled.

## Receipt signing

The trusted approval service signs the UTF-8 canonical JSON payload (keys sorted, compact separators, UTF-8 preserved) with HMAC-SHA256. The receipt envelope is:
- `alg`: `HS256`
- `payload`: the claims listed above
- `signature`: lowercase hexadecimal HMAC-SHA256

The verifier does not mint approvals or contain a signing key. Key material is injected at runtime and must not be committed to the repository.

## Important production limitations

This is a reference implementation, not a complete production identity or key-management service. Before production use:
1. Move keys into an OS-backed secret store or dedicated approval service; define rotation and revocation.
2. Authenticate the approval issuer and its operator identity out-of-band.
3. Protect the replay database against replacement, rollback and unauthorized writes; consider a central transactional ledger for multi-host deployments.
4. Add an explicit approval revocation/status check if approvals can be withdrawn.
5. Ensure trusted verifier initialization is performed only by the authorized application bootstrap, not arbitrary caller input.
6. Add operational monitoring and backup/restore tests for the replay ledger.

HMAC is symmetric: every verifier holding a key can also mint approvals. If the deployment needs separation between issuer and verifier, use an asymmetric signature scheme backed by a reviewed cryptographic library and a trusted public-key distribution process. Do not substitute a test boolean or caller-supplied `signature_valid` field for cryptographic verification.

No JCode daemon is contacted and no Stop action is executed by these tests.
