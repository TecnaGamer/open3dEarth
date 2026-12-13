# EDIT-14: terrain sculpt (design only; nothing in compiler/ changed; nothing committed)

Role: designer. Date 2026-12-13. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Inputs read: AGENTS.md, USER_DIRECTIVE_2026-12-09 items 15/16/20/28-30, edit7/DESIGN.md (T6, 2.3), edit3/DESIGN.md (terrain gate),
edit6/{REVIEW4,deferred/README}, handoffs EDIT-11/12, and the code: real/terrain.py, terrain_adaptive.py, meshing.py, scene.py,
scene_no.py, scene_osm.py, shore_surface.py, kerb_osm.py, assets/instances.py, ops/{schema,merge,api}.py, ops/ui/{server,privacy}.py.
Evidence scripts (scratch only, monkeypatch the compiler from outside, no compiler edit): research/places/edit14/evidence/.

## 0. Findings that decide the design
F1 (LOCAL-MEASURED, code read) ONE height authority exists. Every level-0 surface is `meshing.drape_faces(faces, z_fn)`: a CDT per face with
   no Steiner points, then z lifted by a pointwise function of (x, y) = `Field.sample` (bilinear on a 2 m node grid, `drape_cell_mm`
   2000) + the shore rule (+ kerb offsets in `kerb_osm`). So the XY topology of terrain, roads, footways does not depend on z.
   Trees take their anchor z from the SHIPPED ground feature (assets/instances.py `ground()`), buildings take base from the ground
   at the footprint ring. Terrain tiles (`terrain-tile:E..N..`, 100 m, `terrain_tile_mm`) are only the unowned faces cut by tile.
F2 (LOCAL-MEASURED) Injecting a height bump at FIELD level (after `build_field`) is local in the final released GLB; injecting at DTM level
   is not (a building 33.8 m from a 15 m bump moved, region of the pull-push hole fill and block mean; cause DEDUCED, not diagnosed).
   Table in section 2.3. Therefore the overlay is added to the Field nodes, never to the DEM raster, and never to source data.
F3 (LOCAL-MEASURED) Building meshes depend on neighbours: a ground change under building A changed the TOPOLOGY (vertex count) of
   3 buildings 6.6 to 9.0 m from the bump (shared wall levels, `meshing.walls(levels=...)`). A tile-only or footprint-only locality model
   would miss them. This is the exact trap of EDIT-6 (hand model of encoding); section 2 does not model it.
F4 (LOCAL-MEASURED) Seams: 0 height mismatches among 15,750 coincident terrain vertices (Fells window, edited) and 898 (toy). A bump centred
   on a tile corner changed 4 of 9 toy tiles by 86 vertices each, all dy 1.000 at the shared edge. Pointwise function => no stitching logic.
F5 (LOCAL-MEASURED) Zero overlay is the identity: toy release id with a delta of 0 equals the no-overlay release id; two runs with a bump give the
   same release id (determinism). Ground classes keep vertex counts and indices; only y moves, x/z move <= 0.031 mm (curvature of the
   local frame, only on vertices whose y moved).

## 1. Data model (ops)

### 1.1 One mechanism, replaces the EDIT-7 proposals
EDIT-7 proposed two ops (`terrain.patch` polygon, `terrain.overlay` sparse cells). They would be two evaluators. Replaced by ONE op
family evaluated by ONE function. The "overlay" is the DERIVED delta field (never stored as truth); the op log (strokes) is the truth (E2).

