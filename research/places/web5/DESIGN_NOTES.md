# WEB-5 design notes: Mapillary facade facts, pavilion facts and plaza paving in the demo, with credits (2026-12-14)

Labels per AGENTS.md. Written BEFORE the code (invariant-first); section 6 holds the measured results.
Owner decisions: requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, section "(after WEB-4), owner answers":
(a) include the street-photo (Mapillary-derived) facade facts with credits and the Mapillary logo (Terms s.11);
(b) use the pavilion facts and plaza paving inputs, credited as owner-supplied reference observations.
Unchanged: roof colour facts (MD iMAP 3-inch) excluded; privacy zone OFF; the denylist text/address gate stays.
The owner's street address is never written here.

## 1. What the inputs are (LOCAL-MEASURED from the files)
| input | file (data root) | PRIVATE content | sources | recorded terms |
|---|---|---|---|---|
| facade observations | derived/cv9_2026-12-12/ids/facade_observations.json | 519 facts: 199 cite only `mapillary:` ids, 320 (89 floors, 231 wall) cite only `md_parcels:` ids | Mapillary photos read by eye (FELLS-3/4); MD iMAP parcel points | mapillary -> com.mapillary@1 (redistribute_compiled YES_WITH_CONDITIONS); md_parcels -> us.md.imap-cama@1 ("NOT cleared") |
| `--pavilion-facts` | derived/pav1_2026-12-10/pavilion_facts.json (sha256 c263bb03...) | the whole file (licence_class PRIVATE) | project owner's description of two private reference views | none recorded (owner decision: credit as owner-supplied reference observations) |
| `--plaza-paving` | derived/pav1_2026-12-10/paving_spec.json (sha256 7eabdfca...) | the whole file (PRIVATE) | same owner reference views; OSM area geometry | none recorded for the views (same decision); OSM org.osm@1 |

DEDUCED: the owner decision (a) covers the Mapillary facts only. The md_parcels facts (MD iMAP parcel points, record
"NOT cleared") are NOT covered and stay out. The adapter switch `--facade-observations-open-only` is all-or-nothing
(it drops every non-OPEN fact and also applies to the height facts), so it cannot express "Mapillary yes, md_parcels no".

## 2. Root invariant
A non-OPEN fact or input reaches a published site only if (a) the caller accepts it by name (a fact-source key or a
report section) AND (b) ONE reviewed entry in compiler/terms/level_sections.json covers it (fact source: reviewed
source-record digest already pinned by attribution.json + terms record granting redistribute_compiled; section: pinned
input-file sha256 + every source mapped) AND (c) its credits and the terms record's conditions are emitted on the
credits page. Every other non-OPEN mark in the report or the facade layouts still fails the open-only gate, and every
other non-distributable fact still blocks attribution.build(distributable=True).

## 3. Mechanism (ONE per class)
### 3.1 Facade facts: accepted fact-source keys
- Data step (no adapter change): `compiler/web/obs_filter.py` writes a derived observation file that keeps every OPEN
  fact and every fact whose cited non-release ids are ALL of an accepted key (mapillary), drops every other non-OPEN fact
  and removes the sources nobody cites any more (md_parcels). The adapter is run with this file WITHOUT
  `--facade-observations-open-only` (flags-off identity of existing builds: adapter untouched).
- Gate: `scan.open_only_problems(report, layouts, accept=(), accept_fact_sources=())`. With keys named: facts in
  `report.facades.buildings.*.observed` and `layouts.layouts[].observed` whose ids cite only accepted keys are removed
  before the existing walk; `observations.sources[key]` and the PRIVATE credit entries whose source text is only on
  accepted facts are removed; `observations.open_only` may then be false; `height_facts.open_only` may be false only if
  it kept OPEN facts only. Anything else PRIVATE still fails (an md_parcels fact, a mixed-id fact, an unaccepted key).
  Default `()` = the WEB-4 gate unchanged.
- Attribution: `build(..., accept_fact_sources=None)`. A named key needs a reviewed `fact_sources` entry in
  level_sections.json (terms record named the same as attribution.json fact_sources[key]); its PRIVATE facts then do not
  block, if the record grants redistribute_compiled. The manifest gets `accepted_fact_sources` only when keys are named
  (None: byte-identical manifest). Fail closed: FACT_ACCEPT_UNKNOWN (no reviewed entry), FACT_ACCEPT_MISMATCH (entry
  names another terms record than the reviewed mapping).
- compiler/web default `PHOTO_FACT_SOURCES = ("mapillary",)` (CLI `--photo-fact-sources`, `none` = strict).

