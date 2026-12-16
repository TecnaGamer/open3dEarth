# R2-4 design review: tile frame, one Mesh per chunk with material groups (research/places/r2/R2-4_DESIGN.md)

- Task: R2-4-design-review. Role: reviewer, read-only. Date: 2026-12-16, 7:45 AM EST. The designer is Fable; this
  review is from a different model family.
- Scope: the uncommitted R2-4_DESIGN.md. Context read: handoffs R2-3e-1, R2-3f-win-1 and R2-3i-win-1; CPUPROF_NOTES.md;
  R2-3_DESIGN.md (sections 0, 5.4 and 6); DECISIONS AF; DESIGN.md (slices, R2-7 lattice); results_r2_3i_win/SUMMARY.txt
  and analysis_p.txt; reader.js (the working copy, which also holds another session's uncommitted R2-3j edits; I read
  chunkBuild, warmRun, warmOnly, fadeSet and texOne); view.js material flags; facade_quant.mjs; tile_worker.mjs;
  r2_blob_dump.mjs; and the vendored three r147 build
  (`~/open3dearth-data/cache/three-0.147.0/build/three.min.js`, minified only; no unminified source exists on this machine).
- Conditions: `nice -n 19`, CPU only, three node runs of about 10 s each. No GPU, browser, network or build. Scratch
  scripts are in `/tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad/r24/`
  (count.mjs, count2.mjs, count3.mjs); the three extractor is `.../scratchpad/ex.js`. The scratch scripts are unreviewed.
  I changed nothing in the repo except this file.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.

## Verdict: CHANGES-REQUIRED (on the probe plan and the estimate, not the mechanism)

- The design's own measurements are solid. Section 0 reproduces exactly, apart from one misread (finding 9). Its
  mechanism (one u16 frame per tile and class, one Mesh per chunk, dense material groups) is consistent with the r147
  source.
- The estimate that motivates it is biased low, and the probe R2-4-pre as written cannot produce the number it gates
  on. Before any GPU time, three P1 items need fixing. All three are edits to the note's sections 3, 4.1 and 4.2. None
  changes the design.
- One cheaper lever is missing and should go in the same probe window (finding 4).

## 1. Reproduced evidence (LOCAL-MEASURED, JS oracle `tile()` with `quant: true, half: true`, build 5b04c17b6c86582b)
| Design claim | My result | Verdict |
|---|---|---|
| 2,251 draws (L0 26, L1 36, L2 2,189) | 443 GEO2 + 18 HGRD + 1,790 facade = 2,251; L0 26, L1 36, L2 2,189 | reproduces |
| Every draw is unique per (class, material, uv format) | 0 violations; every repeated (class, material) is exactly one half/float pair | reproduces |
| L2 (class, material) groups 2,189 -> 1,319; pairs 870 | 1,319; 870 | reproduces |
| Median L2 tile 99 draws / 59 materials (42 facade + 15 geometry); max 135 / 81 | 99 / 59 (42 + 15); 135 / 81 (25 tiles, odd count, so the median is exact) | reproduces |
| 205 materials used; no material shared by geometry and facades in a tile | 205 (library 208); 0 shared | reproduces |
| Promotion of pair halves to f32 uv: 5,339,168 B, +7.1 % of 75,453,872 L2 bytes | 5,339,168 B, 7.08 %; L2 bytes 75,453,872; all bytes 80,507,314 | reproduces |
| "6 groups over 65,535 vertices (largest 77,051): 32-bit indices" | 6 groups, largest 77,051. But **all 6 are already u32 single draws in layout 0**: five are unpaired `o3e_v_gen_detail` draws, and the sixth (2_0_2 stone_light) already has a 66,246-vertex half part. Promotion adds 0 new u32 index buffers | numbers right, reading wrong (finding 9) |
| Max L2 facade extent 160.1 m, frame step <= 2.443 mm; largest draw step 2.439 mm | 160.084 m; class step 2.4427 mm; largest draw step 2.4393 mm | reproduces |
| L0 / L1 largest per-draw step 6.11 / 5.95 mm | L0 GEO2 6.113, L0 HGRD 5.615, L1 GEO2 5.952, L2 GEO2 2.389, L2 facade 2.439 mm | reproduces |
| (not claimed) union extent vs largest draw extent per (tile, class) | Up to **1.150x** (tile 0_0_-1, HGRD, 6 draws: 4.883 -> 5.615 mm); next 1.033x (2_0_-1 GEO2) | finding 5 |
| (not claimed) materials with alphaTest, transparency or polygonOffset | 0 alphaTest, 0 transparent, 6 `overlay` (markings, road surfaces), 11 `under`, 14 double-sided | findings 7 and 8 |

