# EDIT-5 design: footprint and terrain edits without an output-mesh gate (Part 1), and a local test UI (Part 2)

- Task: EDIT-5   Role: DESIGN (no code in compiler/, no commit)   Author model: Sonnet 5.5   Date: 2026-12-12
- Status: DESIGN ONLY. Every choice is provisional and reversible (AGENTS.md rule 5). Nothing here is a decision.
- Basis: research/places/edit3/{DESIGN,GUIDE,SCORES,REVIEW}.md, edit3/deferred/exact_terrain.py (two open findings), edit4/DESIGN.md, owner items 15, 16, 20, 23, 24, 26 of requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED (from code read) | ESTIMATE | HYPOTHESIS | SPECULATION.
- Evidence run: toy region only (compiler/ops/toy.py, 300 m x 300 m, 100 m terrain tiles = 9 tiles, 2 m drape cell, kerbs and shore surface off). Scratch scripts (not committed): `<data>/build/tmp/edit5/loc.py` (which records change) and `cert.py` (exact triangle-multiset comparison, captured inside the compile). Footprint edits were emulated by changing the source records (`make_toy(osm_extra=..., osm_drop=...)`, or a rewritten overpass file for the concave shape), which is exactly what the ops merge does at the observation boundary (edit3 DESIGN section 2); no compiler file was touched.

## 0. Summary
1. The terrain gates failed because they asked the wrong question of the wrong object. They compared two OUTPUT triangle meshes and tried to decide whether two different triangulations are "the same surface outside the cut". That has no exact definition on a triangle mesh (there is only a geometric equivalence, so a tolerance appears) and the cut itself was taken from the output (circular). Each repair moved the threshold.
2. The pipeline output is a deterministic function of its inputs (invariant I1). The edited release is therefore correct BY CONSTRUCTION when it is the ordinary compile of the edited source records; what remains to prove is only a LOCALITY statement: the edit changed nothing it had no right to change. That statement can be made on the INPUT side (which features and which drape cells may change) and checked on the output with equality of canonical bytes or exact vertex tuples, never with a tolerance and never with an area, plane or float32 argument.
3. ONE mechanism (section 5): **recompute and certify.** Baseline build B0 = compile(S0) and edited build B1 = compile(S1) use the same code. The input edit footprint E (old and new polygons) plus the pipeline's own contact and cell constants give an influence set Infl(E). Certificate: every feature and terrain tile outside Infl has the same content hash in B0 and B1; for every feature inside Infl, no exact triangle that differs lies outside the influence cells. Inside Infl nothing is compared geometrically; the unchanged exact ownership gate judges B1.
4. LOCAL-MEASURED on the toy (section 1): 8 footprint scenarios (add inside a tile, add straddling an edge and a corner, delete, move, add touching two neighbours, add across a road, concave L, add 0.1 m from a tile edge). Terrain tiles changed: 1 to 4, always exactly the tiles the footprint reaches. Every changed triangle (exact float64 vertex tuples, multiset difference) is within 1 drape cell (2 m, Chebyshev, centroid) of a cell the footprint touches. Touching neighbour buildings and an overlapped road change too, by the pipeline's own rules.
5. Not proven: the radius on real data (kerbs, shore surface, adaptive TIN, GEOS vertex ordering on a large arrangement, pull-push void fill). Prototype step P0 measures it on the real region before any code lands; the certificate fails closed if the radius is too small.
6. Terrain (height-field) edits are a later phase with the same mechanism (section 10): an input transform of the DTM, wider influence (every class draped on the field), and a global-dependency list (void fill, g_ref median).
7. Part 2 recommends a local web editor built on the existing static viewer (compiler/real/viewer.py): a stdlib HTTP server bound to 127.0.0.1, same op library as the CLI and the generator agents, denylist enforced by serving only a release that does not contain the private area.

---------------------------------------------------------------------------------------------------------------------

# PART 1: footprint edits (and later terrain edits)

## 1. Facts this design rests on
| # | Fact | Label / how |
|---|---|---|
| F1 | Ops are merged into the source records before the builder; an edited build is the ordinary compile of edited sources (edit3 DESIGN 2). No ops-specific geometry exists. | DEDUCED + edit3 tests |
| F2 | Level-0 is ONE planar arrangement (`meshing.conform_partition`: all candidate boundaries + the 2 m grid lines noded with `union_all(grid_size=1 mm)`; every face lies in one grid cell). Terrain = the unowned faces, assigned to a 100 m tile by `point_on_surface`, draped face by face (`meshing.drape_faces`, CDT per face, height = pure function of position). | DEDUCED (scene.py:230, scene_no.py:1204, meshing.py:107,224) |
| F3 | `clean_footprints` runs in KEY ORDER: piece = opening(polygon minus union of earlier pieces). A footprint edit can change every LATER-key footprint within contact distance, and so on transitively (a chain). | DEDUCED (scene_osm.py:169) |
| F4 | Precedence resolution means a footprint overlapping a road or water polygon changes that feature's faces. | LOCAL-MEASURED: way/900 and its centreline change when a building is added across it |
| F5 | Serial feature ids (`f-o3e-default-<serial>`) are allocated over the sorted key set. Adding or deleting a key renumbers every later feature, so UNCHANGED tiles and trees differ in `feature_id` and `observations` bytes. | LOCAL-MEASURED (add: 20 unchanged records differ only by id; delete likewise). ADR-identity.md governs; the equality below is on content, keyed by source key |
| F6 | Toy results (table). Compile 1 s each, nice. | LOCAL-MEASURED |

