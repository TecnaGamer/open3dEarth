# TEX-1 final: shared CC0 material library, evidence-ordered material and tint per building (opt-in `--material-library`), 2026-12-09

Role: designer+implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU; nothing copied to ~/bnge-tests.
`<data>` = the data root. Labels as in AGENTS.md. Design note (written before the code, two changes after the first
look recorded in it): compiler/adapters/beamng/DESIGN_TEX1.md; pointer DESIGN.md 24. Checkpoint TEX-1-1. G6,
ownership_exact.py and validate/policy.py untouched; compiler/terms/registry.json untouched (lines needed: section 7).
Private local build (FELLS-6 PRIVATE photo facts in the level); nothing private in the repository. The owner reference
views were not used (the GEN-1 BENCH-1 compare image and photos were the comparison; nothing used as texture).

## 1. Audit: what the Fells build draws, gaps ranked by visual impact at street level (ROOF-1 build report, LOCAL-MEASURED; ranking ESTIMATE)
1. Brick walls: ONE CC0 relief (Bricks051, modern machine brick) recoloured to 23 palette colours; no variation inside a
   colour, so adjacent houses with the same entry are identical; painted brick has the same rough brick relief. HIGH
   (most of every street view). Addressed.
2. Stone trim (sills, lintels, plinths, cornices, stoops; the benchmark's cream limestone): flat atlas colours. MEDIUM.
   Addressed (grain and joints; geometry still flat bands: no columns or mouldings, that is a geometry gap).
3. Pitched roofs: generated steep roofs all one dark clay-type tile; pre-war Fells pitched roofs are slate (prior).
   LOW-MEDIUM (few generated steep roofs). Addressed for pre-1940 buildings (66).
4. Window frame colours: already per family/observed (white/cream rowhouse sashes, dark for the benchmark); no gap found.
5. Metal railings: atlas `rail_bars` is LIGHT grey, real balconettes are black iron; but 0 balconies are drawn in this
   build, so no visible effect now. Not done (atlas cell change, flag-gated, when balconies are drawn).
6. Flat roofs: every up-facing roof is the dark `roof_flat` asphalt proxy (Asphalt010); real Fells roofs are often
   light coated membranes. Barely visible from the street, large from above. Not done (no suitable CC0 membrane chosen).
7. Belgian block / cobbles: NOT a gap of this owner: road.py already draws granite setts where OSM says sett/cobblestone
   (about 14,900 m2) and brick walks (ROAD-1/2, FELLS-5). A CC0 sett set could later replace the procedural one.
8. Wet/worn variation on walls: none beyond the CC0 maps' own weathering (old brick now carries it). Not done.

## 2. Sets added (part 2; PUBLISHED licence, LOCAL-MEASURED hashes)
`<data>/raw/materials_new_2026-12-09/` (89 MB on disk; downloaded 161 MB of 2K-JPG zips, estimate before fetching
161 MB, cap 1.5 GB). Own manifest `manifest.json` in the DEMO-3 format plus `licence_check`, one empty directory per
download (zips deleted after extraction; zip sha256 and bytes recorded). Source: ambientCG official download
(`https://ambientcg.com/get?file=<id>_2K-JPG.zip`, found through the documented API v2 full_json), retrieved
2026-12-10T02:29Z UTC. Licence page https://docs.ambientcg.com/license/ (CC0 1.0 Universal); each asset's own page
(`https://ambientcg.com/a/<id>`) states "All assets are released under the Creative Commons CC0 license" (checked on
all seven pages). Poly Haven not needed (no set fetched).
| name | asset | used for | repeat (m, ESTIMATE) |
|---|---|---|---|
| brick_old_red | Bricks097 | pre-1940 brick (2 of 3 by id hash) | 1.08 (16 courses x 67.7 mm) |
| brick_red_clean | Bricks005 | pre-1940 (1 of 3), post-1940 brick; painted brick relief | 1.16 |
| brick_mixed | Bricks042 | modern-family brick | 0.81 |
| brick_painted | PaintedBricks003 | fetched, NOT used (flat colour map; see 4) | 0.81 |
| stone_ashlar | Bricks008 | stone trim cells, recoloured | 1.8 (hand count) |
| roof_slate | RoofingTiles003 | pre-1940 generated steep roofs | 2.3 (hand count) |
| render_plaster | PaintedPlaster017 | render walls | 2.0 |
The library is passed as its own root (`--material-library`), so the default materials root and manifest are unchanged.

## 3. Mechanism (part 3; DESIGN_TEX1.md)
- ONE owner `compiler/adapters/beamng/matlib.py`; facade.py gets `matlib=None` and, with it, uses the library's `Out`
  subclass, told the building (`begin(fid, layout, info)`) before its walls are built; it renames materials as
  triangles are written and rescales wall/roof UVs to the set repeat. run.py/build.py flag `--material-library ROOT`
  (needs `--facades`). Missing or tampered set: build refused.
- Rule per building and wall palette entry (the entry facade.py already chose from its own evidence chain):
  observed wall colour (the observations file) > ortho/lidar colour class (NOT AVAILABLE for walls) > era prior
  (observed construction year, else family) + per-building value step from sha256("o3e-tex1:" + id). Tint = palette
  colour moved by (kL sL, kb sb) in CIELAB, k in {-1, 0, 1}; (sL, sb) MEASURED at build time from the observed wall
  colours vs their palette entries (Fells: 2.98 / 4.32 from 24 readings); default 4 / 3 ESTIMATE below 20 readings.
  Unpainted brick: CC0 photo scaled per channel to the target mean (keeps per-brick variation); painted brick: the
  clean brick's light and shade ^ 0.6 under one paint colour; render/stone: luminance ratio (x AO where present).
- Fells result: 103 library materials; walls by evidence OBSERVED 24, PRIOR 1,163 (per building and palette entry);
  by set brick_old_red 447, brick_red_clean 634 (incl. painted), brick_mixed 69, render_plaster 37; slate on 66 roofs.

## 4. Tests and identity (LOCAL-MEASURED)
- compiler/tests/test_tex1.py: 12 OK (`<data>/build/tmp/tex1/tests_tex1.txt`): geometry and layouts unchanged with the
  library, walls renamed, evidence order (observed beats prior), every tint inside the measured range, deterministic
  and order-free, era rule, stone cells get non-collapsed UVs, package maps exist; invalid fixtures refused (tampered
  set, missing set, flag without --facades).
- Fail-first on a HEAD archive: ImportError (`failfirst_head.txt`).
- Related modules OK: test_demo10, demo12, gen1, roof1, fells4, demo29 (`tests_related.txt`, run before the two
  matlib-only changes; the default path does not enter matlib, DEDUCED). Full suite not run.
- A1 Rotterdam demo35 flag set without the flag, HEAD tree vs working-tree snapshot: `diff -rq` EMPTY (`ident_rot.txt`).
- A2 Fells, same flags with vs without the library: visual triangles equal on all 25 tiles (2,197,337), collision
  triangles equal per tile (read through dae.read_dae, `a2_collision.txt`), layout records equal (`a2.json`; its
  text-level collision flag is a comparator artefact, superseded by the direct check).
- `tools/check_public_text.py`: exit 0 on every repo file I wrote or edited.

## 5. Level (part 4, LOCAL-MEASURED) `<data>/out/tex1/`
`o3e_fellspoint_12.zip` sha256 292f94ecd1742c1ae5574f2a18b3879a775e263837fe90e5781ddd0beda0ea6b (166 MB; ROOF-1 151 MB).
PIER-1 release 342b8ba8..., PIER-1 shapes 7196a55b..., FELLS-6 facts, GEN-1 section 7 flags (incl. --facade-scale) +
ROOF-1 `--roof-elements` + `--material-library`. 25 tiles, 2,197,337 visual / 438,320 collision tris, 136 materials.
`check --obstruction`: exit 0, pass; route obstruction 0 hits of 6,488 candidates; 3 wheel lines 0 gaps 0 steps;
`check --zip` ok. Facade textures 46 MB (33 MB in ROOF-1). Base build without the library: `<data>/out/tex1_base`.

## 6. Looked at (bar A4 written in DESIGN_TEX1.md 4 before rendering; textured SOFTWARE renders, point-sampled,
no normal maps, NOT the game: `<data>/build/tmp/tex1/pair_*.png`, before on top)
- Better: unpainted brick reads as old hand-made brick with per-brick colour variation instead of one uniform machine
  brick (rowhouse views); neighbouring same-colour houses now differ in structure or value; stone plinths read as
  dark stone blocks and sills/lintels/cornice bands carry stone grain; colours stay within their entries (no
  implausible houses). (a), (b), (c), (d) met by eye (one reader).
