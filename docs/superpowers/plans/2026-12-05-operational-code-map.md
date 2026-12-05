# Operational Code Intelligence Map Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing SÁCH TRỜI command center a source-backed operational map and expose code intelligence to JCode without adding unnecessary services or visual complexity.

**Architecture:** Keep `command-center.html` as the primary map; use Graphify as the baseline evidence engine and add a small pure-JS adapter for its real graph schema. Generate a self-contained HTML artifact in CI, keep the raw Graphify viewer as an advanced view, and prepare local stdio MCP integration for JCode. Benchmark Atlas and repo-graph-mcp before selecting a long-term agent engine.

**Tech Stack:** Python 3.12, Graphify, vanilla JavaScript, Node built-in test runner, Playwright Chromium, JCode MCP stdio.

**Spec:** `docs/superpowers/specs/2026-12-05-operational-code-map-design.md`

## Global Constraints

- Do not merge to `main` or deploy GitHub Pages / Cloudflare Worker.
- Do not modify learning progress, Notion state, credentials, or source PDFs.
- Do not require paid APIs or upload private code.
- Keep the default UI workflow-oriented; advanced code graph details remain secondary.
- Treat absent Graphify evidence as unknown, not as proof of no dependency.
- Pin all third-party versions; do not upgrade Graphify from 0.9.124 until regression checks compare 0.9.126.
- JCode MCP must use local stdio; preserve manual approval.

## Review Focus

- Graphify nodes with `source_file` but no `type` must still show the correct file path.
- Graphify links with object endpoints or missing endpoint nodes must not corrupt the map.
- Multiple symbols in the same source file must be aggregated without duplicate file counts.
- `INFERRED` relations must remain visibly distinct from `EXTRACTED` relations.
- A component whose declared source files are absent from the graph must show incomplete coverage, not zero impact.

---

### Task 1: Graphify schema adapter and tests

**Files:**
- Create: `03_KNOWLEDGE_GRAPH/graphify-code-intelligence.js`
- Create: `tests/graphify-code-intelligence.test.cjs`

**Interfaces:**
- `normalizeGraphifyGraph(graph)` returns normalized nodes, links, node lookup, and graph metadata.
- `analyzeComponentFiles(filePaths, normalizedGraph, options)` returns coverage, symbols, direct dependencies, direct dependents, relation counts, and evidence status.
- `sourceUrl(repoUrl, commitSha, sourceFile, sourceLocation)` returns a GitHub permalink with a line anchor.

- [ ] **Step 1: Write failing tests** for actual Graphify field names, object endpoints, duplicate symbols per file, cross-file calls/imports, confidence distinction, missing files, and line permalink.
- [ ] **Step 2: Run** `node --test tests/graphify-code-intelligence.test.cjs`; expected: FAIL because the adapter does not exist.
- [ ] **Step 3: Implement** the pure adapter. Ignore `contains` and `method` only for cross-file dependency summaries; keep all relations in normalized graph data.
- [ ] **Step 4: Run** `node --test tests/graphify-code-intelligence.test.cjs`; expected: all tests PASS.
- [ ] **Step 5: Commit** `feat: add Graphify code intelligence adapter`.

### Task 2: Enrich the existing command center

**Files:**
- Modify: `03_KNOWLEDGE_GRAPH/command-center.html`
- Modify: `tests/graphify-code-intelligence.test.cjs` or create `tests/playwright/command-center-graphify.spec.cjs`

**Interfaces:**
- The inspector reads `window.SACH_TROI_GRAPHIFY_DATA` when present.
- Component source paths continue to come from the existing `N[*][10]` source-file list.
- The code-intelligence section is collapsed by default and appears only when Graphify data is present.

- [ ] **Step 1: Write a browser test** that selects a known component and asserts coverage, dependency/dependent labels, evidence state, and exact source permalink.
- [ ] **Step 2: Run** the targeted Playwright test; expected: FAIL because the inspector has no Graphify section.
- [ ] **Step 3: Add** a compact “Code intelligence” inspector section with mapped/unmapped file counts, symbols, direct dependencies/dependents, line links, and an advanced-view link.
- [ ] **Step 4: Run** the targeted Playwright test at desktop and 390px viewport; expected: PASS without obscuring the existing component inspector.
- [ ] **Step 5: Commit** `feat: add code evidence to command center`.

### Task 3: Repair the advanced Graphify map adapter

