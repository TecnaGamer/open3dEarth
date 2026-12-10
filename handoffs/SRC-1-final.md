# SRC-1 final: terms records for the MAPS-1 open sources (2026-12-09)

## Done
- `compiler/terms/registry.json`: 17 new records, all `status: REGISTERED`, `sources: []` with a reserved source prefix each.
  Class A: us.usda.naip-nd-2024, org.naturalearthdata, com.polyhaven, com.ambientcg, gov.nasa.nasadem-v001, gov.usgs.landsat,
  de.nrw.geobasis-open. Class B: esa.worldcover, com.microsoft.global-ml-building-footprints, org.gebco.grid, org.wri-meta.chmv2,
  fi.helsinki.3d-mesh, com.foursquare.os-places, eu.copernicus.dem-glo30, eu.copernicus.dem-glo90, com.google.open-buildings,
  com.mapillary. Each has licence_name, licence_url, licence_quote {text, url, accessed, read_by}, licence_class, accessed,
  attribution, required_notices, permissions {offline_compile, derived_assets, redistribute_compiled}, unproven [{item, blocks}],
  scope, evidence. All 15 existing records got `status` (IN_USE; us.md.imap-imagery-2023 EXCLUDED).
- Copernicus GLO-30 and GLO-90: Art. 6(a) notice, 6(b) modified-data notice, 6(c) liability sentence, 6(d), 6(e) flow-down copied
  verbatim from the licence PDFs (text via pdftotext) into required_notices and the attribution rules' mandatory list.
- Owner decisions: com.mapillary carries `decision` (Terms s.12, effective 2024-02-15; conditions; s.11 logo + link; s.5.1);
  derived_assets NO (image adaptations, share-alike). org.osm@1 got `decision` (ODbL approved 2026-12-09, packaging design pending)
  and an updated decision_status; attribution.json org.osm gained unresolved ODBL_PACKAGING_DESIGN.
- `compiler/terms/attribution.json`: a rule per new record (publisher, mandatory for B / courtesy for A, links, unresolved = the
  record's UNPROVEN items).
- `compiler/terms.py`: `check_record` called from `TermsRegistry.load`: status required; evidence labels from AGENTS.md set;
  REGISTERED/UNPROVEN records need the catalogue fields; a permission listed in an unproven item's `blocks` cannot be granted;
  UNPROVEN or class C/D grants nothing; UNPROVEN governs no source; REGISTERED only A/B; B needs attribution and conditional
  redistribution; A has attribution_required false.
- `compiler/tests/test_src1.py` (7 tests, 22 invalid-record mutations). Fail-first: before the validator all 22 mutations loaded
  and 2 tests errored. After: OK. Also OK: test_attr1 (25), test_rev4 (29), test_fact1 (11), test_evidence (7), test_geodesy (18),
  test_bergen (15), test_m3v2 (9), test_crash (3). check_public_text.py clean on all files written.
- docs/DATA_LICENSING.md: short "Registered, not yet used" section.

## Licence pages re-read (WebFetch 2026-12-09)
All readable: WorldCover, Microsoft README, data.gov NAIP, Natural Earth, Poly Haven, ambientCG, GEBCO terms, CHMv2 AWS record,
Helsinki 3D, Foursquare OS Places, Open Buildings, USGS Landsat FAQ, NASA NASADEM record, Mapillary Terms (readable this time),
GLO-30 PDF, ESA consolidated PDF (GLO-90 Art. 4/6), NRW licence PDF. Not re-read (adjudicator reading carried, marked in read_by
or evidence): Mapillary help page (CC BY-SA quote), NAIP North Dakota 2024 metadata, CDLA text, GovData dl-de/zero page, NRW mesh guide.

## Caveats / open
- ambientCG had no earlier terms record (only mentions in materials.py, beamng/road.py, DEMO-7); created, not duplicated.
- No record ended as status UNPROVEN: the adjudication classed all requested sources A/B; UNPROVEN points are recorded per record
  (e.g. GLO-90/30 flow-down design and owner approval in pending_owner_decisions, NAIP other state-years incl. Maryland not covered,
  Helsinki vintage mapping, Foursquare categories claim, GEBCO exact citation, NASADEM label discrepancy) with blocks [] because
  the adjudicator did not make them licence blockers. Mapillary derived_assets is NO.
- Registry digest changed: existing compiled releases need recompiling before attribution.build (TERMS_REGISTRY_MISMATCH).
- org.osm stays version 1 (decision text added, licence terms unchanged).
- attribution.py LICENCE_URLS knows none of the new licence ids (CDLA, Apache, CC-BY-SA, DL-DE-ZERO, LicenseRef-*): a build using
  them fails closed with LICENCE_UNKNOWN until an adapter task adds them. attribution.py also promotes a registry `attribution`
  string to mandatory even for class A (pre-existing behaviour).
- Acquisition routes needing accounts (CDSE, Earthdata) are noted, not used. Not legal advice. Nothing committed.
- Unrelated working-tree changes from another task (beamng build/facade/run, matlib, TEX-1) were not touched.
