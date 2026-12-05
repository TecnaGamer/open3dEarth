# INT-3 final: road markings + bridge structure records in the compiled release (integration engineer, Claude Opus 5.5, 2026-12-05)

Nothing committed. Labels: LOCAL-MEASURED unless marked. Design: compiler/real/DESIGN_INT3.md (invariants, schema,
attachment, failure cases, acceptance A1-A6, results, hooks). Data root: /home/tecnagamer/open3dearth-data/out/int3/.
Frozen code for every build: out/int3/frozen = git 99264ea + the INT-3 files (freeze.sh; the RUST-2 native_bridge
wiring hunk of pipeline_real.py is NOT in the builds; it stays in the working tree as instructed, opt-in, Python gate
authority). Checkpoints INT-3-1/2/3.

## What is now in the compile
- Two optional product groups (compiler/build.py OPTIONAL_GROUPS; admissible = base + any union of whole groups):
  `markings.json` (o3e.markings v2) and `bridges.json` (o3e.bridge_records v1). Enabled per region by a NEW top-level
  `derived_products` key (absent = off); committed regions untouched. New configs:
  compiler/real/regions/{rotterdam,bergen}_slice1_int3.json (= INT-1 integrated configs + derived_products).
- compiler/real/pipeline_real.py: derived_identity() + post-gate actions `markings` / `bridge_records`, keyed by every
  feature digest, the features product digest, the scene digest, options, product code digest (all *.py of the
  markings / bridges package + conventions registry digest) and the derived input records (sidecar/sha256/licence,
  opened like scene inputs); manifest config.derived_products holds the same -> `verify-region` reports STALE when
  options/code change (checked: Bergen OK with the int3 config, STALE ["config"] with the off config).
- compiler/real/markings/release.py (new): one generator for all road keys. Bergen: NVDB vegnett segments with
  feltoversikt (car types + Sykkelveg), carriers by identity (segment road feature, Bru/Tunnelløp by linear reference,
  REF-2 chain features); dash phase anchored at the NVDB veglenkesekvens position 0 (DEDUCED from startposisjon x
  lengde/span). Rotterdam: OSM ways with a lanes tag (derived input org.osm.overpass, ODbL), carriers = BGT rijbaan on
  the way's level within 20 m (DEDUCED association, recorded per marking); phase at the way's first node.
  Generator rules added from release findings (all documented in code): offset fold limit, support-inset sampling,
  midline cut vs other ways / carrier-sharing segments, self-cut (hairpins), break-driven regeneration, curvature-
  adaptive published reference line, arrows only on one valid interval, arrow colour from the registry record.
- compiler/real/bridges/release.py (new): BRG-2 records through the existing generic path (bridges/real.py
  parametrised: nvdb_objects(p), bergen_records(...), rotterdam(paths, use_gar)); per record `record_id`,
  `physical_parts` [{part_id, role deck|support|abutment|carried_road|deck_surface, feature_id, class, source_key}],
  evidence_class, licence_summary. ONE record per physical structure (REF-2 group features are parts of their NVDB Bru
  record) and each delivered feature a part of at most one record (shared BGT pier -> nearest deck axis, declared).
- Detail-ready (DECISIONS V): sub-feature identity (`<marking_id>/p<s0_mm>`, `<record_id>/<role>/<source key>`),
  per-run carrier feature IDs (`run_surface_features`), carriers' external keys (`surface_keys`); no universal ontology.
- Validator: compiler/validate/markings.py (product, schema, binding, attachment, gate_neutral, value_labels +
  on_surface, inside_road, direction, overlap, continuity, zones, phase_joins, boundary_state, provenance via the
  independent MARK checker, tolerances unchanged) and compiler/validate/bridge_records.py (product, schema incl.
  validate_brg2, binding, attachment, evidence); registered in validate/run.CHECKS. report.py: new category
  OPTIONAL_PRODUCT_ABSENT -> overall.optional_products_absent (state unchanged); enabled-but-missing or
  delivered-but-not-enabled FAIL. markings/check.py overlap made z-aware (stack_sep_mm 100: paint on a deck over a road
  is not an overlap; 154 Bergen pairs were exactly that).
- M3-R-05 verified-values rule implemented: value_status per value field from the registry flags; values_verified iff
  all VERIFIED-PRIMARY (0 markings in either region); REPORTED-UNVERIFIED stays labelled; no non-observed value OBSERVED.
