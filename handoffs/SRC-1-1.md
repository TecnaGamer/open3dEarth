# SRC-1 checkpoint 1 (2026-12-09)

Done: read AGENTS.md, maps1 FINAL/codex-r2/compare-r1 (relevant rows), USER_DIRECTIVE_2026-12-09_maps_sources.md, compiler/terms.py,
registry.json, attribution.json, attribution.py, related tests. Re-read licence pages with WebFetch (all 2026-12-09):
WorldCover, Microsoft footprints README, data.gov NAIP record, Natural Earth, Poly Haven, ambientCG, GEBCO terms, CHMv2 (AWS registry),
Helsinki 3D, Foursquare OS Places, Google Open Buildings, USGS Landsat FAQ, NASA NASADEM record, Mapillary Terms (readable: effective
2024-02-15, s.11, s.12, s.5.1), Copernicus GLO-30 licence PDF and ESA consolidated PDF (GLO-90 Art. 4 and 6) via pdftotext,
NRW Geobasis licence PDF (dl-de/zero 2.0 sentence). Not re-read: NAIP North Dakota 2024 metadata, CDLA text page, GovData dl-de/zero page.
No ambientCG terms record existed (only mentions in compiler/real/materials.py, adapters/beamng/road.py, DEMO-7 handoff).

Plan (in progress): `status` on every registry record (IN_USE | REGISTERED | UNPROVEN | EXCLUDED); catalogue records (REGISTERED,
UNPROVEN) need licence_name, licence_url, licence_quote{text,url,accessed,read_by}, licence_class A-D, accessed, permissions
{offline_compile, derived_assets, redistribute_compiled}, unproven[{item, blocks}]; validator in compiler/terms.py TermsRegistry.load;
tests in compiler/tests/test_src1.py written first (fail-first). Mapillary record with owner decision; org.osm gets the ODbL decision.

Continuation: write test_src1.py, add records, run tests (expect fail), implement validator, run test_src1/attr1/rev4/fact1/evidence.
