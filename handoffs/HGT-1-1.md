# HGT-1 checkpoint 1 (2026-12-10, Claude Opus, implementer)

## Done (read-only diagnosis so far; no tracked file changed)
- Read AGENTS.md, GEN-4-final (flags, run script `<data>/build/tmp/gen4/run_gen4.sh`), G6-1-final, directive item 6,
  lidar_shapes.py assess/produce/load_shapes/ShapedRelease, build.py flow, facade.py fact loader (OBS_FACTS,
  FACT_KEYS, fact_class, credits), attribution.py ATTR-4 facts path (reads facades.buildings[].observed).
- PIER-1 shapes `<data>/derived/pier1_2026-12-09/shapes/building_shapes.json`: 1179 buildings, 542 corrected,
  637 kept; G6-only refusals (LOCAL-MEASURED): 0043 (Pendry), 0136, 0254, 0597, 0689, 1969, 2101 (ids
  f-o3e-default-000000xxxx). 0129 and 0599 fail G3 + G6 (not G6-only).
- BENCH-1 per-edge wall tops for 0043 (`<data>/bench1/work/sides.json`, M3 method), above base:
  head 20.16 m (93.6 m of edges), wing 8.09 m (193.4 m), south end 7.81 m (41 m), courtyard 12.13 m (155.8 m);
  all edges length-weighted median 9.66 m. Released box 13.34 m.
- KEY FINDING (DEDUCED): one scalar height for the whole Pendry feature cannot fix the head without raising the
  wing by about 12 m; a 20.2 m box roughly doubles the all-edge wall-top error (4.28 m -> about 8.5 m, ESTIMATE).
- No `usgs` fact_sources mapping in compiler/terms/attribution.json (registry has terms_id us.usgs.3dep); I will not
  add one (reviewed terms file) -> open item.
- Lidar cloud: `<data>/derived/lidar1_2026-12-08/work/frame.npz` (only frame.npz on disk; frame check by Cloud.load).

## Plan
New module compiler/adapters/beamng/height_facts.py: producer (lidar per-edge wall-top reduction, homogeneity rule,
writes o3e-facade-observations@1 with `height` facts) + loader/validator + HeightedRelease wrapper (scalar
re-extrusion of released building tops, visual and collision) + one hook in build.py/run.py (`--height-facts`).

## Next
Diagnosis numbers for all 7 with the reduction; DESIGN_HGT1.md; hash bars; implement; tests; build; renders.
