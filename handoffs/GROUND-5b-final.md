# GROUND-5b final: lime "IMPORT..." rectangles on level 22 corner walks (diagnosis, 2026-12-10)

## Root cause (HIGH confidence, LOCAL-MEASURED + DEDUCED): not a compiler defect
The lime outlined lettering is BeamNG's TextureCooker placeholder shown while a texture is still being cooked
("importing"). Screenshot cam03 of the level 22 run was taken before the sidewalk textures had been cooked.
Evidence (files outside the repo, read-only):
1. Level 22 beamng.log (~/bnge-tests/o3d-test-1210/res/22/beamng.log): 217 textures are referenced by main.materials.json,
   209 have an "imported in" line; the 8 never imported are o3e_v_road_surface_sidewalk_{b,nm,r}, o3e_v_road_surface_sett_{b,nm,r},
   soil_ao, soil_r. The last cook line is at 138.96 s; cam03 was saved at about 145 s (file mtime 18:43:20, 4 min before the
   log's final write; screenshot spacing is 28.5 s: cam01 87 s, cam02 116 s, cam03 ~145 s).
   Levels 19/20: all 173 of 173 imported, sidewalk_b done at 46 s (level 19) / by the cam03 shot (level 20, max frame 2 ms).
   Level 21 (tint only): sidewalk_b done at 49 s.
2. Lazy cooking: log shows textures cooked in first-use order interleaved with the cams (e.g. paving_block at 120-137 s). Level 22
   and 21 have 209-210 textures to cook (tint variants add 36 over level 19's 173), so the queue is ~20 % longer; level 22's
   order put sidewalk last. Level 22 cam03 frame stats (131 fps, low1 7 fps, max 166 ms) show the same streaming stall that
   level 19/21 cam01-03 show. Level 21 cam03 was simply luckier on timing.
3. Transient: level 22 cam04 (29 s later) shows the same sidewalk as level 19/20, light grey, no lime (res/22/o3e_cam04.jpg).
4. The "darker grey" walk is the placeholder colour, not different geometry or material.
5. IMPORT text: the cooker's "importing" placeholder texture; the lime text-bearing texture is NOT in the level zip
   (no lime pixels in any of the 217 level PNGs, scanned), so it is an engine-side asset. (Placeholder identity is DEDUCED
   from the log text "started importing" / "imported in" plus the lettering "IMPORT..."; not verified inside BeamNG files.)

## Ruled out (LOCAL-MEASURED, level 20 vs 22 tile meshes, all 25 tiles, sidewalk/kerb/concrete/paving/asphalt classes)
- Geometry at cam03 corners: tile t_1_1 / t_0_1 window x 20-160, y 195-240: sidewalk tri counts 715 / 2051 identical in
  19, 20, 22 with identical UV ranges ([-28,26] x [-38,37]) and identical z. Only difference in the window: 2 sidewalk + 8
  curb tris at x~79, y~215 (mitre/return area), a few mm; no duplicates added (coplanar dup keys: 151 in 22 vs 163 in 20).
- No material mix-up: same material set on those faces; sidewalk and concrete definitions and all road textures
  are byte-identical (md5) between 19 and 22; no mapTo collisions; no undefined materials.
- Ramp-merge changes net: sidewalk tris 99189 (19) -> 100292 (22), concrete 8067 -> 8335; none within the cam03 view.
- No double ownership/z-fighting evidence at the corner; no UVs outside the usual range.
I did not need to render with web_view.py (not run). build_report.json ramp-merge counts not needed once the log explained it.

## Proposed fix (harness/test, not compiler; not applied)
- Test harness: before each screenshot wait for TextureCooker idle (no "started importing" without matching "imported in" for
  N s, or fixed warm-up of 150 s / pre-visit every bookmark once), and re-shoot any frame while frame max_ms > 50 ms.
  Discard cam01-03 shots of a run if the log has un-imported textures at shot time.
- Optional compiler-side mitigation (speculative, untested): cook cost grows with tint variants (36 extra brick textures,
  ~5 s each when cold); keep --brick-tint-bounds textures at lower resolution or ship pre-cooked .dds only if the
  owner wants shorter warm-up.
- Re-verify: re-run level 22 with the warm-up; expect cam03 identical to level 20 (apart from the 2+8 tris at x~79).
No build code changed; ramp_merge default unchanged.
