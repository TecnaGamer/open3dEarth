# GROUND-11 final
## Result
- Corners conflict: root cause = nearest-kerb-segment tie (fillet leg on another way's kerb, heights 0.114/0.064) made the field height non-functional (50 mm wall/walk mismatch). One fix (TIE_M = 3 mm, max height, corners only).
  Corners-on level 26 passes the exact gate, build, check --obstruction, check --zip, determinism. Ramp-only level 25 (main deliverable, ramp returned walls use the walk material) passes all the same checks.
- Identity: level 25 vs 24 geometry identical, 171 ramp-return materials differ (amended label, SCORES.md AMENDMENT 4); Rotterdam demo35, Fells combo identical; Fells release only manifest.json.
- Bars (research/places/ground11/SCORES.md): corners CB2, CB5 pass; CB1 not confirmed (weak measure 84.8 %); CB3 miss (40 of 270 sharp, accepted); CB4 8 of 230 fillets under the 0.5 m building clearance (5 touching);
  RB1 17.3 % / RB2 9.6 % misses unchanged; RB7 2 sites dropped (cap 80 recovers them, no regression); RB8 corners-on misses (+2.25 % total, worst tile 5.93 %), ramp-only passes (+0.85 %, 3.22 %).
- RB1/RB2 cause: the ramp plane is exact; it is capped by the deficit-mode walk offset field o, which is irregular on the ramp (0 to 0.15 m within 1.5 m); real geometry, not slivers. Fix needs a walk-contract change (owner decision).
- Game-test dark seams of level 24: no holes at vertex level (checkpoint 1); they were dark kerb_stone wall faces, now walk material in level 25. NEW OBSERVATION: the viewer render of ramp 07 shows thin sky-blue slivers along crease/tip lines
  (possible sub-mm cracks where wall heights under 1 mm are dropped and tip-snapped, GROUND-5 rule). NOT verified; check in game (they would show black); if present the fix is in KerbField.walls (tip handling) and needs the gate re-run.
## Deviations / notes
- Region files ground11r.json (ramp-only) and ground11.json (corners) are copies of ground10r/ground10 (names only). Corners remap needed 2 more vanished trees dropped (derived/ground11c_2026-12-11/pre).
- ramp-only ids dir derived/ground11_2026-12-11 was briefly overwritten by a failed corners remap and regenerated (remap re-run, same result).
- A fresh in-process score run needs an empty output dir (cached compile skips the hooks).
## Artefacts
Code: compiler/real/kerb_osm.py (TIE_M), compiler/real/scene_osm.py (_kerb_emit), compiler/adapters/beamng/build.py, compiler/tests/test_ground9.py, compiler/real/regions/fellspoint_place3_ground11{,r}.json (uncommitted).
Builds: out/ground11/build/o3e_fellspoint_25.zip (ramp-only), out/ground11c/build/o3e_fellspoint_26.zip (corners-on); renders out/ground11/render (3 corner sites, top-down + 4 angles), out/ground11/render/ramps (4 ramps);
viewers out/ground11{,c}/viewer. Scripts/data: build/tmp/ground11/. Cameras and drive-over list: ~/bnge-tests/open3d-handoff/ramp_cameras_L25.txt (12 sites, 3 drive-overs; start z approximate).
