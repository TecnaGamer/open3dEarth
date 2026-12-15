# WEB-4 final (2026-12-14): privacy zone off by default, waterfront facts in with credits, Pendry check
Nothing committed. Detail: research/places/web4/DESIGN_NOTES.md (design first, section 5 results). Checkpoint: WEB-4-1.md.

## 1. Privacy zone OFF by default
- compiler/web: `build_site(privacy_zone="off")`, CLI `--privacy-zone off|on` on build, scan-site, chunk-stitch. Off = the
  pinned denylist is loaded for the TEXT rule only, zone geometry empty, so no cut, blend, generic core, start-view distance
  rule or scanner zone rule. Zone options without `--privacy-zone on` are refused (they would do nothing).
- compiler/instr: `write_file(path, chunks, zone=None, ..., deny=None)`; zone None = no zone gate, no zone check in the
  read-time scan; new `text_gate` (FoldedDenylist on every chunk payload and decoded record) is the instr privacy gate.
  measure2.main() defaults to no zone (not re-run).
- The privacy gate is now: denylist text rule + tools/check_public_text.py (unchanged, still run on every tile/text file).
  No address written anywhere.

## 2. Photo-derived facts
- `--waterfront` IN: sources OSM (org.osm@1) + Mapillary photos via the official API (com.mapillary@1:
  redistribute_compiled YES_WITH_CONDITIONS; derived_assets NO concerns image adaptations, not used). Accepted through
  `scan.open_only_problems(accept=("waterfront",))` (compiler/web default `PHOTO_SECTIONS`) and the new reviewed table
  compiler/terms/level_sections.json + attribution.sections_from_report / build(sections=) (pinned spec sha256, every
  report attribution line mapped, per-photo creator credits, fail closed SECTION_*). attribution.json not edited
  (existing NOTICE digests unchanged); without `sections` the manifest is byte-identical. Credits page: "Photo-derived
  facts" block naming Mapillary + OSM, creators, mapillary.com link.
- STOPPED: `--pavilion-facts` and `--plaza-paving`. Source: "project owner's description of two private reference views
  (research/places/bench1/BENCH1.md Addendum 3)", i.e. two owner screenshots of "third-party imagery" whose provider and
  terms are recorded nowhere (no terms record, no note; files <data>/derived/pav1_2026-12-10/{pavilion_facts,paving_spec}.json).
  Unclear, not forbidden. Recorded as `held` in level_sections.json.
- Roof colour facts (MD iMAP 3-inch) still excluded; facade observations still open-only.

## 3. Pendry
- Shots (same camera): research/places/web4/shots/01_pendry_front_before_web3.jpg, 02_pendry_front_after_web4.jpg (front
  identical: NO portal arch, NO columns), 03_waterfront_before_web3.jpg, 04_waterfront_after_web4.jpg (waterfront visible).
- Cause (LOCAL-MEASURED from facade_layouts/build reports): the portal and 6 columns come from the GEN-4 civic order prior;
  they fit only with the storey profile [7.20, 5.76] m given by the Mapillary facade fact floors=2 (FELLS-3, PRIVATE,
  dropped by --facade-observations-open-only). Open-only fits 3 storeys [4.99, 3.99, 3.99]: column storey 3.99 < 4.0 m
  (ORDER_STOREY_MIN), portal fails its rise/span rule. Waterfront/pavilion/plaza inputs do not draw it.
- Owner question: include the Mapillary facade facts (at least floors) in the demo? com.mapillary@1 allows it with credits.

## 4. Measurements (Chrome, visible tab, own serve.py; fps capped at display rate this session)
- Default first view is now "Overview" (no zone filter): 3.48 MB / 12 requests, first frame 523 ms, view complete 604 ms,
  57.9 fps. "Overview east": 15.98 MB, 47 / 236 ms (warm), 58.6 fps; WEB-3 same view 15.83 MB, 59 / 209 ms, 58.6 fps.
- Site <data>/web4/site build d475f6d80975dad5: 33 tiles, 0 triangles cut, 191 materials, 12 start views, 69 MB.

## 5. Tests
(LOCAL-MEASURED, nice 19, heavy lock; log <data>/web4/tests.log) test_web4 16 OK (13 of 16 fail on a HEAD archive);
test_web1 19, test_web2_edge 13, test_web2_chunks 10, test_web3_jobs 18, test_web3_seed 12 (1 expected failure, as WEB-3),
test_web3_zone 21, test_instr1 20, test_instr2 14, test_attr1 25, test_attr2 18, test_attr4 10: OK. All 37 modules importing
adapters.beamng OK (test_rules_coverage holds no tests) except test_cal0: 3 failures, identical on a clean HEAD archive
(unregistered compiler/real/kerb_osm.py FLARE_FLOOR_M, TIE_M; not WEB-4 code). check_public_text clean on all changed
files except the HEAD-existing home path in compiler/instr/measure2.py line 24.

## Files
Code: compiler/web/{build,scan,chunks,__main__}.py, compiler/attribution.py, compiler/terms/level_sections.json (new),
compiler/instr/{facade_file,measure2}.py. Tests: compiler/tests/test_web4.py (16; 13 fail on HEAD). Notes:
research/places/web4/DESIGN_NOTES.md, pointers appended to web1/web2/web3/instr2 DESIGN_NOTES. Not touched: adapter,
compile, verify, rules registry, terms registry.json, attribution.json, export_package.
Data: <data>/web4/{build_look (323 MB, kept: the site's level), site (69 MB), build_look.sh, site.sh, logs}. Servers
(own pids 3198961/3198963) stopped, browser tab closed. df /home: 312 GB free.
