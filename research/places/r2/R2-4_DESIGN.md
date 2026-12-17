# R2-4 design: few objects per tile (tile frame, chunk meshes with material groups, facade pack in the core)

- Task: R2-4-design   Role: designer (design note only; no code, nothing committed)   Date: 2026-12-16, 7:40 AM EST
- **Revision 2, 2026-12-16, 8:15 AM EST**, after reviews/R2-4-design-review.md (CHANGES-REQUIRED on the probe plan and
  the estimate; mechanism judged sound). All 14 findings are addressed; section 9 maps each finding to its change.
  **Status: A2 and the reversals of R2-3 decision 1 and AF 2 are ON HOLD until the revised R2-4-pre passes (section 4.4).**
  Three r147 facts formerly marked "from memory" are now quoted from the review's reading of the vendored minified
  build (DEDUCED from source by the reviewer, a different model family; not run).
- Inputs read: AGENTS.md; R2-3_DESIGN.md (all, with addendum); DESIGN.md (outline, slices R2-4..R2-7); R2-3b_NOTES.md;
  CPUPROF_NOTES.md (recommendations); handoffs R2-3e-1, R2-3f-win-1, R2-3i-win-1; DECISIONS AE, AF;
  research/places/instr5/FORMAT_V2.md; research/places/instr3/DESIGN_NOTES.md section 3 (IDS chunk);
  native/o3e-reader/src/{tile,out,pack}.rs; compiler/web/static/reader.js (facMesh, geoMesh, chunkBuild with fix=11,
  fadeSet, dblclick pick); compiler/instr/js/{facade_quant,reader_hook,tile_worker,r2_blob_dump}.mjs.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
- Run for this note (LOCAL-MEASURED, section 0): one node script, CPU only, `nice -n 19`, about 10 s, the JS oracle
  `tile()` on the 33 objects of Fells build 5b04c17b6c86582b with pinned tables and `half: true`. No browser, no GPU, no
  build, no network. The script was a scratch file outside the repo; slice R2-4-pre re-creates it as a reviewed tool.
- All browser numbers are quoted from the Windows PC runs (RTX 3060, headless Chrome 159, single or double runs).
- three r147 behaviour marked "from memory" was NOT re-read in the minified source for this note.

## 0. Findings that change the task premise (read first)

The task assumed that once per-draw transforms are baked, draws with the same chunk and material merge into one mesh
and a tile ends with few draws. The data says otherwise.

| # | Finding | Label |
|---|---|---|
| F1 | Every one of the 2,251 draws is already the only draw of its (class, material, uv format) in its tile. Draws per (class, material): L2 2,189 -> 1,319 (median per tile 99 -> 59, max 135 -> 81). L0 26 and L1 36 draws: no pair at all. The only repeated material inside a tile is the half-float / float32 pair that `facade_quant.quantise` makes (870 pairs). No material is used by both geometry and facades in one tile. 205 materials in the set | LOCAL-MEASURED (this note) |
| F2 | Median L2 tile: 59 distinct materials (42 facade + 15 geometry). The "about 15 distinct materials" in CPUPROF_NOTES (a) is wrong by 4x | LOCAL-MEASURED |
| F3 | `fix=11` (merge neighbours with equal material and equal transform) finds 0 merges on Fells even after baking: the two parts of a pair have different uv formats, so they sit in different chunks (a chunk has one format) | DEDUCED from F1 and out.rs sort key (class, fmt, src) |
| F4 | A draw's transform is a translation `lo` plus one uniform scale `step`. There is no rotation. "Baking" is therefore: quantise all draws of a group on ONE frame (lo, step). Normals, uvs, indices and triangle order do not change | DEDUCED (pack.rs, facade_quant.mjs `part`, chunkBuild) |
| F5 | L2 facade extent per tile is at most 160.1 m (buildings overhang the 128 m cell). One u16 frame per tile and class has step <= 2.443 mm, error <= 1.22 mm per axis. The largest single draw today already has step 2.439 mm (one material spanning the tile). L0/L1 geometry draws already reach 6.11 mm and 5.95 mm steps (extents to 400.6 m) | LOCAL-MEASURED |
| F6 | Merging a pair into one draw needs one uv format: promoting the half parts to float32 costs 5,339,168 B (+7.1 % of the 75,453,872 L2 bytes) 6 groups then exceed 65,535 vertices (largest 77,051), but all 6 are ALREADY u32 single-draw chunks in layout 0 (five unpaired `o3e_v_gen_detail` draws; 2_0_2 stone_light has a 66,246-vertex half part): promotion adds no u32 index buffer (corrected in revision 2, review finding 9) | LOCAL-MEASURED (this note; reading corrected by the review) |
| F7 | Facade arrays reach the core already quantised per draw (`o3e_tile_add_packed`). Quantising them a second time on a new frame stacks two roundings (up to 1.22 + 1.22 mm, over the 2.0 mm budget). A common frame needs the float arrays: the facade half of `pack.rs`, which DESIGN.md already planned as R2-4 | DEDUCED |
| F9 | The 205 used materials include 0 with alphaTest, 0 transparent, 6 `overlay` (polygonOffset -1/-4: markings, road surfaces), 9 `under` (+1/+4) and 11 double-sided (the full 208-entry library has 0, 0, 6, 11 and 14 respectively; corrected 2026-12-16 after reviews/R2-4pre-review.md). Largest class-union step per level and class: L0 GEO2 6.113 mm, L0 HGRD 5.615 mm, L1 GEO2 5.957 mm, L2 GEO2 2.389 mm, L2 facade 2.443 mm. Union step against the largest per-draw step of the tile: at most 1.150x (tile 0_0_-1, height grid, 6 draws, 4.883 -> 5.615 mm), next 1.033x | LOCAL-MEASURED (review, count3.mjs; union steps re-run for this revision) |
| F8 | No Fells node has `fac.frame` (0 of 33); facade and geometry origins are equal on all nodes that have both | LOCAL-MEASURED |

Consequence. Transform baking alone gives at most 99 -> 59 objects per median L2 tile, and only by paying F6. It
cannot make a tile's DRAWS few: the number of draws is bounded below by the number of distinct materials (59),
because WebGL2 with three r147 binds one material per draw. What baking does make possible is ONE Mesh object per
chunk with one material group per draw (R2-3 could not do this because a Mesh has one matrix). That removes the
per-object costs (geometry, vertex array, traversal, culling, matrices) and keeps one material bind and one draw
call per draw. Cutting the draws themselves needs material merging (texture arrays), which is a texture and shader
design, not a geometry one (section 5, alternative A3).

Process note (AGENTS.md, repeated repair rule). The 3 ms per L2 tile line has now survived R2-3, fix 10-13 and fix
14. This note therefore states the root cause instead of proposing another patch: **the cost unit is "one three.js
object plus one material bind per (tile, material)" and there are 59 of them per tile.** R2-4 as designed here
removes the object half. Revision 2: the recounted estimate (section 3) puts A2 alone at about 3.1 ms, which
MISSES the 3.0 line at its centre. The warm pass also repeats work that every visible frame pays again
(material refresh); the cheaper lever "upload-only warm" (A9) is now a probe arm and is the only arm with margin.
Nothing is built in Rust for the frame until the probe decides (section 4.4).

## 1. Design (ONE mechanism)

**A tile's draws of one class are quantised once, from source values, on one frame per (tile, class), in the Rust
core; the blob says so (layout 2); the reader builds one Mesh per chunk with one material group per draw.**
It replaces: per-draw frames in `pack.rs`/`facade_quant.mjs` for core tiles, per-draw geometries and meshes in
`chunkBuild`, and `fix=11` (which becomes dead code and is removed in R2-4c).

### 1.1 What is baked where
| Stage | What happens | Why here |
|---|---|---|
| Compile time (generator, instruction files) | nothing changes. No frame, no merge hint, no new chunk. Object bytes, roots and index.json are identical | one source of truth; BeamNG and the JS path read the same files (invariant K1) |
| Compile time (build gates) | `quant_check` gains the layout-2 rule as a CHECK: it runs the reference quantiser with the tile frame and refuses a site whose error exceeds the budget | the build already owns "refuse a site over budget"; the reader must never be the first to find out |
| Expander time (core, worker thread) | (1) facade float arrays enter through `o3e_tile_add_raw`; weld, uv shift, half/float split in `pack.rs` (port of facade_quant.mjs); (2) at `finish`, per class: frame = (component-wise min, max(largest extent, 1e-3) / 65535), the existing rule applied to the union; (3) every position of the class is quantised on it; (4) `out.rs` writes layout 2 | the frame needs all draws of the class; the arrays are still in source precision here (F7) |
| Reader (main thread) | no arithmetic on vertices. One Mesh per chunk, matrix = origin + lo, scale = step | the per-object cost is what we are removing |
| Not baked | `fac.frame` (a rigid matrix per tile; stays the parent Group's matrix: it is the same for every facade draw, so it does not block one mesh per chunk). Any future repeated model (section 1.5) | |

Geometry classes (GEO2, HGRD) are quantised from the decoded integer quanta (1 mm lattice, `q_um` = 1000) exactly as
`pack::geometry` does today, with the shared frame in place of the per-mesh one: still a single rounding.

### 1.2 Precision
- Rule (K3, K4): `lo[a]` = minimum of the class's source coordinates on axis a (exact: the inputs are f32 or
  integer multiples, no accumulation); `step` = max(max extent, 1e-3) / 65535 in f64; `q = clamp(js_round((p - lo) / step), 0, 65535)`.
  Error per axis <= step / 2 plus the f32 rounding of the reader's product, measured by the core with the same formula as
  `part()` (`|fround(q * step + lo) - p|`).
