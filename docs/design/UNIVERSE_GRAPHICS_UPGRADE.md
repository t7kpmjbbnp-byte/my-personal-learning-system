# SÁCH TRỜI — Universe Graphics Upgrade Audit

Date: 2026-12-02
Status: Phase 1 audit and design baseline
Target: existing GitHub Pages application; no production deployment in this phase.

## Goals

Upgrade the visual quality of the existing knowledge-universe map while preserving its learning behavior, data contracts, navigation, authentication, progress history, and iPhone/laptop usability.

The work is an incremental graphics-engine improvement, not a rewrite of the learning application.

## Verified repository baseline

Inspected on `main`:

- `03_KNOWLEDGE_GRAPH/universe.html` is the current knowledge-map entry point. It contains the existing SVG/CSS map, scene/navigation logic, and multiple Three.js/WebGL render paths for universe and mother-planet views.
- The current main branch already creates WebGL renderers in the map. The code applies device-pixel-ratio caps (observed values include 1.35) and contains animation lifecycle logic that stops/restarts rendering based on scene visibility and document visibility.
- `03_KNOWLEDGE_GRAPH/universe.html` loads global Three.js 0.149.0 from jsDelivr; the map uses this global for the overview, mother-system, and planet render paths.
- `03_KNOWLEDGE_GRAPH/cosmic-lobby-3d.js` imports Three.js 0.170.0 as an ES module from jsDelivr and creates a separate 3D login lobby. It includes a WebGL initialization fallback that leaves login usable.
- Therefore the current application uses two Three.js versions (0.149.0 and 0.170.0) in separate contexts. This is the first consolidation candidate, but the target version must be selected only after compatibility checks against all scenes and browser tests.
- The repository root does not expose a `package.json` at the inspected path. Existing CI initializes a temporary npm project and installs Playwright for tests; do not add a permanent package manifest or graphics dependency without proving it is needed.
- `README.md` identifies the Pages app and its existing architecture/learning layers. The current work must preserve those layers.

## Existing graphics branches: audit result

The following branches were compared with `main`; they are significantly diverged and must not be merged or cherry-picked wholesale without reviewing their diffs and tests:

| Branch | Ahead | Behind | Changed files |
|---|---:|---:|---|
| `feat/cinematic-cosmos-and-usable-orbits-20261129` | 2 | 118 | `03_KNOWLEDGE_GRAPH/universe.html` |
| `feat/3d-cinematic-blackhole-ship-lobby-20261130` | 35 | 94 | lobby JS, index, workflows, smoke test |
| `feat/godview-blackhole-forceful-infall-preview-20261130` | 17 | 83 | lobby JS, index, smoke test |
| `feat/cinematic-spacetime-rift-warship-20261130` | 5 | 86 | lobby JS |
| `feat/blackhole-ship-interaction-20261130` | 2 | 105 | index |

These branches are reference material only until their unique changes are individually inspected and proven compatible with current main.

## Architecture decision

1. Keep the current application entry point and existing learning/data layer.
2. Keep Three.js as the single 3D rendering engine; do not add Babylon.js or a second engine.
3. Do not install a new repository or add dependencies during the audit phase.
4. Separate visual scene/rendering concerns from topic IDs, satellite IDs, mastery state, source maps, and Event Log contracts.
5. Prefer small, isolated modules only after confirming the Pages deployment can load them without a bundler.
6. Preserve WebGL fallback, reduced-motion behavior, visibility-aware animation, and mobile pixel-ratio limits.
7. Do not introduce remote paid APIs, external AI calls, or paid assets.

## Proposed scene direction

### Scene 1 — cosmic overview

- Deep-space background, layered stars and restrained nebulae.
- Existing subject/system labels remain readable and selectable.
- No relationship diagram overlay.
- Optional cinematic black-hole/ship set piece must not obstruct navigation or reduce map legibility.

### Scene 2 — mother-planet systems

- Top-down/god-view composition.
- One clear orbit per mother planet/system.
- Related systems may be spatially grouped without overlap.
- Selected planet uses a gold selection indicator that does not cover its label.
- Planet materials/lighting may improve, but topic identity and click targets remain unchanged.

### Scene 3 — satellite learning tasks

