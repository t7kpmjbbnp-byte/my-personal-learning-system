# Galaxy isolation audit — 2026-12-02

## Scope and evidence

Code/data contract audit of the two digestive teaching galaxies in `universe.html`. This is not a claim that all medical content has been clinically validated or that production data has been migrated.

| Boundary | CLS Tiêu hóa | Triệu chứng học tiêu hóa |
|---|---|---|
| Runtime galaxy ID | `cls` | `trieuchung` |
| Curriculum/catalog file | `cls_tieu_hoa_satellites.json` | `trieu_chung_tieu_hoa_curriculum.json` |
| Mother topics | 17 | 8 |
| Satellites | 57 | 24 |
| Source-map file | `cls_tieu_hoa_source_map.json` | `trieu_chung_tieu_hoa_source_map.json` |
| Source records | 38 | 8 |
| Coverage file | `cls_tieu_hoa_coverage.json` | `trieu_chung_tieu_hoa_coverage.json` |

Counts are repository data counts, not claims of source completeness or learner mastery.

## Runtime dependency map

```text
curriculum[] (galaxy id + group id + topic label)
  └─ topicId(g, gr, label)
       └─ "<galaxy>.<group>.<normalized-topic>"
            └─ state.topics[topicId]                 (per-topic learner state)

topicId -> allTopics() -> topic.g.id
  ├─ catalogForTopic()      -> galaxyCatalogs[galaxyId]
  ├─ sourceMapForTopic()    -> sourceMapsByGalaxy[galaxyId]
  └─ coverageMapForTopic()  -> coverageMapsByGalaxy[galaxyId]

loadGalaxyCatalog(galaxyId, file, validator)
loadGalaxySourceData(galaxyId, sourceFile, coverageFile, expectedSourceId, counts)
  └─ each loader writes only its own galaxyId slot
```

## Confirmed safeguards

- Runtime topic IDs include galaxy ID and group ID; learner topic records are read through `state.topics[id]`.
- Catalog, source-map and coverage registries are keyed by galaxy ID.
- The two source-data loaders validate distinct source IDs and expected record/satellite counts.
- App snapshot writes pass the full topic ID as `topicId`; Event Log reads query by that same ID. The Worker queries Topic State by exact Topic ID and Event Log by exact Topic ID.
- Existing Worker test `sync-worker/test/topic-state-ambiguity.test.js` proves duplicate Topic State IDs block reads, snapshot writes, and event writes with HTTP 409 and zero Notion writes.
- Existing tests verify catalog separation, source/coverage namespace prefixes, and symmetric fetch-failure isolation.
- PR #241 fixes a confirmed presentation defect: the eight symptom source records share one Notion index destination and should not be rendered as eight distinct pages.
- PR #242 aligns stale CLS curriculum visual-review metadata with its separate source audit; visual page review is not clinical validation.

## Remaining risks / not yet proven

- The new runtime contract test checks the map's snapshot-write and Event Log-read paths; other sync clients and historical records still need a broader audit.
- It does not prove historical production records contain no legacy aliases or collisions.
- No production migration, Worker write, or live learner-state mutation was performed.
- Automated tests do not replace manual inspection on the physical iPhone and Windows laptop.
- The symptom source map has eight logical sections pointing to one index page; page-level traceability still needs review.

## Regression contract

The test suite constructs two topics with the same display label in different galaxies and verifies:
1. IDs remain distinct and galaxy-prefixed.
2. Reading each ID returns only that topic's own progress.
3. Source-map and coverage lookups route to the correct galaxy-specific datasets.

## Next work

1. Audit sync/Event Log read-write paths for stable galaxy-scoped topic IDs without changing production data.
2. Review topic-to-source/page locator mapping for both galaxies.
3. Continue P3 geometry, hitbox, orbit, fullscreen and motion review; distinguish automated browser emulation from physical-device measurements.