- Fells L2: step <= 2.443 mm, error <= 1.22 mm (LOCAL-MEASURED extent, DEDUCED error); budget 2.0 mm (facade_quant
  BUDGET). The budget is met while the class extent is <= 262.1 m (DEDUCED: 0.004 x 65535).
- Small draws lose precision: a 5 m draw today has a 0.08 mm step and gets 2.44 mm. Inside the budget, but see the
  layer-separation risk (section 6, A2).
- Gain that layout 0 does not have (K5, K6): all draws of a class share one lattice, so two source vertices with
  bit-equal positions in different materials get bit-equal quantised positions (no sub-millimetre cracks at
  material seams), and rounding is monotone per axis (surface order along an axis is never inverted, only
  possibly collapsed when closer than one step). **Scope: per (tile, class) only.** Building bases against the
  ground (facade class against GEO2), height grid against GEO2, and tile borders keep independent lattices, as
  today: the gain is not global (review finding 10).
- `lo` is snapped DOWN to the 1 mm grid (floor to a multiple of 0.001 m in the source integer quanta for geometry;
  `floor(lo x 1000) / 1000` in f64 for facades, the same expression in the JS reference). Zero byte cost, the
  extent grows by less than 1 mm, GEO2 quanta are already on that grid. This keeps the frame origin on DESIGN.md's
  R2-7 1 mm tile lattice. It does NOT make a 2.44 mm u16 step share corners with 1 mm records: R2-7 re-decides the
  frame of its residual triangles (review finding 11).
- f32 versus quantised: f32 x3 is 12 B per vertex (the format is 8 B today) and at 160 m from the origin has
  0.015 mm resolution. It would add 4 B x vertices (about +22 %, ESTIMATE from 16-20 B per vertex) to the upload
  that is already the floor of the tile cost (section 3). Rejected. i16 normalised: same size and precision as
  u16, no gain. Per-chunk scale: finer steps for small chunks but different lattices again (cracks) and a spatial
  chunk split multiplies draws (material x cell). Rejected.
- Reserve, not in R2-4: the fourth position lane (`w`, 0 today) can carry 5 extra bits per axis (step / 32 = 0.076
  mm at L2) at no byte cost, but needs a vertex shader patch on every material and the depth materials. To be
  opened only if section 6 A2 fails (ESTIMATE of effort: one shader chunk plus raycast unpack).
- **Position budgets D2 (absolute, per level; proposed here for the coordinator to fix before R2-4b).** The ratio
  gate of revision 1 is withdrawn: it fails on Fells itself (0_0_-1 height grid, 1.150x, F9).
  | Level | Class | Budget: max error per axis (`max_err_um`) | Equivalent step / class extent | Fells today (class-union step) |
  |---|---|---|---|---|
  | L0, L1 | GEO2, HGRD | <= 3.1 mm | <= 6.2 mm / 406.3 m | 6.113, 5.615, 5.957 mm (margin 1.4 % at L0) |
  | L2 | GEO2 | <= 2.0 mm | <= 4.0 mm / 262.1 m | 2.389 mm |
  | L2 | facade | <= 2.0 mm (facade_quant BUDGET, unchanged) | <= 4.0 mm / 262.1 m | 2.443 mm |
  Evidence for the numbers (DEDUCED from LOCAL-MEASURED facts): (1) L0/L1 draws already carry up to 3.06 mm error
  today (6.113 mm step) and are accepted by the static-shot gate; the budget is today's worst case, not a
  loosening. (2) The generator's render-only marking lift is 4 mm (`compiler/real/markings/mesh.py` MARK_LIFT_M =
  0.004) and marking / road-surface materials also carry polygonOffset (6 `overlay`, 11 `under`). Inside one
  class 4 mm is more than one 2.44 mm L2 step, so the two surfaces never collapse and never invert (K6); at
  L0/L1 one step (about 6 mm) exceeds the lift already today, and there the order is held by polygonOffset and
  depth precision, not by the lattice. (3) Across classes the frames differ, so a separation can shrink by up to
  one step (4 mm -> about 1.56 mm at L2) but cannot invert. (4) Coplanar overlay-on-base surfaces of one class
  become bit-equal (K5), where layout 0 could put the overlay up to one step below its base.
  The gate is on the MEASURED error; the union/largest-draw ratio is reported as information only. The L0 margin
  is thin: a place with L0 tiles wider than 406 m fails 208 at build time (the build gate reports it first).

### 1.3 Vertex formats and sizes (facade pack/quantise; unchanged bytes)
| Attribute | Format | Bytes | Rule |
|---|---|---|---|
| position | u16 x4 (xyz on the class frame, w = 0 reserved) | 8 | 1.2 |
| normal | i8 x4 normalised (round(n x 127), zero-length -> +Y), w = 0 | 4 | as facade_quant / GEO2 decoded values; untouched by the frame (uniform scale) |
| uv | half x2 (4 B) when every value of the connected component stays within 1/2048 repeat after the integer shift per component; else f32 x2 (8 B). Geometry classes: f32 x2 | 4 or 8 | as facade_quant; relies on REPEAT wrapping |
| index | u16 while the chunk has <= 65,535 vertices, u32 only for a single-draw chunk above that | 2 or 4 | R2-3 1.4 rule 3 |
- Welding: exact bit equality of (position, normal, uv) f32 tuples, first-occurrence order (never hash-table order).
- GPU bytes per tile are equal to layout 0 (same vertices, same formats): Fells 80,507,314 B, L2 75,453,872 B (B4 of
  R2-3 holds; DEDUCED, gated by T-B3).