- tools/visual/render_baseline.py `--markings` overlay (render-only 4 mm lift + polygonOffset) + viewer_template.html.

## Builds (2 threads, nice 19, flock; pauses logged in out/int3/pause.log)
| region | A: off (cold) | C: on (cold) | delta CPU | B: derived actions only (warm) | peak RSS A / C |
|---|---|---|---|---|---|
| Bergen | 94.7 s CPU / 106 s wall | 147.6 s / 150 s | +52.9 s (+56 %) | 56.1 s CPU (v3: 56.2) | 1.79 / 1.79 GB |
| Rotterdam | 815.6 s / 896 s | 855.5 s / 917 s | +39.9 s (+4.9 %) | 34.5 s (v3: 31.7) | 2.65 / 2.68 GB |
C timings are with the v2 code (before the arrow / shared-part fixes; those re-ran only the two derived actions, v3 in
both build dirs). Machine load 2-5.5; +-10 % noise. Validator cost of the new checks: markings 33 s Bergen / 16 s
Rotterdam, bridge_records < 0.01 s.
| | Bergen | Rotterdam |
|---|---|---|
| release (final, v3) | 7b87edd8e698fd727509c267dc6fc830ebf439ae75b16eb14be69d1654e33c4d | f0498192b9e64b478183437d6b4e74633202afb0a66b739c70abdf739dfdc0c8 |
| release off (A) | 037563b9531d... | 2db023002bf4... |
| A1 base products A vs final byte-identical | yes (all 8) | yes (all 8) |
| A5 determinism, two build dirs (ab, c) | identical release digest | identical release digest |
| size off -> on | 77.3 -> 91.2 MB | 117.1 -> 121.9 MB |
| markings.json / bridges.json | 11.62 MB / 121 KB | 2.29 MB / 30 KB |
| markings | 1750 (edge 1220, centre 432, lane 55, cycle 22, bus 21) | 387 (edge 202, lane 146, arrow 39) |
| road keys marked / total | 252 / 491 NVDB segments (180 no feltoversikt, 52 no valid interval, 7 other) | 37 / 107 lane-tagged ways (of 212 vehicle ways); 12 lane_markings=no, 58 no valid interval/convention |
| painted line length / pieces / carriers / zones | 31.3 km / 4997 / 260 / 259 | 5.1 km / 1046 / 90 / 191 |
| value flags (label items) | REPORTED-UNVERIFIED 5819, VERIFIED-PRIMARY 645, ESTIMATE 6 | REPORTED-UNVERIFIED 426, MEASURED-ONE-ROAD 348, ESTIMATE 550 |
| bridge records | 17 (L1 11, L0 6; box_girder 10, portal_lid 3, slab 1, retaining 1, unknown 2); 55 parts on 11 | 5 (L1 4, L0 1; all type unknown); 20 parts on 3 |
Rotterdam with the STRICT default policy (sourced_only category, crow; dry run on the same release): 39 arrows only,
all 295 boundaries `unknown-convention` (no sourced NL road category on disk: NWB wegtype empty).
markings.json size: 35 % published reference lines (curvature-adaptive, 3 mm re-projection), 28 % draped runs.

## Validator (final releases; reports out/int3/raw/{ber,rot}_v3_validate.validate_report.json)
- bridge_records: PASS both regions (schema incl. validate_brg2, binding, attachment, evidence).
- markings Bergen: PASS product, schema, binding, attachment (260 carriers), gate_neutral, value_labels, on_surface
  (231,133 samples, 0 > 2 mm), overlap (154 stacked pairs, 0 coplanar), zones, phase_joins (3334, 0 jumps),
  boundary_state, provenance. FAIL 3 findings on 2 markings: inside_road mk-d396c01f... 2477 mm2 (> 2000 mm2);
  mk-114a5cbf... (804743-15-10, edge line at t = +6.2 m) direction 34.5 mm + continuity 4.5 m - re-projection of the
  offset line onto a reference line that turns sharply near its end (global nearest point jumps; DEDUCED root cause).
- markings Rotterdam: PASS all except inside_road 5 (edge lines, 2027-16757 mm2 outside) and overlap 2
  (3516 / 1396 mm2): short edge-line fragments at a multi-way junction mouth (ways 130303180 / 130303174 / 315069729,
  s 8.5-13.5 m) - zone radius ESTIMATE too small there. Reported, not tuned; a second patch round would be the
  "stop patching" trigger, so the junction model (MARK-3 connectivity) is the real fix.
