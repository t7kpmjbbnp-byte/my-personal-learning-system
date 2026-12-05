# REA — Reverse Engineer Anything

Upstream: https://github.com/morluto/rea
Pinned upstream commit: `639da1a3cf8ec1bf573cc6908db5fc529191d1f7`
Integration mode: Git submodule (isolated open-source tool).

## Purpose
REA is evaluated as a specialist reverse-engineering and artifact-inspection tool. It is not the SÁCH TRỜI task registry, coordinator, or autonomous issue executor.

## Safety boundary
- Keep REA isolated under `05_OPEN_SOURCE_LAB/rea`.
- Do not run untrusted binaries or inspect systems without authorization.
- Do not grant repository write, secrets, deployment, or production-data permissions to REA by default.
- MCP/CLI installation and runtime validation are separate follow-up steps; this submodule entry alone does not install or execute REA.

## Update policy
Review upstream changes, release notes, dependencies, license, and security impact before moving the pinned submodule commit.
