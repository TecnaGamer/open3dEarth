# GROUND-4 final (2026-12-10): P2 walk height, opt-in `kerb_raise_mode`, level o3e_fellspoint_20

Implementation agent (Claude Sonnet 5.5). CPU only, no GPU, nothing committed. `<data>` = data root. Labels as AGENTS.md. Same-flight caveat
(lidar reference and DEM share one flight) applies to every lidar number. DESIGN.md sections 1-4 sha256 re-verified unchanged:
f778cfda7bb7c1384364b067bfbdc669dc721483058b2ca3afc67f5058469fff. Checkpoints GROUND-4-1, GROUND-4-2.

## M1 (before any code): cause CONFIRMED (LOCAL-MEASURED)
ACC-1 scorecard ground arrays (`<data>/build/tmp/ground4/dump_ground.py`, `m1.sh`), walk = footway/kerb class cells of the kerb-on build, odd-index
lidar class-2 1 m cells, n 14,181: kerb-off release (place3 fb6b5cc0) walk median -0.007 m, share |e|>0.10 m 0.023; kerb-on release (pier1 342b8ba8)
median +0.0998 m, share 0.50. Kerb-on minus kerb-off = +0.110 m. Double raise confirmed (carriageway unchanged ~0.003 m).

## Mechanism
`compiler/real/kerb_osm.py` `KerbField.offset`: param `kerb_raise_mode` "add" (default = HEAD) | "deficit" | "station"; deficit: z_R = max(ground_z, z_ref + h*w),
z_ref = ground_z at the nearest POINT of the nearest kerb line (design said segment midpoint; the point makes o = h exactly at a kerb vertex, the design's own
K2 claim; a midpoint breaks it on sloping streets). rest_z, ramp_z, wall tops read the one function. Plumbing: it is a COMPILER region param (KerbField lives in
the compiler, a release input), not an adapter CLI flag: new regions `compiler/real/regions/fellspoint_place3_ground4.json` (deficit), `..._ground4s.json`
(station escalation; per-station h from kerb_obs rows via `kerb_osm.load_stations`, scene_osm.py one added line). Release pins: pavilion and roof observation documents
are pinned to the release name, so they were re-measured on the new release with the unchanged tools (`<data>/derived/ground4_2026-12-10/`).

## Bars (A2.*; ACC-1 method; new release 4aafe033...)
| bar | result | verdict |
|---|---|---|
| A2.1 walk median within +-0.03 m, share \|e\|>0.10 <=10 % | deficit +0.0244 m, 8.8 % (add: +0.0998, 50 %) | MET |
| A2.2 kerb step \|e\| <=0.04 m | 0.0312 (add 0.0322) | MET |
| A2.3 carriageway unchanged; K2 vertex rules; no wall pair 0<h<=50 mm | carriageway median 0.0033 (add 0.0034); exact gate OK (compile status OK), kerb walls end >=51 mm check in code, check --obstruction pass | MET (carriageway "byte-identical" not shown: only the class median vs add; same ground_z field by construction) |
| A2.4 no tile worse than +-0.06 m | worst 5 tiles (100 m): +0.074, +0.064, +0.057, +0.056, +0.053 | MISSED (2 tiles) |
| A2.5 z_R >= ground_z | by construction (`max(0, .)`), unit test; walk now lower than add by 0.057 m median | MET (code/test) |
Escalation once (station mode, same method): median +0.0227, share 9.8 %, worst tile +0.0612 (bar 0.06 still MISSED by 1 mm; worst 5: +0.061,+0.057,+0.056,+0.055,+0.054); kerb step 0.0083 is in-sample (station h = lidar h), not evidence. No second tuning.
Not tested: odd/even held-out split of A2.2; the profile (lidar level - ground_z) vs distance. HYPOTHESIS: residual +0.02..0.07 m is the 150 mm default h on 55 of 119 ways (measured median 125 mm) plus the DEM kerb smear in z_ref.

## Level o3e_fellspoint_20 (deficit; GEN-4 + COMBO-1 flag set; script `<data>/build/tmp/ground4/run_ground4.sh compile|pav|roof|build|det|check|zipcheck`)
Release `<data>/out/ground4/compile/releases/4aafe03304bdb8349b04a9eb4ff72ae70eed790ae268f67a881abd69ecd88a63`. Output `<data>/out/ground4/build/`.
Triangles 2,240,745 visual (COMBO-1 2,239,874), collision 438,928 (439,062). build 247.9 s. `check --obstruction` exit 0 pass (0 gaps, 0 steps); `check --zip` ok, level identity ok.
Zip 173,013,486 B sha256 ff4b06bfaea157d5a330b279625121a1e378ee20b4c7326d5252c06b4b9be645. Determinism rebuild (`out/ground4/det`): `diff -rq` empty, same zip sha.
Renders (software, web_view.py): `<data>/build/tmp/ground4/render/` 00 Thames St, 01 Broadway, 02 corner ramp, 03 plaza edge (levels viewed: 00, 01, 02; 03 not opened). None near the owner area. Walk-height difference not judged visually.

## Default OFF identity
Fells: working-tree compile of fellspoint_place3_pier1 and HEAD-archive compile: all non-manifest files identical to each other and to the stored 342b8ba8 release (manifest.json differs only, as expected: `<data>/out/ground4_ident/`). Full COMBO-1 flag build from the stored release with new code: `diff -rq out/combo1` EMPTY. Rotterdam demo35 flag set: `diff -rq` vs gen4_ident/rot_base EMPTY.
Tests: compiler/tests/test_ground4.py 11 OK; fail-first on a HEAD archive: 2 FAIL + 1 ERROR of 8 (`<data>/build/tmp/ground4/failfirst.txt`, before the station tests); test_kerb1 14 OK. Full suite not run.

## Files (uncommitted)
New: compiler/tests/test_ground4.py, compiler/real/regions/fellspoint_place3_ground4.json, ..._ground4s.json, handoffs/GROUND-4-{1,2,final}.md. Modified: compiler/real/kerb_osm.py, compiler/real/scene_osm.py (one hook, `_kerb_stations`).
Failures/caveats: A2.4 missed; kerb-off M1 baseline uses place3 (no pier fix) release; scorecard cannot decode the credible-tree policy so bars were measured on a plain build of the same release (ground identical); level is private (FELLS-6 facts).