- Distinct, adequately spaced satellite orbits.
- Tap targets sized for iPhone.
- Slower orbital movement to support laptop pointer selection.
- No satellite overlap or hidden targets.
- Planet brightness continues to reflect existing learning progress only.

### Scene 4 — learning task experience

- Preserve the current learn/explain/recall/apply workflow and all existing task navigation.
- Visual polish must not change question, assessment, or progress semantics.

## Performance and accessibility requirements

- Honor `prefers-reduced-motion`.
- Pause animation when the document is hidden or the scene is inactive.
- Avoid multiple active render loops for the same canvas.
- Dispose renderer, geometries, materials, textures, observers, and event listeners when a scene is destroyed/replaced.
- Cap pixel ratio on mobile; provide a lower-cost quality mode.
- Keep labels high-contrast and readable without glow/shadow obscuring text.
- Preserve keyboard focus and pointer/touch interaction.
- If WebGL is unavailable, core map navigation and login must remain usable.

## Safety and data invariants

- No edits to learner data, topic/source maps, progress, mastery, Event Log, sync Worker, or authentication in the graphics-only workstream.
- No production Worker deployment.
- No merge to `main` until the draft PR has passing static checks, browser smoke tests, and manual iPhone/laptop acceptance evidence.
- Keep each implementation stage on an isolated branch/PR and make rollback straightforward.

## Implementation sequence

1. **Audit (this phase):** inspect current main, renderer lifecycle, old graphics branches, existing workflows and tests.
2. **Graphics architecture:** document renderer ownership, scene lifecycle, visual/data boundary, and dependency loading strategy.
3. **Scene 1 prototype:** upgrade only the cosmic overview background/visual layer; preserve navigation and map semantics.
4. **Scene 2:** improve mother-planet materials, orbit composition, selection and labels.
5. **Scene 3:** improve satellite spacing, hit targets, motion speed and progress lighting.
6. **Performance/accessibility:** test mobile/desktop, reduced motion, WebGL fallback, resize/fullscreen and cleanup.
7. **Acceptance:** automated checks plus real-device evidence; then request review. Do not deploy automatically.

## Acceptance checklist

- [ ] Existing login and session gate unchanged.
- [ ] Existing topic and satellite IDs unchanged.
- [ ] Existing learning progress and history unchanged.
- [ ] Scene transitions and back navigation work.
- [ ] No duplicate render loops or WebGL context leaks.
- [ ] No overlapping planet/satellite hit targets.
- [ ] iPhone touch targets and text remain usable.
- [ ] Laptop pointer and keyboard navigation remain usable.
- [ ] Reduced-motion and WebGL fallback work.
- [ ] Static/browser tests pass.
- [ ] No Worker deploy or learner-data write occurred.

## Current limitations / next audit tasks

- The root `package.json` lookup returned 404; inspect existing workflow files to establish how tests are actually run before adding tooling.
- The old graphics branches are diverged; inspect their unique commits and tests selectively, not by bulk merge.
- Verify the exact Three.js loading mechanism used by each map scene and whether import maps/CDN modules are duplicated.
- Inspect scene teardown paths for renderer/context/resource leaks before changing visuals.
- Determine whether existing Playwright/browser smoke tests cover the map scenes or only the login lobby.


## Deeper audit findings (2026-12-02)

### Renderer lifecycle

- The map currently has separate renderer/state owners for the universe overview, mother-system scene, and planet scene.
- The mother-system path has explicit teardown: cancel RAF, remove resize/fullscreen/orientation and pointer listeners, disconnect ResizeObserver, dispose scene geometries/materials/textures, dispose renderer, force context loss, and replace the canvas.
- The overview and planet paths have separate pause/resume behavior. Their complete teardown/resource ownership should be reviewed before extracting shared renderer utilities.
- The document visibility handler pauses the active scene and resumes the appropriate scene when visible.
- CSS and scene code include `prefers-reduced-motion` handling, but the reduced-motion behavior of every Three.js animation loop still needs a direct browser assertion.

### Existing automated tests

