# Obsidian exam vault — SÁCH TRỜI

Task-ID: ST-EDU-OBSIDIAN-001 · Issue #312. Isolated pilot.

Source: https://github.com/obsidianmd/obsidian-skills/tree/9c9560a870fd490b0e1a847f2c8401a50e2d931d
Verbatim pinned Markdown, Bases and JSON Canvas skills and references. MIT notice in LICENSE.upstream. No new runtime dependency, CLI, headless sync or plugin enabled.

## Workflow: Nội cơ sở RHM CTUMP
1. Capture one permitted web question or image, source URL, selected answer if available. A web question is unverified practice unless official exam provenance is established. Never bypass access controls or bulk-copy protected question banks.
2. Apply .agents/skills/sach-troi-tutor/SKILL.md and AI Assistant Contract: one MCQ per turn, hints before answer, direct explanation on request, distractor analysis, independent transfer question. Separate source facts, interpretations and uncertainty.
3. Resolve canonical Topic ID and source record; if unknown leave blank for review. Deduplicate concepts and questions; never invent IDs, pages, answers or evidence.
4. Use private vault Question and Concept templates, wikilinks, Bases filters and Canvas for verified relationships. Label original exam, web practice and generated variants separately.
5. Notion/Worker remains authoritative for Topic State/Event Log. Obsidian is a derived study view, not a second progress store. Never upload real learner records, private sources or protected questions to this repository. No automatic mastery or sync.
6. If authorized persistence is unavailable, say not saved and provide exact pending record. Preserve historical events.

## Setup and acceptance
In a PRIVATE Obsidian vault, create the root folders `Templates/` and `Questions/`:
- Copy `templates/Question.md` and `templates/Concept.md` to `Templates/`. If you enable Obsidian's built-in Templates plugin, set its template folder to `Templates`. Keep blank templates out of `Questions/`.
- Copy `templates/Questions.base` and `templates/Workflow.canvas` to the vault root. Enable built-in Bases and Canvas if desired.
- Create question notes under `Questions/` (subfolders are fine). The Base requires both `record_type: question` and a location inside that folder. Notes in Templates or elsewhere stay out of the table, even when they have the same frontmatter. If you choose a different questions folder, update `file.inFolder("Questions")` in the Base.
- In a private test vault, create one test question in `Questions/`, put a copy outside it, and open `Questions.base`. Expect only the in-folder note, not the outside copy or blank template. Check backlinks/Bases/Canvas on the real device before using it to study.

Review permitted Web Clipper captures manually. Official plugin: https://chatgpt.com/plugins/plugins_6aee4fde227881919d61b034b1c31096 (account availability not confirmed). Verify upstream files, MIT notice and PR diff; verify canonical records untouched. Independent review before merge; no Worker deployment, secrets, live API or sync installation. This pilot is not production integration or device acceptance.