### 3.2 Pavilion facts and plaza paving: reviewed sections, owner observations
- level_sections.json `sections` gains `pavilions.facts` (report digest key `sha256`) and `plaza_paving` (key
  `spec_sha256`), each pinning its file's sha256. Their source is `{"kind": "owner_observation", "credit": ...}`:
  no terms record and no licence text is invented; the credit says what it is ("project owner's reference observations
  of third-party imagery; imagery provider and terms not recorded"). The plaza's OSM geometry maps to org.osm@1.
- Report sections without attribution lines are allowed only when the reviewed entry declares the owner-observation
  source for that case (`report_attribution: null`); a report that states a line still needs it mapped.
- Dotted section names (`pavilions.facts`) are resolved in the report by one helper used by the scan, build_site and
  attribution. `held` becomes empty.
- compiler/web default `PHOTO_SECTIONS = ("waterfront", "pavilions.facts", "plaza_paving")`.

### 3.3 Mapillary conditions (com.mapillary@1 required_notices + attribution.json rule)
| condition | how it is met |
|---|---|
| attribution "Mapillary contributors, CC BY-SA 4.0 (creator recorded per fact)" + creators | mandatory attribution (existing ATTR-4 fact credits: one line per photo creator and image id) |
| Terms s.11: visibly display the Mapillary logo and link back to the Mapillary homepage | logo from Mapillary's own press kit (the asset s.11 links as "Mapillary logo") on the credits page, linked to https://www.mapillary.com; plus the text link |
| s.12 no re-identification/unblurring; safeguards; incident notice | facts only, no image published (scanner: no image of Mapillary in the site); notice printed |
| s.5.1 published interfaces only | the photos were fetched through graph.mapillary.com (FELLS-3/4 manifests); not a publication condition |
| images/adaptations never redistributed | the site carries facts only; the logo is the brand asset, not an image adaptation |
| CC BY-SA 4.0 licence link, changes indicated | the credits page links the licence; "facts read by eye from the photos" |

### 3.4 Asset statement (before any fetch; dispatch item a)
- Source: https://github.com/mapillary/mapillary_press/releases/download/v0.0.4/logos.zip (the press kit that
  mapillary.com/terms s.11 links as "Mapillary logo"; www.mapillary.com/press-kit "High-resolution logos"). Size
  1,728,942 bytes (GitHub release API). Release note: "Added logo usage guidelines to (a PDF) logos.zip".
- Licence: the repository states NO licence (GitHub API license null; archived). Use right: Mapillary Terms (effective
  2024-02-15) s.11 requires the logo for attribution; s.7 forbids other uses of Mapillary marks without permission. So
  the logo is used ONLY as the s.11 attribution mark, unmodified, linked to the homepage, per the PDF guidelines.
- Kept in its own empty dir <data>/downloads/web5/mapillary_logos/ (sha256 recorded), read with `python -I` only.

## 4. Failure cases
Observation file with an md_parcels fact (scan refuses; attribution blocks); a fact citing mapillary AND md_parcels
(not accepted); the accepted key without a reviewed entry (FACT_ACCEPT_UNKNOWN); terms record changed to forbid
redistribution (blocker); pavilion/plaza file edited after the build (SECTION_SPEC_CHANGED / SECTION_UNREVIEWED);
unregistered photo-fact file (a section not in the table -> SECTION_UNKNOWN; a key not in the table -> refused);
logo asset missing at build time with Mapillary used (build refuses); roof colour still refused (REFUSED_SECTIONS).

## 5. Acceptance
- Fail-first tests compiler/tests/test_web5.py (default gate changes: the WEB-4 HEAD refuses the WEB-5 level).
- Existing suites pass; flags-off identity: adapter, verify, rules registry, export_package untouched; attribution
  without the new arguments byte-identical.
- Real: Fells level rebuilt with the filtered observations + pavilion facts + plaza paving; site under
  <data>/web5/site; browser shots (same camera as web4 01/02) show the Pendry portal arch and 6 columns; pavilion and
  plaza; first view MB / first frame / fps re-measured.

## 6. Results (LOCAL-MEASURED unless labelled)