```
{"op":"terrain.sculpt","id":"t000017","mode":"offset","path":[[x_mm,y_mm],...],"radius_mm":8000,"hardness_permille":300,
 "dz_mm":500}                                   # raise (+) / lower (-)
{"op":"terrain.sculpt", ..., "mode":"level",  "z_mm":3200}                 # pull toward an absolute height (pad)
{"op":"terrain.sculpt", ..., "mode":"smooth", "passes":2}                  # relax toward the 3x3 mean
{"op":"terrain.sculpt", ..., "mode":"ramp",   "z0_mm":3000,"z1_mm":4500}   # path = exactly 2 points; plane along A->B
```
Common fields as every op (id, why, author, intent...). Schema `o3e.ops/2` (strict superset of /1, written as version 2 only when used).
Coordinates: integer mm in the region CRS (same frame as tree.add `at`). Heights: integer mm in the region vertical datum (the Field's own).
Engine neutral: no engine, material or layer name appears (E5). Materials stay `material.set kind=terrain` (EDIT-11).

### 1.2 Semantics (deterministic, order-defined, integer)
- Order: ascending op id (bytewise), the existing `SORT`; later strokes see the result of earlier ones (`level` after `offset` levels the raised ground).
- Node grid = the compile's Field grid (x0 + i*cell). Sculpt resolution is therefore `drape_cell_mm` (2 m in Fells) (DEDUCED from F1; finer is open question Q1).
- Weight per node: d = distance from node to the stroke capsule (polyline buffered; one weight per stroke, so the result does NOT depend on how many
  mouse samples the editor took). t = d / radius. w = 1 for d <= hardness*r, else smoothstep 3u^2-2u^3 with u = (1-t)/(1-hardness), 0 for t >= 1.
  All in int64 ppm arithmetic: d^2 integer compare, one correctly rounded sqrt then an integer correction step, no trig/exp/pow. Result is bit-identical
  across platforms and in the JS preview (Number holds these products exactly; max 1e12 < 2^53). (DEDUCED; parity test in M0.)
- offset: delta += w * dz.  level: z' = z + w * (z_target - z).  ramp: z_target = linear along A->B by orthogonal projection (clamped), then as level.
  smooth: `passes` Jacobi passes of z' = z + w * (mean3x3(z) - z); passes <= 8; support grows by passes*cell.
  The current z for level/smooth/ramp = base Field z (after road grading and shore fill) + earlier strokes.
- Materialised: delta_mm int32 array over the touched node window only (sparse by stroke bounding boxes). Applied as
  `z = np.where(delta != 0, z + delta/1000.0, z)`: nodes with delta 0 keep their exact float bits (F5).
- Bounds (ESTIMATE, rationale: numpy cost about 1 ms per 1e4 nodes): path <= 64 points; radius 1 m .. 100 m; |dz| <= 50 m; passes <= 8; strokes <= 2000
  per layer; total touched nodes <= 4e6; sum of node-evaluations <= 2e7. Support (radius + passes*cell + 2 cells) must lie inside the region bbox
  (else OPS_OUT_OF_REGION; avoids `Field` edge clamping). Violations are schema/validate errors, never silently clipped.
- Never mutates source data: the DEM raster, `Field` built from it and every pinned input are untouched; the overlay is added in memory in a copy
  of the Field and appears only in compiled products and in the pinned op layer.
- Honesty: vertices in the support carry height assertion INFERRED with provenance step `terrain-sculpt@1` + the op ids (as `_ops_prov` does for
  tree ops); `z_rule` becomes `dtm_field+sculpt`. Source vintage/licence of the DEM is preserved (the overlay adds the layer's `source`/author).

## 2. Compiler consumption and the locality invariant

### 2.1 Opt-in and the hook (ONE place)
Region param `terrain_sculpt: "ops"` (like `roof_shapes`); ops present without the flag -> OPS_NOT_ENABLED; flag with 0 terrain ops -> release
byte-identical to flag-off (acceptance test; F5 is the evidence for the identity of a 0 delta). Flag off: code path not entered (as EDIT-11/12).
Hook: a single factory `terrain.finish_field(field, overlay)` called where a Field becomes final: `build_field` return (covers scene.py, scene_no.py
and the second `build_field` call inside `shore_surface.apply`, which REPLACES `b.field`), and `AdaptiveField` construction. A static scan test
(as UI-1 E1) requires that no code constructs a Field without it. Caches (`_cm`, `_cmin`) are lazy and built after, so `upper/lower/cell_max` see it.
Mode limits in M1 (fail closed, OPS_NOT_ENABLED with reason): `terrain_mode != "grid"` (adaptive refinement lines depend on z, topology would change
inside the support) and any stroke whose support meets a declared corridor_v1 zone (that mechanism replaces ground_z inside zones).

### 2.2 What depends on terrain height (owner / reader table)
| consumer | how it reads ground | with the overlay | evidence |
|---|---|---|---|
| terrain tiles | drape_faces(rest_ground_z) | z-only change, same triangles | LOCAL-MEASURED: 4 tiles, vertex counts and indices equal |
| roads, footways, centre lines | ground_z, kerb offsets | follow the sculpt (default, Q2) | LOCAL-MEASURED |
| kerbs (kerb_osm, mode deficit) | ground + per-edge deficit | shift AND re-shape (nonlinear) | LOCAL-MEASURED: 12% of moved road/kerb vertices differ >5 mm from base+delta, max 0.27 m |
| shore rule / bank walls | max(z, wl+T+1 mm) pointwise | deviates only on shoreline vertices | DEDUCED |
| buildings | base from ring ground; wall levels shared with neighbours | base moves, neighbour walls re-split | LOCAL-MEASURED: 6 changed, 3 topology changes |
| trees | anchor z = shipped ground z | follow | LOCAL-MEASURED: 4 of 276 changed |
| collision.o3col, features.arrow, instances.arrow | derived from the same meshes | change where those change | LOCAL-MEASURED (files differ; per-feature compare in 2.4) |
| decks, tunnels (`upper/lower/cell_max`, deck_under_ok) | 3x3 cell max/min | clearance can fail | DEDUCED, not measured (no bridge in the window): compile refusal named per op |
| ledger, ids, local frame origin | independent of heights | unchanged | LOCAL-MEASURED (ledger sha and feature ids equal, 1059 keys equal) |
| GLB normals | none shipped in these packages (POSITION only) | nothing to derive | LOCAL-MEASURED |

### 2.3 Measurements (LOCAL-MEASURED; nice 19; load average about 14 on 16 cores; one compile at a time)
Bump = cosine bump, R 15 m, dz 2 m, centred at local (-0.5, 75) of the Fells window; toy R 20 m, dz 1 m.
| run | wall | features changed (of) | farthest changed feature (min vertex distance to centre) |
|---|---|---|---|
| toy none / dtm / field | 1.6 / 1.3 / 1.3 s | 0 / 2 of 21 / 2 of 21 (1 of 9 tiles, 1 of 5 buildings, dy <= 11 mm) | |
| toy corner (field) | 1.3 s | 4 of 21 (4 of 9 tiles) | |
| Fells window none | 15.5 s | (baseline 1059 features) | |
| Fells window DTM-level | 15.8 s | 24 of 1059 | 33.8 m (a building; R + 18.8 m): NON-LOCAL leak |
| Fells window FIELD-level | 15.1 s | 21 of 1059 (6 building, 4 tree, 4 terrain, 2 road, 2 centre line, 2 kerb, 1 footway) | 17.4 m = R + 2.4 m (< R + cell diagonal 2.83 m); 0 unchanged features within R |
1038 of 1059 GLB nodes are bit-identical (per-node hash of positions, indices, material). Peak RSS 441 MB. A 2 m sculpt cell on a 100 m tile: terrain tile
has about 1.3k to 2.2k vertices (measured), so a stroke does not blow up mesh size (no re-meshing).

### 2.4 The locality invariant WITHOUT a hand-written certificate (options)
Invariant L: every compiled feature whose geometry is not within the stroke influence of the overlay is bit-identical, in the RELEASED artefacts, to the
layer-free release. It is checked by observation, not derived.
| option | idea | verdict |
|---|---|---|
| O1 scene-object neighbour gate (existing `merge.collect`, EDIT-3) | compare feature objects | REJECT for terrain: compares objects, not released bytes (the EDIT-6 failure family); also it forbids the intended terrain change |
| O2 recompile-and-diff of FINAL released artefacts | compile B1 with the overlay, diff against the layer-free release B0 (content addressed, usually cached), per feature, from the released bytes | RECOMMENDED |
| O3 construct-by-design (re-mesh only tiles in the support, stitch by shared edge heights) | needs an incremental compile (EDIT-7 3.3 option B, ESTIMATE 3 to 5 d); F3 shows tile is not the dependency unit (neighbour buildings); F4 shows stitching is automatic already | NOT for locality; a later PERFORMANCE milestone, always verified by O2 |
O2 definition (decoders read the released bytes only, one canonical record per feature `(class, key)`):
1. Records: `features.arrow` row (positions, triangles, attributes), the `visual.glb` node keyed by `extras.key` (POSITION, indices, material),
   `collision.o3col` per-feature record, `instances.arrow` row. Any feature present in one release and not in the other is a violation.
2. Changed set Ch = features whose record differs in any artefact. Allowed set Al = features whose B0 or B1 xy extent comes within
   `m = sqrt(2)*cell + 1 m` of the support polygon S (stroke capsules buffered by r + passes*cell), PLUS buildings that share a lattice vertex with a
   building in that set (the one-hop wall-level coupling of F3; the margin is a stated policy, not a proof).
3. Verdict: Ch subset of Al, else OPS_TERRAIN_NEIGHBOUR_CHANGED naming the first features (fail closed; a false refusal is allowed, a false accept
   is not, because nothing is inferred: a changed feature outside Al is seen directly).
4. Z-only check for ground classes (terrain, road, footway, kerb, road_centerline): vertex count and index array equal; |dx|,|dz| <= 0.1 mm in the local
   frame, and zero wherever y is unchanged (F5: measured max 0.031 mm). Catches a re-meshing or a topology edit hidden in a "height" change.
5. Inside Al there is NO claim except determinism of the build (ledger equal, B1 compiled twice equal in a test).
Why this survives the EDIT-6 lesson: the check never says "this change is explained by that dependency"; it only bounds WHERE changes may occur and
reads every comparison from released bytes. Derived values (normals, wedge ranges, order, materials) are inside the compared record by construction.
Mutation tests (must be killed): each decoder drops one artefact; a poisoned feature far from S in each artefact; a topology change in a ground class; a
shifted vertex by 1 ULP; margin = 0; skipping `collision`.
Cost: B1 is one more full compile of the editing window (15 s measured) plus B0 (cached). Honest limit: touched-area compile does not exist (EDIT-7 3.4);
in the editor, Save appends ops and the compile runs in the background as for roofs (`/api/compile` route).

### 2.5 Preview versus compile (fidelity plan)
Preview height of a baseline GLB vertex v of class terrain/road/footway/kerb = y_base + bilinear(delta nodes at v.xz), computed in the client by the SAME
integer evaluator (JS port, parity vectors from Python in CI). Because XY topology is invariant (F1, F4) the preview mesh IS the compiled mesh except y.
Measured gap of that formula against the real compile, Fells bump (vertices of changed features, all with the analytic delta on the true node grid):
terrain 98.2% within 5 mm, max 0.62 m (shore/kerb neighbourhood); road 12% >5 mm (max 0.27 m); footway 12% (0.52 m); kerb 12% (0.22 m); buildings 38% (max
0.98 m: base follows the ring maximum, walls re-level), trees 59% of 4 trees (0.15 m). So: terrain fill exact to the vertex in the open; road, kerb, building and
tree show "approximate" (hatched) until the compile of the same op-set hash returns (E3). The hatch comes from the same ownership table as 2.2, not from guesses.
Fidelity acceptance (M3): median |preview - compile| <= 2 mm for terrain vertices outside a 5 m shore/kerb band; the band is reported, never hidden.

## 3. Editor UX (3D, extends editor3d.js; one new tool "Terrain", key T... existing keys: v h t m, so use `g` for ground)
- Brush ring follows the cursor on the ground by ray cast on the loaded baseline GLB; wheel = radius (with number tag "radius 8 m"), Shift+wheel = hardness.
- Modes in a strip: Raise, Lower (same op, sign of dz_mm), Smooth, Level (click sets the target height from the ground under the cursor, shown as
  "level 3.2 m"; Alt+click picks a height without painting), Ramp (drag A then B; both heights default to the ground at A and B).
- Live preview while dragging from the evaluator (a stroke of N mouse samples is a path; the weight is per stroke, so the shown result equals the saved one).
  Only the vertices of loaded terrain/road/footway/kerb meshes inside the stroke's bounding box are rewritten (ESTIMATE < 2 ms per frame for 1e4 vertices).
- One drag = ONE op batch (`append_ops`, E6): one `terrain.sculpt` with the path simplified to <= 64 points (Douglas-Peucker with tolerance radius/20, a
  stated rule applied BEFORE preview so shown = saved). Undo/redo = remove/restore of the session's last batch through `api.remove_op`; earlier sessions
  get an explicit revert op (EDIT-7 T8). No state outside the op log.
- Seams: no seam handling in the editor (pointwise height; F4). The editor shows a hatched "will be recomputed" outline around S + margin and lists the features
  inside (buildings and trees move with the ground; "ground changed under 3 buildings, 4 trees").
- Status: preview only -> compiling -> verified (invariant L holds) | refused (feature named, in words). Before/After uses the real compiled GLB (EDIT-9/10 route).
- Not offered: freehand per-triangle editing, cliffs (a step inside one cell), editing roads/water geometry (source-driven, Q5 of EDIT-7 stands).
Generator parity (item 20): the generator writes the same `terrain.sculpt` ops (a pad, a ramp, a berm); no second API.

## 4. Privacy
- The UI serves only a public-window release (UI-1 I4). The denylist (`<data>/private/denylist.json`, discs, polygons, feature keys) is applied to terrain
  ops at validate time: any stroke whose support S buffered by the margin of 2.4 meets a denied polygon/disc is refused with the GENERIC message
  (`privacy.py` never says which rule or where). Reason: a stroke next to a denied building changes that building's base in the public output.
- The B0/B1 diff report names features, so it is shown to the editor only for features that pass the same gate; denied features are listed as a count.
- Level target heights come from the compiled public mesh under the cursor, never from a source outside the window.
- The ops layer holds only strokes in region mm; it is not published. No screenshot or note of the owner's home (1800 Eastern Ave) is produced; test fixtures
  use the toy or an open street. DEM and the sculpted result carry the same licence/attribution as before (overlay adds no third-party data).

## 5. Failure cases (each is a fixture)
| case | expected |
|---|---|
| stroke leaves the region / touches bbox edge | OPS_OUT_OF_REGION at validate |
| radius, points, strokes, total node budget exceeded | schema error (never clipped) |
| flag off with terrain ops; /1 header with terrain op | OPS_NOT_ENABLED; OPS_UNKNOWN_OP |
| adaptive/TIN terrain mode, corridor zone | OPS_NOT_ENABLED with the reason |
| stroke near deck or tunnel fails deck clearance | compile error mapped to the op ids, layer unchanged |
| partial write / crash during Save | append is atomic (E6); compile runs from the pinned layer; a half-built release is never CURRENT |
| source DEM re-pinned later | offset/ramp keep meaning (relative / absolute z); smooth and level read the new base; op layer pins source digests, a mismatch is OPS_STALE (existing pin check), never silently re-applied |
| two ops same id / reused id after undo | existing duplicate-id refusal; undo reuses no id (monotonic counter in the session) |
| float or platform difference | integer evaluator + parity vectors Python vs JS; release id equal on two platforms (HYPOTHESIS, one platform available) |
| overlay changes outside Al (a pipeline dependency not seen yet) | OPS_TERRAIN_NEIGHBOUR_CHANGED, fail closed; investigate, never widen Al to pass |
| overlay on water/sea nodes | allowed to edit the field, but the shore rule dominates; stroke whose support is >50% water: warning "no visible effect" |
| huge Save while compile running | latest wins (existing queue rule) |
| two authors, concurrent strokes | compare-and-set `base_sha` (UI-1); order by id then defined |

## 6. Acceptance criteria (measurable; never relaxed to pass)
A1 Flag off: product files byte-identical to `git archive HEAD` (as EDIT-11 identity.sh); flag on with 0 terrain ops: release id equal to flag off.
A2 Evaluator: Python and JS produce identical int32 delta arrays on 200 random strokes (all modes); order change gives different result only where defined.
A3 Fells window, 10 strokes of every mode in 3 places incl. one on a tile corner and one near a shore: invariant L holds (Ch subset Al), ground classes
   z-only (2.4 item 4), 0 seam mismatches over all coincident vertices, release deterministic (two builds equal).
A4 Mutants of 2.4 all killed; one fail-first fixture per refusal row of section 5.
A5 Fidelity: numbers of 2.5 reported per class on the same strokes; terrain open-ground median <= 2 mm.
A6 Source immutability: sha256 of every pinned input unchanged before/after; overlay never written outside the layer and the release.
A7 UI: one drag = one batch; undo restores byte-identical layer; Esc cancels; privacy refusal message generic (test with a poisoned denylist fixture).
A8 Performance: save-to-verified on the Fells window <= 60 s (ESTIMATE from 2 x 15 s + diff); preview frame <= 16 ms for 1e4 vertices.

## 7. Effort and milestones (ESTIMATE, working days, one implementer)
| M | content | days |
|---|---|---|
| T0 | schema `terrain.sculpt` (/2), evaluator (numpy, int), JS port + parity vectors, validate bounds, flag plumbing and OPS_NOT_ENABLED | 2 |
| T1 | `terrain.finish_field` hook (+ static scan), merge integration (ops pinned in region; sculpt provenance), flag-off identity test | 1.5 |
| T2 | released-artefact differ (`release_diff`: arrow, GLB, collision, instances decoders), Al computation, z-only check, mutation tests, refusal codes | 2.5 |
| T3 | editor tool (brush, modes, preview, batch, undo, hatch, status), privacy gate, `/api/terrain-preview` NOT needed (client evaluator) | 3 |
| T4 | Fells measurement (A3, A5), screenshots, review hand-off | 1.5 |
| total | | about 10.5 (range 8 to 14) |
Optional later (not in the estimate): incremental compile (O3, 3 to 5 d), finer edit cell with refinement lines (Q1, 3 d, topology changes inside S only; needs its own measurement),
corridor and adaptive mode support (3 d), heightmap import op (generator, 1 d).
Review plan: a reviewer of a different model family, fed the differ and its mutants first (EDIT-6 lesson).

## 8. Open owner questions (max 5; default = recommended)
Q1 Sculpt detail: is the 2 m node grid of the compile (about the DEM detail) enough, or do you want 1 m or finer ground? Default: 2 m now, finer later as an option.
Q2 Should roads, footways, buildings and trees follow the sculpted ground (a hill under a street lifts the street; Level makes pads)? Default: yes (one ground authority); the editor shows what moves.
Q3 Near bridges, tunnels and the TERR-3 corridor zones: refuse sculpting (clear message) until measured? Default: refuse.
Q4 Level tool height: store absolute metres in the region vertical datum (shown also as "above current ground")? Default: absolute, shown both ways.
Q5 When the verification refuses (a feature outside the expected neighbourhood changed): keep fail closed and ask a human, or allow an explicit "accept anyway" per save? Default: fail closed, no override.
