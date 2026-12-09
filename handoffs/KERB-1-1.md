# KERB-1 checkpoint 1 (2026-12-08, opus)

## Done
- Read AGENTS.md, DESIGN_PLACE2, scene_osm, scene_no (partition, drape, compose), scene.ground_z/set_shore,
  meshing (drape_faces, walls), ownership_exact rule (pairs of DIFFERENT owners only; F x F overlap with |dz| <= T or
  sign change = DOUBLE_OWNERSHIP), instances.Ground (kerb walls class "kerb" already excluded by KERB-2 near_kerb),
  KERB-2 / M3-K history (lesson: kerbs as a LOCAL edit of the one ground; never a 0 < step <= T along a shared edge).
- Scope addition from coordinator: lidar measurement of curb position/height and carriageway width.
- New: compiler/real/places/kerb_measure.py (offline tool; class-2 returns, cross profiles every 5 m, +-6 m pooling,
  step fit with a +-0.3 m transition band; per-way medians).
- Box LAS (classes 1-2, PDAL) at <data>/build/tmp/kerb1/box12.las; measurement runs meas_v1.json, meas_v2.json there.
- Private evaluation script (scratchpad eval_meas.py) against city Edge of Pavement (no licence, year-2000 source
  date; evaluation only).

## Evidence so far (LOCAL-MEASURED, v2)
- 117 car ways, 64 measured (7.3 of 9.4 km); 1884 stations, left 1008, right 1102, both 783 accepted.
- Curb step h p10/50/90 = 0.059 / 0.125 / 0.192 m (first version without transition band: 0.06 median, smeared).
- Width per station vs EoP (both sides, EoP < 20 m, 507 stations): median +0.20 m, MAD 0.30, 65 % within 0.5 m.
- Per way (44 ways, EoP < 20 m): measured - EoP median |d| 0.41 m; class/lanes ladder median |d| 1.46 m (median -1.46).
- OSM centreline vs EoP mid: MAD 0.58 m -> use per-side offsets, not a symmetric width.
- Intensity: asphalt ~6-9k, sidewalks ~15-25k in sample profiles, but walk/road ratio p50 1.38 with p10 0.82: not a
  reliable separator alone. Class-1 returns include many ground-level points on streets (not used yet).

## Next
1. Design note compiler/real/DESIGN_KERB1.md. 2. kerb_obs input kind (sources.py pinned kind, crs_evidence),
terms registry product. 3. scene_osm width rung lidar_kerb (asymmetric offsets). 4. Raised walk + kerb walls +
crossing ramps (module compiler/real/kerb_osm.py). 5. Region fellspoint_place3_kerb1.json, compile, gate, VAL before/
after, BeamNG build + check --obstruction (route fellspoint_fells1.json). 6. Rotterdam/Bergen/place3 identity.

## Checkpoint 2 (same file, about 60 tool calls)
- Written: compiler/real/DESIGN_KERB1.md (design note), compiler/real/kerb_osm.py (KerbField, ramps, walls),
  scene_osm.py (lidar width rung 0, kerb hooks, _kerb_ramp, _kerb_emit, _bank_wall_mesh, _add for terrain raise),
  scene_no.py identity hooks (_level0_ready, rest_ground_z, _bank_wall_mesh), sources.py (kerb_obs kind, pinned),
  crs_evidence.py (kerb_obs in ELEVATION_INPUTS), compiler/tests/test_kerb1.py (12 OK; on a HEAD archive 9 fail,
  the 3 gate fixtures pass on both = premise check).
- Pending: measurement run into <data>/derived/fellspoint_2026-12-08/kerb1 (waiting on the shared heavy lock);
  then scratchpad mkregion.py writes compiler/real/regions/fellspoint_place3_kerb1.json and a separate terms record
  us.usgs.3dep-kerb@1 (attribution.json entry still to add); compile; gate; VAL; BeamNG; identity
  (<data>/build/tmp/kerb1/ident.sh fellspoint_place3 rotterdam_slice1_int3 bergen_slice1_int3).