### 6.1 Implementation notes (deviations from sections 3-4)
- The logo file name in the press kit contains `@2x`, which tools/check_public_text.py reads as an e-mail address in
  credits.json; the table pins a byte-identical copy `downloads/web5/mapillary_logo_dark_2x.png` (sha256 0c367377...)
  instead. The site serves it as `credits/mapillary_logo.png` (720 x 240 px, shown 180 x 60, unmodified, linked to
  https://www.mapillary.com). Asset: logos.zip 1,728,942 B, sha256 932eb1c5043eec9b3b1278f3f101ef39119aff365916cec6dbeefc59c3dd9ada,
  <data>/downloads/web5/mapillary_logos/ (x/ holds the extracted PNGs and "Logo usage.pdf"; read with python -I).
- Logo rule: build.load_logos refuses a site when a used terms record's required notices ask for a logo and no reviewed
  logo entry exists, or when the pinned file is missing/changed. This also applies to the WEB-4 waterfront section
  (com.mapillary@1), which shipped without the logo before.
- Filtered observations <data>/web5/facade_observations_mapillary.json (sha256 5a65e541...): 1638 OPEN + 199 Mapillary
  facts kept, 320 md_parcels facts dropped, md_parcels source removed.
- test_web4: two assertions that pinned the WEB-4 hold were updated (the owner answer superseded them): the table test
  and "plaza_paving unreviewed file" now SECTION_UNREVIEWED (still fail closed; SECTION_UNKNOWN tested with a section
  that has no entry).

### 6.2 Builds
- Level <data>/web5/build_look (build_look.sh): 300.7 s wall, nice 19, heavy lock, single process. Report:
  facades.observations open_only false, facts_kept OPEN 1638 / PRIVATE 199, sources baltimore_rp, mapillary, osm,
  usgs_3dep (no md_parcels); pavilions.facts sha256 c263bb03...; plaza_paving spec 7eabdfca...; no roof_colour;
  height facts OPEN only. Pendry (f-o3e-default-0000000043): floors 2, profile [7.20, 5.76] m, portals 1, columns 6.
- Site <data>/web5/site (site.sh, all defaults + three --section-spec): 33 tiles, 2,212,238 adapter triangles kept,
  0 cut; scans clean (33 tiles, 33 pack tiles, 14 text files); attribution 69 required credits, 7 terms records, no
  distribution blockers; accepted_fact_sources mapillary 189 facts applied; level_sections pavilions.facts,
  plaza_paving, waterfront; logo shipped. 70 MB on disk.

### 6.3 Browser (Chrome, window 2648 x 1307 CSS px, DPR 1.45, visible tab; own serve.py on 127.0.0.1)
Shots research/places/web5/shots/ (BEFORE for the Pendry = research/places/web4/shots/01 and 02, same camera
`#v=107.0,-199.0,4.0,107.0,-226.0,10.0`):
- 01_pendry_front_after_web5.jpg: 2 storeys; the ground-floor portal arch (brick voussoirs, glazed) and the 6 columns
  framing the 5 arched windows of the 2nd storey are drawn. WEB-4 shot 02 shows 3 storeys, no arch, no columns.
- 02_broadway_square_before_web4.jpg / 03_broadway_square_after_web5.jpg (camera `#v=25.0,-145.0,22.0,25.0,-200.0,3.0`):
  the square and its sidewalks change from grey paving to red brick (plaza paving facts).
- 04_pavilion_after_web5.jpg (`#v=44.0,-186.0,6.0,25.8,-201.4,5.0`): market pavilion with cupola, standing-seam roof,
  transoms. The pavilion facts equal the pavilion class prior already used in WEB-4 (same element values, same counts,
  2,274 triangles in both reports): the look is unchanged, only the labels become OBSERVED (owner reference views).
- 05_credits_mapillary_logo.jpg: credits page with the owner-observation credits, the Mapillary section, the logo linked
  to https://www.mapillary.com.
Measurements:
| view | bytes | requests | first frame | view complete | fps |
|---|---|---|---|---|---|
| WEB-5 default "Overview", cold origin | 3.48 MB tiles (4.24 MB incl. shell) | 12 | 64 ms | 124 ms | - |
| WEB-5 Pendry camera (?bench=10) | 12.20 MB | - | 50 ms | 204 ms | 58.6 bench (display cap) |
| WEB-4 Pendry camera, same session | 12.04 MB | - | 71 ms | 170 ms | - |
Uncapped (timer queries, EXT_disjoint_timer_query_webgl2, 235 frames, Pendry camera): WEB-5 GPU 1.05 ms/frame median,
CPU 1.42 ms/frame -> ESTIMATE about 700 fps uncapped; WEB-4 same camera GPU 1.03 ms, CPU 1.32 ms -> about 750 fps.
The first bench pass right after load is noisy (29-40 fps while tiles stream); the settled bench is 58.6 (display rate).
A MessageChannel loop with gl.finish gave about 3,975 fps on the Overview; not trusted (Chrome's finish may not wait
for the GPU), not reported as fps.

### 6.4 Tests (bash runner <data>/web5/tests.sh, nice 19; log <data>/web5/tests.log)
test_web5 17 OK (16 of 17 fail on a HEAD archive, the 17th is the real-level check, skipped there); test_web4 16,
test_web1 19, test_web2_edge 13, test_web2_chunks 10, test_web3_jobs 18, test_web3_seed 12 (1 expected failure, as
WEB-3), test_web3_zone 21, test_instr1 20, test_instr2 14, test_attr1 25, test_attr2 18, test_attr4 10: OK;
test_rules_coverage (pytest) 22 passed. check_public_text clean on every changed file. Not touched: adapter, verify,
rules registry, terms registry.json, attribution.json, export_package.

### 6.5 Residuals
- The reader footer disclaimer still reads "Generated from open data." although the demo now carries Mapillary facts and
  owner observations (build.DISCLAIMER; not changed here: owner wording).
- The logo is on the credits page (reached by the always-visible "Credits" link); the map view itself shows the text
  credits only. Whether s.11 "visibly display" needs the logo in the map footer: owner question.
- The repository on GitHub that carries the press kit states no licence; the logo is used under Mapillary Terms s.11
  (attribution) only. Not legal advice.
- CC BY-SA 4.0 share-alike reach of facts read from photos stays unresolved (COM_MAPILLARY_U2, owner decision).
- The chunked city pipeline (compiler/web/chunks.py) keeps the strict open-only gate; a city build with these inputs
  needs the same acceptance wired there.
- The pavilion facts change no geometry (6.3); the plaza paving and the Mapillary facade facts do.