| scenario (toy) | tiles changed | other records changed | max Chebyshev distance of a changed triangle to a footprint cell |
|---|---|---|---|
| add inside tile (0,0) | 1 | new building | 1 cell |
| add straddling a tile edge | 2 | new building | not measured per tile |
| add on a 4-tile corner | 4 | new building | 0 |
| delete way/105 | 1 | the deleted building | 1 |
| delete way/101 (its edge lies on a tile edge) | 2 | the deleted building | not measured |
| move way/104 by 2 m (replace) | 1 | the building | 1 |
| add 3 m wide infill touching way/102 and way/103 | 2 | way/102, way/103 (shared walls), new | 1 |
| add across the road | 1 | road, road centreline, new | 1 (road) |
| concave L (6 vertices) | 1 | new building | 0 |
| add 0.1 m from a tile edge (not crossing) | 1 (the neighbour tile is NOT touched) | new building | 1 |

Limits of this evidence: planar-ish DEM, kerbs/shore/adaptive TIN off, 5 buildings. It supports the shape of the mechanism; it does not give the radius on real data.

## 2. Root cause: why gates on the OUTPUT terrain keep failing
Root invariant that was being guarded: "no feature other than the edited ones changed". The failing mechanism, each point DEDUCED from edit3 REVIEW.md rounds 1 to 5:
1. **No exact equivalence exists between two triangulations of "the same" surface.** After an edit, the faces touched by the edit are re-triangulated, so triangle sets differ even where the surface is unchanged. A gate must decide "same surface" by area, plane and height comparison. Every such comparison has a threshold (bounds, area 1e-9 m2, plane slack 1e-5 m, then float32 spacing of the highest vertex), and a counterexample sits just beyond any threshold (1.5e-11 m2 sliver, 8 um uniform shift, a 1000 m vertex that sets the tolerance for a whole triangle, duplicate and vertical faces, NaN and inf). Exact rational arithmetic removed the float noise but not the need for a height tolerance, and it exposed the second problem.
2. **The allowed region was derived from the output** (the cut = the edited buildings' own meshes). The gate then trusted the thing it was meant to check; a defect that enlarged the cut enlarged the exemption.
3. **It was validated on planar toy terrain only** (open finding 1 of exact_terrain.py): on real nonplanar terrain the float32 rounding of a re-triangulation near the cut exceeds one spacing, so the gate would reject legitimate edits.
4. **Identity noise**: serial ids shift (F5), so "bytes equal" was never available; the gate had to compare geometry.
5. **Repair pattern**: three rounds moved a tolerance; the AGENTS.md reassessment rule applies: the defect is the question asked, not its parameter.

The way out is to stop comparing re-triangulated meshes. The re-triangulation is made by the pipeline, deterministically, from inputs. The questions that remain are discrete and exact: (a) which inputs changed, (b) which output items can depend on those inputs, (c) is every other output item literally unchanged.

## 3. Invariants
- **L1 (determinism, existing I1).** Same sources + same code + same params => same bytes. Both builds run in the same environment (code digest, requirements.lock, params digest equal), never across environments.
- **L2 (one code path).** The edited release is `compile(S1)`; no ops-specific geometry, no patch of released tiles. Ops only change SOURCE records.
- **L3 (input-derived locality).** The set of items that may change, Infl(E), is computed from the source edit and pipeline constants only, never from output meshes.
- **L4 (exact outside).** Every item outside Infl is equal between B0 and B1 under `content_hash` (canonical bytes of the record without serial ids and observation ids, keyed by source key). Equality only; no tolerance, no area, no plane test, NaN or inf are just bytes (or refused earlier by the existing record validation).
- **L5 (nothing compared inside).** Inside Infl B1 is whatever the pipeline produced; correctness of B1 is the unchanged exact ownership gate plus the pipeline's own validators. (Residual: section 11.)
- **L6 (fail closed).** A violation of L4 is `OPS_LOCALITY_VIOLATION` naming the first differing key, its distance to E and the nearest op; no release is advanced. A too-small radius therefore only refuses; it never accepts a bad result.
- **L7 (ids).** Edited and created buildings get keys that never depend on op ids (existing rule for `tree:e:`); serial ids stay owned by the identity ledger (ADR-identity.md); L4 is keyed by source key.
- **L8 (same tool for generator and human).** The merge path is the one in edit3 section 8; footprint ops are ordinary ops with `author_class` owner or generator_agent.

## 4. Alternatives compared
| | A. Keep a geometric terrain gate (exact rational, edit3 deferred/) | B. Tile-level hash only | C. Recompute + input-derived influence set + exact certificate (RECOMMENDED = B then the triangle layer) | D. Incremental splice (re-cut only affected cells, paste into baseline tiles) | E. No gate, trust the pipeline and the exact ownership gate | F. Forbid footprint edits near anything (cut scope: only isolated buildings, no tile-edge crossing) |
|---|---|---|---|---|---|---|
| Exactness | exact area, but a height tolerance remains | exact (hash) | exact (hash and exact vertex tuples) | exact only if equal to full recompute | none | exact |
| Tolerance anywhere | yes (float32 spacing, open findings 1 and 2) | none | none (radius is a conservative SET size, not a numeric tolerance) | none | none | none |
| Detects a stray change far from the edit | yes (if the gate is right) | tile granularity: a stray change INSIDE a touched tile is invisible | yes: triangles outside the influence cells are exact-compared | depends | no | yes |
| Real nonplanar terrain | open finding | n/a | n/a (no surface comparison) | fine | fine | fine |
| Second code path | no | no | no | YES (splice logic) | no | no |
| Depends on a calibrated radius | no | yes (tile set from footprint) | yes (r cells, calibrated, fail closed) | yes | no | no |
| Cost | rational geometry, slow, 5 failed rounds | trivial | small (hash per feature; capture hook for triangles) | speed-up only | trivial | trivial |
| Verdict | REJECT (root cause, section 2) | adopt as the mandatory first layer | ADOPT | optional later optimisation, admitted only if a CI differential test proves bytes equal to C's full recompute on every fixture | REJECT (loses item 20's neighbour protection) | the fallback scope cut if P0 shows the radius is not bounded on real data |

