# Requirement-quality checklist

- [x] User outcome and scope are explicit.
- [x] Shared engine versus independent data boundary is explicit.
- [x] Existing topic and satellite progress IDs are protected.
- [x] Source provenance and verification status are preserved.
- [x] Source-map and coverage failure isolation are testable.
- [x] CLS regression behavior is explicitly required.
- [x] Mobile/desktop navigation compatibility is covered.
- [x] Rollback is reversible and does not require data restoration.
- [x] No external service, paid dependency, or Worker deployment is introduced.
- [x] Runtime catalog extraction and isolated loaders implemented.
- [x] Automated tests pass for catalog/source isolation, symmetric fetch-failure isolation, stable IDs, and CLS regression.
- [ ] GitHub Pages production deployment and device-level browser acceptance (intentionally deferred until release approval and device access).
