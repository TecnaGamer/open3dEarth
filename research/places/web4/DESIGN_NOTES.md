# WEB-4 design notes: privacy zone off by default (1), photo-derived facts in the demo (2), Pendry check (3) (2026-12-14)

Labels per AGENTS.md. Written BEFORE the code (invariant-first); section 5 holds the measured results.
Owner decisions: requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, last two sections ("privacy scope clarified",
"photo-derived facts in the demo"). The owner's street address is never written here; "the denylist" names the owner's
private list (pinned file in the data root, read only through privacy.Denylist.load).

## 1. Privacy zone off by default

### 1.1 Root invariant
The only privacy rule for the owner's house is TEXT: no published byte may contain a denylisted identifier (denylist text
rule, export_package.FoldedDenylist) or fail tools/check_public_text.py. Geometry is never treated specially: with the
defaults, every building and ground triangle is drawn by the same rule wherever it is (no zone, no cut, no blend, no
generic core, no start-view distance rule, no zone-gated instruction writer).

### 1.2 ONE mechanism, what it replaces
- `compiler/web/build.py build_site(..., privacy_zone="off")` (CLI `--privacy-zone off|on`, default off; the same on
  `scan-site` and `chunk-stitch`). Off: the denylist is still loaded (pinned) for the text rule, but no zone geometry is
  placed: `Zone(None)` (empty). Every zone consumer already treats an empty zone as "no zone" (EdgePlan, cut_region,
  scan_tile zone rule, point_clear, check_markers), so the off path is the existing code with Z empty, not a new branch.
  Start views are then taken without a distance rule.
- `on` keeps the WEB-1/2/3 behaviour exactly (zone_edge blend|hard, zone_core massing|generic). `--zone-edge`,
  `--zone-core generic` and `--generic-build` are refused unless `--privacy-zone on` (they would silently do nothing).