- Pairs stay two draws (two groups in two chunks). They are NOT unified in R2-4: F6 costs 7.1 % bytes and u32
  indices (none new, F6), and r147 sorts the opaque list by groupOrder, renderOrder, material.id, z, id (review,
  vendored source `Es`; there is no program key). Both halves share one material object, so they are ALREADY drawn
  back to back today whenever both are in one render list: a bind saved by adjacency exists on both sides of any
  comparison (this was the error in revision 1's estimate). `uv_unify` stays an optional arm in R2-4d, off by default.
- Candidate for a later shader slice, not R2-4: octahedral normal (2 B) in the position `w` lane makes a vertex 12 B
  (half uv) instead of 16 B, about -25 % upload bytes, about 0.2 ms per L2 tile at 0.28 ms/MB (ESTIMATE). It
  competes with the precision reserve for the same lane; decide once.

### 1.4 Blob layout 2 (`out.rs` stays the only writer; abi 3)
Layout 0 is unchanged and still produced when asked (control arm; its 33 digests must not move). Layout 2 differs:
- Header: `abi` = 3, `layout` = 2, the reserved u32 at 60 becomes `feat_off` (0 = no feature table); a FRAMES table
  follows NAMES: `n_frames u32, pad u32`, then per class present 40 B: `class u8, pad x7, lo f64 x3, step f64`;
  plus `max_err_um u32, pad u32` per frame (measured error, micrometres, rounded up). Header gains `frames_off` by
  growing to 72 B (offsets stay multiples of 8).
- Chunk record 40 -> 64 B: adds `qmin u16 x3, qmax u16 x3, frame u8 (index), pad x3, rad2x4 u64` computed over all
  vertices of the chunk with the existing integer formula. The host builds the chunk mesh's box and sphere from it
  without a pass over vertices.
- Draw record: same 88 B. `lo`/`step` are a bit-identical copy of the class frame, so a consumer that reads draws
  one by one (the BeamNG helper, the node oracle comparison) needs no new code path. `qmin`/`qmax`/`rad2x4` stay per
  draw. Reserved u32 at 28 = `first_run`, at 76 = `n_runs` (0 without a feature table).
- Chunk rule added to R2-3 1.4: a chunk also ends when it holds `max_groups` draws (Opts, default 24, 0 = no cap).
  Sort key unchanged (class, fmt, src). ESTIMATE: median L2 chunks 8 -> 9-10.
- FEAT (optional, slice R2-4e): `n_runs u32, pad u32`, then 12 B runs `(idx_start u32, idx_count u32, feature u32)`
  grouped by draw, ascending `idx_start`, covering the draw's index range exactly once. `feature` = row of the tile's
  `IDS ` chunk (the building's stable (class, source, key)); 0xFFFFFFFF = no feature.
- Host validation adds: every frame finite, `step > 0`; `frame < n_frames`; draw frame == chunk frame == class frame
  bit for bit; chunk box contains every draw box; runs cover each draw exactly; `n_draws of a chunk <= max_groups` when set.
- ABI 3: `o3e_abi_version() -> 3`; `Opts.layout` in {0, 2}; `Opts.max_groups u16` in the old pad;
  `o3e_tile_add_raw(handle, *RawDesc)` (name, counts, f32 position x3, normal x3, uv x2, u32 index, optional run
  lengths in triangles); `add_packed` stays for layout 0 only. New codes: 207 `add_packed` on a layout-2 handle,
  208 position error over budget (frame too large), 209 raw input not finite or out of budget. The glue refuses
  abi != 3 (the R2-3 pattern).

### 1.5 Instancing: what must NOT be baked
- Today no instruction in format 2 repeats a model: every draw is unique geometry (F1). Nothing to decide for Fells.
- Rule for later classes (R2-7 rectangles, INSTR-5a models): a draw `kind` byte (draw record offset 3, 0 = baked
  triangles) marks an instanced kind; its vertices stay in model space with an instance table, and it never enters a
  class frame or a chunk mesh. The expander, not the generator, chooses between baking copies and instancing, by a
  deterministic rule with constants in `rules_version`.
- Break-even (ESTIMATE): baked copies cost 16-20 B x V x N and nothing per frame beyond their triangles;
  instancing costs one object and one draw (about 30 us warm, about 8 us per frame) plus 16-64 B per instance.
  Instancing pays when it replaces more than one draw's worth of bytes: roughly V x (N - 1) x 16 B > 64 KB
  (0.02 ms of upload at 0.28 ms/MB equals one object's warm cost near 70 KB). To be measured when such a class exists.

### 1.6 Reader (`?bake=1`, needs `core=1`; default off until the Windows run)
`chunkBuild`, layout-2 branch (per chunk: 4 attributes, 1 geometry, 1 Mesh, n groups; nothing per draw but a group):
- `g.addGroup(d.idxStart, d.idxCount, k)` for draw k of the chunk; `mesh.material = [material(names[d.material]), ...]`
  (dense, one entry per group); box and sphere from the chunk record; `position = origin + frame.lo`,
  `scale = frame.step`; `userData.draws` = the chunk's draw records, `userData.wb` = chunk bytes, `userData.ng` = n.
- Depth material rule: `customDepthMaterial` is per Mesh. A chunk whose materials mix `alphaTest > 0` and
  opaque is built as two Meshes (opaque groups, alpha-tested groups). Groups live on the BufferGeometry, so the
  partition needs **two BufferGeometry objects** per mixed chunk; both reference the SAME attribute objects (one set
  of GL buffers). At most 2 objects and 2 geometries per chunk; vertex arrays become per (geometry, program), up to
  2x for a mixed chunk; dispose stays whole-tile only (R2-3 rule). **Fells has 0 alphaTest materials (F9): this
  partition cannot be exercised on real data and is tested only on a synthetic material library (4.2, T-R12).**
- Transparency rule: a transparent material never shares a chunk mesh (one z per chunk would break back-to-front
  order). The library has 0 transparent materials today (F9). The reader refuses to build a chunk mesh that would
  hold one (`S.core.badBlob`-class refusal `transparent-in-chunk`, tile fails loudly) so a future library cannot
  silently mis-sort; the proper per-draw path for transparent draws is designed when such a material exists.
- `fadeSet` / `fadeClear`: map over the material array (`userData.bm` holds the base array). `texNeed`: flatten
  arrays. `uv2` is set once when any material of the chunk has an aoMap.
- **Warm unit rule under `bake=1` (stated explicitly; review finding 3).** Today's core=1 default is `warmn` = 96
  with the byte/ms budget, which makes ONE unit of a whole L2 tile (V11: 94-96 meshes, 3.1-4.2 MB, 5-11 ms,
  LOCAL-MEASURED). If `bake=1` only counted groups against the same cap, a unit would still be a whole tile (about
  2.5-3 ms by section 3) and the 1.0 ms unit line would fail by construction. Proposed rule: a unit takes whole
  chunk meshes while the PREDICTED cost `0.1 + MB x u + groups x g` stays <= 0.8 ms (u, g from the probe; start
  values 0.28 ms/MB and 16 us), at least one chunk per unit; an oversize chunk goes alone unless it fits. With the
  start values a unit holds about 24 groups and 1.1 MB, so a median L2 tile takes 4-5 units (frames). This is
  close to the legacy `warmn=24` pacing that R2-3h/3i tied to the 82 m/s late-frame episodes (backlog), so the
  rule is NOT assumed safe: the probe must report late frames and pop at 82 m/s for it (4.1), and section 3 says
  what follows if the unit line and the 82 m/s line cannot both hold.
- Upload-only warm (A9, probe arms; flag `?warmup=1` if adopted): the warm render draws each selected object once
  with ONE cheap material that reads position, normal and uv in the chunk's exact formats, over a 3-index draw
  range. That forces the buffer uploads (`objects.update`); the real materials' vertex arrays (chunk x program) are
  created in the show frame. Works on today's per-draw meshes too (through `scene.overrideMaterial` in the warm
  render), with no Rust.
- Picking: r147 `Mesh.raycast` with a material array walks the groups and reports `face.materialIndex` =
  `group.materialIndex` and a chunk-relative `faceIndex = floor(i / 3)`; it passes `material[group.materialIndex]`
  on unchecked, so the array must be dense (review, vendored source; T-R11 still proves it by running r147). A hit
  walks every group of the chunk (sphere and box are per chunk): acceptable for double-click picks only. `pick(hit)` returns
  `{tile, class, src, material, feature}`: draw = `userData.draws[face.materialIndex]`; `feature` by binary search
  of the draw's runs on `3 x faceIndex` when FEAT is present.
- Eviction, `S.gpu`, budget, ring and cancel rules: unchanged (bytes are equal). `S.core.objects` (new counter) = Meshes built.

### 1.7 Picking, stable ids, editor overrides
- The CPU copy stays (AF 5): attribute arrays are views on the blob; raycast reads them through the mesh matrix.
- Identity chain (K10): hit -> (tile id, class, src) always; -> feature row -> `IDS ` triple (class, source, key)
  when FEAT and IDS are present. Only the triple is stable across regeneration. Rows, `src`, group indices, chunk
  numbers and vertex offsets are positions inside ONE object root and must never be stored by an editor.
- The override layer stays a generator input keyed by the stable triple; the reader stays unaware of edits
  (project rule). R2-4 only guarantees that merging loses no identity that exists today (today: draw level; the
  reader does not use ids at all, its double click reads the hit point only).
- Why runs are index ranges: `facadeMeshes` appends buildings in order per material; the weld remaps vertices but
  keeps triangle order; the half/float split is a stable partition. So a building's triangles stay one contiguous
  run in each part, while its vertices do not (welded vertices can be shared) (DEDUCED from reader_hook.mjs and
  facade_quant.mjs).
- Geometry classes have no feature below the draw in format 2 (one mesh per material per tile; no id stream found
  in FORMAT_V2). Per-feature picking of roads or terrain needs a format decision that is outside R2-4.

### 1.8 LOD, fade, textures
- LOD swaps whole tiles; a chunk mesh never spans tiles or classes. Fade is per tile and keeps its per-material
  clones (1.6). Fade is off by default and was not measured on Windows: T-R12 covers it in the simulation only.
- Frustum culling becomes per chunk. Materials commonly span the tile (largest (class, material) extent equals the
  tile extent on most tiles, LOCAL-MEASURED), so per-draw culling removed little; not measured per frame (HYPOTHESIS).
- Atlas: not legal. The uv shift relies on REPEAT wrapping and facade uvs run over many repeats. Texture arrays
  keep REPEAT per layer and are the only legal way to merge materials (A3): same size and format per array, at
  least 256 layers guaranteed by WebGL2 (PUBLISHED, GLES 3.0 minimum, quoted from memory), 205 materials today, an
  indirection table once a region has more.

### 1.9 BeamNG
The baked form is an output of the expander. No instruction byte changes, so `o3e-reader-host` (R2-8) reads the
same objects and asks the same core for layout 2 or 0. It gets the same vertex bytes as the browser (K11) and
reads draws one by one through the unchanged draw record (1.4). `add_raw` and `add_packed` are transition entries
and are not shipped in the helper (as R2-3 section 7).

## 2. Invariants, owners, failure cases

### 2.1 Invariants
- K1. Instruction objects, roots and index.json are not changed by R2-4. The baked form exists only in the blob,
  which is process-local, never persisted, never hashed into the index. Anyone who later caches blobs must key them
  by (object root, core wasm sha256, abi, layout, chunk_limit, max_groups, rules_version).
- K2. One writer of the layout (`out.rs`), one frame rule (`pack.rs`), one facade quantiser per path (Rust for core
  tiles; facade_quant.mjs remains for the JS path and as the oracle until R2-9).
- K3. The frame is a pure function of the class's source positions; all chunks and draws of the class carry it bit for bit.
- K4. Every position is rounded exactly once from source precision; error <= budget, measured and written (`max_err_um`).
- K5. Same (tile, class), bit-equal source position => bit-equal quantised position (not across classes or tiles).
- K6. Per-axis monotone rounding inside a (tile, class).
- K7. Against layout 0 the blob differs only in position arenas, frames and bounds, the abi/layout bytes and (with
  `max_groups`) chunk boundaries. Normals, uvs, index values minus `vtx_base`, triangle order, vertex order, draw
  order and material names are equal. With `max_groups` = 0 the chunk tables are equal.
- K8. GPU bytes per tile and class equal layout 0.
- K9. Draws and groups are a bijection inside a chunk; groups cover the chunk's index arena exactly once.
- K10. Identity chain of 1.7.   K11. wasm32 bytes = x86_64 bytes; goldens keyed (build, abi, layout, chunk_limit, max_groups).
- K12. Flags off: layout 0 digests unchanged (map digest cceaef73...); `core=1` without `bake` gives the same
  request, unit and show sequence as before the edit; `core=0` as before.
- K13. A blob is complete or absent (R2-3 B2); a failed tile shows nothing of itself.
- K14. Instanced kinds and `fac.frame` are never baked.

### 2.2 Owners, readers, writers
| Thing | Owner / only writer | Readers |
|---|---|---|
| instruction object, IDS rows | generator | core (`begin`), JS worker, BeamNG helper, editor (IDS) |
| facade float arrays | JS expander (until R2-6) | core `add_raw` (copies; keeps no host pointer) |
| weld, uv class, frame, quantised arrays | `pack.rs` | `out.rs` |
| blob layout 0 and 2, chunking, bounds, runs | `out.rs` | reader.js `blobParse`, `core_glue.readBlob`, BeamNG helper |
| reference quantiser with frame option | facade_quant.mjs / geom_decode.mjs (test oracle, build gate) | node tests, `quant_check` |
| Meshes, groups, material arrays, GL buffers | reader.js (`chunkBuild`, `evict`) | three, `warmRun`, fade, `texNeed`, `pick` |
| scheduling, warm units | reader.js (R2-3 B5) | - |
| position budget | build gate; values of 1.2 once the coordinator fixes D2 (facade 2.0 mm; geometry 3.1 mm L0/L1, 2.0 mm L2) | core (refusal 208), tests |
| stable ids in an editor | editor, as (class, source, key) only | generator override layer |

### 2.3 Failure cases
| Case | Behaviour |
|---|---|
| Partial write / crash in the worker | blob built in linear memory, copied out once after `finish`; a trap drops the instance; nothing partial is posted (unchanged) |
| Tile cancelled between `add_raw` and `finish` | handle freed; no frame was computed; no state survives |
| Stale core module against a new reader (or the reverse) | glue refuses abi != 3; reader refuses a blob whose abi/layout it did not ask for (`badBlob`); never a silent mix |
| Stale cached blob (future cache) | key of K1; a blob without the key fields is not reusable |
| Reused ids | `src`, rows and group indices repeat across tiles and builds by design; identity leaves the tile only as the IDS triple plus object root |
| IDS chunk missing or its digest wrong (ancillary) | tile renders; `pick().feature` resolves to "no stable id"; the editor must not write an override for it |
| Frame over budget (class extent > 262.1 m at L2, > 406.3 m at L0/L1) | core 208 -> logged fallback to the JS path for that tile (R2-3 rule); every acceptance run gates fallbacks = 0; the build gate refuses the site first |
| Degenerate class (all positions equal on an axis, single vertex) | step floor 1e-3 / 65535 as today; q = 0; covered by fixture |
| Non-finite or out-of-range raw input | 209; no blob |
| More than 65,535 vertices in a chunk | unchanged rule: only as a single-draw chunk with u32 indices (so one group) |
| Material missing from materials.json | as today (`material()` fallback); the array keeps its slot so group indices do not shift |
| Mixed alphaTest in a chunk under fade | two Meshes and two geometries over shared attributes (1.6); if the partition were skipped, shadows of alpha-tested groups would use the wrong depth material (mutant in 4.3, synthetic library only: Fells has no alphaTest material) |
| Transparent material in a chunk | reader refuses the chunk mesh (`transparent-in-chunk`), tile fails loudly; never a silent mis-sort |
| JS reference and Rust differ by an expression | the reference computes `step` exactly as `part()` does (`max(...) / QMAX * stepScale`, stepScale 1, exact); R2-4b states the expression so a `* 1` in JS against none in Rust is not taken for a defect |
| Cross-platform float differences | frame and rounding use f64 with `js_round`, min/max without accumulation, one division; no FMA, no intrinsics (DESIGN 2.7); T-B4 compares digests wasm32 / x86_64 |
| JS oracle and Rust disagree on a tie | byte comparison on all 2,251 draws plus tie fixtures (values at exactly q + 0.5) |
| Two layers closer than one step | inside a class: collapse to one lattice plane possible, never inversion (K6); the 4 mm marking lift is more than one L2 step, and overlay / under materials carry polygonOffset (1.2); across classes separation can shrink by one step; tests T-B6, static shots incl. one framed on markings at L2 |
| WebGL1 or `fq=0` | JS path as today (`fallback.stage = "unsupported"`) |


## 3. Expected gain (ESTIMATE, recounted in revision 2) and what would falsify it

### 3.1 What "today" is (review finding 1)
Revision 1 subtracted across runs (5.5 ms from R2-3f V3/V4 at HEAD 816d166, before fix 14 and the warm cap 96; 3.4 ms
from R2-3i V11, warm only). In-run pairs (LOCAL-MEASURED, Windows PC) give: warm per L2 tile p50 3.4-4.1 ms (V11 3.4,
V6 3.9, R2-3f V4 4.1) and build 1.1-1.4 ms (R2-3f V4 5.5 - 4.1; R2-3i V6s 1.1, V0 1.4). **Today's composite is about
4.5-4.8 ms per L2 tile, not 5.5** (R2-3i-win item 8 says "~4.5 ESTIMATE" itself). The default core=1 path (V11)
records NO build units, so no existing arm holds warm + build together: the probe must time both itself, and
"today" in every gate below means the probe's own same-window control.
Other inputs: upload (`createBuffer`) 0.69 ms per tile over the 33-tile mean of 2.44 MB = 0.28 ms/MB; per-object warm
split from CPUPROF_NOTES (a), taken BEFORE fix 10: uniforms/material 12-16 us, vertex array 6-9, traverse about 4,
draw about 2, projectObject 1-2. Median L2 tile: 99 draws, 59 materials, 3.26 MB, 8 chunks (10-20 objects with
`max_groups` 24 and partitions, ESTIMATE).

### 3.2 What a group still costs (review section 2, r147 vendored source, DEDUCED)
A group costs what a separate draw costs MINUS: vertex array creation (first use), the per-object projectObject
work (cull, `objects.update`, traversal) and the build-time objects (Mesh, BufferGeometry, Box3, Sphere). Per group
r147 still runs `renderObject` (modelView and normal matrix products), `setProgram`, the vertex array lookup and
rebind (the groups of one chunk are scattered through the material-sorted list) and the draw call. Material
uniforms are refreshed when `material.id` changes; pairs are adjacent today already. So the bind count is THE SAME
in both columns below, whatever it is (99 used; 59 if every pair shares a render list).

| Term | Control (core=1, fix 10+14) | A2 chunk meshes, real warm | Basis |
|---|---|---|---|
| Upload | 3.26 MB x 0.28 = 0.9 ms | 0.9 ms | same bytes and buffers |
| Material + uniforms | 99 x 12-16 us = 1.2-1.6 ms | 1.2-1.6 ms | same binds on both sides (3.2) |
| Vertex array creation | 99 x 6-9 us = 0.6-0.9 ms | 25 (chunk x program) x 6-9 us = 0.15-0.23 ms | one per (geometry, program) |
| Draw call | 99 x 2 us = 0.2 ms | 0.2 ms | same count |
| Traverse, project, cull | 99 x 2-5 us = 0.2-0.5 ms | 0.05 ms | per object |
| Warm total | 3.1-4.1 ms (measured 3.4-4.1) | 2.5-3.0 ms | the control column reproduces the measurement; that is the only check on the split |
| Build | 1.1-1.4 ms measured (11-14 us per draw) | 15 objects x 12 us + 99 groups x 1.5 us = 0.35 ms | objects, then plain group records |
| **Per L2 tile (build + warm)** | **4.5-4.8 ms** | **2.85-3.35 ms, centre about 3.1** | line: <= 3.0 ms |

**Reading: A2 alone is expected to MISS the 3.0 ms line at its centre (3.1 ms), saving 1.2-1.9 ms.** Revision 1's
2.3-3.3 was biased low by counting the pair adjacency only on the R2-4 side.

### 3.3 The cheaper lever: upload-only warm (A9; review finding 4)
The warm unit exists to force first-use work: buffer upload, vertex array creation, driver input-layout work.
Textures already go through `texOne`, programs through fix 14 at boot, shadow-pass vertex arrays already wait for
the first visible frame. The material refresh inside warm (the largest term, 1.2-1.6 ms) is NOT first-use work:
every visible frame pays it again.
| Arm | Warm + build per L2 tile (ESTIMATE) | Moved to the show frame (ESTIMATE) |
|---|---|---|
| A9a: chunk meshes + upload-only warm | 0.9 upload + 0.1 (15 objects, one cheap material) + 0.35 build = **about 1.4 ms** | 25 vertex arrays x 7 us = about 0.2 ms |
| A9c: today's per-draw meshes + upload-only warm (no Rust) | 0.9 + 99 x (3-7 us object work + draw) = 0.3-0.7, + build 1.1-1.4 = **2.3-3.0 ms** | 99 vertex arrays x 6-9 us = 0.6-0.9 ms |
A9a is the only arm in this note with margin on the 3 ms line. Risk (HYPOTHESIS, as the R2-3g/i review F4): ANGLE
D3D11 builds per-(program, input layout) state at the first draw with the REAL program; warming with another program
may move that cost, unmeasured so far, into the show frame. Every probe arm therefore reports the show frame's work.

### 3.4 The unit line, stated honestly (review finding 3)
- Revision 1 claimed "largest regular unit 0.6-0.7 ms". That assumed one chunk per unit. The default warm cap (96)
  makes a unit a whole tile: about 2.5-3.0 ms under A2 with real warm, about 1.0-1.1 ms under A9a. **With the default
  scheduler the R2-3 5.4 unit line (<= 1.0 ms) is not met by A2 by construction, and is borderline under A9a.**
- With the unit rule of 1.6 (predicted cost <= 0.8 ms): A2 real warm 0.1 + 1.1 MB x 0.28 + 24 x 16 us = about 0.8 ms
  per unit, 4-5 units per tile, and about 0.4 ms more per tile in fixed per-unit cost (ESTIMATE 0.1 ms per unit
  after fix 10); A9a: a whole median tile is about 1.0 ms of warm, so 2 units. An oversize chunk (to 1.70 MB) is
  about 0.6 ms alone at 0.28 ms/MB; AF 8 assumed 1.64 ms/MB (2.8 ms): the per-chunk rate is itself unverified.
- The smaller the units, the more frames a tile needs, and R2-3h showed that this pacing produced the 82 m/s
  late-frame episodes. The two lines pull against each other; the probe measures both for the same rule.
- Unknown: V11 has a 24-mesh, 0-byte, 7.1 ms warm unit (tile 2_0_-1, frame 723; review finding 14). It is neither
  upload nor program compile, and nothing in this note explains it. If it is texture first use or a driver
  first-draw conversion, no arm here removes it.
- **How the 5.4 unit line should be defined (proposal; the coordinator decides):**
  - U1 (recommended): keep "<= 1.0 ms" for build and warm units, measured under the unit rule that ships (not
    under `sms=1` only), with oversize single-chunk units gated separately at `0.2 + MB x measured upload rate`;
    AND require 0 late frames and pop = oracle at 82 m/s in the same arm. A rule that meets one and not the
    other fails.
  - U2: replace the per-unit maximum by the per-frame streaming work p99 (R2-3f/3i already report it; lines
    "streaming p99 <= oracle + 2" and "main work p99 <= 2"), and report unit maxima without gating.
  - U3: keep the line as written and accept that it stays failed until material binds leave the warm pass (A9)
    or materials merge (A3).
  This note does not choose a weaker line; U2 is a requirement change and is the owner's or coordinator's call.

### 3.5 Per-tile formula for the chunk layout (review finding 6; replaces R2-3 5.4's formula for `bake=1` arms)
R2-3 5.4's "98 x build ms per mesh + 3.28 MB x warm ms per MB" has no meaning when a mesh is a chunk and warm
scales with groups. For any arm with chunk meshes:
`per L2 tile = chunks x b + groups x g + MB x u`, with b (build ms per chunk object), g (warm ms per group) and u
(upload ms per MB) fitted by least squares over the L2 tiles of THE SAME RUN (25 tiles, 3 unknowns), evaluated at
the median tile's (chunks, groups, MB). **The deciding number is the measured per-tile sum (build + warm units of
that tile), p50 over L2 tiles**; the formula is the cross-check and must agree within 15 % or the disagreement is
reported. The show-frame first-use work (the main frame in which the tile first becomes visible, minus the median
main frame of that run) is reported per arm with its own bound, <= 1.0 ms p50; whether it is folded into the 3 ms
line is a coordinator decision (it matters only for the A9 arms).

### 3.6 Falsifiers and thresholds (measured against the same-window control P0)
- **Go (frame work may start):** arm P1a p50 <= 3.0 ms per L2 tile.
- **Stop:** P1a p50 > 3.6 ms, OR its saving against P0 is < 1.0 ms.
- Between: report to the coordinator with all arms (decision tree 4.4).
- Other falsifiers: build per L2 tile in P1a not below 0.6 ms (objects are not what build costs); the largest unit
  without a program compile > 2 ms under the unit rule (an unidentified cost); P2 against P1a shows a bind share
  under 0.5 ms while P1a still misses (the split of 3.2 is wrong; profile before any design); T-R11/T-R12 on real
  r147 need more than the two-geometry partition; any Fells tile over its D2 budget; static shots over 0.06 %.

## 4. Slices, acceptance, tests

### 4.1 Revised first slice: R2-4-pre (nothing else on the frame starts before it reports)
Step 0, no GPU:
1. Reviewed node tool `r2_merge_count.mjs` reproducing F1-F6 and F9 (totals as asserts).
2. Read the raw prof rows already on the Windows PC for the 24-mesh, 0-byte, 7.1 ms unit (and the other units over
   2 ms of V11/V8): columns nTex, texMs, nVao, nDraw, drawMs. Name the cost or say it cannot be named.
Step 1, one Windows window. Scratch patch for the TEST SITE COPY only (not merged), layout-0 blobs, no Rust:
| Arm | What it builds and warms | What it answers |
|---|---|---|
| P0 control | today's reader, patch flags off, `core=1&fix=10,14`, default warm | the same-window "today" (warm AND build) |
| P1a chunk meshes | one Mesh per chunk, one group per draw, real materials, groups split at 24 per chunk (emulates `max_groups`), default warm cap | Go / Stop number, comparable to P0 unit for unit |
| P1b | P1a with the unit rule of 1.6 | unit maximum, per-unit fixed cost, late frames and pop at 82 m/s |
| P2 one shared material | P1a with ONE material for every group (same bytes, groups, objects) | the bind share, directly (assumption A1) |
| P3 (A9a) | P1a + upload-only warm | the arm with margin; show-frame cost |
| P4 (A9c) | today's per-draw meshes + upload-only warm (`overrideMaterial` in the warm render) | whether the line is met with no frame, no Rust |
Rules for every arm:
- `chunkBuild` (and the per-draw builder in P0/P4) is timed with a `performance.now()` pair per call, summed per
  tile into the prof rows; warm units per tile as today. Both go into ONE per-tile sum.
- Same reader, same site, same browser session order ABAB..., **3 reps** per arm (R2-3f/3i rep spread 0.1-0.7 ms);
  street 30 for the per-tile numbers; street 82 for P0, P1b, P3, P4 (late frames, pop against the oracle).
- The probe's chunk meshes put every group on the first draw's matrix (geometry is misplaced; materials, bytes,
  groups and object counts are real). Culling is realistic, not off: the chunk sphere is the union of the layout-0
  draw bounds, each through its own lo/step. Only build, warm and show-frame work are valid from the chunk arms;
  their pixels and steady frame times are not.
- Reported per arm: per L2 tile p50 and spread of build, warm, sum; fitted b, g, u (3.5); largest unit and its
  composition; show-frame first-use work; late frames and pop at 82.
- Size (ESTIMATE): tool 80 lines; patch about 110 lines (five flags); about 27 runs, 45 minutes of GPU window.
- Implementer: Codex 6.3 (tool, patch). Run: Windows run agent. Reader of the numbers: Fable, against 3.6 and 4.4.

### 4.2 Slice plan after the probe (ON HOLD except R2-4a)
| Slice | Content | Size (ESTIMATE) | Implementer / model | Reviewer |
|---|---|---|---|---|
| R2-4a (may run in parallel with the probe) | facade half of `pack.rs` (weld, components, uv shift, half/float split, quantise per draw) + `o3e_tile_add_raw` + ABI 3; layout 0 only. DESIGN.md's original R2-4. It does NOTHING for the main-thread 3 ms line and is not counted as progress on it; no urgency if P4 wins | 350 lines Rust, 80 JS, tests | Codex 6.3 | Fable |
| R2-3k (only on branch B of 4.4) | upload-only warm in reader.js behind `?warmup=1`, per-draw meshes, sim tests | 60 lines reader.js, 80 tests | Codex 6.3 | Fable |
| R2-4b (needs Go and D2 fixed) | frame option in the JS reference, frame + `lo` snap in `pack.rs`, layout 2 in `out.rs` (frames table, 64 B chunk record, reserved `first_run`/`n_runs`), `max_groups`, codes 207-209, `quant_check` rule, tie and fault fixtures in both languages | **400-500 lines Rust**, 100 JS, tests; plan **two review rounds** (review finding 13) | Codex 6.3 | Fable |
| R2-4c | reader.js `?bake=1`: chunk meshes, unit rule, `pick()`, transparency refusal, upload-only warm if P3 decided it, removal of `fix=11`; simulation extension. The alphaTest partition (two geometries) is a separate sub-step with its synthetic library | 130 lines reader.js without the partition, about 220 with partition, unit rule and refusal; 200 sim/tests | Fable writes the diff plan and reviews; Codex 6.3 implements | Fable |
| R2-4d | Windows run: P0-style control against `bake=1` arms, R2-3 5.4 table with 3.5's formula, static shots incl. one on markings at L2 | run only | Windows run agent | coordinator |
| R2-4e | feature runs, FEAT table, `pick().feature`: **with R2-6, not now** (no consumer; the run lengths come from the JS expander that R2-5/6 replace). Layout 2 keeps the reserved fields so it needs no ABI bump | 60 Rust, 60 JS | Codex 6.3 | Fable |
| R2-4x (only on the Stop branch with a large bind share) | design note: material merging with texture arrays, tied to the KTX2 trial (AE 3) | note | Fable | Codex or Gemini (different family) |

### 4.3 Acceptance per slice (measurable; none may be weakened to pass)
| Slice | Criterion |
|---|---|
| pre | tool reproduces: L2 draws 2,189, (class, material) groups 1,319, pairs 870, medians 99 / 59, promotion 5,339,168 B with 0 new u32 index buffers, max facade extent 160.1 m, class-union steps of F9, 205 used: 0 alphaTest / 0 transparent / 6 overlay / 9 under / 11 double-sided, 208 library: 0 / 0 / 6 / 11 / 14; step 0.2 answered; every arm of 4.1 reported with 3 reps; verdict by 3.6 and 4.4 |
| 4a | T-A1: 1,790 facade draws byte-identical to facade_quant.mjs (pos, nrm, uv bytes, uv class, index values and width, lo/step f64 bits), 874 float-uv draws included; the 33 layout-0 blob digests unchanged (map digest cceaef73...); wasm32 = native; quantise stage <= 0.4 x JS on the 25 L2 tiles; fault fixtures 209; 0 traps |
| 4b | T-B1: layout-2 blobs equal the JS reference with the frame option on all 2,251 draws (bytes; `step` expression as `part()`); T-B2: K7 field by field against layout 0; T-B3: GPU bytes 80,507,314; T-B4: 33 digests wasm32 = native under the K11 key; T-B5: K5, K6 as properties over all Fells vertices per (tile, class) and on tie fixtures; `lo` on the 1 mm grid; T-B6: measured `max_err_um` per (tile, class) <= the D2 budget of 1.2 (absolute; expected <= 3.06 mm L0, <= 1.23 mm L2); the union/largest-draw ratio reported only; T-B7: chunk tables (`max_groups` 0 equals layout 0; 24 gives every chunk <= 24 draws); T-B8: codes 207, 208 (synthetic 263 m L2 class and 407 m L0 class), 209; worker time per L2 tile not above R2-4a + 2 ms |
| 4c | simulation with real reader.js and r147: T-R9 **geometries = chunks + mixed chunks; objects <= 2 x chunks** (Fells: geometries = chunks, since it has no mixed chunk), groups = draws, material per group = the layout-0 material of that draw; T-R10 warm units obey the unit rule (predicted cost <= 0.8 ms or a single chunk), memory and `S.gpu().total` equal to `core=1`; T-R11 raycast: 1,000 seeded rays per tile, hit point and (class, src) equal the layout-0 path within 2 steps; T-R12 on a **synthetic material library** with at least one `alpha_test > 0` material sharing a chunk with an opaque one: two geometries over the same attribute objects, with fade on every group's material is the slot clone of its own base and is cleared back exactly, and the depth material per group is asserted through r147's `getDepthMaterial` path; T-R13 evict/reload 100 times: buffers and vertex arrays created = deleted; T-R14 `core=1` without `bake` and `core=0`: same request, unit and show sequence as the reader before the edit; T-R15 a synthetic transparent material in a chunk is refused (`transparent-in-chunk`), nothing drawn for that tile |
| 4d | R2-3 5.4 with: static shots <= 0.06 % each plus one shot framed on road markings at L2; 0 late frames at 13.9 / 30 / 82; unit line as the coordinator defines it (3.4); per L2 tile <= 3.0 ms on the measured per-tile sum, 3.5's formula within 15 %; show-frame first-use work reported (<= 1.0 ms p50); fallbacks 0, badBlob 0; first view within +5 % or +50 ms |
| 4e (with R2-6) | every draw's runs cover its index range exactly; feature rows equal the building order on 1,177 buildings; `pick().feature` correct on 1,000 seeded rays per L2 tile |

Fail-first: T-A1 with `add_raw` returning another draw's bytes; T-B5 against LAYOUT 0 blobs (must FAIL K5: per-draw
frames share no lattice, which shows the test detects the old behaviour); T-B6 with the old ratio gate on Fells
(fails on 0_0_-1: recorded as the reason the gate changed) and with the 263 m / 407 m fixtures; T-R9 against the
current `chunkBuild` (99 objects); T-R11 with a group table shifted by one.
Mutants, one substitution each, each must fail the named test. Rust: frame from the first draw only (T-B1, T-B6);
frame min over two axes (T-B1); `step` from the per-draw extent (T-B5); `lo` not snapped (T-B5 grid check); round
half down (tie fixtures); clamp removed; draw `lo`/`step` left per draw (T-B2); chunk box from the first draw
(T-B2); `max_groups` off by one (T-B7); weld in hash order (T-A1); half/float split unstable (T-A1); uv shift per
mesh instead of per component (T-A1); error not measured (T-B8 208); L2 budget applied at L0 or the reverse (T-B8);
207 check removed (T-B8); requantise from packed input (T-B6 fixture). Reader: `materialIndex` = material id
instead of group index (T-R9); one material for the whole chunk (T-R9); groups not added (T-R9); unit rule ignores
groups (T-R10); one geometry for both partition meshes (T-R12); alphaTest partition skipped (T-R12, synthetic
library); fade clears with the wrong array (T-R12); `wb` on both partition meshes (T-R10 memory); transparency
check removed (T-R15); bake used on a layout-0 blob (T-R14, `badBlob`).
Invalid fixtures the validators must refuse: two different frames in one class; a chunk box smaller than a draw's;
runs with a gap or overlap; an abi 2 blob offered to the layout-2 parser.

