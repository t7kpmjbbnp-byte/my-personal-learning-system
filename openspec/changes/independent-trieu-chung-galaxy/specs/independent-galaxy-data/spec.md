# Capability: independent-galaxy-data

## Purpose
Allow each SÁCH TRỜI galaxy to own its curriculum, satellite catalog, source map, and source-coverage report while sharing the Universe Engine.

## ADDED Requirements

### Requirement: Symptom curriculum is independently stored
The system SHALL load Triệu chứng học tiêu hóa satellite definitions from a dedicated curriculum file and SHALL NOT read them from the CLS satellite catalog.

#### Scenario: Open a symptom mother planet
- GIVEN the symptom curriculum file is valid and loaded
- WHEN a learner opens any of the eight symptom mother planets
- THEN the planet displays its own three catalog satellites unless saved lesson records already exist
- AND no satellite definition is sourced from the CLS catalog

### Requirement: Source maps are isolated
The system SHALL maintain a distinct source map for each galaxy.

#### Scenario: Both source maps load
- GIVEN CLS and symptom source maps are valid
- WHEN the source integration initializes
- THEN CLS source lookups use only CLS notes
- AND symptom source lookups use only symptom notes

#### Scenario: One source map fails
- GIVEN the CLS source map returns an HTTP or validation error
- WHEN the symptom source map loads successfully
- THEN symptom source notes remain available
- AND the CLS error is isolated to CLS
- AND the reverse condition behaves symmetrically

### Requirement: Coverage reports are isolated
The system SHALL resolve satellite coverage against the coverage report belonging to the satellite's galaxy.

#### Scenario: Inspect a symptom satellite
- GIVEN a symptom satellite has a direct note mapping in the symptom source map
- WHEN its source coverage is rendered
- THEN the symptom coverage report is queried
- AND CLS coverage is never used as a fallback

### Requirement: Legacy provenance aliases preserve stable progress IDs
The system SHALL reconcile legacy source-map aliases without renaming learner topic or satellite progress IDs.

#### Scenario: Resolve the legacy abdominal-pain alias
- GIVEN a source note references trieuchung.symptoms.au-bung
- WHEN the runtime looks up the canonical topic trieuchung.symptoms.dau-bung
- THEN the note is returned for that canonical topic
- AND legacy satellite source references are matched to canonical runtime satellite IDs
- AND existing learner progress IDs and histories remain unchanged

### Requirement: Existing CLS behavior is preserved
The system SHALL retain existing CLS catalog, source-map, coverage, and progress behavior.

#### Scenario: CLS source integration regression
- GIVEN the CLS source map and coverage files are valid
- WHEN a learner opens a CLS topic or satellite
- THEN its source links and coverage are identical in meaning to the current behavior
- AND symptom data is not included

### Requirement: Shared navigation remains shared
The system SHALL keep one Universe Engine and shared 3D navigation for all galaxies.

#### Scenario: Navigate between galaxies
- GIVEN a learner moves between CLS and symptom galaxies
- WHEN they open mother planets and satellites
- THEN the shared navigation works without crossing domain source or progress boundaries