- Other checks: failing subchecks identical in set and finding counts to INT-1 (Bergen 23, Rotterdam 20); the new
  products added no failure elsewhere. overall_state FAIL in both (pre-existing). Release without derived products:
  both product subchecks NOT_CHECKED -> overall.optional_products_absent (checked on Bergen A).
- Integrity: markings.json / bridges.json are manifest-bound; tamper, delete and unbound-extra fail (test_int3).

## Renders (out/int3/render/, contact_sheet.png per set; label = region | commit object | release | date | markings overlay)
ber_base (25 baseline cameras), ber_ground (8), ber_markings (8 picked by out/int3/pick_views.py), rot_base (21; stale
camera 06_street_C_quay skipped, as INT-1), rot_ground (10), rot_markings (8). Superseded v2 renders kept in
render/v2_superseded/, v1 Bergen build + its validate in superseded_v1/. Observed: centre/edge/lane lines follow
slopes, curves and the bridge deck (m02 Bergen) with no floating; Rotterdam 1-3 lane dashes and solid edge lines on
the arterials; most Rotterdam ground cameras look at residential streets without lane tags -> no markings there
(correct). Visible defects: Bergen g01/g02 edge lines wiggle with the delivered outline near junctions; one isolated
edge-line fragment under the Bergen viaduct (g04); m03 Bergen eye camera sits inside terrain (camera pick, not data).

## Limitations / open
- Bergen Kjørebane / Kanalisert veg segments without feltoversikt (180 keys) get no markings (lanes could come from
  the Vegtrase superstedfesting; not done). Turn bays approximated by width shares (MARK-1 residual).
- NL: road category not sourced; INT-3 Rotterdam paints only through the opt-in DEDUCED category + MEASURED-ONE-ROAD
  values (labelled per value); OSM-BGT association is spatial (no shared ID); OSM lon/lat ~1 m offset (MARK-1).
- No observed paint (NVDB 99/519, IMGeo, imagery) yet: every marking evidence_class inferred, values_verified 0.
- Stop/give-way lines, crossings, real lane connectors through junctions: not generated (no control nodes; MARK-3).
- GAR not used (no terms record for nl.rws.gar); Rotterdam bridge types all unknown; REF-2 NL groups not attached
  (hook in DESIGN_INT3). BRG-3 working-tree changes (refline/*) are NOT in these builds.
- markings.json terms list only directly read inputs (ODbL for OSM-derived: blocks publication like INT-1).

## Tests
- compiler/tests/test_int3.py: 24 tests (product sets, integrity tamper/delete/extra, determinism, source-anchored phase,
  midline cut, fold limit, arrows on one valid interval, fail-closed decode, and a deliberately invalid fixture that
  FAILS every new validator subcheck: OBSERVED value, verified-flag lie, unknown / wrong-class carrier, foreign
  features product, floating marking, marking-class feature, absent/enabled states; bridge shared part, missing feature,
  type/basis disagreement, decode fail-closed).
- Full suite once (working tree incl. other agents' uncommitted changes, 2026-12-05 14:15-14:30 EST, nice 19, 2
  threads): 616 tests OK (7 skipped, 17 expected failures) in 872 s; log out/int3/full_suite.log.

## Files (uncommitted; commit-ready together with the RUST-2 2-line native_bridge wiring in pipeline_real.py)
New: compiler/real/DESIGN_INT3.md, compiler/real/markings/release.py, compiler/real/bridges/release.py,
compiler/validate/markings.py, compiler/validate/bridge_records.py, compiler/tests/test_int3.py,
compiler/real/regions/{rotterdam,bergen}_slice1_int3.json, handoffs/INT-3-{1,2,3,final}.md.
Modified: compiler/build.py, compiler/real/pipeline_real.py, compiler/real/bridges/real.py,
compiler/real/markings/{generate,product,check}.py, compiler/validate/{artifacts,report,run}.py,
tools/visual/{render_baseline.py,viewer_template.html}. Not touched: ownership_exact.py, validate/policy.py,
scene_refline.py, refline/*, BeamNG.Earth. Scripts (out of git): out/int3/{freeze.sh,chain.sh,chain3.sh,render.sh,
pick_views.py,stats.py,valcmp.py}.
