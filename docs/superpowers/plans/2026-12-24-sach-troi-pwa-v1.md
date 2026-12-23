# SÁCH TRỜI Glass Universe V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a zero-additional-cost, installable, mobile-first shell that takes the learner to existing learning tools without touching records or auth.

**Architecture:** Add an isolated static app at `03_KNOWLEDGE_GRAPH/app/`; the existing Pages workflow already publishes this directory's parent. Native anchors, hash navigation, modern CSS, local original app icons, and a scoped first-party service worker; no new dependency, backend, or datastore.

**Tech Stack:** HTML, CSS, vanilla JavaScript, Web App Manifest, service worker Cache API, existing Node/Playwright and Python static server.

**Spec:** `docs/superpowers/specs/2026-12-24-sach-troi-pwa-v1-design.md` | Task ST-PWA-V1-001, #340.
Base main at 7be5bb12a7a1529c896395edfe39dd0b49bdef52; work branch feat/sach-troi-pwa-v1; accountable assignee @t7kpmjbbnp-byte.

## Global Constraints
- No paid service or extra hosting; no edits outside scoped files.
- No reading or writing progress, no fake data and no new datastore in V1.
- No modifications to auth, Worker, production data, other dashboards, deployment workflow, or source maps.
- Public static shell, no private links/credentials/records; existing services own authentication.
- Verify 390 and 428 CSS pixel viewports, controls 44×44 CSS px minimum and no horizontal overflow; verify desktop too.
- Independent reviewer and owner-approved merge/deploy. Physical iPhone acceptance separate from emulation.

## Review Focus
- Unexpected/invalid hash: Hôm nay fallback and no broken navigation; Task 1 route test.
- Small phone safari safe area and long labels: no horizontal scroll, each tab >=44px; Task 1 layout test.
- Reduced-motion preference: no transition motion; Task 1 accessibility test.
- Offline first shell reload and first-run no network: show truthful offline status, do not imply private tools work; Task 2 browser test.
- External API/login data and other scopes: service worker never caches or intercepts them, stale own caches only; Task 2 isolation tests.

---

### Task 1: Mobile home and real navigation

**Files:** Create `03_KNOWLEDGE_GRAPH/app/index.html`, `app.css`, `app.js`; create `tests/playwright/pwa-shell.spec.cjs`.
**Interfaces:** DOM data-tab attributes home, library, study, progress; matching data-panel attributes; function `selectTab(id: string): void` in app.js sets hidden states and aria-current. Hash route uses #home/#library/#study/#progress; fallback home. Native URLs: ../index.html, ../source-intake.html, https://chatgpt.com/library, https://chatgpt.com/ (external links labeled). No fake status.

- [ ] Write failing Playwright tests `navigation and history`, `small viewports and motion`, `real handoffs`. Assert all four tabs show matching panel; back restores previous tab; unknown hash opens home, `aria-current` matches; at widths 390/428 document scrollWidth <= clientWidth, interactive tab bounding boxes at least 44×44. Enable reduced motion and assert computed transition duration 0s. Assert exact existing link hrefs and presence of an explicitly labeled Mở ChatGPT handoff; no synthetic progress.
- [ ] Run `npx playwright test tests/playwright/pwa-shell.spec.cjs --config=playwright.config.cjs`; expect failing tests before code.
- [ ] Implement accessible native links/buttons, hash state, readable navy/gold glass styling, responsive safe areas, no ongoing animation. Use two CSS transition properties only (opacity/transform); no library.
- [ ] Re-run tests, screenshot phone and desktop, visually inspect; fix clipping, touch targets, contrast. Commit scoped files.
- [ ] Add manual WebKit configuration for the spec in an isolated temporary config (do not modify existing config); use iPhone 13 simulator profile and record simulated not physical. If required package/browser missing, report exact reason; do not claim pass.

### Task 2: Installability and safe offline behavior

**Files:** Create `03_KNOWLEDGE_GRAPH/app/manifest.webmanifest`, `sw.js`, `icons/icon-192.png`, `icons/icon-512.png`; modify app/index.html and app/app.js; add tests to pwa-shell.spec.cjs.
**Interfaces:** manifest name SÁCH TRỜI, short_name SÁCH TRỜI, start_url ./index.html, scope ./, display standalone, theme/background #081426. Register `./sw.js` with `scope: './'`. `CACHE_NAME = 'sach-troi-pwa-shell-v1'`; allowlist: ./index.html, ./app.css, ./app.js, ./manifest.webmanifest, ./icons/icon-192.png, ./icons/icon-512.png. Every intercept is GET, same origin, exact allowlisted resolved URL in app scope; ignore all other requests, including authenticated endpoints and query strings. Activation deletes caches only with prefix sach-troi-pwa-shell- except current.
- [ ] Add failing test `manifest and icons`: fetch JSON; assert display/start/scope values, PNG signatures and IHDR dimensions 192/512; check HTML link rel manifest and apple-touch-icon. Test `offline shell and isolation`: wait service worker ready and controlled page, inspect named cache keys are exactly allowed app-shell URLs and no external/API route, set browser context offline, reload, verify Hôm nay still visible and offline status appears; existing tool links remain labeled as requiring connection. Seed unrelated cache, verify activation does not delete it. Test non-allowlisted GET and POST bypass without caches on a local same-origin instrumented test route, not production endpoint.
- [ ] Run test suite expecting new PWA checks fail.
- [ ] Create original icon assets at exact dimensions (original navy/gold celestial emblem), manifest, apple meta/link. Implement allowlist-only scoped shell precache/fetch/activation. App renders network status based on online/offline events, no data writes, external handoffs require network.
- [ ] Re-run Playwright tests, check cache keys, offline reload, navigation and no scope leakage. Verify files are present and icons valid PNG. Commit scoped.
- [ ] Run relevant existing static checks and verify changed-path allowlist; compare main hashes to show pre-existing app/Worker/learning records unmodified. No deployment.

### Task 3: Review and handoff

- [ ] Gather commit, diff, exact test commands/output, viewport screenshots, iOS emulation status, limitations. Confirm no secret/personal records and no extra paid service or dependency. Check each spec criterion.
- [ ] Independent review of changed branch before merge; address defects, retest. Open draft PR to main linked #340, leaving production deployment untouched. Include instructions to install from Safari after an approved merge and request owner review for deployment.
- [ ] Owner on real iPhone: open published URL after explicit deployment approval, Add to Home Screen / Open as Web App, open icon, navigate four tabs, return from existing tool, verify login behavior, refresh and offline shell. Report results, do not declare physical-device pass if unavailable.

## Scope deferred
Direct AI/MCP calls, embedded question bank and FSRS, persistent learning progress, authenticated offline study, unification of all existing services, background notifications: separate integration phases only after verification of authorized free interfaces. Do not silently build additional storage or charge APIs.