Why not A with a real-terrain fix: the only way to make A sound is to bound heights of a re-triangulation, i.e. to prove a property of the CDT and the field sampler; C needs no such proof because it never asks it.

## 5. The ONE authoritative mechanism: recompute and certify
### 5.1 Definitions (all integers, region millimetres)
- S0 = source records without the layer's footprint ops; S1 = S0 with them merged (existing `merge`; the plan/apply two-phase logic stays). Height-only and tree ops need no certificate beyond what Milestone A already does (kept: terrain tiles equal, now expressed as the same certificate with E empty).
- E = for each footprint op, old polygon (replace, delete) and new polygon (add, replace), as source polygons after the existing coordinate conversion.
- Contact distance d_c = a function of pipeline constants: 2 x footprint_min_half_width (the opening radius used by `clean_footprints`) + the weld (1 mm) + the existing edit3 touch distance (50 mm), whichever is larger (DEDUCED; value computed by one function `contact_distance(P)`).
- Cluster K = connected component, in S0 union S1, of footprint polygons within d_c of E (transitive: F3).
- Candidate set Q = every other level-0 candidate polygon (road, water, others; for the generic profile `building_cands`, `water_cands`, road polygons) whose geometry comes within d_c of K.
- Cell set C = drape cells (level0 cell, 2 m; `terrain_adaptive.level0_cell(P)`) whose closed square meets K union (Q intersected with dilate(K, r)), dilated by r_cells. Declared r_cells = 2 (ESTIMATE; measured need on the toy is 1, so one cell margin). C is computed with integer cell indices from mm coordinates (no floats).
- Tile set T = 100 m tiles whose closed square meets C.
- Infl = (features keyed in K, features in Q, terrain tiles in T, trees? no: trees ground-anchor on the DTM only, unaffected by a footprint; the tree site rule that drops trees inside buildings is a separate dependency: trees whose position lies in K dilated by d_c are in Infl, DEDUCED, to be confirmed by P0).

### 5.2 Build and certify
1. Build B0 (the layer-free baseline; already exists for free by I2 and is cached by digest) and B1 = compile(S1).
2. content_hash(f) = SHA-256 of the canonical record minus `feature_id` and `observations` (these are derived from serial ids), keyed by external source key.
3. Certificate, all exact:
   - **C1 key set:** keys(B1) minus keys(B0) and the reverse are each contained in Infl (new, deleted, split or merged buildings).
   - **C2 outside Infl:** for every key not in Infl, content_hash(B0[k]) == content_hash(B1[k]); for every terrain tile not in T, the same.
   - **C3 (strong layer, needs the capture hook, section 9 P2):** for every feature in Infl whose key exists in both builds, the multiset of exact triangles (sorted triples of float64 xyz tuples) of B0 and B1 differs only in triangles whose centroid cell is in C. This catches a stray change inside a touched tile or a touched road far from the edit (the weakness of the tile-level layer) with no tolerance.
   - **C4:** the unchanged exact ownership gate and verify-region on B1.
