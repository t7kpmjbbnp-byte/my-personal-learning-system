# Docling dependency and execution security gate review

**Review date:** 2026-12-01  
**Scope:** static review only; no Docling installation, conversion, workflow dispatch, Dropbox access, secret access, or private-document transfer.  
**Branch:** `feat/open-source-intelligence-lab`  
**Status:** HOLD — not approved for private or production documents.

## Executive decision

The Docling smoke workflow must remain manual-only and must not be dispatched yet. Its top-level pins (`docling==2.154.0`, `reportlab==4.4.9`) are not a complete dependency lock. The resolved transitive package versions and hashes have not been captured, an SBOM has not been generated, and the full set of current advisories has not been matched to the resolved environment.

A package version that is newer than a published fixed version is not, by itself, proof that the actual installed dependency graph is patched. The current workflow does not install from a hash-locked requirements file.

## Source-backed advisory triage

The following are relevant vendor/GitHub advisory records found during this review:

| Component / advisory | Affected range | Published fix | Assessment for this candidate |
| --- | --- | --- | --- |
| `docling-core`, GHSA-vqxf-v2gg-x3hc (CVE-2026-24009) | `>=2.21.0, <2.48.4`; exploit condition also depends on PyYAML <5.4 and untrusted YAML deserialization | `docling-core 2.48.4` | Must verify the resolved `docling-core` and PyYAML versions; do not deserialize untrusted Docling YAML. |
| `docling-core`, GHSA-j5xp-7m2f-49jv (CVE-2026-44019) | `>=2.5.0, <2.74.1` | `docling-core 2.74.1` | Must verify resolved version; continue rejecting untrusted `file:` and oversized `data:` image references at the intake boundary. |
| `docling-core`, GHSA-jmmv-h3mp-59v8 (CVE-2026-44023) | `>=1.5.0, <2.74.1` | `docling-core 2.74.1` | Must verify resolved version and keep untrusted remote URL fetching disabled/restricted. |
| `docling`, GHSA-cjqg-rq2h-2fvj (CVE-2026-44017) | versions `<2.91.0` | `docling 2.91.0` | The candidate pin 2.154.0 is above this fixed version, but this does not establish safety of the transitive graph or other advisories. |
| `docling-core`, GHSA-jx5c-6gmw-72m3 (CVE-2026-112310) | `>=2.5.0, <2.103.0` | `docling-core 2.103.0` | Must verify resolved version is at least 2.103.0. This is a local-image-file disclosure path through plain filesystem paths. |

The Docling Core security page lists four October 2026 advisories: GHSA-w7x5-jm2j-2r6j (SSRF validation bypass involving IPv6/IPv4-mapped addresses), GHSA-v733-v3hf-mhjr (SSRF/DNS rebinding in `resolve_source_to_stream()`), GHSA-m9jh-h32w-5f76 (HTML injection through unescaped hyperlink targets), and GHSA-h5cf-6wr9-74qr (exponential validation/iteration denial of service). The vendor security index confirms the issue classes and publication dates, but the exact affected/fixed ranges were not exposed by the available primary advisory detail during this pass. These remain **range-unmapped**; network isolation and resource limits remain mandatory regardless of the eventual fixed-version check.

Additional Docling-package advisories published in October 2026 were identified from GitHub Advisory Database search results:
- GHSA-9jxx-vjrv-h2rq / CVE-2026-105745: unbounded table rowspan/colspan; fixed in `docling 2.131.0`.
- GHSA-cgc7-9qp3-86m3 / CVE-2026-105749: duplicate METS-GBS archive member enumeration DoS; fixed in `docling 2.131.0`.
- GHSA-f4ch-vxwc-3p2m: configured HTTP headers sent to remote image hosts named by a document; fixed in `docling 2.132.0`.
- GHSA-p3fw-7699-7926 / CVE-2026-105742: crafted DoclingDocument JSON can embed local image files in output; fixed in `docling 2.131.0`.
- GHSA-p944-4xh2-x776 / CVE-2026-105748: SSRF guard bypass in remote resource fetching; fixed in `docling 2.132.0`.
- GHSA-pc36-qwjq-x68c / CVE-2026-105743: untrusted TikZ with opt-in Tectonic engine can cause file read/write and command execution when shell-escape is enabled; fixed in `docling 2.132.0`.

The candidate direct pin `docling==2.154.0` is numerically above these Docling-package fixed versions, but this is not a dependency-graph clearance: the actual `docling-core` and transitive versions, optional backends, and execution configuration must still be resolved and scanned. Avoid enabling HTML rendering, remote resource fetching, untrusted TikZ/Tectonic, EasyOCR model downloads, or other optional conversion paths unless separately threat-modeled and disabled/isolated as required.

### Primary references

- https://github.com/docling-project/docling-core/security
- https://github.com/advisories/GHSA-vqxf-v2gg-x3hc
- https://github.com/docling-project/docling-core/security/advisories/GHSA-j5xp-7m2f-49jv
- https://github.com/docling-project/docling-core/security/advisories/GHSA-jmmv-h3mp-59v8
- https://github.com/advisories/GHSA-cjqg-rq2h-2fvj
- https://github.com/docling-project/docling-core/security/advisories/GHSA-jx5c-6gmw-72m3

## Workflow findings

The currently committed `.github/workflows/docling-synthetic-smoke.yml` has been read back from the PR branch:

- Trigger is `workflow_dispatch` only.
- Repository permission is `contents: read`.
- No PR notification job or Dropbox token is present.
- Uses mutable major action tags `actions/checkout@v4` and `actions/setup-python@v5`.
- Installs only direct pins with `pip install docling==2.154.0 reportlab==4.4.9`; no transitive lock or hashes.
- Runs the smoke script and collection intake code on a GitHub-hosted runner. The workflow has not been dispatched.