- Worse / mixed: the benchmark front (observed year 1920, hash gave brick_red_clean) is darker and its coursing lower in
  contrast than before; vs the BENCH-1 photo the red-brown is closer, the banded brick and limestone columns are still
  absent (geometry). First painted-brick version (CC0 PaintedBricks003, flat colour map) read as smooth stucco in this
  render: replaced by the clean brick relief under paint (now reads as painted brick, quieter than before).
- Not seen: slate roofs (no generated steep roof in the chosen views), tiling at long range, normal maps, the game.

## 7. Registry lines needed (for SRC-1; not edited here)
No ambientCG record exists in compiler/terms/registry.json (the DEMO-3 sets are recorded only in their manifest). Proposed:
`{"terms_id": "ambientcg.materials", "version": 1, "licence_id": "CC0-1.0", "synthetic": false, "licence_url":
"https://creativecommons.org/publicdomain/zero/1.0/", "attribution_required": false, "sources": ["ambientcg"],
"source_prefixes": [], "evidence": [{"ref": "research/demo-3-assets.md (DEMO-3 sets, ambientCG CC0)", "label":
"PUBLISHED"}, {"ref": "handoffs/TEX-1-final.md section 2 (per-asset page CC0 statement, licence page, 2026-12-10)",
"label": "PUBLISHED"}]}`. The build report already lists per set asset id, licence and source page
(`texture_sets_used`, `facades.material_library.sets`).