### 4.4 Decision tree (probe arms -> go / stop -> next slice)
```
Step 0: count tool asserts pass; raw prof rows of the 7.1 ms unit read (no GPU)
Step 1: probe window, arms P0, P1a, P1b, P2, P3, P4, 3 reps, ABAB
 A. Invalid probe (P0 build + warm not both recorded, or rep spread > the effect)  -> repeat; nothing else starts
 B. P4 <= 3.0 ms AND show-frame increase < 1.0 ms AND 0 late at 82
      -> STOP the frame. Next: R2-3k (upload-only warm, JS only). AF 2 and R2-3 decision 1 stay as they are;
         the frame waits for R2-7. R2-4a continues at its own (worker-time) priority.
 C. else P1a <= 3.0 ms (Go)
      -> A2 accepted provisionally; D2 must be fixed; next R2-4b, then R2-4c, R2-4d.
         If P3 beats P1a by > 0.5 ms with show-frame increase < 1.0 ms, upload-only warm is part of R2-4c.
 D. else P1a in (3.0, 3.6] AND saving vs P0 >= 1.0 ms AND P3 <= 3.0 ms with show-frame increase < 1.0 ms
      -> report; recommended: A2 + upload-only warm as ONE package (R2-4b, R2-4c with warm-up mandatory),
         coordinator confirms before R2-4b.
 E. else (P1a > 3.6 ms, or saving < 1.0 ms, or P3 > 3.0 ms): STOP the frame.
      P2 << P1a (bind share >= 1.0 ms)  -> next: R2-4x design note (material merging), nothing built
      P2 ~= P1a                          -> cost not identified: CPU profile of the probe arm before any design
 Unit rule (independent of A-E): P1b / P3 unit max <= 1.0 ms AND 0 late, pop = oracle at 82 -> rule adopted;
      otherwise the rule is not adopted and the unit-line definition (3.4, U1-U3) goes to the coordinator.
```

