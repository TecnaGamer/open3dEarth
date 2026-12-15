# INSTR-5 checkpoint 1 (2026-12-15, HOLD received: BeamNG timing run)

State: HOLD honoured. The only heavy job (scratchpad meas.py, v1 vs v2 size measurement, nice 19) was stopped
via its task id; `pgrep -af "[m]eas.py|[b]r.mjs"` is empty. No builds, tests, servers or browser tabs were started.
Nothing committed.

## Done
- Read: AGENTS.md, directive tail (hosting gate: compact GEOM counts; uv lossless), INSTR-4 final + DESIGN_NOTES 6-7,
  READER-1 notes (sections 0, 1.1, 2.6, 6 P3), compiler/web/geoms.py, compiler/instr/{geom,geom_l0,container,codec}.py,
  reader.js object paths, geom_worker.mjs, facade_worker.mjs, o3i_read.mjs, build.py L1/L0 sections.
- Data: <data>/instr5/work/raw/*.o3i (33 decompressed INSTR-4 g/ objects from <data>/instr4/site_all) and
  <data>/instr5/work/meshes.pkl (443 meshes: (file, level, material, (P, N, UV, T)) decoded by geom.decode_tile, 10 s).
- New file compiler/instr/geom2.py (GEO2 = GEOM v2 prototype + reference decoder, not yet measured or tested):
  position topology (positions welded on their own, per-vertex position reference code), parallelogram on the position
  mesh, uv from the last vertex at the same position else barycentric over the position-edge neighbour, normal from the
  last same-position vertex when uv differs else face normal; five sequential decode passes.

## Step 2 finding (L1 parametric as specified is not exact; LOCAL-MEASURED on the release cv9 visual.glb)
- L1 = the release's own triangles: building 157,940 tris (1,179 shells), terrain 90,793 (TIN, irregular spacing),
  roads/footways/kerbs/water/quay 159,132. Buildings are LoD2.2 shells: only 51 of 1,179 have 2 distinct z (a prism);
  wall triangles 119,664 vs roof 38,276; wall vertex refs: 50,256 at the base z, 81,263 = a roof vertex, 69,402 other
  (wall splits at neighbour levels / steps). No bottom faces.
- So "prisms + heightfield reproducing the generator's L1 triangles within 0.5 mm" is impossible without porting the
  compiler/real building emitter (buildings_detail.py + scene.py walls) and storing the TIN; prisms + a 2 m grid are an
  approximation (INSTR-1: terrain p99 142 mm), i.e. an owner LOD decision. Per the task rule this step stops here; L1
  shrinks through codec v2 instead (L1 has no normals/uv: positions + index only).

## Remaining steps (exact continuation after "clear")
1. Rerun the measurement: `cd <repo> && nice -n 19 <data>/envs/py/bin/python -I -B <scratch>/i5/meas.py
   <data>/instr5/work` (script in the session scratchpad i5/; recreate from this note if cleared: encode each tile's
   meshes with geom.encode_tile and geom2.encode_tile, brotli via facades.brotli, sum per level, per-stream sizes).
   Iterate predictors (index code, smooth-normal predictor) until the gain is known; target -30 to -45 % of GEOM.
2. Python round trip of geom2 on all 443 meshes; JS decoder compiler/instr/js/geo2_decode.mjs (same passes), check
   script; FORMAT_V2.md with field widths + test vectors (research/places/instr5/).
3. Merge f/ + g/ into one object t/<lvl>_<x>_<y>.o3i.br (chunks FACD BSHL FMAT [IDS] GEO2 GMAT [HGRD]) behind a
   new opt-in (gated by index block format 2 + requirement o3e-tile-o3i@2); one tile worker (facade expander +
   geometry decoder); reader.js keeps the INSTR-4 g/ path only for format-1 indexes.
4. Tests compiler/tests/test_instr5.py (fail-first: tampered object, L1 expansion mismatch -> codec v2 mismatch,
   round trip + test vectors, size budget); regression suites in the background via a bash script copied from
   <data>/instr4/tests.sh; site build `sh <data>/instr4/site.sh <data>/instr5/site --instr-classes all <new flag>`.
5. Browser: same 5 cameras as instr4 shots 02/05/08/11/14 -> research/places/instr5/shots/.

## Added during the HOLD (writing only, nothing executed)
- compiler/instr/js/geo2_decode.mjs (GEO2 JS decoder, self-contained), compiler/instr/js/tile_worker.mjs (one worker:
  facades + GEO2 + HGRD from one container), compiler/instr/js/obj_check.mjs (merged == separate, byte-identical meshes),
  geom_check.mjs: GEO2 branch (additive).
- compiler/web/objects5.py (merge, site files, index block), geoms.Plan(fmt=2) -> GEO2 chunk, build.py
  `instr_format=2` (merge after both writers, index "objects" block + requires o3e-tile-o3i@2, f/ g/ not published,
  report "objects"), __main__ `--instr-format 2`, scan.scan_objects + dispatch, reader.js loadObject path (format-2 only).
- compiler/instr/geo2_vectors.py (writes research/places/instr5/test_vectors.json), compiler/tests/test_instr5.py,
  research/places/instr5/{FORMAT_V2.md, DESIGN_NOTES.md sections 0-5}, <data>/instr5/{site.sh, tests.sh}.
- Still needed after "clear": size_budget.json (after the real build), run geo2_vectors, measure, real build, tests,
  browser, DESIGN_NOTES section 6-7, final hand-off. None of the new code has been run yet: expect first-run fixes.
