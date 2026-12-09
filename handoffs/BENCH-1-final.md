# BENCH-1 final: the Pendry hotel building as a tier-1 generator benchmark, 2026-12-09

Role: measurer/designer, CPU only. Model: Claude Opus. Nothing committed; generator and shared docs not edited.
`<data>` = the data root. Labels as in AGENTS.md. Checkpoints: BENCH-1-1.md, BENCH-1-2.md.
Report: `research/places/bench1/BENCH1.md` (spec, evidence, metrics M1-M12, scores, tier ladder, ranking).

## Done
- Identified (LOCAL-MEASURED): OSM relation 11506239 (outer + courtyard ring, no height tags) = release feature
  f-o3e-default-0000000043 = the large pier building of LIDAR-1/FELLS-6. Two masses: head house (walls 18.8-22 m,
  monitor 24 m above base) and pier wing (8.1 m walls, pitched dormered roofs, terraces, glazed atrium).
- Spec per side from 8 Mapillary images (ids and view directions in the report), lidar 0.5 m grid and sections, OSM,
  and the MD iMAP ortho. South end and courtyard facades: NOT EVALUABLE (no photos). East side DEDUCED from symmetry.
- Scored the current output (`<data>/out/pier1/beamng` and `<data>/out/fells8`; facade layout of this building is the
  same in both except z0): footprint IoU 0.911 (pass); wall tops -6.8 m head, +5.3 m wing (length-weighted 4.28 m);
  roof MAE 3.78 m (shell 0.47 m refused by G6); roof forms 1/4; window rows 4 vs 3; openings 3.7-6.2x too many;
  bay pitch 1.8 m vs 5.2-6 m; features 3/13; materials 1/3 parts; deck next to the building pier1 within
  0.02-0.23 m, fells8 0.57-1.95 m low.
- Tier ladder (user addendum) 0-5 and capabilities ranked across tiers: 1 lidar massing reaching facades (size-relative
  gate, per-section wall grid); 2 bay rhythm/opening module by class and wall size plus composition; 3 unequal storey
  profiles; 4 roof-owned elements (parapets, pediments, dormers, chimneys, monitors); 5 building parts; 6 curtain
  walls and glazed roofs; 7 large openings/arcades; 8 relief orders; 9 curved walls and roof primitives; 10 structural.

## Evidence on disk (`<data>/bench1/`, 14 MB; photo crops are CC BY-SA, keep out of the repo)
- scripts/: b1_photos, b1_crop, b1_lidar, b1_sides, b1_layout, b1_render, b1_pkg, py.sh (nice 19, 2 threads, -I -B).
- work/: photos_near.json, lidar_measure.json, lidar_grid.npz, sides.json, layout_beamng.json, layout_fells8.json,
  pkg_pier1.json, pkg_fells8.json, rel_footprint.wkt.
- img/: photo crops, ortho crop, lidar height map, render_pier1/ and render_fells8/ (flat-colour software renders,
  NOT the game), pair_north.png, render_pier1_mosaic.png.

## Caveats
- One reader by eye; FINAL 8.2 needs a second reader of another family before the bars become gates.
- Storey proportions, arch span and wing bay count are ESTIMATE from single views and the ortho (+-1.5 m, +-2 bays).
- Courtyard glass roof is a reading of the ortho plus mixed lidar returns (HYPOTHESIS strength).
- Tier shares across cities not measured; the ranking is DEDUCED/ESTIMATE except the LIDAR-1 counts it cites.
- fells8 renders were made but only the pier1 set was looked at (the layouts are the same).
- `python3 tools/check_public_text.py` clean on BENCH1.md and the three handoff files.

## Continue
Rerun on a new package: `<data>/bench1/scripts/py.sh <data>/bench1/scripts/b1_layout.py <out>/facade_layouts.json`,
`b1_pkg.py <out> <tag>`, `b1_render.py <out> <dest>` (render and pkg under the heavy lock); b1_lidar/b1_sides only if
the release changes (they read the PIER-1 release).