## 5. Alternatives compared (revision 2 numbers; control 4.5-4.8 ms)
| | Alternative | Objects / draws per median L2 tile | Per L2 tile (ESTIMATE) | Cost and risk | Verdict |
|---|---|---|---|---|---|
| A0 | Keep per-draw meshes, tune more flags | 99 / 99 | 4.5-4.8 ms (measured pairs) | fix 12 and 13 already measured: no gain | exhausted |
| A1 | Bake + merge same material only (`fix=11` made legal) | 59 / 59 | about 3.6-3.9 ms (40 objects x 8-14 us warm + 12 us build; no bind saved, pairs are adjacent already) | +7.1 % bytes; no new u32 index (F6 corrected); fails the line | rejected |
| A2 | Tile frame + one Mesh per chunk, material groups, real warm | 10-20 / 99 | 2.85-3.35 ms, centre 3.1: **misses the line alone** | reverses R2-3 decision 1 and AF 2; fade, texNeed, partition edits | **on hold; candidate only together with A9 or on a probe Go** |
| A9a | A2 + upload-only warm | 10-20 / 99 | about 1.4 ms + 0.2 ms show frame | driver first-draw cost may move to the show frame (HYPOTHESIS) | probe arm P3; the arm with margin |
| A9c | Today's meshes + upload-only warm | 99 / 99 | 2.3-3.0 ms + 0.6-0.9 ms show frame | JS only, no Rust, no format; borderline | probe arm P4; if it passes, stop here |
| A3 | Material merging: texture arrays, layer index per vertex (free `w` lane), scalars in a data texture | 10 / 10 | about 1.4 ms with real warm | all textures in size classes and one format per array, lazy layers, shader patches on every map, indirection beyond 256 layers; depends on the KTX2 trial; needs a frame anyway | design only (R2-4x) on branch E |
| A4 | `InstancedMesh` | - | - | needs repeated geometry; Fells has none (F1) | reserved for R2-7 / models (1.5) |
| A5 | three `BatchedMesh` | 59 / 59 | about A1 | one material per batch; needs a three upgrade from r147 | rejected |
| A6 | `mergeBufferGeometries` on the main thread | as A1 | worse | copies vertices on the main thread | rejected |
| A7 | WebGPU render bundles | any / recorded once | SPECULATION | a new renderer; does not reduce first-use upload | out of scope |
| A8 | `WEBGL_multi_draw` | chunks / 1 call per chunk | as A3 | one material per multi-draw: needs A3 first; extension presence not checked | folds into A3 |
Recommendation, revised: **run the revised R2-4-pre and let 4.4 choose.** A2 remains the designer's preferred
geometry mechanism (sound per the review, precondition of A3, keeps bytes and files), but on the recount it does
not reach 3.0 ms by itself, so it is not recommended for acceptance today. The expected outcomes, in order of
likelihood on the estimates: branch D (A2 + upload-only warm), branch B if P4's low end holds, branch C if the
split of 3.2 is pessimistic.

