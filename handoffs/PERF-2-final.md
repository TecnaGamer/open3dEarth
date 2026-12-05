# PERF-2 final: algorithmic hot spots removed, releases byte-identical (implementer, Opus 5.5)

Code base: HEAD 7c4350d plus the PERF-2 working-tree changes listed below; nothing is committed.
- Pre-change copy: /home/tecnagamer/open3dearth-data/out/perf2/frozen_pre (`git archive HEAD compiler`).
- Post-change copy: out/perf2/frozen_post.
- Data, scripts and raw JSON: out/perf2/{raw,builds,capture,scripts}. Checkpoints: PERF-2-1.md and PERF-2-2.md.

## 1. Verdict
- **Byte-identity gate: PASS** for Rotterdam and Bergen (LOCAL-MEASURED; per-file sha256 in raw/cmp_{rot,rot_run2,rotcap,ber}.json).
  - Identical files: features.arrow, visual.glb, collision.o3col, ownership.json, provenance.json, ledger.json (6 of 7).
  - manifest.json differs in exactly one field, `/adapter/version/code` (the code digest), as expected.
  - ownership.json is identical, so the exact gate result is unchanged.
- **Rotterdam cold compile** (hooks mode, back to back, run 2): wall 291 -> 214 s, CPU 272 -> 185 s (-32 % CPU). The run-1
  "pre" is INVALID (load 34 at start: 528 s).
- **Bergen**: wall 91 -> 79 s, CPU 84 -> 72 s (-14 %).

## 2. What the hot spots computed and why they were slow (DEDUCED, confirmed by measurement)
- `measurement.py:51` is shapely's own `distance` wrapper.
  - The call site is scene.py `_make_comp.zrule`: `shapely.distance(points(x, y), self.water_union)`, the distance of
    every deck vertex or sample to the water union.
  - It feeds the clearance cone `z = max(z, min(plateau, wl + clear - slope * dw))`. zrule runs under zpre/zfree, so it
    is reached from `_make_comp` and from `_elevated`/`_abutment` (the "elevated/abutment 90 s").
  - GEOS DistanceOp is brute force per point: point-in-polygon over every ring, then point-to-segment over all segments.
    Prepared geometry is not used (LOCAL-MEASURED: 12.1 s prepared or not).
  - Real Rotterdam water: a MultiPolygon of 5 parts and 12,617 vertices; 545 calls, 649,171 points.
