# GEN-1 checkpoint 3 (2026-12-09)

- First builds: Rotterdam demo35 without the flag byte-identical (`<data>/build/tmp/gen1/ident_rot.txt` empty);
  Fells `<data>/out/gen1` (o3e_fellspoint_7) build/check/zipcheck exit 0; 1,168 of 1,168 domestic layouts identical
  to PIER-1; 7 civic + 4 commercial buildings changed (`eval_fells.json`).
- Benchmark building (prior only, no new facts): observed floors 2 now taken (profile 7.19 + 5.76 m); openings per
  read side / hand read N 6.19 -> 1.31, W head 3.47 -> 0.67, W wing 4.24 -> 0.96; pitch 1.7-1.8 -> 3.8-4.3 m (ref
  5.2-5.75); rows 4 -> 2 (ref 3, 3, 2).
- Rotterdam with the flag exposed a defect: footprint read in take(), which sees no roofs under --ortho, so large
  buildings were classed domestic. Fixed (footprint from the release mass in __init__), new test fails on the
  pre-fix code (`failfirst_prefix.txt`), 14 tests OK. Rebuilds running: `run_gen1.sh build check zipcheck rot_scale
  rot_ident` -> `run_all2.txt`; pre-fix Fells layouts kept as `facade_layouts_prefix.json` for comparison.
- Held-out hand reads (Fells, by eye, one reader): market hall (way 206041502) 1 row, arches about 5-6 m apart on
  the long side (about 9-11 openings per long side, ESTIMATE); way 337507932 street front about 35 m, two facades
  in one footprint, 3 rows, about 30 openings, pitch about 2.8 m (left) and 3.6 m (right).
Remaining: Rotterdam held-out numbers, renders (b1_render running on the pre-fix build), looking, final handoff.
