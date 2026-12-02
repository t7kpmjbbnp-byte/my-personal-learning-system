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
- [ ] Runtime catalog extraction and isolated loaders implemented.
- [ ] Automated tests pass for all required scenarios.
- [ ] GitHub Pages build/deploy validation passes without deploying production data.