- STRtree.query (55 s):
  - 20 s in `meshing._membership` and 22 s in `check_owner_preservation`, both of the form
    `STRtree(large source polygons).query(faces, "intersects")`. Each small face is prepared, then tested against every
    large candidate, at a cost of O(#vertices of the large polygon) per pair.
  - The other 9 s is `_box_pairs` in ownership_exact.py, which this task may not edit.
- `conform_partition`: about 124k per-line `intersection(line, box)` and `get_parts` Python calls for the adaptive-terrain
  extra lines.

## 3. Design (ONE mechanism per site, in compiler/real/indexed.py)
### PolygonalDistance: indexed, bit-identical `shapely.distance(points, polygonal)`
Invariant: the output is bit-identical to the original call for every point. The original call stays as the fallback.
- Rings are cut into chunks of 8 consecutive segments, keeping ring order, so each (A, B) segment is the same as in the
  full ring. The chunks go into an STRtree.
- Points with `intersects_xy(valid geom)` true get 0.0. This uses the same exact RayCrossingCounter kernel as
  DistanceOp's PointLocator, and GEOS returns exactly 0.0 for non-EXTERIOR points.
- Outside points:
  - Upper bound: distance to the `query_nearest` chunk.
  - Candidates: every chunk within that bound + 1 mm (`dwithin`).
  - M = min of GEOS `distance(point, chunk)` over the candidates. This equals the minimum of the same
    `Distance::pointToSegment` values over ALL segments, because rounding differences are about 1e-10 m, far below 1 mm.
- GEOS can skip whole rings by envelope pruning. That can change the result only if another ring lies within rounding
  error of M. Any point with a chunk of a different ring within 0.1 mm of M therefore uses the original call.
- The original call is also used for non-finite input and for empty, invalid or non-polygonal geometry.
- Scene wiring: `SceneBuilder._polygonal_distance(geom)` is cached by geometry object identity, so a reassigned water
  union never reuses a stale index.

### intersects_pairs
Invariant: it returns the same pair SET as `STRtree(tree).query(query, "intersects")`.
- When every geometry is valid, the query is swapped: STRtree over the faces, queried with the large geometries (each
  prepared once). `intersects` is the same exact relation in both directions for valid geometries (robust orientation
  predicates).
- If any geometry is invalid, it uses the original direction.
- Output is sorted by (query, tree) index. `_membership` does not depend on pair order (lexsort plus first per face).
- In `check_owner_preservation`, the failure path re-runs the original query, so the error message lists the same faces
  in the same order.

### extra_lines clip
One vectorised `intersection(array, box)` then `get_parts`, filtered by type id (1 LineString, 2 LinearRing,
5 MultiLineString). These are the same elementwise GEOS operations, in the same part order, as the old loop.

What it replaces: the three brute-force or per-element call patterns above. Nothing else changes; no tolerance, policy
or output-format change.

## 4. Equality evidence (LOCAL-MEASURED)
- **End to end**: the section 1 gate. Two Rotterdam post builds and one capture build all give the same six product
  files. Bergen is the same.
- **Real inputs**: the capture of the pre-change Rotterdam compile (out/perf2/capture). All 545 zrule calls
  (649,171 points) are bit-identical; none of these points needed the brute-force fallback. All 4 real `_membership`
  calls return identical owners and identical intersects pair sets.
- **Tests**: compiler/tests/test_perf2.py, 14 tests (12 synthetic + 2 real-capture), all OK. The real-capture tests are skipped when
  /home/tecnagamer/open3dearth-data/out/perf2/capture is absent. Coverage:
  - random polygons with holes;
  - a MultiPolygon with components touching at a vertex and an island inside a hole;
  - exact ties: bisectors, the touching vertex, dense lines through ties. A cross-ring tie is asserted to use the
    original call for exactly those points;
  - repeated vertices, Z coordinates, empty input, 2-D input shapes, NaN/inf, empty geometry, invalid bow-tie (falls
    back), a sub-mm polygon at RD-scale coordinates;
  - chunk sizes 1..10000;
  - the comparator rejects a 1-ulp perturbation (the deliberately invalid fixture);
  - intersects_pairs on random, touching (edge, vertex, none), invalid and empty inputs;
  - `_membership` against a copy of the old code;
  - the failure path of `check_owner_preservation`;
  - the vectorised clip is WKB-identical to the old loop.
- **Regressions**: test_ownership, test_m1_fix, test_m3t and test_m3t2 all OK.
- **Micro benchmark on the real capture** (flock, nice 19, load 6): all 545 zrule distance calls take 76.6 s brute force
  vs 4.7 s indexed (16x). Synthetic case: 20k points against a 50k-vertex polygon, 12.1 s vs 0.25 s.

## 5. Timing (hooks mode, flock, nice 19, 2 threads, SHARED box; +-10 % noise; raw/rot_*_hooks*.json, ber_*)
| | Rot pre (run 2) | Rot post (run 2) | Rot post (run 1) | Ber pre | Ber post |
|---|---|---|---|---|---|
| wall s | 291.3 | 214.0 | 181.3 | 91.3 | 78.9 |
| CPU s | 271.8 | 185.3 | 168.5 | 83.6 | 71.9 |
| peak RSS GB | 2.52 | 2.41 | 2.52 | 1.72 | 1.55 |
| load 1-min, before/after | 11.0/4.9 | 7.3/7.4 | 10.7/6.0 | 9.3/5.8 | 10.7/6.5 |

Per-label wall, Rotterdam run 2 (pre -> post):
- bridges.elevated_abutment: 80.2 -> 28.3
- scene.partition_core: 73.9 -> 43.1
- bridges.build_decks: 9.7 -> 4.9
- roads.nwb: 5.2 -> 0.8
- bridges.make_comp: 22.0 -> 20.6
- ownership_gate: 29.3 -> 32.7 (unchanged code: noise)
- cas.put / build.run (fsync): 11.6 / 11.6 -> 17.9 / 16.0 (fsync noise)

Bergen: partition_core 27.4 -> 17.3; everything else within noise.

RSS shows no material change (within the run-to-run spread). Rotterdam is now about 185 s of CPU. The largest
remaining items are partition_core (43 s: union_all, polygonize and covers/intersection), the ownership gate (30 s) and
elevated_abutment (28 s).

## 6. Not changed (and why)
- **run_correction distance**: about 8 s, profile. Inverse-squared-distance weighting needs every run's distance at
  every point, so there is no exact pruning. A subset would change the low bits of the weighted sum.
- **`_box_pairs` STRtree**: 9 s, in ownership_exact.py, forbidden for this task. The same swap or prepare idea probably
  applies (HYPOTHESIS).
- **make_comp**: barely moved (22 -> 20.6 s). The water distance was not its main cost. No profile was taken after the
  change, so its remaining cost is unattributed: open.
- **Partition union_all/polygonize**: GEOS-bound; no batching opportunity without changing arrangement semantics.

## 7. Crop finding: DOUBLE_OWNERSHIP in the PERF-1 Rotterdam crops (diagnosis only, not fixed)
Evidence: out/perf2/raw/crop2_{a25,a50}.json, from the pre-change code with the full error list, owner metadata and
2-D overlaps. The a25 crop is 500 m square and a50 is 700 m, both centred on the slice.
- All conflicts are in one place, about 245-280 m north of the centre, where a **level-3 deck component** crosses a
  **level-1 footway deck**:
  - level-3 component: BGT overbruggingsdeel G0599.b2198ab1..., wegdeel ...6a7f/6a7e, ondersteunendwegdeel ...6cce8d3;
  - level-1 footway: wegdeel G0599.170ade244d1f5..., fit group deckgrp-e4d87358.
- The conflicts are coincident (min |dz| = 0 mm) with overlaps of 0.07 to 83 m². In a50 they lie 70-100 m inside the
  crop border, so they are not slivers at the cut. A 7e-8 m² steep bridge_structure/building contact follows from the
  lowered deck.
- Cause (DEDUCED from the feature attributes):
  - In the full-slice release the level-3 component has `deck_fit_group = deckgrp-710e805d`,
    `deck_fit_influence_permille = 1000`, and is already `clipped_by_region = 1`.
  - In both crops the same pieces have `deck_fit_influence_permille = 0`: no observed fit. The level-1 footway lies fully
    inside the crop and keeps its fit.
  - `SceneBuilder._match_fit` accepts a PC-1 DeckFit only on EXACT member-set equality with the component.
  - The derived input `derived/pointcloud/rotterdam_slice1/deck_fits.json` was computed for the full slice, and the crop
    cuts that component differently. The match therefore fails (counted as component_mismatch or no match).
  - The deck falls back to the M1 rule (plateau, ramps from the crop-cut landings). That pulls it down to the height of
    the level-1 deck underneath; the a50 at-grade cells went from 1083 to 1105.
  - The exact ownership gate then correctly fails closed.
- Classification: **not a partition or clip geometry bug at the region ring.** It is a crop artefact here, because the
  crop reused a region-specific derived input. But it exposes **two real boundary-robustness issues that matter for
  adjacent-region work** (any bridge crossing a region border):
  - (a) deck-fit matching is all-or-nothing on member sets that depend on the region cut. Deck fits must be computed per
    region, or matched by overlap or geometry instead of exact membership.
  - (b) the rule fallback gives no guarantee against an observed lower deck: it can sink a high deck onto a lower one.
    The gate catches this, but the compile fails.
- Not verified: no crop compile with crop-specific deck fits was run, since that needs pointcloud processing. That is
  the next experiment to confirm (a).

## 8. Files
Changed or new (working tree, not committed):
- compiler/real/indexed.py (new)
- compiler/real/scene.py: import, `_polygonal_distance`, the zrule call
- compiler/real/meshing.py: import, `_membership`, `check_owner_preservation`, the extra_lines clip
- compiler/tests/test_perf2.py (new)
- handoffs/PERF-2-{1,2,final}.md

compiler/ownership_exact.py and validate/policy.py are untouched.

Scratch: /home/tecnagamer/open3dearth-data/out/perf2/scripts/{capture,crop_diag,crop_diag2,compare_releases,summarize}.py
and run_all.sh / run2.sh. Builds in out/perf2/builds can be deleted after review, 1.3 GB (capture 123 MB).