The separate PR validation workflow also uses mutable action tags. It is a fixture validator, not a security or OCR acceptance test.

## Required gates before any Docling smoke execution

- [ ] Resolve the complete dependency graph in a disposable build environment; record Python/platform markers and exact versions.
- [ ] Generate a lock file with hashes for every installable artifact (for example, a reviewed `uv.lock` or fully hashed requirements export). CI must install with hash enforcement and fail closed.
- [ ] Generate an SPDX or CycloneDX SBOM from the exact locked environment; retain the artifact and its SHA-256.
- [ ] Scan the resolved graph against GitHub Advisory Database and OSV; record package, installed version, advisory ID, fixed version, applicability, and disposition. Recheck the four unmapped October advisories above.
- [ ] Verify all GitHub Actions references against their official upstream release commits and pin full immutable commit SHAs; record the corresponding release tags and verification URLs.
- [ ] Keep `GITHUB_TOKEN` read-only, avoid secrets, set `persist-credentials: false` on checkout where no authenticated Git operation is needed, and keep untrusted PR code away from write-capable jobs.
- [ ] Run only in an ephemeral, non-root, isolated worker with read-only input, a bounded writable output directory, CPU/memory/time/file/page/pixel limits, and no access to host credentials or other jobs.
- [ ] Deny outbound network by default at the worker/network layer. Do not rely on application URL checks alone to prevent SSRF or DNS-rebinding egress.
- [ ] Test malicious synthetic fixtures for path traversal, oversized archives/images/tables, malformed structures, remote URL references, and resource exhaustion before accepting untrusted uploads.
- [ ] Confirm logs contain no document text, OCR output, access tokens, signed URLs, personal information, or raw provider error bodies.
- [ ] Run the smoke test only on synthetic fixtures after all preceding gates pass; inspect outputs and prove no network egress or cross-job file access.

## Dropbox private-exam bridge remains separately blocked

This Docling review does not authorize the Dropbox OCR workflow. Its earlier static review still has unresolved file-count/byte/pixel limits, duplicate-name collision and overwrite behavior, retry/idempotency/checkpoint handling, conversion resource limits, Dropbox token effective scope, error-log sanitization, immutable action pins, and the explicit privacy decision for sending private exam images to a hosted runner. Do not dispatch it or transfer any private image.

## Sandbox acceptance design (proposal, not implemented)

Use a disposable worker/VM per batch. Mount source files read-only; use a fresh empty output volume; run as an unprivileged UID; remove ambient credentials; enforce hard wall-clock, CPU, RAM, process-count, disk, page-count and image-pixel quotas; block all egress except explicitly allowlisted package retrieval during a separate build phase; disable remote document fetching and external plugins; destroy the worker and temporary volume after output review. Keep dependency build/network access separate from document conversion.

This architecture is a proposed acceptance target. No sandbox has been built or tested in this change.

## Explicit non-results

- No Docling package was installed or executed in this review.
- No lock file, hashes, SBOM, vulnerability scan of the resolved environment, or sandbox was produced.
- No workflow was dispatched.
- No Dropbox connector/API, secret, or private exam material was accessed.
- No website, Worker, secrets, learning progress, Topic State, or Event Log was changed.
- PR #88 remains Draft/open and unmerged.

**Decision:** HOLD. Continue with dependency resolution and advisory mapping in an isolated environment; do not process private or production documents.


## October 2026 Docling Core advisory descriptions — follow-up review

The upstream Docling Core Security page lists the following October 2026 advisories and short descriptions:

- GHSA-w7x5-jm2j-2r6j: SSRF check bypass in `_is_safe_url()`; the page summary describes incomplete IPv4/IPv6 address validation.
- GHSA-v733-v3hf-mhjr: SSRF check bypass in `resolve_source_to_stream()` via DNS rebinding.
- GHSA-m9jh-h32w-5f76: HTML injection through unescaped hyperlink targets in `HTMLDocSerializer`.
- GHSA-h5cf-6wr9-74qr: exponential validation/iteration of crafted documents, causing denial of service.

The upstream security overview confirms the advisory identities and issue classes, but this review has not independently verified the affected-version and patched-version ranges for these four records. They remain **range-unmapped** and must not be treated as fixed by the candidate direct pin. Obtain the full advisory metadata and verify the resolved `docling-core` version before any execution. Network egress remains denied by default regardless of package version.

Reference: https://github.com/docling-project/docling-core/security

This is a static advisory-description update only. No package was installed, no advisory scan of a resolved environment was run, and no workflow was dispatched.


## Verified immutable GitHub Action references — 01/12/2026

The two workflows in this branch that execute third-party actions have been updated and read back from GitHub:

- `actions/checkout@11d5960a326750d5838078e36cf38b85af677262` — upstream tag `v4.4.0`; verified tag ref resolves directly to this commit. Checkout now sets `persist-credentials: false`.
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` — upstream tag `v5.6.0`; verified tag ref resolves directly to this commit.

Verification endpoints:
- https://api.github.com/repos/actions/checkout/git/ref/tags/v4.4.0
- https://api.github.com/repos/actions/setup-python/git/ref/tags/v5.6.0

Updated branch files:
- `.github/workflows/docling-synthetic-smoke.yml` (still hard-disabled by `if: ${{ false }}`)
- `.github/workflows/open-source-lab-validation.yml`

The Dropbox OCR workflow currently contains no third-party action steps and remains hard-disabled. This closes the mutable-action-tag finding for the two inspected workflows only; it does not constitute a full repository-wide action inventory or a dependency/SBOM clearance. The Docling job remains non-runnable.
