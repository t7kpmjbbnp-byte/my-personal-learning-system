# SÁCH TRỜI Core Registry v1

A dependency-free, Node.js standard-library registry for engineering tools and specialist cores. This is separate from the existing Repository Registry dashboard: that dashboard inventories repositories and tools; this module describes runtime eligibility, capabilities, and permission boundaries.

## Scope

- Inventory REA, GitNexus, Graphify, and future specialist cores.
- Validate unique IDs, versions, roles, and permission profiles.
- List current integration states.
- Check whether a capability is allowed for a core.
- Default deny. This registry does **not** execute tools, install packages, start servers, access the network, or write to the learner data store.

## Requirements

- Node.js 22 or newer.
- No npm install, external package, API key, or paid service.

## Run

From this directory:

```powershell
node .\core-registry.mjs list
node .\core-registry.mjs validate
node .\core-registry.mjs check rea readLab
node .\core-registry.mjs check rea network
```

The final command must report DENY.

## Initial records

- REA Agents 7.0.0: package inspected; adapter and sandbox not verified; not integrated.
- GitNexus: candidate specialist for repository/code relationship analysis; current machine installation/runtime not verified here.
- Graphify: candidate specialist for graph-based repository analysis; current machine installation/runtime not verified here.

Licenses, exact versions, platform compatibility, and benchmark evidence must be revalidated against each upstream release before installation. REA's package-level MIT declaration does not relicense bundled third-party components or commercial reverse-engineering products.

## Permission boundary

Allowed in the initial policy:
- Read an isolated LAB copy.
- Write reports under the isolated LAB reports directory.

Denied by default:
- Read or write the main repository through an automated core.
- Network access.
- Execute target code.
- Install dependencies.
- Modify learning records, Topic State, Event Log, question bank, Notion, Worker, secrets, or production deployment.

A `check` result is a policy decision only. It is not an OS sandbox, process isolation, authentication system, or enforcement hook for external tools. Do not connect a tool executor until those controls are implemented and independently tested.

## State lifecycle

`discovered → evaluated → lab_pending → testing → verified → approved → active`

No automatic transition to `approved` or `active`. `disabled` and `rejected` are terminal until a human-reviewed registry change.

## Safety

This module is engineering metadata only. It must never import, read, update, or infer learner progress. No Worker deployment, Notion write, or production integration is part of this pilot.