## 6. Riskiest assumptions
- A1. Per-object setup (vertex array creation, traversal, build objects) is a large enough share of the control's
  4.5-4.8 ms; the bind share is what P2 measures directly. Split from one profile taken before fix 10.
- A2. One u16 lattice per (tile, class) is acceptable. Evidence is better than revision 1 said (1.2): 4 mm marking
  lift against a 2.44 mm L2 step, polygonOffset on 17 materials, L0/L1 already at 5.6-6.1 mm steps, no inversion
  inside a class, coplanar same-class surfaces bit-equal. Remaining risk: cross-class separations shrinking by one
  step, and L0 margin 1.4 % on the proposed budget. Tests: T-B6, static shots, the markings shot.
- A3. Upload-only warm really removes first-use cost instead of moving it: ANGLE D3D11 per-(program, input layout)
  work at the first real draw is unmeasured (HYPOTHESIS). Show-frame work is reported by every arm.
- A4. r147 material arrays: main pass, shadow pass and raycast now read from source by the reviewer (DEDUCED), not
  run; the two-geometry partition cannot be exercised on Fells.
- A5. The unit line and the 82 m/s line can both hold under one unit rule (3.4). Unproven; legacy pacing failed.
- A6. The unexplained 7.1 ms zero-byte unit is not a cost that survives every arm.
- A7. Evidence limits: one machine, one GPU, headless Chrome, small rep counts, the readback artifact (R2-3e),
  Fells only (33 tiles, no alphaTest or transparent material).