## 2. three r147 facts read in the vendored minified build (DEDUCED from source; offsets are into three.min.js)
- **Opaque sort (`Es`, @314302):** groupOrder, renderOrder, **material.id**, z, id. There is no program-id key in r147.
  The two halves of a pair share one material object (`material()` caches by name), so they are already drawn back to
  back today whenever both are in the same render list. The design marks this "from memory".
- **projectObject (@393600):** it does the frustum test and `objects.update` (attribute version checks and first
  upload) once per object. For a material array it then pushes **one render item per group**.
- **renderObject (`zt`), per render item, that is, per group:** `onBeforeRender`, `modelViewMatrix.multiplyMatrices`
  and `normalMatrix.getNormalMatrix`.
- **renderBufferDirect / setProgram (@387600), per group:**
  - `resetTextureUnits`, the material-version and program checks, and `useProgram`.
  - The material uniforms (`refreshMaterialUniforms` and `upload`, including texture binds) are refreshed only when
    `material.id !== currentMaterialId` or the program changed.
  - The `modelViewMatrix` / `normalMatrix` / `modelMatrix` setValue calls compare against a cache and upload only on
    a change.
  - Then `setMaterial` (GL state), `BindingStates.setup`, the index `update` and `drawElements`.
- **BindingStates.setup:** the VAO is keyed by (geometry.id, program.id, wireframe) and created once per key. On every
  call it still does the key lookup, a `bindVertexArray` when the key changes, and the `needsUpdate` attribute
  comparison.
- **Answer to brief question (2):** yes. A group costs what a separate draw costs, minus four things: VAO creation
  (first use only), the per-object projectObject work (cull, `objects.update`, traversal), and the build-time objects
  (Mesh, BufferGeometry, Box3, Sphere). The saving is real but confined to those terms. Material binds, uniform
  uploads, VAO binds and draw calls per frame do not fall. The groups of one chunk are scattered through the
  material-sorted list, so VAO rebinds per draw remain. The design's table mostly says this; see finding 2 for the
  exception.
- **Shadow pass (@~327700):** it iterates groups, and `getDepthMaterial` runs per group. `customDepthMaterial` is per
  Mesh, and for groups with `map && alphaTest > 0` it is cloned per (depth material, group material). So the design's
  two-Mesh partition is the right shape. Groups live on the BufferGeometry, so two Meshes with different group lists
  need **two geometries** over the shared attributes (finding 7).
- **Mesh.raycast (@107369):** for a material array it loops over groups. It reports `faceIndex = floor(i/3)`
  (chunk-relative) and `face.materialIndex = group.materialIndex`, and it passes `material[group.materialIndex]` to
  the triangle test unchecked. So dense arrays are required (the design has them), and `userData.draws[materialIndex]`
  is valid. The ray is tested against the chunk's sphere and box only, so a hit walks every group's triangles; that
  matters only for double-click picks.

## 3. Findings