- `.github/workflows/universe-static-check.yml` extracts inline JavaScript and runs Node syntax checks; it also runs the dashboard status unit tests.
- `.github/workflows/universe-playwright-smoke.yml` installs Playwright temporarily and runs `tests/playwright/universe-smoke.spec.cjs`.
- Current universe Playwright coverage checks desktop/phone viewport overflow and fullscreen control operation. It does not yet assert successful WebGL renderer creation, scene 1→2→3 navigation, satellite hit-target separation, context loss/fallback, or renderer cleanup after repeated scene changes.
- `cosmic-lobby-browser-smoke.yml` separately covers the login lobby; it must not be mistaken for map-scene coverage.

### Immediate engineering implications

1. Resolve the two-version Three.js split before introducing new visual effects. Do not update both versions blindly.
2. Keep the existing renderer separation for now; first add lifecycle tests and identify any resource leaks. Only then consider a shared renderer factory or shared version loader.
3. Add browser assertions for scene navigation, visible canvas, fallback behavior, reduced motion, resize/fullscreen, and repeated open/close cycles.
4. The first visual implementation should remain a small Scene 1-only prototype, with a feature flag or safe fallback so the current map can be restored without touching learner state.
5. No permanent npm dependency is justified by the current audit. Existing CI installs Playwright transiently, and Three.js is currently loaded from CDN.


### CI observation from Scene 1 prototype (2026-12-02)

- Universe static validation passed, including syntax checking the new backdrop helper.
- The existing three viewport/fullscreen Playwright checks passed.
- The new helper-loading check initially failed only on `window.THREE?.REV`: the browser runner did not expose the global Three.js object, although the local helper script loaded successfully. This does not prove whether the external jsDelivr script was blocked, delayed, or otherwise failed.
- The assertion was narrowed to verify the pinned script URL and helper loading; actual Three.js runtime/WebGL initialization remains a separate acceptance gate. Do not report 3D rendering as browser-verified until a browser test confirms the renderer is created or a known fallback is shown.
- Follow-up decision: evaluate local vendoring versus CDN reliability as a separate dependency decision. Do not silently add a package manager or change the pinned version in this visual prototype.

- After narrowing the assertion to the pinned script URL (rather than requiring a CDN global in this CI environment), the corrected Universe Playwright workflow passed 4/4 tests: desktop viewport, phone viewport, fullscreen operation, and local backdrop-helper loading. This is a UI smoke pass, not a WebGL-rendering pass.


## Visual direction update — 2026-12-02

The user explicitly selected the existing mother-system scene (planets orbiting a central star) as the preferred visual reference. Preserve this orbital language as the visual north star for the wider universe map:

- one distinct orbit per mother planet, with restrained depth and spacing;
- a warm central star with layered, subtle corona rings;
- cool, low-contrast orbital tracks that become more legible for related/selected planets;
- slow, readable orbital motion; labels remain clear and selectable;
- do not add a second graphics engine, external imagery, paid API, or learning-data coupling.

The current prototype makes the central star more dimensional with two lightweight corona toruses and improves orbit-track visibility while retaining the existing per-topic orbit model and selection/related-state interpolation. This is a visual-only change; learning progress, source maps, and sync logic are untouched. WebGL runtime rendering remains an explicit acceptance gate because the CI browser previously did not expose the Three.js global.


## Three.js runtime reliability update — 2026-12-02

The external jsDelivr script was not exposed as `window.THREE` in the earlier Playwright run, so a script-tag URL assertion was insufficient and did not establish a working 3D runtime. To remove this fragile network dependency, the branch now vendors the exact existing Three.js r149 browser build at `03_KNOWLEDGE_GRAPH/vendor/three-r149.min.js`

The upstream MIT license is included alongside the vendored file as `03_KNOWLEDGE_GRAPH/vendor/THREE-LICENSE.txt`. The browser smoke test now checks the actual runtime revision (`149`) rather than only inspecting a script URL. This is the same engine version the map already used, not an additional graphics engine.


### Browser runtime acceptance evidence

On the current implementation, the Playwright Chromium run successfully loads the local Three.js r149 build, verifies `THREE.REVISION === "149"`, waits for the Scene 1 container to receive `universe-3d-ready`, and confirms `#universe3DCanvas[data-cosmic-backdrop="ready"]`. This establishes that a WebGL renderer initialized and the procedural backdrop was attached in the CI browser. Separate phone-width layout and fullscreen smoke tests also pass. It does not replace a final visual check on a physical iPhone or laptop GPU.
