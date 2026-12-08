# DEMO-30-FIX checkpoint 1 (implementer, opus): design note, written before code

All six findings of reviews/DEMO-REV2-codex.md checked against the code (DEDUCED from reading; fail-first tests will
measure):
1. Real. `load_observations` filters on the fact's own `licence_class`; a fact's `ids` cite file sources by prefix
   (`city:`, `bag:`, `mapillary:`), and nothing ties the class to them. Credits, layouts and README follow `out`.
2. Real. `route_obstruction` and `LaneGuard.hits` measure distance to lane samples 0.25 m apart (and sample triangles
   on a 0.1 m grid); furniture's pre-check does the same.
3. Real. Band storeys (`_layout_band`) call `_layout_balcony_runs` without the oriel spans; band windows also ignore
   them. Oriel exclusion was an argument some paths passed.
4. Real for records: `_layout_oriels` clamps a canted depth, but `check_layout` accepts any canted depth <= 1.5, so a
   supplied 2 m x 1.2 m canted oriel makes a reversed front face.
5. Real. `not f.get("source")` accepts a list/dict; `credit()` then uses it as a dict key.
6. Real. `_layout` rounds the record after every clearance decision.

## Root causes and the one rule each
- (a) Lane: ONE envelope in check.py (`LaneEnvelope`): exact distance from triangle geometry to the lane polyline
  segments; floor linear between the 0.25 m floor samples; per segment the band [min floor + lo, max floor + hi]
  (superset of the old nearest-sample reference, so never weaker). Exact triangle test: minimum of the planar
  distance to the segment over triangle-clipped-to-band (boundary edges + interior). Users: route_obstruction (build,
  furniture gate, lidar G7, package check), facade LaneGuard (margins +0.15/-0.1/+0.1 as before), furniture placement
  distance. Old end-sample exclusion dropped (stricter).
- (b) Licence: effective class = most restrictive of the fact's class, its `licence` text (if any) and every source it
  cites (`ids` prefix naming a file source; an unknown non-release prefix counts as not OPEN). Unknown = not OPEN.
  Used everywhere after load (report, layouts, credits).
- (c) One schema validation per document: observations (every field read later: source str, licence_class,
  licence, attribution, label, ids, value) and layout records (types of every field the builder reads, incl. canted
  oriel front >= 0.6 m). Generated layouts pass the same validation.
- (d) One placement decision `Facades._admit` for every protruding element (oriel, balcony, awning, band): record
  rounded first, emitted into a scratch mesh by the builder's own `_emit`, then occupancy (wall-frame box against
  admitted oriel/balcony/awning bodies; openings behind an oriel), headroom exact over the emitted triangles, lane
  guard on the emitted triangles. Supplied layouts go through the same decision in the builder.

## Remaining
Implement check.py, facade.py, furniture.py; test_demo30.py fail-first on HEAD (git archive); demo30 build + diff.

## Checkpoint 2 (about 50 tool calls)
Done (uncommitted): check.py `LaneEnvelope` (exact, polyline, used by route_obstruction); facade.py LaneGuard on
`LaneEnvelope` (accepts triangles or points), `_Scratch`/`_geometry` (builder emission), `_headroom(X, z_ref)` exact
on emitted triangles (z_ref at 0.1 mm), `_admit` (headroom, occupancy, probe, lane), `_clear_spans` on records,
`_behind_oriel` (wall state `_ori`, `_occ` reset per wall), all placements routed; check_layout = one schema
(`_check_element`), generated layouts validated, supplied layouts admitted in `_build`; observations schema
(`_check_fact_record`) + `fact_class`; furniture `lane_d` via `LaneEnvelope.distance`.
Test fixture edits in test_demo23.py: atlas-cell names instead of "x"/"white" (the builder could never emit those),
`f._occ = []` between two placements on one fake wall. Tests 10, 20, 23, 29 pass.
Failed attempt: occupancy before headroom changed skip counts (demo20 awning test): order is now headroom first.
Failed attempt: supplied-layout round trip refused 4 awnings at exactly 2.5 m because z0 was unrounded at layout
time: `_headroom` now takes z_ref as stored (0.1 mm).
Next: test_demo30.py; fail-first on HEAD (git archive to <data>/build/demo30_head); all test suites; demo30 build.

## Checkpoint 3 (about 85 tool calls)
- test_demo30.py: 13 tests, all OK on the tree; on HEAD (git archive in <data>/build/demo30_head) 11 failures +
  1 error of 13 (`<data>/build/demo30_logs/failfirst_head.log`); the dense-sampling property test passes on both.
- All 15 requested suites OK (`<data>/build/demo30_logs/all1.log`, then r5.log after the candidates change).
- Failed attempt: `candidates` = triangles with a segment pair broke test_demo13 (a wall piece 1.1-1.6 m off the lane
  is no longer a pair); now = every corridor triangle (all tested exactly).
- Licence counts on the demo29 file, HEAD vs tree: identical (open-only 482 OPEN kept / 110 dropped; all 592 kept
  as 482 OPEN + 110 PRIVATE without open-only).
- Build running: scratchpad build30.sh -> <data>/build/demo30 (level name kept o3e_rotterdam_demo29 so the package
  diff shows only real changes); log <data>/build/demo30_build.log. Compare with scratchpad cmp.py.
