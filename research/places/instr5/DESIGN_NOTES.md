# INSTR-5 design notes: one object per tile, L1 parametric feasibility, GEOM codec v2

Labels per AGENTS.md (PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS). Sections 0-5 were written before the
code ran; section 6 holds the results. Byte layout: FORMAT_V2.md. Data: `<data>/instr5/` (<data> = ~/open3dearth-data).

## 0. Scope and order (task INSTR-5)
1. Merge the per-tile facade object (f/) and geometry object (g/) into ONE object per tile.
2. L1 parametric (building prisms + heightfield, exact within 0.5 mm) - feasibility first; stop with a continuation plan
   if it cannot be verified.
3. GEOM codec v2 (INSTR-4 6.2: per-corner normals stop the weld, predictors rarely fire).
4. Measurements, browser check on the INSTR-4 cameras.
Constraints kept: opt-in flags (format 1 = INSTR-3/4 unchanged; flags-off build ids WEB-5 0f8838ac77c1fd03 and INSTR-3
bbc79b6e81c2217f; INSTR-4 all-classes id 1232a65527d6716b stays the format-1 output), no edits to compiler/real, verify,
rules registry, export_package.

## 1. Root invariants
- I1 One source: the instruction objects are the only runtime input; every reader path decodes them with the code the
  build itself runs to check them (geom_check / obj_check use the reader's modules).
- I2 Identity: what the reader draws equals the generator's triangles in order: positions <= 0.5 mm, int8 normals equal,
  uv equal (lossless at 1e-4, owner 2026-12-15), GPU arrays within the INSTR-4 budgets.
- I3 One object per tile in format 2: one fetch, one brotli frame, one root digest pinned by the index; every chunk keyed
  to its tile; the facade set and the geometry set appear exactly when the index names them.
- I4 Versioning: a format-1 index is read by the INSTR-3/4 paths only; a format-2 index (requirement o3e-tile-o3i@2,
  "objects" block) by the tile worker only; GEO2 is a distinct critical chunk type with a version field, so an older
  reader refuses it instead of misreading it; the tile worker refuses a v1 GEOM chunk.

## 2. Merge (step 1): ONE authoritative mechanism
- Owner: compiler/web/objects5.merge. Writers unchanged: facades.Plan.write_objects and geoms.Plan.write_objects still
  write and identity-check their own objects (facade_check + quant_check; geom_check). The merge copies their chunks
  BYTE FOR BYTE into one container per tile and replaces both (f/ and g/ are not published in format 2).
- Checks: (a) the source objects are the checked ones (root digest); (b) every chunk keyed to the tile and in the right
  source; (c) merged chunk set == source chunk set (type, key, criticality, payload sha256); (d) obj_check.mjs: the merged
  object through tile_worker.decodeTileObject gives byte-identical meshes to the separate checked objects.
- Readers/dependents: reader.js (loadObject -> addFacades / addGeoms unchanged), scan.scan_objects, build report,
  index nodes (obj + fac/geo origin and gpu). chunks.py (CITY-1) still writes format-1 facade objects (not wired).
- Failure cases: partial writes (staging dir; nothing published unless every check passes, as INSTR-3/4); stale object
  (root mismatch); reused tile ids (chunk keys); facade-only or geometry-only tiles (parts flags); frames (CITY-1 framed
  facades refused in format 2 until wired).

## 3. L1 parametric (step 2): feasibility (LOCAL-MEASURED on the release cv9 visual.glb, read_release)
- L1 is the release's own triangles: building 157,940 (1,179 shells), terrain 90,793 (irregular TIN), roads 82,976,
  footways 36,427, kerbs 25,486, water 11,601, quay 2,642; 407,865 in all.
- Buildings are LoD2.2 shells (compiler/real/buildings_detail.py: roof faces re-meshed by CDT from 3D BAG / OSM roof
  shapes, walls split at every neighbour's level for conforming corners): only 51 of 1,179 have exactly two distinct
  heights (a prism); wall triangles 119,664, roof 38,276; wall vertex references: 50,256 at the shell's base height,
  81,263 equal to a roof vertex, 69,402 at neither (split levels and steps). No bottom faces.
- The terrain is a TIN with irregular spacing (no grid), so a heightfield cannot reproduce its triangles.
- Conclusion (DEDUCED): "prisms + heightfield reproducing the generator's L1 triangles within 0.5 mm" is not possible.
  Exact parametric L1 needs a port of the release building emitter (buildings_detail + scene walls, thousands of lines)
  and the TIN as stored geometry; prisms + a 2 m grid (READER-1 2.6, INSTR-1: terrain p99 142 mm) are an approximation,
  i.e. a different LOD whose error is an owner decision. Per the task rule this step stops here; L1 (no normals, no uv:
  positions + connectivity only) shrinks through codec v2 instead. Continuation: section 7.

## 4. Codec v2 (step 3) design
INSTR-4 found per-corner normals (flat shading on steep faces, smooth ground) stop the exact (position, normal, uv) weld,
so most L2 meshes were triangle soups for the predictor. v2 keeps the SAME output vertices and triangles (identical GPU
arrays, generator's triangle and corner order) and changes only how they are predicted and laid out.
- First prototype (written before measuring): position topology (positions welded on their own, a reference code per
  output vertex) with the v1 triangle-order context. MEASURED (6.2): no gain (L1 +0.1 %, L2 +0.9 %): L1 has no normals or
  uv, so its positions were already welded; and in the generator's triangle order only 14-21 % of new positions have a
  parallelogram neighbour (most triangles introduce two new vertices at once).
- Final GEO2 (FORMAT_V2.md): position references + a breadth-first WALK over the position mesh (seeds in triangle order,
  neighbours through shared position edges): every non-seed triangle has at most one unknown position, predicted by the
  parallelogram across its entry edge; a new output vertex takes the uv of the entry triangle's corner at the same
  position (normal splits share the uv), else the barycentric extrapolation over the entry triangle; its normal comes from
  that corner when the two differ in uv (seam of a smooth surface), else from its own face. Index codes with a 32-entry
  most-recently-used list. Streams grouped per tile (all index codes together, all x residuals together, ...).
- Rejected: octahedral int8 x2 normals (not exact against the baked int8 xyz normals: breaks I2); derived flat normals +
  smooth flag (needs a port of the generator's angle-weighted corner smoothing; normals are only 6-7 % of GEO2 bytes);
  byte-plane or interleaved residual layouts (MEASURED worse than separate varint streams under brotli); triangle
  reordering for an Edgebreaker-style connectivity code (changes the generator's triangle order, which the identity check
  and the coplanar draw order depend on).
- Decode: linear passes; floating point only in the v1 face-normal and barycentric rules (IEEE float64, fixed order).
Target (ESTIMATE, INSTR-4 6.2): -30 to -45 % of GEOM. Result: section 6.2.

## 5. Acceptance
- A1 GEO2 round trip (Python) and JS identity on synthetic meshes; fail-first wrong position / uv / normal predictions in
  the writer and a coarse quantum on an L1-style mesh are refused; test vectors reproduce byte for byte.
- A2 Real build (format 2): geom_check identity on every object (0.5 mm, 0 normal differences, uv exact, GPU budget),
  facade identity + budget as INSTR-3, obj_check byte-identical meshes, scan_site clean, deterministic build id.
- A3 Flags-off: WEB-5 and INSTR-3 build ids unchanged; format-1 all-classes id 1232a65527d6716b unchanged.
- A4 Size: served object bytes below INSTR-4 (facades 1.144 MB + geometry 4.063 MB); regression budget recorded in
  size_budget.json. Browser: 5 INSTR-4 cameras, no errors, pixel differences within the INSTR-4 range.

## 6. Results (LOCAL-MEASURED unless labelled; written after the code)
Data: `<data>/instr5/` (site = build 540246d32cfcee29, site.sh, tests.sh, tests.log, bench_fmt{1,2}.json, work/meas*.log).
### 6.1 Build and identity (`sh <data>/instr5/site.sh <out>` = INSTR-4 all classes + `--instr-format 2`)
- 0 GLB tiles; 33 objects o/<lvl>_<x>_<y>.o3i.br (24 with facade + geometry, 9 geometry only), one request per tile
  (L2: 49 -> 25 requests for the 25 tiles). 132 s build.
- geom_check (reader's GEO2 decoder): 929,250 triangles, max 0.500 mm, 0 normals differ, uv error 0, GPU max 3.51 mm
  (same as INSTR-4). Facade identity 1,177 buildings equivalent; obj_check: merged objects give byte-identical meshes
  (920 facade + 461 geometry) to the separate checked objects. scan_objects: 33 objects, 24 facade parts, 33 geometry parts.
- Flags-off rebuilt: INSTR-3 bbc79b6e81c2217f and WEB-5 0f8838ac77c1fd03 unchanged; INSTR-4 format-1 all-classes id
  1232a65527d6716b unchanged (test_instr4 real build).
### 6.2 Bytes (served)
| Part | INSTR-4 (format 1) | INSTR-5 (format 2) |
|---|---|---|
| geometry L0 / L1 / L2 (GEOM -> GEO2, separate objects) | 67,717 / 1,286,872 / 2,709,152 | 69,520 / 1,162,282 / 2,332,742 |
| facade chunks | 1,144,092 | (inside the merged objects) |
| tile objects served | 5,207,833 (57 files) | **4,706,571 (33 files, -9.6 %)** |
| whole site | 13,784,732 | 13,295,245 (-3.6 %; materials 7.52 MB dominate) |
GEO2 vs GEOM per tile (33 tiles, brotli-11): 4,051,232 -> 3,551,222 B (-12.3 %): L0 +3.0 %, L1 -9.7 %, L2 -13.9 %.
The ESTIMATE of -30 to -45 % is NOT reached. Stream shares (tile-grouped, all tiles): positions L1 747 KB + L2 935 KB
(47 %), index L1 384 KB + L2 379 KB, uv L2 564 KB, normals L2 234 KB. First prototype (position topology with the
generator-order context): +0.1 % / +0.9 % (no gain). Index: MRU-32 vs high-water mark -12 % (L1), -7 % (L2).
### 6.3 Per-tile decode + expand in node (best of 3, one process, nice 19)
| Level | INSTR-4 median / max ms | INSTR-5 median / max ms |
|---|---|---|
| L0 | 4.1 / 5.9 | 3.4 / 4.6 |
| L1 | 52.9 / 57.8 | 45.2 / 48.8 |
| L2 (facades + geometry) | 98.9 / 155.2 | 99.7 / 171.2 |
GPU bytes of the geometry part identical (L0 237,820; L1 4,815,622; L2 12,795,946). A first JS walk with a hash map took
L1 94.5 ms; the CSR adjacency walk (same order, FORMAT_V2 3.2 step 3) fixed it.
### 6.4 Browser
NOT DONE: the Chrome extension was not connected (account mismatch) when the browser step started; the run was ended
before it reconnected. GPU arrays are byte-identical to INSTR-4 (obj_check + geom_check), so pixels should equal the
INSTR-4 shots (DEDUCED, unverified). Continuation: serve <data>/instr5/site, the 5 hashes of instr4 shots_raw/*_all.json
(pendry #v=107.0,-198.4,10.9,107.0,-226.0,10.0; overview #v=120.0,-759.4,320.0,0.0,0.0,5.0; street1
#v=223.4,217.4,8.6,183.4,215.3,7.3; terrain #v=301.6,-100.0,150.0,100.0,-200.0,0.0; road #v=-20.0,147.9,6.8,-18.4,107.9,5.5),
compare with instr4 shots 02/05/08/11/14; check S.obj, S.errors, net bytes.
### 6.5 Tests
test_instr5 24 OK; regressions all OK (tests.log): instr4 24, instr3 20, instr2 14, instr1 20, web1 19, web2_edge 13,
web2_chunks 10, web3_jobs 18, web3_seed 12 (1 expected failure), web3_zone 21, web4 16, web5 17, city1 25, data2_plan 9,
attr4 10, rules_coverage 22 passed. test_instr5 rerun after the JS walk change: 24 OK.

## 7. Coverage and continuation
Coverage unchanged by INSTR-5 (no class became parametric): baked GLB 0 %; of the 4.71 MB of tile objects, facades
(parametric records + BSHL shells) 1.144 MB and L0 HGRD 2.4 KB parametric (24.4 %), GEO2 stored geometry 3.56 MB (75.6 %).
L1 parametric: not possible exactly (section 3); owner decision needed for an approximate L1 LOD. Next byte levers:
positions (47 % of GEO2): per-building z palettes for walls (BSHL-style, -34 % there in INSTR-2), multi-parallelogram;
uv: per-feature affine charts; triangle reordering only with owner approval of a changed draw order.