## 8. Still wrong / next
1. Not seen in game; the renderer has no normal maps or mips. In-game check: brick relief, painted brick, slate, tiling.
2. Benchmark: needs geometry (columns, banding, portal arch), not more textures; its brick set is a hash pick.
3. Railings (dark iron cell) when balconies are drawn; flat-roof membrane set; CC0 sett set for road.py; wall
   weathering/wet variation; ortho colour class for roofs (walls cannot use it).
4. Set choice weights and the 1940 split are ESTIMATE; tint range from 24 PRIVATE readings (local build only).

## 9. Commands (repository root; D=<data>; script `$D/build/tmp/tex1/run_tex1.sh`, heavy steps under
`flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads, `python -I -B`)
```
$D/envs/py/bin/python -I -B $D/build/tmp/tex1/extract_sets.py $D/raw/materials_new_2026-12-09 <utc>  # after the 7 zips in _dl/<id>/
$D/build/tmp/tex1/run_tex1.sh snap failfirst                 # HEAD vs working-tree snapshots; fail-first on HEAD
$D/build/tmp/tex1/run_tex1.sh build check zipcheck           # Fells o3e_fellspoint_12 with the library -> $D/out/tex1
$D/build/tmp/tex1/run_tex1.sh base ident_rot                 # Fells without the library; Rotterdam identity (diff -rq)
$D/envs/py/bin/python -I -B $D/build/tmp/tex1/compare_a2.py $D/out/tex1_base $D/out/tex1
$D/envs/py/bin/python -I -B $D/build/tmp/tex1/render_tex.py $D/out/tex1 $D/build/tmp/tex1/render_tex1 $D/build/tmp/tex1/views.json
$D/envs/py/bin/python -I -B $D/build/tmp/tex1/pairs.py $D/build/tmp/tex1
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_tex1.py
```
Outputs `$D/out/tex1_ident/` and `$D/out/tex1_base/` are deletable.

## 10. Files (uncommitted)
New: compiler/adapters/beamng/matlib.py, DESIGN_TEX1.md; compiler/tests/test_tex1.py; handoffs/TEX-1-1.md, this file.
Modified: compiler/adapters/beamng/facade.py (opt-in hook), build.py, run.py (flag), DESIGN.md (section 24 pointer).