### P1 (block the probe / gate as written)
1. **P1: R2-4-pre does not measure its own gate metric.**
   - Falsifiers 1 and 2 and the go/stop rule are stated in "warm + build per L2 tile p50". The planned control is V11
     (`core=1&fix=10,14`, no sms). R2-3i-win item 6 and analysis_p.txt show that this path records **no build units**
     ("build ms/tile n 0").
   - So the probe yields warm only for both arms, and falsifier 2 (build < 1.0 ms) cannot be evaluated.
   - The design's "today" figures are also not one arm:
     - 5.5 ms is R2-3f V3/V4 at HEAD 816d166, before fix 14 and the WARM_N 96 change.
     - 3.4 ms is R2-3i V11, warm only.
     - Their difference (build "about 2.0 ms") subtracts across runs.
   - In-run pairs give a build of about 1.1-1.4 ms (R2-3f V4: 5.5 - 4.1; R2-3i SUMMARY V6s build 1.1, V0 1.4). That
     makes today's composite about 4.5-4.8 ms, not 5.5 (R2-3i-win item 8 itself says "~4.5 ESTIMATE").
   - Exact fix, in the note's 4.1 (R2-4-pre) and 3:
     - Time `chunkBuild` explicitly in both arms (a `performance.now()` pair around each call, summed per tile into
       the prof rows), or run both arms on the same sms setting.
     - The control is the same reader with the patch flag off, in the same window, alternated ABAB, **3 reps**
       (R2-3f/3i rep spread is 0.1-0.7 ms).
     - Restate "today" as the in-window control's warm + build.
