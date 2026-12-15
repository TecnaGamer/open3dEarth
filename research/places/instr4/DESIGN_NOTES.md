# INSTR-4 design notes: every tile class out of the baked GLB and into instruction objects

Labels per AGENTS.md. Sections 1-5 were written BEFORE the code (invariant-first); section 6 holds the measured results
and section 7 the coverage table and continuation. Owner gate (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md,
2026-12-15): hosting waits until the instruction files REPLACE 100 % of the baked geometry (terrain, roads, roofs,
ground, facades; no baked meshes left in the tiles) and the web reader is finished; the owner is to be told when that is
reached.

## 0. Inventory of a Fells site today (INSTR-3 site bbc79b6e81c2217f; compiler/instr/inventory4.py; LOCAL-MEASURED)
Bytes = zlib-9 of each primitive's GLB attribute streams (the tile files are zlib-9 GLB; the per-primitive sum is 7.43 MB
against 7.52 MB of L2 tile files, so the shares are faithful). `<data>` = the local data root (open3dearth-data).
| Level / class (materials) | Triangles | zlib bytes | Normals flat (1 deg) | UV planar per part |
|---|---|---|---|---|
| L2 facades (149 `lib_*`/`gen_*`) | 1,638,235 drawn | 1,144,092 (brotli objects) | (expander) | (expander) |
| L2 roads_surface (sidewalk, asphalt, sett, brick, boards, paving_block, concrete) | 222,395 | 2,982,709 | 0.58-0.83 | 1.0 (look surfaces), 0.0-0.6 (palette) |
| L2 kerbs (kerb_step, edge_granite_curb x2) | 145,096 | 2,043,212 | 0.74-0.94 | 0.0 |
| L2 roofs (facade_generic_roof, roof_* x5) | 73,630 | 1,258,455 | 0.86-1.0 | 0.07-0.18 |
| L2 markings (white, yellow) | 20,660 | 366,283 | 0.12-0.48 | 0.0-0.07 |
| L2 waterfront (wf_* except water) | 16,600 | 213,005 | 0.17-1.0 | 0.0-0.15 |
| L2 water (wf_water) | 11,601 | 92,880 | 1.0 | 1.0 |
| L2 trees (crowns x3, bark) | 4,536 | 67,020 | 0.0 (smooth) | 0.0-0.38 |
| L2 ground_cover (soil) | 5,557 | 64,863 | 0.68 | 0.01 |
| L2 furniture (ofu_*, furn_dark) | 3,642 | 41,443 | 0.0-1.0 | 0.0-0.2 |
| L2 pavilions (pav_*) | 2,274 | 37,084 | 0.1-1.0 | 0.0-0.39 |
| L1 release geometry (base_*: ground, asphalt, paved, pavement, kerb_stone, quay, water, massing wall/roof) | 447,865 | 3,191,852 | none stored (flat-shaded) | none |
| L0 16 m ground grid (base_* ground classes) + building prisms | 15,328 | 178,608 | none | none |
Totals: L0 185,308 + L1 3,219,893 + L2 7,522,000 tile bytes (zlib GLB) + 1,144,092 facade objects = 12.07 MB of geometry.
Facts that decide the mechanisms:
- There is NO separate terrain layer at L2: the adapter's ground is the release ground TIN relabelled and cut by the
  road look (road.py `surface_parts` / `_ground_parts`) and the kerb walls are released curb walls with an invented look
  (`wall_parts`). Its triangles are the generator's (compiler/real) TIN, not a function of a few parameters. INSTR-1
  measured that a 1 m heightfield misses the kerb breaklines (p99 142 mm), so a heightfield cannot carry L2 ground.
- Normals: the adapter smooths up-facing faces over exact shared positions of the WHOLE emitter mesh before tiling
  (adapter mesh.corner_normals), so a tile cannot recompute them from its own triangles (58-94 % flat only).
- UVs: the look surfaces use a world-planar rule with a per-feature angle (road.py `_look_uv`), the walls the dominant-axis
  rule (mesh.corner_uvs): per connected part the uv is an affine function of position for most surface materials.

## 1. Root invariants
1. **Same look, one authority per triangle.** For every tile the reader draws exactly the triangles the build drew
   before: each (tile, material) primitive is drawn from EITHER the GLB tile OR the tile's geometry object, never both,
   never neither. Selected classes leave the GLB in full; a tile whose primitives all left has no GLB at all.