4. Certificate record (side output next to the ops report, not in the release): digests of S0, S1, code, params and requirements.lock; E; K, Q, C, T sizes; the list of affected neighbours with reason (`cluster`, `overlapped_candidate`, `tile`); result per check. It is bound to the exact tuple of digests, so a stale certificate is ignored.

### 5.3 Neighbour exclusion with this mechanism
- An op's declared effect is the footprint E. Any change in a key outside Infl is a refusal (C2). Changes inside Infl that are not the targeted buildings are NOT silent: they are listed as "affected neighbours" (way/102 and way/103 in the infill case, the road in the road case).
- Policy (owner decision D1): default `neighbours: report` for touching/clustered buildings and tile re-triangulation, default refuse for an add whose interior overlaps an existing building (`OPS_FOOTPRINT_OVERLAP`, old behaviour) and for an op whose Q contains a road or water candidate (`OPS_OVERLAPS_ROAD`), each overridable per op by `neighbours: allow`. HYPOTHESIS that these defaults suit editors; the mechanism supports either.
- Ordering effect of F3: because later keys lose to earlier ones, a created building's key position decides who is trimmed. Created keys are `b:e:<layer>/<16 hex>` (content hash of `ekey` or of the canonical polygon), never op ids. Their sort position relative to `way/N` is deterministic and documented; the report names the building that was trimmed.

### 5.4 What this does to the four review-found classes
| Finding class (edit3 REVIEW) | Outcome |
|---|---|
| tolerance from the highest vertex | no height tolerance exists |
| duplicate coincident or vertical faces | multiset counts them exactly (C3); outside C2 any extra face changes the record hash |
| NaN, inf raising raw exceptions | comparison is on bytes/tuples; a NaN is an ordinary unequal value, no arithmetic is done on it |
| real nonplanar terrain | no surface equivalence is asked |
| 1.5e-11 m2 sliver, 8 um uniform shift outside the cut | any change outside C changes a hash or a triangle tuple: refused; inside C it is the pipeline's output by definition (L5) |
| serial id noise | content hash excludes serials (F5) |

## 6. Failure cases
| Case | Behaviour |
|---|---|
| Partial write of the ops layer | existing: temp file + fsync + rename on a directory fd; canonical bytes required |
| Crash during B1 compile | workspace CURRENT advances only after verify; certificate and report written before CURRENT (existing rule for ops_report) |
| Crash or stale cached B0 | B0 is cached under (S0 digest, code digest, params digest, lockfile digest); a cache entry that fails `verify-release` is ignored and rebuilt; B0 is never taken from another environment |
| Reused ids | `way/N` targets keep the existing `fp` stale check; created keys are content hashes, so two adds of the same polygon are `OPS_CONFLICT`; a replace names the source key and an `fp` point |
| Stale versions | op bound to a source record that changed upstream: existing `OPS_STALE`/`OPS_ORPHAN`; certificate bound to the digest tuple |
| Races | per-compile input snapshot (existing); baseline cache is content-addressed and written by rename; one heavy job at a time (heavy lock) |
| Two edits on overlapping or touching footprints (human vs generator, or two layers) | Milestone A has one ops input per region; within it two ops whose E come within d_c are `OPS_CONFLICT` (order is never the resolver); multi-layer priority stays deferred |
| Edit crossing a tile edge or the region edge | tile edge: allowed, T has several tiles (measured). Region edge: polygon partly outside the region is refused (`OPS_OUTSIDE_REGION`), never clipped silently |
| Invalid polygon (self-intersection, hole outside, duplicate vertex, < 3 vertices, area below `min_area_mm2`) | refused at schema (`OPS_BAD_VALUE`) or, for an area the builder releases, `OPS_NOT_REALISED` (existing code) |
| Concave or holed footprint | allowed; ring orientation canonicalised; fixture (section 8) |
| Edit under water/deck/bridge | Q contains the candidate: refused by default (D1); never silently cut |
| Cross-platform differences | GEOS/shapely version changes the arrangement; both builds always run in one environment; no committed expected bytes except via recompute |
| Radius too small (real data) | C2 or C3 fails: refusal with the offending key and distance; calibration test P0 and a permanent fixture catches regressions of the constants |
| Radius too large | less checking, still sound; reported as `infl_tiles`, `infl_cells` |
| Non-local pipeline effect (GEOS ring start vertex, void fill, global statistic) | would show as a C2 failure on a far tile; this is the main unknown (section 11) |
| Serial id shift after add or delete | not an error (F5); an owner/design note: community editing needs stable ids (item 16b); ADR-identity remap is outside EDIT-5 |