2. **P1: the estimate's low end counts a saving that already exists, and the go threshold sits above the line.**
   - Section 3 charges "Material + uniforms" at 99 binds for today and at 59 binds ("pairs back to back") for R2-4.
   - By finding 2.1 (r147 sorts by material.id), the pairs are already adjacent today: the default core=1 warm unit
     is a whole tile (V11: warm units per tile p50 1). So whatever the bind count is, it is the same in both columns.
   - With the same bind count, the design's own rows give R2-4 warm 0.9 + 1.2-1.6 + 0.15-0.23 + 0.2 + 0.05 =
     2.5-3.0 ms. Adding build 0.35 gives **2.85-3.35 ms per L2 tile (centre about 3.1)**, not 2.3-3.3. The centre
     misses the 3.0 line (ESTIMATE, DEDUCED from the note's rows).
   - The go threshold of <= 3.3 ms would therefore start about 700 lines of Rust and JS on a probe result that fails
     R2-4d's acceptance.
   - The stop threshold of >= 4.5 ms equals today's composite. A probe showing no gain at all (4.4-4.5) would land
     in "coordinator decides".
   - Exact fix:
     - **Go** = probe p50 <= 3.0 ms, with the probe emulating `max_groups` 24 (split groups at 24 per chunk).
     - **Stop** = probe p50 > 3.6 ms, or a reduction < 1.0 ms against the same-window control.
     - Between the two, report to the coordinator with the arms of finding 4.
     - Correct section 3's table to the same bind count in both columns.
3. **P1: the unit estimate assumes a scheduler the default does not use.**
   - "Largest regular unit 0.6-0.7 ms" assumes one chunk (<= 24 groups, <= 512 KB) per warm unit.
   - The current core=1 default is `WARM_N = 96` with the byte cap (R2-3g/3i). On V11 that makes one unit per whole
     L2 tile (94-96 meshes, 3.1-4.2 MB, 5-11 ms).
   - Section 1.6 keeps "the cap counts `ng`, so `warmn` keeps its meaning". So under `bake=1` a unit is still about
     a whole tile, about 2.5-3 ms by the note's own estimate, and R2-4d's "unit <= 1.0 ms" fails by construction.
   - The setting that would give one chunk per unit is `warmn=24`. That is the legacy setting R2-3h/3i tied to the
     82 m/s late-frame episodes (`WARM_ISO` defaults on at 24).
   - Exact fix:
     - Section 1.6 states the `bake=1` unit rule (proposed: one chunk mesh per unit, or as many whole chunks as fit
       in 512 KB and 24 groups; an oversize chunk alone).
     - R2-4-pre runs that rule and also reports late frames and pop at 82 m/s, alongside the per-tile numbers.
     - Otherwise drop the 1.0 ms unit claim from section 3.

### P2 (fix before the slice they belong to)
4. **P2: a cheaper lever is missing. The warm path duplicates steady per-draw work.**
   - Of the about 25 us per draw in today's warm, the largest term is the material and uniform refresh (12-16 us),
     followed by VAO creation (6-9 us).
   - The material refresh is not first-use work: every visible frame pays it again (finding 2.1). The warm unit
     exists to force first-use work: buffer upload (done in `objects.update`), VAO creation, and ANGLE input-layout
     and format conversion.
   - Textures already go through `texOne`/`initTexture`, programs through fix 14 at boot. Shadow-pass VAOs are already
     left to the first visible frame (warm sets `shadowMap.needsUpdate = false`).
   - With chunk meshes, "upload-only warm" means: render each chunk once with one material that reads position,
     normal and uv in the chunk's exact formats, over a 3-index draw range. This uploads the chunk's buffers and leaves
     only (chunk x program) VAO creation, about 25 x 7 us = about 0.2 ms, to the show frame.
   - ESTIMATE: warm + build per L2 tile of about 0.9 + 0.1 + 0.35 = 1.4 ms, plus about 0.2 ms in the show frame,
     against 2.85-3.35 for A2 alone. That is the only arm in this note with margin on the 3 ms line.
   - Risk (HYPOTHESIS, as R2-3gi review F4): ANGLE D3D11 builds per-(program, input layout) state at first draw. Using
     a different program in warm may move that cost into the show frame. The probe must report the show frame's work.
   - Exact fix: add three arms to R2-4-pre (each a few lines in the scratch patch):
     - (a) chunk meshes + upload-only warm.
     - (b) **one shared material for every group** (same bytes and groups). Against the real-material arm, this
       measures the bind share directly: it is the discriminating test for riskiest assumption A1, which the current
       probe only infers from a threshold.
     - (c) per-draw meshes (today) + upload-only warm. This needs no Rust. If (c) alone meets 3 ms with a show-frame
       increase under 1 ms, the coordinator can stop before R2-4b.
   - Also give the probe realistic culling instead of `frustumCulled = false` on every chunk. Set the chunk sphere to
     the union of the layout-0 draw bounds (each draw's qmin/qmax through its own lo/step). With culling off, every
     loaded group renders in every main frame, which inflates frame work and, on the sms path, the adaptive warm
     budget.
5. **P2: the provisional D2 gate fails on Fells itself.**
   - The gate "class step <= 1.05 x the largest per-draw step of that tile" fails on tile **0_0_-1, HGRD (6 grids):
     4.883 -> 5.615 mm, 1.150x** (count3.mjs). T-B6 would therefore fail on the reference set as soon as R2-4b runs.
   - 5.615 mm is below the largest L0 per-draw step today (6.113 mm), so it is not a regression of the worst case.
   - Exact fix: replace the ratio gate with an absolute per-level gate on the measured `max_err_um`, fixed by the
     coordinator (D2) **before** R2-4b starts.
     - Proposed: geometry error <= 3.1 mm at L0/L1 (step <= 6.2 mm, covering today's 6.113 / 5.952 mm) and
       <= 2.0 mm at L2 (as facades).
     - Report the ratio as information only.
6. **P2: the per-tile acceptance formula must be redefined for layout 2.**
   - R2-3_DESIGN 5.4 defines the line as "98 x build ms per mesh + 3.28 MB x warm ms per MB". Under R2-4 a "mesh" is
     a chunk (10-20 per tile), and warm cost scales with groups, not MB.
   - R2-4d says "both the formula and the per-tile sums" without restating the formula.
   - Exact fix: in 4.2/4d, define the formula as `chunks x build ms per chunk + groups x warm ms per group + MB x
     upload ms per MB`, with all coefficients from the same run. Keep the measured per-tile sum p50 as the deciding
     number.
7. **P2: the partition and its tests disagree with r147, and Fells cannot exercise the partition.**
   - Groups live on the BufferGeometry, so the two-Mesh partition (1.6) needs two geometries per mixed chunk. T-R9
     says "geometries = chunks".
   - Fells has **0 alphaTest materials**, so the partition, T-R12's "alpha-tested groups keep their own depth
     material" and the mutant "alphaTest partition skipped" are all untestable on real data.
   - Exact fix:
     - T-R9 becomes "geometries = chunks + mixed chunks; objects <= 2 x chunks".
     - T-R12 and the mutant run on a synthetic material library with at least one `alpha_test > 0` material in a
       chunk shared with an opaque one, in the simulation, with the depth material per group asserted through r147's
       `getDepthMaterial` path.
     - State in 1.6 that both geometries share the attribute objects. Then dispose stays whole-tile only, and VAOs
       become per (geometry, program), up to 2x.
8. **P2: the precision risk A2 is better evidenced than "insufficient evidence", and the note should say so.**
   - The generator's render-only marking lift is 4 mm (`compiler/real/markings/mesh.py` MARK_LIFT_M = 0.004, "+
     polygonOffset"). The library has 6 `overlay` materials (polygonOffset -1/-4) and 11 `under` (+1/+4) (view.js
     lines 61-62).
   - Inside one class, a 4 mm separation is more than one 2.44 mm step, so it never collapses, and rounding is
     monotone (K6).
   - Across classes the frames differ, so the separation can shrink by up to one step (to about 1.56 mm) but cannot
     invert.
   - Coplanar overlay-on-base surfaces of the same class become bit-equal (K5): strictly better than layout 0, where
     two per-draw lattices could put the overlay up to one step below.
   - L0/L1 already run 5.6-6.1 mm steps with these lifts. Z-fighting at 2.44 mm is therefore governed by
     polygonOffset and depth precision, not by the lattice (DEDUCED).
   - Exact fix: in 6 A2 and 2.3, cite these facts. Keep T-B6 and the static shots as the test. Add one static shot
     framed on markings at L2.

### P3 (correct in the note; no gate)
9. **F6/A1:** "6 groups over 65,535 (32-bit indices)" should read "6 groups, all already u32 single-draw chunks in
   layout 0; promotion adds no u32 index". A1 is still rejected on the line (and its 3.7 ms uses the cross-run build
   baseline of finding 1).
10. **K5 scope:** the shared lattice is per (tile, class). Building bases against ground (facade vs GEO2) and tile
    borders keep today's independent lattices. Say so in 1.2 so the "no cracks at material seams" gain is not read as
    global.
11. **R2-7 compatibility (decision 1):** "R2-7's lattice can adopt the same frame record" conflicts with DESIGN.md's
    R2-7 record, a 1 mm integer tile lattice (i32 corners, 0.5 mm error). Layout 1's residual triangles on a 2.44 mm u16
    frame would not share corners bit-for-bit with 1 mm records. Either state that R2-7 will re-decide the residual
    frame, or snap `lo` to the 1 mm grid now (zero byte cost, extent grows < 1 mm, and GEO2 quanta are already on it).
12. **Transparency:** none in the library today (0 transparent materials). Add a rule: a transparent material never
    shares a chunk mesh (per-chunk z would break back-to-front order). Make it a host-validation refusal, so a future
    library cannot silently mis-sort.
13. **Slice sizes:** R2-4b at 250 Rust + 70 JS looks light. It has a frames table, a 40 -> 64 B chunk record,
    `max_groups`, codes 207-209, the quant_check rule, and tie and fault fixtures in both languages. Expect 400-500
    Rust lines (ESTIMATE); plan two review rounds. R2-4c's 130 reader lines are plausible only without the partition.
14. **Unexplained warm units:** V11's unit list includes a **24-mesh, 0-byte, 7.1 ms** unit
    (2_0_-1, frame 723, analysis_p.txt). That is neither upload nor program compile. The composition (nTex/texMs/
    nVao/nDraw columns) is already in the raw prof rows on the Windows PC. Read those rows before the probe window: it
    costs no GPU time and may name the cost behind falsifier 3 (texture first use, or ANGLE first-draw conversion).

## 4. Invariants and failure cases checked
- **One source of truth:** sound.
  - K1: instruction files are unchanged. The blob is process-local, with a cache key that includes the wasm sha256,
    abi, layout, chunk_limit, max_groups and rules_version.
  - K2: one writer (`out.rs`) and one frame rule.
  - BeamNG reads the same draw records because the draw `lo`/`step` become a bit copy of the class frame. Readers that
    process one draw at a time therefore need no new code path.
- **wasm vs native:** sound.
  - f64 min, one division and `js_round` are the existing DESIGN 2.7 rules.
  - T-B4 is keyed (build, abi, layout, chunk_limit, max_groups).
  - The JS oracle must compute `step` exactly as `part()` does (`max(...)/QMAX * stepScale`, with stepScale 1, which
    is exact). State that in R2-4b so a JS `* 1` vs Rust omission is not taken for a defect.
- **Picking:** sound with dense arrays (2.7). The stable-identity chain (1.7) correctly refuses to store rows, `src` or
  group indices.
- **Fade:** `fadeSet` clones per material name and the mapping over arrays is straightforward. Fade is off by default
  and never measured on Windows, so T-R12 is simulation-only. Disclosed.
- **Shadows:** correct per group (2.6). With the partition (finding 7), fade's `customDepthMaterial` never reaches an
  alpha-tested group.
- **Stale versions:** covered. The glue refuses abi != 3; `badBlob` covers a wrong layout; a future cache is keyed.
- **Reused ids:** covered. **Partial writes:** covered (K13, the R2-3 B2 rule). **Frame over budget:** covered (208
  -> logged JS fallback, gated at 0).
- **K7** (layout 2 differs only in positions, frames, bounds and header; with `max_groups` 0 the chunk tables are
  equal): testable as written.

## 5. Coordinator decisions (section 7): reviewer recommendation
1. **A2 and the reversal of R2-3 decision 1 and AF 2: do not accept yet.** Accept provisionally only if the corrected
   R2-4-pre (findings 1-4) meets go <= 3.0 ms with the chunk-mesh arm. If the upload-only-warm arm (4c) on today's path
   meets the line, keep AF 2 and defer the frame to R2-7 (finding 11).
2. **D2:** give an absolute per-level geometry budget before R2-4b (finding 5; proposed <= 3.1 mm L0/L1, <= 2.0 mm L2
   error). The ratio gate as written fails on 0_0_-1.
3. **R2-4-pre first: yes, revised.** Build timing in both arms, same-window ABAB control with 3 reps, the
   `max_groups` 24 split, the `bake=1` unit rule, 82 m/s late frames, realistic culling, and arms 4a-4c. Read the
   existing prof rows of finding 14 first.
   - **R2-4a in parallel: acceptable.** It is DESIGN.md's original R2-4 (facade pack port, layout 0, byte identity),
     and A2 and A3 both need float input.
   - It does nothing for the main-thread 3 ms line, so do not count it as progress on that line.
   - If 4c wins, R2-4a has no urgency.
4. **R2-4e: with R2-6, not now.** No consumer exists (the reader does not use ids; there is no editor yet). The run
   lengths come from the JS expander that R2-5/R2-6 replace, so building them now means building them twice. Keep the
   reserved draw-record fields (`first_run`, `n_runs`) in layout 2 so that R2-4e needs no ABI bump.
5. **CPUPROF_NOTES (a) correction:** yes. 59 median materials per L2 tile is reproduced; "about 15" is wrong.

## 6. Limits of this review
- three r147 behaviour is DEDUCED from minified source at the quoted offsets, not run.
- No GPU numbers were produced; all timing statements are ESTIMATE or quoted LOCAL-MEASURED Windows rows (single or
  double runs).
- The scratch count scripts are unreviewed. Their totals match r2_blob_dump.mjs's asserted ones (33 tiles, 461 geo,
  1,790 facade, 80,507,314 B).