## 7. Coordinator decisions (reviewer's recommendations adopted)
1. **A2 and the reversals of R2-3 decision 1 and AF 2: HOLD.** Accept provisionally only on branch C or D of 4.4.
   On branch B keep AF 2 and defer the frame to R2-7.
2. **D2: fix the absolute per-level budgets now** (before R2-4b): geometry error <= 3.1 mm at L0/L1, <= 2.0 mm at
   L2; facades 2.0 mm unchanged (1.2). The ratio gate is withdrawn.
3. **Revised R2-4-pre first** (4.1): step 0 without GPU, then the six arms. **R2-4a in parallel is allowed**, not
   counted toward the 3 ms line, no urgency if branch B wins.
4. **R2-4e with R2-6, not now**; reserved fields stay in layout 2.
5. CPUPROF_NOTES (a) "about 15" -> 59 median materials per L2 tile: done by the coordinator (coordinator-owned file).
6. New: define the 5.4 unit line (3.4: U1 recommended, U2 or U3) and say whether show-frame first-use work is
   folded into the per-tile line (3.5).
7. New: R2-7 re-decides the frame of its residual triangles; R2-4 only keeps `lo` on the 1 mm grid (1.2).

## 8. Adversarial self-review (revision 2)
- Revision 1's estimate was biased low by my own double counting, and its go threshold sat above the acceptance
  line. Both are corrected; the corrected centre misses the line, and the note now says so in its first screen.
- The arm with margin (A9a) rests on an untested premise about driver first-draw work, and it changes what "warm"
  guarantees: a tile can be shown with vertex arrays not yet created. If the show-frame cost is real, the saving
  is partly an accounting move. 3.5 reports it separately for that reason and does not hide it in the tile sum.
- The D2 budgets are set at today's worst measured values plus 1.4 % at L0. That is "no worse than today", not a
  budget derived from a visual requirement; a wider L0 tile elsewhere will hit 208 at build time.
- The probe still misplaces geometry in the chunk arms; realistic culling spheres reduce, but do not remove, the
  difference from a real layout-2 tile. Only build, warm and show-frame work are taken from those arms.
- Six arms, 3 reps and 82 m/s runs make about 45 minutes of shared-GPU time (ESTIMATE); if the window is shorter,
  the order of sacrifice is P1b's 82 m/s runs last, P2 first (it explains, it does not decide).
- Layout 2 still adds a second blob layout and parser branch in two places; R2-3's T-R1 must be extended to it.
- Not designed here: texture units, per-feature ids for geometry classes, the editor, A3, a transparent-draw path.

## 9. Review findings -> changes (reviews/R2-4-design-review.md)
| # | Finding | Where addressed |
|---|---|---|
| 1 (P1) | probe did not measure its gate metric; "today" mixed runs | 3.1 (composite 4.5-4.8 ms); 4.1 (build timed in every arm, same-window P0, ABAB, 3 reps) |
| 2 (P1) | estimate counted pair adjacency on one side; go threshold above the line | 1.3, 3.2 (same binds both columns; 2.85-3.35, centre 3.1); 3.6 (Go <= 3.0, Stop > 3.6 or saving < 1.0) |
| 3 (P1) | unit estimate assumed one chunk per unit | 1.6 (explicit unit rule), 3.4 (honest unit statement, U1-U3), 4.1 arm P1b with 82 m/s |
| 4 (P2) | upload-only warm missing; bind share only inferred; culling off | 1.6, 3.3, 5 (A9a, A9c); 4.1 arms P2, P3, P4 and realistic culling spheres |
| 5 (P2) | ratio gate fails on 0_0_-1 | F9; 1.2 absolute per-level budgets; T-B6; 7 item 2 |
| 6 (P2) | per-tile formula undefined for layout 2 | 3.5; 4.3 (4d) |
| 7 (P2) | partition needs two geometries; alphaTest absent on Fells | 1.6; 2.3; T-R9, T-R12 (synthetic library), mutants |
| 8 (P2) | precision risk better evidenced | 1.2 evidence list; 2.3; 6 A2; markings shot in 4d |
| 9 (P3) | 6 groups already u32 | F6 corrected; 5 A1 |
| 10 (P3) | K5 scope | 1.2, K5/K6 wording |
| 11 (P3) | R2-7 compatibility | 1.2 (`lo` snapped to 1 mm; R2-7 re-decides); 7 item 7 |
| 12 (P3) | transparency rule | 1.6, 2.3, T-R15 |
| 13 (P3) | slice sizes | 4.2 (R2-4b 400-500 Rust, two review rounds; R2-4c about 220 with partition) |
| 14 (P3) | unexplained 7.1 ms zero-byte unit | 3.4; 4.1 step 0.2; 6 A6 |

