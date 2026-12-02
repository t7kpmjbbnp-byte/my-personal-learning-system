# SÁCH TRỜI — Repository Performance Assessment

**Assessment date:** 2026-12-02  
**Baseline:** `main` at `0b66a5e66c5a46b43ca94f7b96f8cb13376ec19a`  
**Candidate optimization:** PR [#202](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/202) at `1cb846b09c42b9087348519a4f33aaa3ef1cfc80`  
**Status:** Provisional engineering assessment; not a measured FPS benchmark.

## Executive assessment

**Overall performance-readiness score: 3.0 / 5 — moderate, with important device-level evidence still missing.**

This score measures the maturity of performance engineering and its evidence, not the application's measured speed. The repository now has automated checks that initialize the Scene 1 WebGL renderer at desktop and phone-sized Chromium viewports, and exercise repeated mother-system open/close cycles. The latest iPhone-oriented rendering-budget changes are isolated in PR #202 and all five associated GitHub Actions workflows passed.

The most important limitation remains unchanged: **there is no verified real-iPhone Safari measurement of FPS/frame time, GPU load, memory, thermal behavior, or battery impact.** CI passing is evidence of functional correctness under its test environment; it is not proof of smooth performance on the user's iPhone.

## Scope and repository snapshot

- Repository tree on `main`: 256 tracked files across 73 directories (GitHub recursive tree; 2026-12-02).
- File mix: 118 Markdown, 38 Python, 22 JavaScript, 12 HTML, 21 GitHub Actions workflow YAML files, plus structured data and scripts.
- The Pages application is a static HTML/JavaScript application; the root does not expose a permanent `package.json`. Playwright is installed temporarily in its CI workflow.
- The universe map uses a locally vendored Three.js r149 runtime. The separate 3D login lobby imports Three.js r170 from jsDelivr, so the repository still has two Three.js versions in separate application contexts.
- The current assessment is limited to observable repository and browser evidence. No local-laptop benchmark, production traffic benchmark, or physical-device profiling was performed.

## Scorecard

Scores use a 1–5 scale. A score reflects evidence and engineering readiness; an unknown measurement is not treated as a pass.

| Dimension | Weight | Score | Evidence and limitation |
|---|---:|---:|---|
| Browser/UI regression checks | 25% | 4.0 | Playwright covers desktop and 390×844 phone viewport, Scene 1 WebGL initialization, local Three.js/backdrop loading, fullscreen, and repeated mother-system navigation. Chromium emulation is not iOS Safari. |
| Renderer lifecycle and resilience | 20% | 3.5 | Mother-system lifecycle is exercised through three open/close cycles; existing code has explicit cleanup paths. Overview/planet resource teardown and context-loss recovery are not yet comprehensively asserted. |
| Mobile GPU/render-budget controls | 20% | 3.0 | PR #202 proposes lower pixel-ratio cap, disabled MSAA on the planet renderer, low-power preference, lighter mobile blur and reduced-motion handling. The PR is not merged, so these changes are not in the current `main` deployment. |
| Runtime/dependency efficiency | 15% | 3.0 | Universe engine is pinned and locally served, reducing reliance on an external CDN for that scene. The login lobby still uses a separate CDN Three.js version; bundle/startup and memory costs have not been profiled. |
| Real-device performance evidence | 20% | 1.0 | No verified physical-iPhone Safari run, frame-time distribution, sustained FPS, memory/GPU capture, thermal or battery test is available. |

**Weighted score:** 3.0 / 5 (rounded from 2.95).  
**Confidence:** Medium for automated browser behavior; low for actual mobile performance.

## Verified automated evidence

All five workflows below completed successfully for PR #202 head `1cb846b09c42b9087348519a4f33aaa3ef1cfc80` on 2026-12-02:

1. [Validate Universe Map](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46861436238) — success.
2. [SÁCH TRỜI Sync Tests](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46861436422) — success.
3. [Galaxy Data Isolation Validation](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46861436270) — success.
4. [Open Source Lab validation](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46861436206) — success.
5. [Universe Playwright UI smoke](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/actions/runs/46861436105) — success.

The Playwright suite currently includes five browser tests. In particular, it checks actual Three.js r149 renderer initialization at a phone-sized Chromium viewport and repeats mother-system navigation three times. These checks strengthen confidence in startup and navigation but do not measure frame rate or GPU utilization.

## Candidate optimization in PR #202

PR [#202](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/202) contains the following proposed changes:

- Reduce the planet renderer's maximum pixel ratio from 2 to 1.35.
- Disable MSAA for the planet renderer while retaining its materials, lighting and shading.
- Use `powerPreference: "low-power"` for the three map renderers.
- Reduce expensive nebula and panel blur effects on narrow screens.
- Respect `prefers-reduced-motion` for CSS planet animations.

The branch has passed the five CI workflows listed above. It remains an open PR and has not been merged or deployed. The browser tests do not compare before/after frame-time or GPU metrics, so the optimization's real performance gain is not yet quantified.

## Main strengths

- Static hosting and existing browser tests avoid introducing a permanent build toolchain solely for this work.
- The map's Three.js r149 asset is locally pinned rather than depending on a runtime CDN fetch.
- Browser CI exercises both desktop and phone-sized layouts and verifies WebGL startup in Scene 1.
- Data-isolation and sync test workflows passed for the candidate branch.
- The graphics work is separated from learning progress, source maps, authentication and Worker deployment.

## Main risks and gaps

1. **No physical iPhone benchmark.** Chromium's phone viewport does not reproduce iOS Safari, the device GPU, thermal throttling or battery behavior.
2. **No before/after performance baseline.** There are no comparable median/p95 frame-time, sustained FPS or memory readings for `main` versus PR #202.
3. **Partial scene coverage.** Automated coverage is strongest for Scene 1 and mother-system navigation; Scene 3 satellite interaction, long-running animation, WebGL context loss/recovery and full teardown remain incomplete.
4. **Multiple Three.js versions.** The map and login lobby use different versions in separate contexts. Consolidation may reduce duplication, but should only happen after compatibility and regression tests.
5. **No performance budget gate.** CI currently gates correctness/smoke behavior, not frame-time or memory regressions.

## Recommended next measurement protocol

Before calling the iPhone optimization complete:

1. Compare the current `main` build with PR #202 on the same physical iPhone and the same Safari version.
2. Use the same scene, viewport, brightness, device state and network conditions. Keep the device cool and close unrelated apps.
3. Warm up for at least 3 seconds; measure at least 240 frames per run; repeat five separate runs and report the median plus p95 frame interval.
4. Record sustained FPS/frame-time, visible stutter, WebGL context loss, memory if available, and device heating/battery observations. Do not infer GPU utilization from FPS alone.
5. Repeat the same navigation and touch-selection path in Scenes 1, 2 and 3. Confirm that touch targets and labels remain usable.
6. Keep the results as a dated report artifact and compare them against the same device baseline. Set any regression threshold from the measured baseline, not from an unrelated device.

## Release and data-safety status

- Current `main`: unchanged by PR #202.
- PR #202: open; CI passed; not merged.
- GitHub Pages deployment of the optimization: not performed.
- Physical iPhone acceptance: not yet verified.
- Learning data, Event Log, Topic State, source maps, authentication and Cloudflare Worker: not changed by this assessment.
- No new paid service, API, package dependency or production runtime dependency was introduced.

## Assessment conclusion

SÁCH TRỜI has a **moderate and improving performance-engineering baseline**: browser startup/navigation checks are real and passing, the map has a locally pinned 3D runtime, and a conservative mobile rendering-budget patch has passed CI. It is not yet evidence-based to claim that the repository is “smooth on iPhone” or to publish an FPS improvement percentage. The next decisive evidence is a reproducible before/after test on the actual iPhone, followed by coverage for Scene 3 and renderer recovery/cleanup.


## Continuation check — 2026-12-02 10:52 UTC

A follow-up repository check found two additional integration blockers among the open engineering PRs:

| PR | Branch comparison against current `main` | Current status | Required next step |
|---|---|---|---|
| [#182 Core Registry](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/182) | 111 commits ahead, 136 behind; diverged | Draft; CI passed on its own head | Rebase/update onto latest `main`, resolve conflicts, review the resulting diff, rerun all workflows. Keep specialist execution and scheduled coordinator disabled until safety gates are independently verified. |
| [#196 Local browser OCR](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/196) | 45 commits ahead, 129 behind; diverged | Draft; CI passed on its own head | Rebase/update onto latest `main`, resolve conflicts, review the resulting Worker/OCR diff, rerun all workflows. Do not deploy Worker or enable production intake until Durable Object configuration and owner-only access are verified. |
| [#202 iPhone WebGL budget](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/202) | 2 commits ahead, 0 behind | Open, not merged; five required checks passed | Await physical iPhone Safari and Windows Chrome acceptance before release. |
| [#203 performance assessment](https://github.com/t7kpmjbbnp-byte/my-personal-learning-system/pull/203) | 1 commit ahead, 0 behind before this update | Open, documentation only | Keep the assessment provisional until real-device measurements are recorded. |

**Interpretation:** a green workflow on a stale, diverged branch is not proof that the change integrates with current `main`. PR #182 and #196 must not be merged solely on the basis of their existing CI results. This continuation check did not modify application code, learner records, source maps, Worker configuration or deployment settings.