- `compiler/instr/facade_file.py write_file(path, chunks, zone=None, ...)`: zone None = no zone gate and no zone check in
  the read-time scan (the scan still decodes every record with the reader's JS and counts); new `deny=` runs the denylist
  text rule over every chunk payload before writing (the privacy gate for instruction files). `measure2.py` defaults to
  no zone; `--privacy-zone` opts back in.
- Kept as opt-in tooling (owner: "may stay as optional tooling"): zone.py, EdgePlan, the generic core, the zone scanner
  rule, the instr zone gate. Removed from the plan, not from the code.

### 1.3 Failure cases
Denylist missing or unpinned: build refuses (unchanged; the text gate cannot run without it). A start view that happens to
look at the house: allowed (the house is a normal building). Default flip silently re-enabling the zone: tested (fail-first:
the default build of a fixture with a denylist disc over a building keeps the building's look triangles; HEAD replaced them).

## 2. Photo-derived facts in the demo

### 2.1 Which inputs, which sources (LOCAL-MEASURED from the files and the cv9 build report)
| adapter input | file (data root) | report section | sources | recorded terms |
|---|---|---|---|---|
| `--waterfront` | derived/fells7_2026-12-09/waterfront.json (spec sha256 11523cd4...) | `waterfront` (licence_class PRIVATE) | OSM (positions); Mapillary photos read by eye, fetched through graph.mapillary.com (raw/mapillary_fellspoint_2026-12-08/manifest.json) | org.osm@1 (ODbL, already used by the release); com.mapillary@1: redistribute_compiled YES_WITH_CONDITIONS, derived_assets NO (image adaptations only), owner decision 2026-12-09 "facts ship" |
| `--pavilion-facts` | derived/pav1_2026-12-10/pavilion_facts.json | `pavilions.facts` | "project owner's description of two private reference views" (BENCH1.md Addendum 3: two owner screenshots, "third-party imagery") | NONE: the imagery provider and its terms are not recorded anywhere (no terms record, no note) |
| `--plaza-paving` | derived/pav1_2026-12-10/paving_spec.json | `plaza_paving` | same owner reference views (plus OSM area geometry) | NONE (same) |

Decision (per dispatch: "if the recorded terms forbid use or are unclear, STOP that part"): `--waterfront` goes IN with
its credits; `--pavilion-facts` and `--plaza-paving` are STOPPED (terms unrecorded, not forbidden) and reported to the
owner. Roof colour facts (MD iMAP 3-inch) stay excluded. Facade observations stay open-only (not part of the decision).

### 2.2 Root invariant
A report section whose licence class is not OPEN may reach a published site only when (a) the caller accepts it by name
AND (b) the attribution gate finds ONE reviewed entry for it that pins the exact input file (spec sha256), maps every
attribution line the report states to a terms record, finds every record usable and granting redistribute_compiled, and
emits its credits (record credits + per-photo creator lines read from the pinned spec). Anything else fails closed.

### 2.3 Mechanism
- `scan.open_only_problems(report, layouts, accept=())`: sections named in `accept` are skipped by the PRIVATE walk and
  the open-class checks; nothing else changes (default `()` = WEB-1 strict gate). `build.PHOTO_SECTIONS = ("waterfront",)`
  is the compiler/web default (CLI `--photo-sections`, `none` = strict open-only).
- Reviewed table `compiler/terms/level_sections.json` (new file: compiler/terms/attribution.json is not edited, so the
  rules digest pinned by every existing NOTICE stays the same). Entry `waterfront`: style, reviewed spec digests,
  sources {key: terms, report attribution line, photo ref prefix}, decision reference. Held (not accepted) entries name
  the reason, for the record.
- `attribution.sections_from_report(report, specs)` + `build(..., sections=...)`: with `sections=None` the manifest is
  byte-identical to ATTR-4 (no new key). With sections: checks 2.2, adds the terms records to `terms_used` (answered by
  the current registry when the release does not read them, as ATTR-4 facts), adds `level_sections` to the document and
  the creator credits at the record's duty. A spec file that does not match the report digest, an unknown section,
  an unmapped attribution line or a record without redistribution fails closed (codes SECTION_*).
- Credits page: a "Photo-derived facts" block per section: sources, terms, creators, and the Mapillary s.11 link.

### 2.4 Failure cases
Spec edited after the build (digest mismatch -> refuse); new photo source added to the spec (unmapped line -> refuse);
registry changes the Mapillary record to forbid redistribution (blocker -> distributable refuses); section accepted by the
caller but not in the table (refuse); table names a section the report lacks (nothing added).

## 3. Pendry check
Diagnosis BEFORE the rebuild (LOCAL-MEASURED, facade_layouts.json and build reports of out/cv9/build vs web1/build):
the Pendry (release feature f-o3e-default-0000000043) draws its portal arch and its 6 free-standing columns from the
GEN-4 civic order prior in BOTH builds; the order is placed only when the storeys allow it. The full cv9 build carries a
Mapillary facade fact floors = 2 (PRIVATE, FELLS-3, three photo ids), so the storey profile is [7.20, 5.76] m: the portal
fits under the 2nd-storey band and the columns pass ORDER_STOREY_MIN = 4.0 m. The open-only build drops that fact
(`--facade-observations-open-only`), fits 3 storeys [4.99, 3.99, 3.99] m to the eave, so the column storey is 3.99 m
< 4.0 m (no columns) and the portal fails its rise/span rule (counter order_portal_span). The waterfront, pavilion and
plaza inputs do NOT draw the Pendry facade. Prediction (to be checked by the rebuild): adding --waterfront does not restore
the pillars and arch; restoring them needs the Mapillary facade facts (floors) of that building, which the owner decision
does not cover (owner question).

## 4. Acceptance
- Fail-first tests compiler/tests/test_web4_*.py: default build has no zone effect (fixture), scan-site default ignores
  zone geometry but still refuses denylisted text, instr writer default has no zone gate and refuses denylisted text,
  open-only gate accepts `waterfront` only by name, attribution accepts the waterfront section only with the pinned
  spec and refuses every failure case of 2.4, credits page names Mapillary and OSM for the section.
- Existing suites pass (test_web1, test_web2*, test_web3*, test_instr1, test_instr2, every test importing adapters.beamng,
  test_attr*). Flags-off identity: no adapter, compile, verify, rules-registry or export_package file changes.
- Real: Fells site rebuilt into <data>/web4/site with defaults; scans clean; browser BEFORE (WEB-3 site) / AFTER shots of
  the Pendry front from one camera; first view MB, first frame, fps re-measured.

## 5. Results (LOCAL-MEASURED unless labelled)

### 5.1 Builds
- Look level `<data>/web4/build_look` (`<data>/web4/build_look.sh`): the WEB-3 open-only look flag set (stable seed) +
  `--waterfront` (spec sha256 11523cd4...); 247 s wall, nice 19, heavy lock, single process. Report `waterfront`
  licence_class PRIVATE, attribution = the two reviewed lines. No pavilion facts, no plaza paving, no roof colour.
- Site `<data>/web4/site` (`<data>/web4/site.sh`, all defaults + `--section-spec waterfront=...`): build d475f6d80975dad5,
  28 s; 33 tiles (4 L0, 4 L1, 25 L2), 2,183,140 adapter triangles kept, adapter_triangles_cut 0, edge massing 0, faded 0,
  191 materials, no `~e` variants; scans clean (33 tiles, 33 pack tiles, 14 text files); attribution: 37 required credits,
  7 terms records incl. com.mapillary@1 (creator lines of the waterfront photos: 3 creators); no distribution blockers.
  12 start views (WEB-3 site: 5, the zone rule dropped 7). Site 69 MB on disk (WEB-3: 68 MB).
- The WEB-1 zone scanner (opt-in) REFUSES the default site (look geometry at the house, as intended); the default scan passes
  (test_web4 RealSite).

### 5.2 Pendry (research/places/web4/shots, same camera `#v=107.0,-199.0,4.0,107.0,-226.0,10.0`; the reader lifts the eye to 10.9 m)
- 01_pendry_front_before_web3.jpg (WEB-3 site) and 02_pendry_front_after_web4.jpg (WEB-4 site): the front is identical:
  3 storeys, arched 2nd-storey windows with balconettes, NO portal arch, NO columns. Only the paving in front differs.
- Prediction of section 3 confirmed: Pendry layout in build_look = {window 483, band 29, door 4, balconette 7, console 2},
  storeys [4.99, 3.99, 3.99] m; the full cv9 build (Mapillary facade facts in) = {portal 1, column 6, window 203, ...},
  storeys [7.20, 5.76] m. Skip counters: order_portal_span 1 (open-only) vs none for the Pendry in cv9. Cause: the Mapillary
  facade fact `floors = 2` (FELLS-3, PRIVATE class, dropped by `--facade-observations-open-only`), not the waterfront,
  pavilion or plaza inputs. Restoring the arch and pillars needs either that fact (owner decision: include Mapillary facade
  facts; com.mapillary@1 already grants redistribute_compiled YES_WITH_CONDITIONS and ATTR-4 credits them) or an open
  source for the storey count; a smaller lever (DEDUCED, untested): an order-front storey rule in the generator.
- 03/04_waterfront_*: the waterfront section is visible after (brick paving at the water edge, rails in the setts, coping).

### 5.3 Reader (Chrome, window 2648 x 1363 CSS px, DPR 1.45, visible tab; own server compiler/web/serve.py, packs mode)
| site, view | bytes | requests | first frame | view complete | fps (?bench=10) |
|---|---|---|---|---|---|
| WEB-4, default first view "Overview" (cold origin) | 3.48 MB | 12 | 523 ms | 604 ms | 57.9 |
| WEB-4, "Overview east" (WEB-3's first view; warm cache) | 15.98 MB | 23 | 47 ms | 236 ms | 58.6 |
| WEB-3, "Overview east" (warm cache, same session) | 15.83 MB | 23 | 59 ms | 209 ms | 58.6 |
fps were capped at the display rate in this session (both sites 58.6); WEB-3's 225 fps was an uncapped session, so fps are
not comparable across sessions. The default first view changed: with no zone, "Overview" is no longer dropped, and it loads
L0/L1 only (3.48 MB instead of 16.5 MB).

### 5.4 Residuals
- Mapillary Terms s.11 asks for the Mapillary LOGO and a link where API-derived facts ship: the credits page links
  mapillary.com and carries the notice; no logo file is shipped (would be a download of a brand asset: owner question).
- Pavilion facts and plaza paving STOPPED (section 2.1): source = owner screenshots of third-party imagery, provider and
  terms not recorded anywhere; the owner must name the provider before a terms record can be written.
- compiler/instr/measure2.py was not re-run (its default changed to no zone; INSTR-2 numbers stay as measured with the zone).
- check_public_text: the only hit in changed files is the home path in compiler/instr/measure2.py line 24, already in HEAD.
