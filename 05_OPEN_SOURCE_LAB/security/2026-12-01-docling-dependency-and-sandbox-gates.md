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

- Trigger is `workflow_dispatch` only and the job has an unconditional `if: ${{ false }}` guard.
- Repository permission is `contents: read`.
- No PR notification job or Dropbox token is present.
- Checkout and setup-python use verified immutable commit SHAs; checkout has `persist-credentials: false`.
- The job still contains direct `pip install docling==2.154.0 reportlab==4.4.9` commands, but the false job guard prevents execution.
- The workflow has not been dispatched and cannot execute while the guard remains false.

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


## Follow-up execution attempt and current environment limitations — 2026-12-01

### Repository-wide workflow action inventory

All nine workflow files in the branch were read. Every explicit third-party `uses:` reference found is now pinned to a full immutable SHA:
- `actions/checkout@11d5960a326750d5838078e36cf38b85af677262` (v4.4.0)
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065` (v5.6.0)
- `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` (v4.2.2)
- `actions/setup-node@49933ea5288caeca8642d1e84afbd3f7d6820020` (v4.4.0)

The Docling and Dropbox workflows remain hard-disabled. No other explicit `uses:` references were found in the remaining workflow files.

### CI evidence qualification

Run [46547604533](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46547604533) completed successfully on commit `341d652947813e40d1da5ef6863f3153ae0279c8`. The job log confirms static validation PASS and all five synthetic fixture checks plus ROUND2 PASS. It predates the final workflow hardening and is not a validation run of current head `9a012fea58fe9cb93c0747f882934488eb337170`. A query for runs on the current head returned no runs. The available GitHub connector has read and rerun-failed-job operations, but no create/dispatch-workflow operation; no new current-head CI pass is claimed.

### Dependency resolution attempt

A lock-generation attempt was made with `uv lock` for the direct candidate pins. The environment has no outbound DNS/network access and no cached Docling distribution metadata. A Python 3.12 interpreter was also unavailable locally, so uv attempted to download one and failed at network resolution. Retrying offline with the available Python 3.13.5 failed because Docling was not in the cache. No partial lock file was accepted or committed. This is an environment limitation, not evidence that the candidate dependency set is safe or unsatisfiable.

### Sandbox build capability

The current execution environment has no Docker or Podman executable. Therefore a real container image could not be built, hardened, or tested here. No substitute claim of sandbox isolation is made. A Dockerfile or wrapper without an actual build, runtime tests, network-denial proof, and resource-limit verification would not satisfy the acceptance gate.

### Advisory ranges

The Docling Core security index confirms the four October 2026 issue identities and classes, but the available primary index does not expose affected/fixed version ranges. The exact ranges remain unverified and must not be inferred from the candidate Docling top-level version. Sources:
- https://github.com/docling-project/docling-core/security
- https://github.com/docling-project/docling-core/issues/860 (documents a known limitation associated with the SSRF fix path)

**Decision remains HOLD.** The remaining gates require a network-enabled, disposable build environment and a container-capable isolated runner with access to authoritative advisory metadata. Do not remove either hard-disable guard until those artifacts and tests are reviewed.

## Prepared manual dependency and sandbox workflow — 2026-12-01

A separate manual-only workflow is now committed at `.github/workflows/docling-dependency-sandbox-review.yml`. It is not the legacy Docling conversion smoke workflow; the legacy workflow remains hard-disabled.

### Workflow design
- Resolves the current candidate roots (`docling==2.154.0`, `reportlab==4.4.9`) for Python 3.12 using uv and emits a hash-complete requirements lock as a temporary artifact.
- Runs `pip-audit 2.10.1` against OSV over the fully resolved, hash-locked Python graph and emits a CycloneDX JSON SBOM.
- Queries the GitHub Advisory Database for GHSA-w7x5-jm2j-2r6j, GHSA-v733-v3hf-mhjr, GHSA-m9jh-h32w-5f76, and GHSA-h5cf-6wr9-74qr; compares the exact locked `docling-core` version against published ranges. API errors, absent ranges, and unparseable ranges fail closed.
- Only after both dependency audit and four-advisory mapping pass, builds a Docker image from the hashed requirements using a digest-pinned Docker Official Python base image.
- Runs a policy probe as UID 65532 with no network, read-only root filesystem, read-only synthetic input, bounded tmpfs output, dropped capabilities, no-new-privileges, 2 GiB memory, 2 CPU and 128 PID limits. It checks the cgroup limits, confirms network egress is unavailable, and imports Docling without conversion.
- Uploads the lock, SBOM, advisory map, tool versions, and sandbox evidence as a 14-day artifact. A final gate fails the workflow if dependency audit, advisory mapping, or sandbox evidence is missing/failed.

### Explicit scope limits
- The workflow has **not yet been run**. Its success is not presumed.
- The probe imports Docling but does **not** convert a PDF, download OCR/layout models, or establish model artifact hashes/licenses.
- The SBOM covers the resolved Python package graph; it is not an OS/base-image SBOM.
- This does not authorize Dropbox access, private exam images, production documents, or a live ingestion workflow.
- The legacy Docling and private Dropbox OCR workflows remain hard-disabled.

The new security workflow is also exposed as a reusable workflow called by the existing default-branch **Open Source Lab validation** dispatcher, and its job runs only for a manual `workflow_dispatch`. Operator action: open [Open Source Lab validation](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/workflows/open-source-lab-validation.yml), select branch `feat/open-source-intelligence-lab`, then click **Run workflow**. This runs the static validator and the reusable synthetic-only dependency/sandbox review. Review the run and download its artifact; do not enable the legacy workflows.

## First manual dependency/security review run — 2026-12-01

Run: [46553109535](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46553109535)  
Commit tested: `d0ce8bd8a6a5a65b138a209315d8645889982caf`  
Event: `workflow_dispatch`  
Artifact: `sach-troi-docling-security-review-46553109535` (84,766 bytes; SHA-256 `7df894a661f00912f1671fb6254be4ddfce181a240839ceb7a424f9ebd537970`; expires 2026-12-15 01:25 UTC).

### Verified results
- Static validator job: **PASS**.
- Python runtime: 3.12.16; uv 0.13.10; pip-audit 2.10.1.
- Dependency resolution: **PASS**. Lock contains 126 packages with generated SHA-256 hashes. Exact roots/resolution: `docling==2.154.0`, `docling-core==2.108.0`, `reportlab==4.4.9`.
- Lockfile SHA-256: `8afdc14aa827dd8a80d4b90fed81bb009203d5d7efa2af2bc5605702ed083928`.
- CycloneDX SBOM: **126 components**.
- OSV audit: pip-audit reported **“No known vulnerabilities found”** for the resolved graph.
- Important limitation: pip-audit emitted a warning that `--require-hashes` with the OSV service checks hash presence, not hash validity; it recommends the PyPI service for hash validation. Therefore the first run did not yet establish hash validity.
- Four named Docling Core GHSA lookups via the global GitHub REST endpoint returned HTTP 404. This is a lookup failure, **not evidence that the advisories do not exist**: the upstream [Docling Core Security page](https://github.com/docling-project/docling-core/security) lists all four IDs and their issue summaries. Exact affected/fixed ranges remain unverified.
- Because the advisory step failed closed, Docker image build and sandbox runtime probe were **skipped**. No Docling document conversion occurred.
- Run status artifact confirms `documentConversionExecuted=false`, `privateDataUsed=false`, and `productionDataTouched=false`.

### Corrective changes prepared after this run
The workflow has been amended on the PR branch (not yet rerun):
1. Advisory lookup now tries OSV first, then GitHub global advisory API, then the Docling Core repository advisory API; it records each source/HTTP failure and still fails closed if no authoritative range is returned.
2. A second pip-audit pass uses the PyPI vulnerability service to independently validate lock hashes, in addition to the OSV vulnerability/SBOM pass. Both must pass before sandbox execution.
3. Sandbox probe output is copied from the bounded `/output` tmpfs while the container is still running; this avoids losing tmpfs evidence after container exit.
4. Static validation now asserts these safeguards exist in the workflow and advisory lookup script.

The corrective workflow also now guarantees cleanup if the tmpfs evidence file or exit marker is missing. Current PR head after these corrective commits: `ea940d1b4177d176267f3bcba78cfbd6fa95023b`. The corrective workflow has **not** been run yet. PR #88 remains Draft/open and unmerged. Overall decision remains **HOLD**; do not process private or production documents.

## Superseding CI evidence — PR #105 latest head, 2026-12-01

The earlier static-review findings above are historical and have since been partially closed by manual workflow run [#88](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46588203884) on commit `c6ee27b8efd0901c342c6747b8b6983faf8fd3bb`:

- Python 3.12 dependency graph resolved with hashes; OSV and independent PyPI hash audits passed; Python CycloneDX SBOM generated.
- Four named Docling Core advisories were checked against locked `docling-core==2.108.0`; PASS applies only to those four records.
- Docker sandbox image built; CycloneDX image/OS SBOM generated and validated; Debian 12.15 identified.
- Intake quota unit tests ran inside the constrained container and passed. Runtime policy probe passed: non-root, read-only root/input, writable output, outbound network blocked, 2 GiB memory, 128 PIDs, 2 CPU; Docling 2.154.0 import passed.
- Artifact `sach-troi-docling-security-review-46588203884` was downloaded and inspected. Archive SHA-256: `095f8a563e67f0c2d57bf01f7a4153b8ca47251efce6181f35940f6f3391c800`.

**Remaining HOLD:** this run did not execute the `ingest_collection.py` entrypoint, parse/convert any document, run OCR, download or mount Docling model weights, prove an offline model-backed conversion, or exercise adversarial parser fixtures end-to-end. The image SBOM has zero vulnerability entries, but that is not a complete independent CVE disposition for all OS packages. The four-advisory check is not a blanket clearance. Private Dropbox OCR remains hard-disabled; no private/production data, secrets, Worker, learner records, merge, or deployment were touched.
