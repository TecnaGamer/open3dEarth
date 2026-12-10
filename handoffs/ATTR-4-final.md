# ATTR-4 final (implementer, Claude Opus, 2026-12-09). Not committed.

`<data>` = the private data root. Design note: compiler/DESIGN_ATTR4.md. Checkpoint: handoffs/ATTR-4-1.md.
Changed: compiler/attribution.py, compiler/cli.py (`--distributable`), compiler/terms/registry.json (+ snapshot
69b015f7...json), compiler/terms/attribution.json, docs/DATA_LICENSING.md. New: compiler/tests/test_attr4.py,
compiler/DESIGN_ATTR4.md. Not touched: beamng adapter, G6, validate/policy, raw data, sidecars.

## 1. Baltimore terms record (PUBLISHED, read 2026-12-09)
- Dataset: the 1472 OPEN facts cite source key `baltimore_rp` (fact ids `baltimore_rp:BLOCKLOT ...`; record
  `place_evidence.BALT_SOURCE`, file real_property.json). The raw manifests (PLACE-1 south, PLACE-3 north) show queries
  on `baltegis.baltimorecity.gov/.../CityView/RealProperty_OB/MapServer/0`, i.e. layer "Property Information". The
  research note (LICENCES_BALTIMORE.md 1.3) puts it in the Open Baltimore catalogue.
- Licence re-read (WebFetch):
  - ArcGIS item 64110b108565433d8da40dd0e422064e ("Real Property Information", owner baltimore_city, public):
    licenseInfo "This work is licensed under a Creative Commons Attribution 3.0 Unported License." It links
    https://creativecommons.org/licenses/by/3.0/. accessInformation is "City of Baltimore". Its url is
    .../CityView/RealProperty_OB/FeatureServer.
  - City Code art. 1 section 9-8(b) (Ord. 16-463): "no restrictions on copying, publishing, further distributing,
    modifying, or using the data for any non-commercial or commercial purpose".
  - catalog.data.gov "Real Property Information": publisher Baltimore City, licence CC BY 3.0, landing page
    data.baltimorecity.gov/datasets/64110b..._0.
- Record `us.md.baltimore-city.real-property@1`:
  - REGISTERED, CC-BY-3.0, class B. Credit "City of Baltimore". All three permissions YES_WITH_CONDITIONS.
  - fact_class OPEN. One CC BY 3.0 s.4(b) notice.
  - UNPROVEN, blocking nothing:
    - MapServer vs FeatureServer endpoint, same data DEDUCED;
    - the portal page answered with its title only, so the listing was read through data.gov.
  - The decision field states that the owner's approval was relayed by the coordinator and not verified by me.
- CC-BY-3.0 was added to the SPDX table in attribution.py.

## 2. Facade-fact credits (attribution.py)
- `facts_from_report` reads `facades.buildings[].observed` and `facades.observations.{sources,credits}` from the
  build report, read once. The report sha256 is pinned in the manifest.
- `_facts`: the keys come from the fact ids. Each key goes through `fact_sources` in attribution.json to one record,
  pinned to the sha256 of the reviewed source record. Fail-closed codes:
  - FACT_SOURCE_UNKNOWN / UNREVIEWED / UNDECLARED / MISSING;
  - FACT_CREDITS_INCONSISTENT;
  - FACTS_MALFORMED.
- Reviewed mappings:
  - baltimore_rp -> the new record;
  - mapillary -> com.mapillary@1;
  - md_parcels -> us.md.imap-cama@1 (DEDUCED: same Parcel Points layer; the facts stay PRIVATE);
  - md_cama -> us.md.imap-cama@1;
  - osm -> org.osm@1.
- Records used only by facts are read from the current registry. org.osm@1 stays pinned to the release registry.
- Per-fact credits (the 32 Mapillary creator lines) go in at their record's duty.
- `distribution_blockers` covers PRIVATE facts, a record that does not grant redistribute_compiled, a record whose
  fact_class is not OPEN, and REPORT_RELEASE_MISMATCH. `--distributable` refuses with NOT_DISTRIBUTABLE. The status
  stays BLOCKED.

## 3. ATTR-3 cheap items
- Pins:
  - Each upstream entry now carries `sidecar` (sha256 of its sidecar bytes), so an edited upstream sidecar changes the
    manifest. Tested; a changed payload claim still fails UPSTREAM_CHANGED.
  - Direct inputs record their bound sidecar digest.
  - The release format is unchanged.
- `credit_aliases` (exact strings, reviewed):
  - OSM: 3 wordings collapse to "© OpenStreetMap contributors (https://www.openstreetmap.org/copyright)". The ODbL
    line stays.
  - USGS: 3 wordings collapse to "U.S. Geological Survey, 3D Elevation Program (3DEP)".
  - "State of Maryland" collapses to the record wording.
  - Safety rules:
    - the target must be stated by a used record or its rule (ALIAS_UNANCHORED);
    - no alias chains;
    - duty is never lowered;
    - manifest source records stay verbatim.

## 4. Tests (LOCAL-MEASURED; flock + nice 19 + `-I -B`, O3E_TEST_TMP set)
- Passed: attr1 25, attr2 18, attr4 10 (new), rev4 29, fact1 11, src1 7, evidence 7, kerb1 14, place2 23, pier1 17.
  All OK.
- Fail-first: test_attr4 run against HEAD code (with the new registry and rules) gave 9 errors and 1 failure out of
  10.

## 5. Real NOTICE, level o3e_fellspoint_12 (LOCAL-MEASURED, deterministic: a rerun is byte-identical)
- Command: `compiler attribution --release <data>/out/attr3/fells_compile/releases/9aab6865... --region
  compiler/real/regions/fellspoint_place3_pier1.json --build-report <data>/out/tex1/build_report.json`.
- Outputs:
  - `<data>/out/attr4/notice_level12`: ATTRIBUTION.txt 9b3ee5c3..., manifest cb884e47.... The same bytes are in
    notice_level12_rerun.
  - Release-only NOTICE: notice_release.
  - `--distributable` refused, as intended: notice_level12_distributable is empty.
- Contents:
  - The Baltimore credit and the CC BY 3.0 notice.
  - The MD iMAP acknowledgement.
  - The Mapillary s.11 logo-and-link notice, plus s.12, s.5.1 and the 32 creator credits.
  - One OSM wording and one USGS wording.
  - 3 blockers:
    - REPORT_RELEASE_MISMATCH: level 12 was built from 342b8ba8, which ATTR-3 found payload-identical;
    - mapillary: 189 PRIVATE facts;
    - md_parcels: 282 PRIVATE facts.

## Open / residual
- Level 12 is not distributable until the Mapillary and md_parcels facts become OPEN (or are dropped) and the level is
  rebuilt from 9aab....
- Only the level 12 source records and the FACT-1 cama_source() record are reviewed. Other levels' records fail closed
  until someone adds them.
- Per-term lists do not include sidecar wordings (ATTR-1 shape).
- Not legal advice. Needs review by a different model family. check_public_text: all new and changed files are clean,
  apart from the 3 home-path hits in cli.py that are already in HEAD.