## 7. Measurable acceptance criteria (Part 1)
- F1 Soundness of the locality claim on the toy: for each fixture in section 8, C2 and C3 pass with r_cells = 2 and the observed maximum distance <= r_cells - 1.
- F2 Calibration is meaningful: with r_cells = 0 the add-inside, delete, move, infill and road fixtures FAIL C3 (killed mutant); with C = empty everything fails C2.
- F3 Planted violations are all refused by name: (a) one far terrain vertex moved by 1 ulp of float32, (b) an 8 um uniform shift of one far tile, (c) an extra coincident duplicate triangle in a far tile, (d) an extra vertical face, (e) NaN or inf height in a far tile, (f) a sliver of 1.5e-11 m2, (g) a far tree height changed, (h) a far road re-noded. None needs a threshold; each must give `OPS_LOCALITY_VIOLATION` with the key. These are the review counterexamples recorded in edit3 REVIEW.md.
- F4 No ops-only path: a grep/AST test shows footprint ops do not construct meshes or call terrain code; `compile(S1)` is called through the same function as a compile of a hand-edited source file, and a differential test shows: build from "source records edited by hand" equals build from "same edit as an op" on every product byte (including the manifest except ops entries).
- F5 No-ops byte identity unchanged (A3); height/tree ops byte behaviour unchanged (their certificate has E empty, T empty: all tiles equal).
- F6 Determinism: two builds in different cwd and order give the same certificate and the same release bytes.
- F7 Report: every affected neighbour is listed with a reason; none unlisted (fixture: infill lists way/102 and way/103; road fixture lists the road).
- F8 Real-region calibration (P0): on the real region (public window only), 20 synthetic add/delete/move edits at sampled positions: 0 certificate failures at r_cells = 2 and the maximum observed distance reported; if any failure, the radius is not bounded and the fallback F-column scope cut is proposed to the owner instead of a bigger radius.
- F9 Performance: B1 compile time as today (no extra heavy step beyond B0, which is cached); certificate cost <= 10 % of a compile (ESTIMATE; hashes only).
- F10 Mutants: at least 8 mutations of the certificate (drop C1, C2, C3; r=0; ignore K closure; include serial ids in the hash; compare after sorting only vertex sets; skip duplicates) all killed by fixtures.

## 8. Fixture plan (toy region; synthetic only)
Ops used (a new schema, proposal): `building.add{geom{ring}, set?, ekey?}`, `building.replace{target{key,fp}, geom{ring}}`, `building.delete{target}`. A move is a `replace` (one op, the certificate sees old and new). `geom.ring` open ring of integer mm, same as the pre-cut schema.
| id | fixture | expected |
|---|---|---|
| FP1 | add inside tile (0,0) | 1 tile in T; new key; certificate passes |
| FP2 | add across a vertical tile edge, across a corner | T = 2 and 4 tiles; passes |
| FP3 | add 0.1 m from a tile edge, not crossing | neighbour tile NOT in T and equal |
| FP4 | delete way/105; delete way/101 (on a tile edge) | passes; deleted key only in B0 |
| FP5 | replace (move) way/104 by 2 m; replace with a larger footprint | passes; old and new E |
| FP6 | infill touching way/102 and way/103 | K = {101..103,new}; affected neighbours listed; default policy per D1 |
| FP7 | add overlapping way/103 interior | `OPS_FOOTPRINT_OVERLAP` unless `neighbours: allow`; if allowed, 103 is trimmed or trims by key order, listed |
| FP8 | add across Toy Lane | `OPS_OVERLAPS_ROAD` unless allowed; if allowed the road is listed |
| FP9 | concave L, U-shape with courtyard, and a ring with a hole | pass; hole ring orientation canonical |
| FP10 | chain: A touches B touches C (all later keys) edit A | K is the whole chain (F3) |
| FP11 | two footprint ops within d_c | `OPS_CONFLICT` |
| FP12 | polygon outside / partly outside region; self-intersecting; area below min | the named codes |
| FP13 | add then delete the same shape in one layer versus no ops | byte-identical release (I2-like idempotence for equal source sets), proves L2 |
| FP14 | planted violations a-h (F3) | each refused with its key |
| FP15 | reorder ops in the file / reformat | same canonical bytes, same release |
| FP16 | edit plus height edit plus tree op in one layer | all certificates pass; report lists all |
All FP fixtures are built with `nice`, one at a time; toy compile about 1 s each (LOCAL-MEASURED).