2. **Identity against the generator's own triangles**, checked by the build on the published bytes (fail closed): the
   decoded object gives, per (tile, material), the same triangle list in the same order (exact count, identical index
   topology after the exact weld), positions within the stated quantum of the level's DAE positions (the adapter output
   the GLB is made from), normals EQUAL to the baked tile's int8 normals, uvs within the stated quantum of the DAE uvs.
3. **Integers only in the stream** (INSTR-1 3): positions in integer units from the tile origin, normals as int8 with a
   predictive residual, uvs as integers; every prediction is integer arithmetic or IEEE float64 in a fixed operation
   order rounded with floor(x + 0.5), so Python and JS reconstruct the same integers (checked by the identity check).
4. **Fail closed in the reader** (INSTR-3 invariant 4): container CRC + per-chunk sha256 + root digest against the index,
   only known critical chunks; a failed object fails its tile visibly; the parent tile stays drawn.
5. **Flags-off identity**: without the new option the site build id and every file except reader.js are byte-identical
   (reader.js only acts on an index that names the new block and requirement).
6. **Text/privacy gate** unchanged: the GEOM payload holds numbers only; material names are checked against the
   denylist text rule and scanned again in scan_site.

## 2. Mechanism per class (ONE authority each) and what it replaces
| Class | Mechanism (this task) | Replaces | Parametric successor (continuation) |
|---|---|---|---|
| Facades | parametric FACD/BSHL/FMAT (INSTR-3, unchanged) | - | done |
| L2 roads_surface, ground_cover (soil), water | compact geometry `GEOM`: the generator's TIN, positions 1 mm, normals int8 predicted from the face normal, uv predicted by the parallelogram/affine rule of the neighbour triangle | GLB primitives of those materials | release ground TIN as a heightfield + breakline set (compact geometry from compiler/real) + the road look rules (road.py port) |
| L2 kerbs | GEOM | GLB | curb polyline + profile + look (road.py `wall_parts` port) |
| L2 markings | GEOM | GLB | us_markings rules port (OSM ways + rule table) |
| L2 roofs | GEOM | GLB | roof records from the lidar shapes + roof_elements port |
| L2 waterfront, pavilions, furniture, trees | GEOM | GLB | instance tables + asset library (trees, furniture), waterfront/pavilion records |
| L1 release geometry | GEOM (positions only; flat-shaded materials) | GLB | release prisms (BLDG) + ground heightfield |
| L0 ground grid | parametric `HGRD` heightfield: integer mm heights on the 16 m grid + per-cell material, the reader builds the quads exactly as build.ground_grid | GLB primitives of the grid | done |
| L0 building prisms | GEOM | GLB | prism records (ring + base + top) once the CDT triangulation is ported |
One switch per class (build option `instr_classes`, CLI `--instr-classes`), so each class is verified on its own; the
facade class keeps its own switch (`--facade-truth`). Classes not switched stay in the GLB, unchanged.
Object: ONE brotli-11 object per tile `g/<lvl>_<x>_<y>.o3i.br` (O3I v0.1, raw chunks, Content-Encoding: br, as INSTR-3):
chunks `GMAT` (critical: material names of the tile's meshes, records codec) + `GEOM` (critical: the meshes) and, on L0,
`HGRD` (critical). The facade object stays its own object (the INSTR-3 code path is not touched); merging the two per L2
tile is a continuation item (one request less per tile).

## 3. GEOM codec (compiler/instr/geom.py, compiler/instr/js/geom_decode.mjs)
Per mesh (one per tile and material, triangles in the generator's order): stream set
1 header [nv, nt, flags (1 normals, 2 uv), pos quantum um, uv quantum 1e-6 units],
2 index codes (INSTR-1 high-water mark),
3-5 position residuals per axis (integer units from the tile origin) against the parallelogram prediction
  p = a + b - c over the neighbour triangle across the introducing edge when there is one, else the previous vertex,
6-8 normal residuals (int8 target minus round(127 * unit face normal of the introducing triangle)),
9-10 uv residuals (integer uv units) against the barycentric extrapolation of the neighbour triangle's uvs to the new
  vertex in the neighbour's dominant plane (exact for a part whose uv is affine in position), else the previous vertex.
Vertices: exact weld of identical (position units, int8 normal, uv units) tuples, then first-use order; the triangle list
is kept as it is (degenerate triangles are kept, the count is exact).
Quanta (set before measuring, from the INSTR-3 budget): positions 1 mm (error <= 0.5 mm against the DAE, then the reader's
uint16 quantisation <= step/2; total budget 2.0 mm as INSTR-3); uv 1e-4 (the DAE's own decimals: lossless against the
DAE); normals int8 (identical to the baked tile).
Reader: decode -> Float32 meshes in the three.js frame relative to the tile origin -> the INSTR-3 quantiser
(facade_quant.quantise: uint16 positions, int8 normals, Float16 uv when within budget) -> BufferGeometry. Meshes without
normals (L0/L1 flat-shaded materials) skip the normal attribute, as the GLB did.

## 4. Failure cases
| Case | Handling |
|---|---|
| prediction differs between Python and JS (float order, rounding) | identity check decodes the published bytes in node and compares every vertex: build refuses |
| a class is drawn from both GLB and object, or from neither | per (tile, material) bookkeeping: a material of a switched class never reaches gltf.write_tile; the check compares the object's (tile, material, triangle count) set with the level's taken set exactly |
| a tile loses every primitive | node without GLB (`file`/`pack` absent, `bytes` 0), drawn from its object(s); scan_site accepts only nodes that name an object |
| object tampered / truncated / swapped | container CRC, sha256, root digest against the index (reader + scan_site) |
| unknown critical chunk | refused by reader and scanner |
| host drops Content-Encoding: br | as INSTR-3: fail closed with a clear message, the parent stays drawn |
| material name carries denylisted text | text gate on GMAT before writing, again in scan_site |
| uv value outside the JS-safe integer range | encoder refuses (varint < 2^53) |
| eviction | geometry disposed with the tile, GPU estimate decremented |
| partial write / crash | objects are written inside the staged site and renamed with it |

## 5. Acceptance (measurable; not weakened)
- Identity per published object: triangle count and order exact per (tile, material); max position error <= 0.5 mm
  (+ float32 DAE noise) against the DAE positions; normals equal to the baked tile's int8 normals (0 differences); uv
  error <= 0.5e-4 + float32 noise against the DAE uvs; reader quantisation within the INSTR-3 budget (2.0 mm, 1.0 deg,
  1/2048 repeat).
- Flags-off identity: build id and files equal to the INSTR-3/WEB-5 path except reader.js.
- Browser: same cameras as research/places/instr3/shots (Pendry front, overview, Street 1) plus a terrain-heavy and a
  road-heavy view; pixel statistics against the GLB build (> 24 of 255 in any channel, PSNR); network bytes, first view
  MB, view-complete time, GPU estimate per step.
- Fail-first tests compiler/tests/test_instr4*.py: tampered object, swapped object, a deliberately wrong prediction
  (decoder mismatch), a coarse quantum over budget, a material drawn twice / missing, an unknown critical chunk.

## 6. Results (LOCAL-MEASURED unless labelled; written after the code)
Machine: load average 4 to 17 (other lanes), node 22, Chrome 157 (window 2226 x 1125 CSS px, DPR 1.15, WebGL2). Times are
noisy single cold loads (one fresh serve.py port per load), not benchmarks. Data: `<data>/instr4/` (site_all, site.sh,
site_sizes.json, browser_compare.json, shots_raw, tests.log).

### 6.1 Build and identity (`<data>/instr4/site.sh <out> --instr-classes all` = INSTR-3 flags + every class)
- Site build 1232a65527d6716b, 85 s; **0 GLB tiles** (33 nodes, all object-only), 33 geometry objects + 24 facade objects.
- Identity check (geom_check.mjs, the reader's own decoder, on the published brotli bytes): 33 objects, 461 meshes,
  929,250 triangles in the generator's order; max position error 0.500 mm (the 1 mm quantum) against the level's
  positions; **0 normals differ** from the baked tile's int8 normals; uv error 0 (lossless at the DAE's 1e-4); GPU
  positions max 3.51 mm (an L1 tile: within that tile's own baked quantum + 0.5 mm; every L2 mesh within 2.0 mm).
- scan_site: 24 facade objects + 33 geometry objects pass (container, root, sizes, keys, text rule, library names).
- Flags-off identity: without `--instr-classes` the build gives the INSTR-3 id bbc79b6e81c2217f, and without
  `--facade-truth` too the WEB-5 id 0f8838ac77c1fd03; `diff -rq` against both sites: only reader.js differs.

### 6.2 Bytes (served, one copy of the tiles)
| Part | INSTR-3 site | INSTR-4 all classes |
|---|---|---|
| L0 + L1 + L2 GLB tiles (zlib-9) | 185,308 + 3,219,893 + 7,522,000 | **0** |
| facade objects (parametric FACD) | 1,144,092 | 1,144,092 |
| geometry objects (brotli-11) L0 / L1 / L2 | - | 67,717 / 1,286,872 / 2,709,152 |
| materials (WebP) | 7,517,512 | 7,517,512 |
| reader, three.js, credits, index | 1,033,993 | 1,059,387 (+ instr/geom_*.mjs) |
| **total** | **20,622,798** | **13,784,732 (-33 %)** |
Geometry alone: 12.07 MB (GLB + facade objects) -> 5.21 MB (2.3x). L2 non-facade: 7.52 MB GLB -> 2.71 MB.
GEOM stream shares on L2 (zlib-9 per stream, research measurement): index codes 640 KB, positions 1.35 MB, normals
271 KB, uv 882 KB. Finding: the uv and position predictors rarely fire on the real tiles (uv residual 0 for 7.6 %):
per-corner normals (flat-shaded steep faces, smooth ground) stop the exact (position, normal, uv) weld, so most meshes are
triangle soups for the context rule and fall back to the previous vertex. A synthetic welded mesh predicts > 70 % of
uvs to the rounding (test_instr4 Codec). Next codec step: context on POSITION topology (weld positions for the
predictor, keep attribute tuples for the output) and a strip-aware index code (ESTIMATE: -30 to -45 % of GEOM).
Uv quantum 1e-4 is kept lossless; a 1/4096 quantum would save little (the residual noise floor is the rounding).

### 6.3 Browser (same cameras as INSTR-3 + terrain-heavy "Overview east" + road-heavy "Street 5"; GLB = INSTR-3 site)
| View | Net bytes GLB -> objects | First frame ms | View complete ms | GPU (S.gpu total) | Triangles drawn | > 24 px | PSNR |
|---|---|---|---|---|---|---|---|
| Pendry front `#v=107,-199,4,107,-226,10` | 9.47 -> 7.36 MB | 93 / 98 | 800 / 827 | 14.57 -> 13.87 MB | 270,338 = | 0.021 % | 51.6 dB |
| Overview (start view) | 4.25 -> 2.25 MB | 67 / 98 | 169 / 206 | 6.71 -> 5.05 MB | 408,825 = | 0.005 % | 56.2 dB |
| Street 1 | 11.46 -> 8.45 MB | 79 / 91 | 1,044 / 1,095 | 30.13 -> 28.72 MB | 806,201 / 806,052 | 0.027 % | 46.0 dB |
| Terrain-heavy (Overview east, L0/L1 ground + water) | 4.25 -> 2.25 MB | 80 / 101 | 151 / 250 | 6.71 -> 5.05 MB | 408,825 = | 0.036 % | 51.3 dB |
| Road-heavy (Street 5: kerbs, markings, setts) | 11.90 -> 8.38 MB | 79 / 72 | 1,093 / 1,270 | 26.70 -> 24.98 MB | 569,385 / 561,912 | 0.057 % | 44.2 dB |
- No errors in any load; draw calls equal or 1-4 fewer (the object meshes get tight bounding spheres, the GLTFLoader ones
  come from accessor boxes, so a few meshes just outside the frustum are culled: same pixels). The differing pixels are
  single-pixel edges of road markings and kerb lines (masks 03/06/09/12/15): the 1 mm stream quantum moves edges by a
  sub-pixel against the baked tile's 2-4 mm grid. No element is missing or moved.
- Worker decode per tile 14-68 ms warm (2 geometry workers + 2 facade workers: <= 4 in all). View complete +3 to +16 %
  on L2 views, +22 to +66 % on the L0/L1-only views (worker start-up dominates a 0.15-0.25 s view).
- One outlier, not reproduced: the very first load of the browser session (all-objects site, Pendry) took 3,955 ms to
  first frame; the repeat cold load on a fresh port took 98 ms (DEDUCED: browser/GPU process warm-up).
- Shots: research/places/instr4/shots/01-15 (per view: GLB, objects, diff mask > 24).

### 6.4 Tests
compiler/tests/test_instr4.py, 24 tests OK, with all regression suites (handoffs/INSTR-4-final.md): codec round trip, HGRD == ground_grid quads,
JS identity; fail-first: wrong position prediction in the writer, wrong uv prediction, 5 mm quantum labelled 1 mm, GPU
budget below the quantum, mesh missing / doubled, tampered brotli, tampered payload, swapped object, orphan object,
unknown critical chunk, re-keyed chunks, denylisted material name, material not in the library, reader file changed,
object-only node naming GLB bytes, browser decoder refuses tampering and a wrong root; real: all-classes build
deterministic, kerbs-only switch leaves exactly the kerb materials out of the GLB.

## 7. Coverage and what remains (for the owner gate)
| Class | Baked today (bytes, zlib GLB) | Now | Instruction bytes (brotli, apportioned per tile) | Triangles |
|---|---|---|---|---|
| Facades | (in INSTR-3 already) | **parametric** FACD/BSHL/FMAT | 1,144,092 | 1,638,235 |
| L0 ground grid | 6,269 | **parametric** HGRD heightfield | 2,407 | 608 |
| L2 roads_surface | 2,982,709 | compact geometry GEOM | 964,849 | 222,395 |
| L2 kerbs | 2,043,212 | GEOM | 851,313 | 145,096 |
| L2 roofs | 1,258,455 | GEOM | 542,041 | 73,630 |
| L2 markings | 366,283 | GEOM | 126,590 | 20,660 |
| L2 waterfront | 213,005 | GEOM | 100,013 | 16,600 |
| L2 water | 92,880 | GEOM | 34,576 | 11,601 |
| L2 trees | 67,020 | GEOM | 25,689 | 4,536 |
| L2 ground_cover (soil) | 64,863 | GEOM | 23,354 | 5,557 |
| L2 furniture | 41,443 | GEOM | 22,585 | 3,642 |
| L2 pavilions | 37,084 | GEOM | 18,142 | 2,274 |
| L1 release geometry | 3,219,893 | GEOM | 1,286,872 | 407,865 |
| L0 building prisms | 172,339 | GEOM | 65,310 | 14,786 |
Totals: baked GLB in the tiles **0 %** (was 10.93 MB). Of the 5.21 MB of instruction bytes, **22.0 % parametric**
(facades + L0 grid: 1,146,499 B) and **78.0 % compact geometry** (GEOM: 4,061,334 B, the generator's triangles stored
predictively, not rules). By triangles: 1,638,843 parametric (63.8 %), 928,642 GEOM (36.2 %).
**Is 100 % reached?** "No GLB/baked tile meshes left" is reached for Fells with `--instr-classes all`. "Every class from
rules + parameters" is NOT: the GEOM classes above still carry the generator's triangles (compactly). Owner question 1.

### 7.1 Exact continuation to 100 % parametric (byte order; each needs a JS expander checked like facades)
1. L2 roads_surface + ground_cover + water (1.02 MB): the release ground TIN stays compact geometry (it is generator
   output of compiler/real, not a rule); port road.py's look rules (`surface_parts`, `_ground_parts`, `_look_uv` with
   the per-feature angle, mesh.corner_normals smoothing) so uv and normals become rule outputs (drops the uv and normal
   streams: about 40-50 % of these bytes, ESTIMATE).
2. L2 kerbs (0.85 MB): curb polylines + profile + look (road.py `wall_parts`, `_band`, `_face`, kerb_step atlas).
3. L1 (1.29 MB): BLDG prism records (INSTR-1: 83 KB for all buildings) + release ground as a heightfield/TIN record.
4. L2 roofs (0.54 MB): roof records from lidar_shapes + roof_elements + roof_colour (largest port, about 3.4 k lines).
5. L2 markings (0.13 MB): us_markings rules over OSM ways. 6. waterfront, pavilions (records), trees and furniture
   (instance tables + asset library, INSTR-1: 17.7 KB). 7. L0 prisms: ring + base + top (needs a portable
   triangulation of the top: CDT port or stored top indices).
Also: codec v2 (6.2), merge the f/ and g/ objects per tile (one request), city pipeline (chunks.stitch) wiring,
Cloudflare checks (INSTR-3 section 6 applies unchanged to g/ objects).
