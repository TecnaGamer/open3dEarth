# DEMO-4 checkpoint 1

## Done
- Code: compiler/adapters/beamng/appearance_rdam.py (standalone; imports only compiler.product_formats,
  compiler.coordinates, compiler.real.geodesy for the geoid number). Runs as a script, writes outside the repo only.
- Frame chain verified (LOCAL-MEASURED): b3dm node matrix -> y-up->z-up -> +RTC_CENTER gives plausible geodetic
  positions; without the y-up step heights are nonsense. Their heights are NAP stored as ellipsoidal heights.
- Full runs (scratch, not final): build/tmp/demo4/full1 (bbox crops), full2 (UV-island crops). ~65 s each.
- Correction derived: ENU (-0.005, +0.021, +43.634) m from 299 groups (median); geoid N at slice centre 43.609 m
  -> vertical agrees with -N to 2.5 cm. Horizontal is 2 cm (below the 0.10 m raster; CI excludes 0 so the
  pre-registered rule applies it; immaterial).
- full2 results: 344/348 BAG groups matched, 281 usable (281 features), 73 our features without a usable textured
  match (4 not in tiles, the rest unusable: FOOTPRINT_IOU 44, HORIZONTAL_RESIDUAL 29, ROOF_HEIGHT 14, TEXTURE 6).
  Usable: |shift| p50 0.018 m p95 0.074; roof dz p50 0.004 m, |dz| p95 0.22; IoU p50 0.977.
  Textures at cap 20 texels/m: 832 Mpx atlases, 180 MB JPEG (usable 563 Mpx, 124 MB glb).

## Remaining
- Tests compiler/tests/test_demo4.py (synthetic: b3dm round trip, frame chain, correction derivation, usable rule
  detects shifted/raised/partial fixtures, uv_rects, glb writer).
- Render comparison images (numpy+PIL z-buffer, no installs) into out/demo4/renders/.
- Bridges (2 municipal ids br05A040 Erasmusbrug, br18A058 Rijnhavenbrug; no BAG id): optional, spatial measure only.
- Final run into out/demo4, handoffs/DEMO-4-final.md.

## Continuation
nice -n 19 timeout 3000 flock /tmp/o3e-heavy.lock <py> -I -B compiler/adapters/beamng/appearance_rdam.py
(default --out /home/tecnagamer/open3dearth-data/out/demo4).
