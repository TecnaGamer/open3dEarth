# ATTR-4 checkpoint 1 (implementer, Claude Opus, 2026-12-09). Not committed.

Done:
- registry.json: new record us.md.baltimore-city.real-property@1 (REGISTERED, CC-BY-3.0, class B). Licence re-read
  2026-12-09 on the ArcGIS item 64110b108565433d8da40dd0e422064e (licenseInfo CC BY 3.0 Unported), City Code 9-8(b)
  and the data.gov harvest record. Snapshot written to compiler/terms/snapshots/.
- attribution.json: Baltimore rule, `fact_sources` (key -> terms, pinned source record digests), `credit_aliases`.
- attribution.py: facts_from_report, _facts, fact credits, distribution_blockers, `distributable` mode, upstream
  sidecar digests, alias collapse; cli --distributable.
- Dry run on <data>/out/tex1/build_report.json: 4 keys resolved, 2 blockers (mapillary, md_parcels PRIVATE).

Remaining: tests (new test_attr4.py), run the related suites, DESIGN_ATTR4.md, real NOTICE into <data>/out/attr4/,
docs/DATA_LICENSING.md note, final handoff.