## 9. Minimal prototype plan (not implemented)
- **P0 (measure first, ~0.5 day, ESTIMATE; real-data, heavy, public window only).** Using the real region compile of the owner's baseline (level 29d; never inside the denylist), add 20 synthetic buildings and 10 deletions at positions sampled from the public window, run `loc.py`/`cert.py`-style comparison, record the distribution of the distance and any C2 failure. Decision gate: if the maximum distance exceeds 2 cells or a far tile changes, stop and bring the finding to the owner (scope cut F) instead of enlarging the radius.
- **P1 (~1 day)** `compiler/ops/locality.py`: pure functions `contact_distance(P)`, `influence(E, S0, S1, P)` (integer cell sets), `content_hash(record)`, `certify(B0, B1, infl)`; unit tests with synthetic records and the planted violations.
- **P2 (~1 day)** capture hook: a read-only list of (key, class, vertices, triangles, attrs) handed to `certify` from `SceneBuilder.compose` output (not a new geometry path); used only when the ops input is present, like the existing hooks.
- **P3 (~1 day)** schema: lift `OPS_FOOTPRINT_DEFERRED` for `building.add|replace|delete`, rebuild bind/merge for polygons (the pre-cut version was not committed; reimplement against the current merge), created keys, conflict rules (FP7, FP11), `neighbours` policy field, report extension.
- **P4 (~1.5 days)** fixtures FP1 to FP16, mutation run, differential test F4.
- **P5** one independent review (reviewer family different from the implementer) of the certificate only; budget: one round plus one verification (the previous budget of three rounds on the old gate must not recur).
Total ESTIMATE 5 to 6 working days plus review, 0 downloads, 0 new dependencies.