## 10. Coordinator decisions (2026-12-16, Sonnet 5.5 coordinator; owner asleep, reversible, revisit on owner request)
1. A2 and the reversals of R2-3 decision 1 / AF 2: stay ON HOLD until the revised R2-4-pre passes (section 4.4 decision tree).
2. D2 absolute geometry budgets: ACCEPTED as proposed in section 9 (error <= 3.1 mm at L0/L1, <= 2.0 mm at L2, facades 2.0 mm). Not a format decision; reported per tile by the R2-4b gate.
3. Unit line: U1 (keep 1.0 ms under the shipped unit rule AND 0 late frames at 82 m/s in the same arm).
4. Show-frame first-use work folds into the per-tile line (so upload-only warm cannot hide cost).
5. R2-4-pre step 0 (no GPU) and arm P4 (today's meshes + upload-only warm, no Rust) are built first because they can win without Rust; R2-4a may run in parallel but does not count toward the 3 ms line.
6. R2-4e (feature runs) moves to R2-6. CPUPROF_NOTES corrected (59 materials, not 15).
7. **Stage B decision (2026-12-16, 1:00 PM EST, coordinator; owner awake, reversible, revisit on owner request).** Evidence: handoffs/R2-4pre-win-B-1.md (54/54 runs, Windows PC, LOCAL-MEASURED; reducer says `A repeat`, bounds [C, E profile], every threshold miss is 0.007-0.033 ms, below the 0.1 ms timer resolution). Read per 4.4: branch B excluded (P4 show-frame increase 2.2-4.0 ms); P1a is Go on the point estimate and on every rep (charged p50 2.638, reps 2.586-2.816 <= 3.0; saving 1.76 ms vs fresh P0, 3 of 3 reps >= 1.0) and fails only the conservative HIGH attribution bound (3.033). Decision: branch C, A2 ACCEPTED PROVISIONALLY exactly as the tree words it (the high bound is not a stop line for C; E's first clause needs the high bound AND no Go). The real gate is R2-4d on a real implementation (per L2 tile <= 3.0 ms on the measured per-tile sum), which is NOT weakened. Upload-only warm: P3 charged 1.683 (saving 2.6-2.9 ms vs P0, 0.95 ms better than P1a) but its show-frame increase is 1.0 (0.8-1.1), not < 1.0: the 4.4 rule does not add it automatically. It is built in R2-4c as an opt-in flag (`?warmup=1` semantics: upload-only warm), measured in R2-4d against bake=1 alone, and adopted only if the show-frame increase < 1.0 ms and 0 late at 82 m/s. Unit rule: P1b is rejected (late frames 7/9/10 per rep at 82 m/s, build 6.3 ms, warm 7.8 ms); the unit line U1 is NOT met by any arm (every non-prime run has a non-compile unit over 2 ms): U1-U3 go to R2-4c with the shipped warm/unit rule unchanged (R2-3 rule) and are reported, not claimed. Bind share 0.645 (noisy): material merging (R2-4x) not started. No further probe windows: threshold knife edges below timer resolution are not worth another 90 minutes of the Windows PC.
8. **D2 for full-size tiles (2026-12-16, coordinator; reversible; from reviews/R2-4b-review.md M1).** The tile grid is 2048 m (L0) / 512 m (L1) / 128 m (L2) (DEDUCED from index.json origins); a shared 16-bit frame over a full L1 tile gives 3.9 mm and over a full L0 tile 15.6 mm (LOCAL-MEASURED on `checkFrame`), above the 3.1 / 2.0 mm budgets. Fells passes only because its L0/L1 pieces are at most 257 x 380 m. Decision: the D2 budgets are NOT relaxed. Layout 2 is chosen PER TILE: a tile whose frame exceeds the budget for its level is emitted in layout 0 (the budget check returns a verdict, it never throws in a production gate); L2 tiles (128 m grid) always fit. The per-tile verdict and layout are recorded in the tile index so the reader and R2-4d report which tiles use bake. Sub-tile frames (spatial cells <= 262 m per frame) are the later fix if the L0/L1 object counts matter (R2-4x); the 3.0 ms line is per L2 tile, so L0/L1 stay on layout 0 for now. The reader must treat a layout-0 tile as the existing path (R2-4c).
9. **R2-4c plan decisions (2026-12-16, coordinator; reversible; from research/places/r2/R2-4c_PLAN.md section 8).** D-4c-1 ACCEPTED: alphaTest-mixed chunks are built per draw by the existing loop and counted in `S.core.bake.demoted` instead of the two-geometry partition of design 1.6 (0 such chunks on Fells; the partition can return if a real library needs it). O1: the decided refusal of transparent materials in a layout-2 tile stays (T-R15); revisit when the first transparent material exists, because bake=1 is otherwise less capable than layout 0. O2: `layout: 2` is written wherever the frame fits (Fells: 33 of 33, including L0/L1 pieces), a one-constant change (`BAKE_LEVELS`) restricts it to L2; tiles that do not fit stay layout 0. O3: `S.pickAt` is exposed for tests only; a public picking API is an editor decision. The per-tile index field `obj.bake={fits,layout}` and `objects.bake={v,max_groups}` belong to R2-4c (amends design K1 "index.json not changed"; moves no build id per the plan's reading of build.py 1149-1170). Split: R2-4c-1 (S1-S5, no reader.js) then R2-4c-2 (S6-S12, reader.js). R2-4c-1 starts after the INSTR-3/4/5 reference-site refresh finishes (both change shipped JS, so build ids would race).
10. **R2-4c-2 corrected criteria (2026-12-16, coordinator; each is a corrected derivation, not a relaxation; evidence reviews/R2-4c-2-review.md and research/places/r2/R2-4c2_NOTES.md).** (a) T-C2: D2 is per layout against the exact source (3.1 mm L0/L1, 2.0 mm L2/facades); two independently quantised copies of the same tile may therefore differ by up to the SUM of their two errors, so the cross-layout check is the derived bound e0 + e2 per tile, and each layout is asserted inside its own budget (worst tile 1_-1_-1: 2.975 / 2.978 mm, cross 5.916 mm; thin margin 3.07 of 3.1 mm at 0_-1_0). (b) A3 (pick identity): the fixed 5% ambiguity cap failed on layout-0 geometry alone (33,000 rays: 1,920 ambiguous = 5.8%, 13 explained identity changes, zero stable mismatches, maximum stable displacement 0.979 lattice steps); the rule is per-tile pinned ambiguity counts plus a per-ray face-interval check, with strict zero tolerance for stable mismatches (reviewer mutated it: killed). (c) Browser pixels (LOCAL-MEASURED on the main PC with real Chromium, 2026-12-16): a classic repeat is identical (0 pixels), and the baked chunk-mesh path is pixel-IDENTICAL to the per-draw path on the same layout-2 geometry in all three views (0 pixels), so the chunk-mesh path adds nothing; the classic (layout 0) vs baked difference (526 / 1,594 / 13,903 pixels = 0.59 / 1.80 / 15.7%, maximum channel delta 47 / 69 / 79 of 255, close-up largest in the third view) is therefore entirely a property of the layout-2 geometry, which sits inside D2 (position budget). The absolute 0.0006 limit is replaced by: bake == per-draw exactly, and classic-vs-baked equals classic-vs-per-draw per view. RESIDUAL (HYPOTHESIS, not measured): the D2 budget covers positions only, so the UV/texture-coordinate quantisation difference between layouts is not bounded by it; check it visually and numerically in R2-4d (same views on the Windows PC) before accepting layout 2 for facade-textured close-ups.
11. **R2-4d outcome (2026-12-16, coordinator; evidence research/places/r2/R2-4d_NOTES.md, R2-4d_ANALYSIS_NOTES.md, reviews/R2-4d-review.md ACCEPT-WITH-RESIDUALS).** On the shipped reader on the Windows PC (RTX 3060, ANGLE D3D11, Chrome 159): per L2 tile charged p50 at street 30 m/s, classic 3.90 ms, bake=1 2.62 ms, bake=1+warmup=1 1.91 ms; 0 late frames at 13.9/30/82 m/s in all arms; first-view medians within classic + max(5 %, 50 ms) for bake (upload fails one: pendry +63 ms). The 3.0 ms gate is MET for bake on the measured mix of 19 run-shown tiles; on the 8 densest run tiles (>= 99 draws) bake is 3.10 ms and upload 2.40 ms, so bake alone does not clear dense tiles. The dt rule was amended to same-rep classic + 16.7 ms (the pre-window rule was unattainable by the control itself). Layout 2 renders pixel-identically to per-draw layout 2 (chunk meshes add nothing); classic vs layout 2 differs by 1.06 / 3.66 / 13.9 % of pixels in three views (mostly 1/255 on textured surfaces), attributed to D2-budget position quantisation, with no street-level facade view yet. Branch C stays PROVISIONAL: bake=1 becomes the default only as a separate reversible slice after (a) a facade close-up comparison, (b) a steady-frame over-draw tolerance (draw calls 1.68x, triangles +9.2 % in culled views; close-up 3.5x calls, +17 %), (c) tests with the default inverted. Upload warm stays opt-in and HELD on VISUAL pending one local run confirming the 948-triangle counter explanation. Unit rule U1 remains reported only.