**Files:**
- Modify: `03_KNOWLEDGE_GRAPH/graphify-map.html`
- Modify: `tests/playwright/graphify-map.spec.cjs`

**Interfaces:**
- Graphify nodes read `source_file`, `source_location`, `file_type`, `community`, and `community_name`.
- Graphify edges read `relation`, `confidence`, and `confidence_score`.
- Embedded data uses `window.SACH_TROI_GRAPHIFY_DATA`; file-picker loading remains a fallback.

- [ ] **Step 1: Replace** the old mock schema in the test with a minimal fixture matching actual Graphify JSON.
- [ ] **Step 2: Run** the targeted Playwright test; expected: FAIL on missing path/relation/community assertions.
- [ ] **Step 3: Fix** node/edge normalization, source links, community labels, and embedded-data initialization.
- [ ] **Step 4: Run** the targeted Playwright test; expected: PASS, including duplicate-ID rejection and mobile viewport.
- [ ] **Step 5: Commit** `fix: parse Graphify native graph schema`.

### Task 4: Build a self-contained operational map artifact

**Files:**
- Create: `05_OPEN_SOURCE_LAB/scripts/build_operational_map.py`
- Modify: `05_OPEN_SOURCE_LAB/scripts/run_graphify_code_only_pilot.py`
- Modify: `.github/workflows/graphify-code-only-pilot.yml`
- Modify: `tests/graphify-code-intelligence.test.cjs`

**Interfaces:**
- Build script accepts `--repo-root`, `--graph-json`, `--command-center`, `--advanced-map`, and `--output-dir`.
- It embeds a compact JSON payload in both HTML files and writes build metadata.
- Generated artifacts stay outside the repository checkout.

- [ ] **Step 1: Write failing tests** for safe JSON embedding, exact build commit, code-only filtering, and output files.
- [ ] **Step 2: Run** the tests; expected: FAIL because the builder does not exist.
- [ ] **Step 3: Implement** the builder and include the command center, advanced map, native Graphify viewer, graph JSON, report, and metadata in the artifact.
- [ ] **Step 4: Run** unit and browser tests; expected: PASS with no manual graph upload.
- [ ] **Step 5: Commit** `feat: package self-contained operational graph map`.

### Task 5: JCode MCP setup and candidate audit

**Files:**
- Create: `05_OPEN_SOURCE_LAB/docs/CODE_INTELLIGENCE_ENGINE_AUDIT_2026-12-05.md`
- Create: `05_OPEN_SOURCE_LAB/docs/JCODE_GRAPHIFY_MCP_SETUP.md`
- Create: `05_OPEN_SOURCE_LAB/windows/Setup-Graphify-JCode-MCP.ps1`
- Modify: `05_OPEN_SOURCE_LAB/core-registry/cores.json`

**Interfaces:**
- The setup script installs a pinned Graphify MCP environment in an isolated local virtual environment, builds the code-only graph outside tracked source, backs up the existing JCode config, and adds a local stdio server while preserving all existing servers.
- The setup script never enables HTTP transport, auto-approval, or a remote service.
- The audit records license, version, supported languages, platform, local/API requirements, unique capability, limitations, and evaluation status for each candidate.

- [ ] **Step 1: Write tests** for registry data and PowerShell config merge behavior (existing servers preserved; backup made; no duplicate server overwrite without confirmation).
- [ ] **Step 2: Run** the relevant validation tests; expected: FAIL until the audit and setup script exist.
- [ ] **Step 3: Add** the setup guide/script and record Atlas, repo-graph-mcp, Code System Graph, Codebase Graph MCP, OpenFlowKit, CodeFlow, and GitDiagram as candidates with evidence-based limitations.
- [ ] **Step 4: Run** JSON validation, PowerShell parser validation, and the existing open-source lab checks; expected: PASS.
- [ ] **Step 5: Commit** `docs: audit code intelligence tools and JCode MCP setup`.

## Final Verification

- Run all new Node tests.
- Run the Graphify full-repository workflow on the isolated branch.
- Run the targeted Playwright tests on Chromium at desktop and mobile sizes.
- Inspect the generated artifact and verify it contains the embedded graph and both map views.
- Verify the JCode setup script parses and preserves existing configuration; do not run it against the user's machine.
- Confirm no changed files touch learner progress, Worker deployment, secrets, or Notion data.
- Confirm the branch is not merged and no deployment ran.