## 10. Terrain edits proper (later phase; design intent only)
### 10.1 What the op is
The height field enters the pipeline as the DTM raster (`build_field` block-means the DTM per 2 m drape cell, then pull-push void fill, then road grading). The ONE authoritative place to edit it is the DTM INPUT, at the observation boundary, like ops for buildings:
- `terrain.patch{area{ring}, mode, ...}` with `mode` in `offset{dz_mm}` (add a constant), `set{z_mm}` (flat pad, e.g. a building platform), `plane{origin, slope}`, `smooth{radius_mm}`; all integer mm; plus `falloff_mm` (linear blend from the patch edge outward, default 0 = step refused unless `cliff: true`).
- Procedural verbs are expressions over these (grade a road corridor, level a pad for a footprint): they expand to patches before merge, so the generator and a human use the same primitives (owner item 20). Expressions and modules are the EDIT-2 L1 layer, still deferred.
- Implementation shape: the ops layer produces a sparse overlay of DTM source cells (cell index -> z mm, int); the field builder reads `dtm_with_overlay`; the raw DEM file and its pin never change.
### 10.2 Invariants it needs
- T1 edit is an input transform: cells outside the patch mask and falloff are bit-identical (exact raster comparison, trivial, no mesh).
- T2 influence is wider and spans classes: every item that samples the field in the dilated mask (terrain tiles, roads, building bases and wall heights, trees' ground anchors, water shore lift, kerbs): Infl_terrain = dilate(mask + falloff, drape cell + `road_grading_window_cells` + 1 fine cell). Same certificate: outside Infl_terrain every feature is content-equal; inside nothing is compared geometrically.
- T3 global dependencies listed and refused or flagged: pull-push void fill is not local (a changed coarse level moves void nodes far away); `g_ref` is the median of the whole DTM (used by deck plateau, so bridge decks anywhere may move); an adaptive TIN's refinement choices depend on global error control. Rule: a patch is refused if the region has voids or decks unless the certificate is run in global mode (every feature compared inside and outside; heavier). HYPOTHESIS that the default generic profile has none of these in the public toy; real data unknown (P0-T).
- T4 no NaN creation, z within physical bounds (existing DTM sanity), patch edge continuity (falloff) unless `cliff`.
- T5 conflicts: a patch under water, a deck or a building footprint of the same layer is refused or ordered (terrain first, then buildings: buildings read the ground) and reported; wall-top height of a building above lowest ring ground changes legitimately and is listed with generated vs edited values (item 23b).
- T6 provenance: edited ground is INFERRED (ops-edit step); OBSERVED only with a declared survey source (existing confidence rules).
- T7 stable ids: no identity change (no key added), unlike footprint edits.
- Open finding 1 and 2 of exact_terrain.py are closed by the same argument as section 5.4: no surface equivalence is asked.
Gate to start this phase: Part 1 prototype accepted and reviewed. Effort ESTIMATE 4 to 5 days after that, plus P0-T measurement.

## 11. Honest unknowns and residuals (Part 1)
1. The radius on real data is unmeasured (kerb ramps, shore surface, adaptive/TIN modes, 10^4 faces arrangements). The toy supports 1 cell; the declared 2 is an ESTIMATE.
2. GEOS vertex/ring-start ordering could in principle change the triangulation of an unchanged face when the input line set changes; the toy shows no such case (all differences were within 1 cell) but a 1.5 km arrangement is untested (HYPOTHESIS that it is local).
3. C3 needs a read-only capture of the exact triangles inside the compile; if capture proves invasive, the mandatory layer is still C1 + C2 (tile and feature hashes) and C3 becomes a post-product comparison on quantised record positions (exact on integers, still no tolerance).
4. Inside Infl a defect that stays within C is not caught by locality; it is the pipeline's output and is judged by the exact ownership gate and by visual before/after (Part 2). This is the price of removing the mesh comparison, and it is the same trust the project already places in the generator for any unedited area.
5. Key-order dependence (F3) and serial renumbering (F5) are properties of the existing pipeline; footprint adds in a community setting will want stable ids (item 16b); not solved here.
6. The profile coverage is `generic` only (as Milestone A).

---------------------------------------------------------------------------------------------------------------------

# PART 2: a local UI so people can test the editor

## 12. Constraints
- Local only: a server on 127.0.0.1, no hosting, no accounts, no outward contact, no downloads, no new dependencies (item 16, AGENTS.md rule 9). The viewer's three.js r147 is already vendored under the data cache (compiler/real/viewer.py); Chromium exists locally for headless tests; Blender and JOSM are NOT installed (no installs are authorised).
- Same write path as the CLI and the generator: today `cli.py` has per-command functions that take argparse objects (`cmd_review_mark` appends and rewrites the layer). The design needs ONE small library `compiler/ops/api.py` (`new_layer, append_op, remove_op, check, diff, apply`), with the CLI, the web server and generator agents all calling it. A test asserts that no other module writes a layer file, and that the same op via CLI, API and HTTP gives byte-identical layer bytes.
- Privacy (memory rule, item 25c): the owner's private area must never be displayed. Existing convention: an owner-maintained, pinned (sha256) denylist outside the repo in the data root (`<data>/private/`, discs, feature keys, polygons; `roof_colour.load_denylist` refuses an in-repo file, a symlink, an empty file; EDIT-4 3.4 buffers 135 m tile / 45 m point). The UI reuses that loader or a general file of the same format (decision D3).
- Intent, author, author_class are mandatory on every op (item 24); UI writes `author_class: owner`, the author handle from a launch argument, `intent` from a drop-down.

## 13. Approaches compared
| | U1 Static HTML + local Python server | U2 Blender integration | U3 JOSM-like plugin / OSM editor |
|---|---|---|---|
| What it is | extend the existing static three.js viewer with a stdlib `http.server` on 127.0.0.1 and a small JSON API calling `ops.api` | Blender add-on: import the release GLB, pick a building, panel writes ops via `ops.api` | JOSM Java plugin or an OSM-style web editor (iD) editing OSM XML/GeoJSON |
| Dependencies | none new (stdlib; pygltflib/trimesh already in the env if a GLB must be rewritten) | Blender (not installed; install not authorised; version-fragile Python API) | JOSM/Java (not installed), or a hosted iD with tile servers (outward contact), plus a GeoJSON/OSM-XML round trip that does not exist (edit3: deferred) |
| Smallest useful thing | days | weeks (add-on, importer, panels, packaging) | weeks to months |
| 3D preview and click-to-pick | already exists (userData.feature_id raycast) | strong, but a second renderer unlike the product | 2D only |
| Footprint drawing | 2D canvas on the plan view: moderate work | very strong tools | very strong 2D tools |
| Testability without a human | HTTP-level tests, headless Chromium screenshots (existing SwiftShader path) | hard (needs Blender headless) | hard |
| Privacy control | server decides what to send; release served contains no private area | harder to guarantee; a file on disk | OSM data of the area would sit in the editor |
| Fit to owner items | local, no accounts; generator and human share `ops.api` | fine, but Blender-only users | encourages an OSM data flow that the licence/terms work (item 21) has not cleared |
| Verdict | RECOMMENDED | defer; maybe a later exporter for modelling complex buildings | reject for now (needs interchange, terms, outward data flow) |

## 14. Recommendation: U1 in five milestones
Server: `python -m compiler ops serve --region REGION.json --layer LAYER.ops.jsonl --data-root <data> --port N`. It binds 127.0.0.1 only; prints a URL with a random per-launch token; rejects any request without the token; checks the Host and Origin headers (DNS-rebinding and cross-site POST defence); serves only a fixed whitelist of files; no path comes from the client (the client names features and ops, never file paths); body size cap; one write at a time under a lock; no CORS; no external fetches (CSP `default-src 'self'`).
Privacy (D3): the server REFUSES TO START unless the release it serves was built from a region whose bbox and features pass the denylist test, i.e. the private area is not in the served artefact at all (a "public window" region compile whose bbox excludes the denylist cells plus buffers). Filtering a full release at serve time is rejected: a GLB buffer carries all geometry bytes even if nodes are hidden (SPECULATION about the cost of rewriting; the safe design avoids needing it). The API also rejects any op whose target key or position falls inside the denylist (belt and braces), without echoing why.

| Milestone | Content | Acceptance | Effort (ESTIMATE) |
|---|---|---|---|
| UI-0 read-only | serve the plan view (existing top view) and 3D preview; click a building: panel with source key, attributes, kind/assertions, generated values; stream the GLB as a file instead of base64 in scene_data.js (the base64 embedding will not scale to a real region: UNKNOWN size on the owner's region) | HTTP test: token required, host/origin checks, whitelist, no path traversal; headless screenshot of the toy; denylist startup refusal fixture (a toy release with a planted zone must refuse) | 1.5 to 2 days |
| UI-1 attribute edits | forms for height_mm, levels, roof_colour, review-mark (area drawn as a box), note; intent drop-down; POST -> `ops.api.append_op` -> `check` -> canonical atomic write; list of ops with delete/undo (`remove_op`); inline `ops check --region` result with the existing codes | op bytes via UI == op bytes via CLI (fixture); every error code shown; invalid inputs refused by the schema, not by the page | 2 to 3 days |
| UI-2 diff and apply | button "build preview": runs `ops apply` into a scratch dir (nice, queued, one job at a time, progress; toy 1 s, real region minutes) and shows before/after toggle, per-feature generated-vs-edited table from the ops report, changed-feature list, certificate summary | before/after on the toy matches the existing demo render; a failing build shows the code and op id; report contains no private feature | 2 to 3 days |
| UI-3 footprint edits (needs Part 1 P1 to P4) | draw / move / delete polygons on the plan view with integer snapping, concave allowed; before saving, show the INFLUENCE overlay (cells, tiles, affected neighbours) computed by `locality.influence` and the policy decisions D1 | the overlay equals the certificate sets of the build; refused cases show their code; same op bytes as CLI | 3 to 4 days after Part 1 |
| UI-4 terrain patches (needs Part 1 phase 2) | brush/area, mode, falloff; overlay of influence | as above | 3 days after phase 2 |
Total through UI-2 about 6 to 8 days (ESTIMATE), UI-3 and UI-4 depend on Part 1.
Generator agents use `ops.api` directly (no server); a generator-written layer can be loaded in the UI like a human layer, with `author_class: generator_agent`, which demonstrates item 20's "same tool". The UI edits one layer per session (Milestone A limit).
Tests: stdlib `unittest` plus `urllib` against a server on an ephemeral port; headless Chromium (already used by viewer.py) for screenshots; no UI framework.

## 15. Unknowns (Part 2)
1. Size and load time of a real-region GLB in the browser (the owner's real region); may need per-tile GLBs.
2. Picking maps a mesh to a feature via `userData.feature_id`; mapping that id to the SOURCE key (ids are serials, F5) needs the release's external keys served by the API (available in feature records; to be confirmed in UI-0).
3. 2D polygon drawing quality on a plan view is a UI-3 risk; an alternative is "paste GeoJSON/WKT ring" first (local file, no GUI work).
4. The role of three.js r147 (old, vendored, MIT): fine offline; upgrading is a separate, un-authorised download.
5. Whether a headless-browser test is stable on this machine (SwiftShader worked for viewer.py screenshots).

## 16. Owner decisions needed
- D1 Neighbour policy defaults for footprint edits: report vs refuse for touching buildings, overlap of an existing building, overlap of a road/water (section 5.3). Recommended: report touching; refuse overlap of a building interior, road or water unless `neighbours: allow`.
- D2 Approve the P0 real-region measurement (heavy compile, public window only) and the fallback scope cut F (isolated footprints only) if the radius is unbounded.
- D3 Denylist for the UI: reuse the existing roof denylist file or create one general `<data>/private/denylist.json` of the same format; and approve the "serve only a public-window release" rule.
- D4 Approve `compiler/ops/api.py` as the single op-writing library (CLI and generator agents move onto it; no behaviour change).
- D5 Whether footprint edits may add new keys in the generic profile before stable-id work (F5/item 16b) is done.
- D6 UI order: UI-0 to UI-2 now (attributes) while Part 1 is prototyped, or wait for Part 1.
- D7 Whether the terrain phase starts only after Part 1 review (recommended).
Nothing in this document authorises hosting, accounts, downloads, spending or outward contact.
