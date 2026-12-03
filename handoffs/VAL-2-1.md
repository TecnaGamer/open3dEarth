# VAL-2 hand-off 1 (checkpoint) | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed, nothing staged

## Done (reading + design, no code yet)
Read: compiler/validate/* (all), DESIGN_VAL1.md, docs/VALIDATION_BASELINE.md, handoffs/VAL-1-3.md, M2-b-4.md,
DECISIONS.md (N, O), compiler/real/continuity.py (read-only, the M2-b measure), region configs, raw file formats,
delivered manifest/features/provenance of out/m2b/after_*.

## Facts established (LOCAL-MEASURED unless marked)
- Delivered features carry external_keys [source_id, key] (BGT lokaal_id, OSM way/relation id, NVDB ids), so source
  matching is per feature, not only per class.
- manifest.inputs lists name + sha256 of every raw input (no paths); region config maps names to raw paths.
- Raw BGT contains superseded records (eind_registratie != null): compiler reports dropped_ended (e.g. wegdeel 1492 of 2665).
- Bergen roads have no source polygons (NVDB centrelines + ESTIMATE widths): road IoU is not defined; use centreline
  coverage + spurious-area metrics instead. Bergen water = OSM coastline-derived sea + OSM natural=water.
- NVDB bru has NO pier count/positions field ("Antall spenn" absent; "Lengste spenn" on 12/17). So Bergen pier counts are
  derived lower bounds (INFERRED), not observed (M2-b-4 text says "count OBSERVED": to report).
- manifest.scene.report: Rotterdam landing_points_mm / elevated_end_points_mm (RD mm); Bergen deck_ends (UTM mm, end
  point + dz range + status). These give the landing population independently of compiler/real/continuity.py.
- pyproj 3.8 + RDNAPTRANS2018 grid at /home/tecnagamer/open3dearth-data/cache/proj-data (compiler geodesy reads it).

## Design (to implement)
1. coverage.ground_holes v2 (decision O): FAIL area = hole area with NO owned non-vertical surface at any level;
   covered part split into at-grade (surface within passage_clearance of rim ground) vs elevated-only
   (new subcheck ground_under_elevated, provisional).
2. wall_closure check: boundary samples of up-facing non-prism surfaces; outward/inward probes; required vertical
   interval [stop, z_top] (stop = neighbour below or an underside/ceiling); covered by vertical triangles within
   wall_eps; unclosed length per feature; region edge = declared open.
3. source_fidelity check + sources.py independent reader (+ own CRS pipeline); raw digests bound to manifest.inputs and
   added to the cache key.
4. landing_crosscheck check: steps from collision at manifest landing stations vs M2-b claims (37 mm / Bergen).
5. ground.py: pier tops vs declared pier_top_gap_mm; pier_evidence subcheck (provenance assertions vs source fields).

## Running
Background compile into out/val2/{bergen,rotterdam}/build (first attempt used a wrong subcommand name
'compile-real'; correct is 'compile-region').

## Continuation
Implement items 1-5 in compiler/validate/, tests in compiler/tests/test_validate.py, run both regions, append
"After VAL-2" to docs/VALIDATION_BASELINE.md, final handoff VAL-2-2+.

## Checkpoint 2 (~50 tool calls)
- Fresh compiles done (scratchpad wrapper runc.py inserts the repo on sys.path because -I drops cwd):
  Bergen c2cadbe87cef... 54.4 s / 1.38 GB; Rotterdam 318bcf368e3b... 189.5 s / 2.49 GB (same digests as M2-b after_*).
- artifacts.py: Scene.ext / Scene.assertions + meta frame_record, scene_report, config, inputs.
- coverage@2 (decision O) implemented: ground_holes FAIL area = ring area with no owned surface at any level;
  new subcheck ground_under_elevated. Rotterdam 8194 m2 ring = 1214 no-surface + 2898 at-grade + 4082 elevated-only.
- closure.py (wall_closure@1) implemented and registered; classes joined/solid/high/low_side/overhang(enclosed)/void.
  Failed attempts: (a) neighbour z read at the 5 cm probe -> slope x 5 cm read as steps (2.9 km false step edges in
  Bergen); fixed: neighbour plane evaluated AT the edge point. (b) 'void' counted low-side edges (water below terrain)
  -> 3.2 km false voids; fixed with low_side + enclosed (top continues over Pi) rule.
- Remaining: tests for coverage@2/closure, sources.py + fidelity.py, landing.py, pier checks, runs, docs, handoff.

## Checkpoint 3 (~78 tool calls)
- sources.py (independent reader + CRS via EPSG-registered PROJ op), fidelity.py (source_fidelity@1), landing.py
  (landing_crosscheck@1), ground.py v2 (pier_tops declared-gap comparison, pier_evidence) implemented, registered.
- Sea assembly failed attempt: clipped coastline endpoints did not node with the box outline (1 face); fixed by noding
  full coastlines with the outline and keeping faces inside the box.
- Early results (LOCAL-MEASURED, to be rerun in the final full runs): Rotterdam landing steps vertex-exact max 107 mm
  within 0.25 m of a landing station (claim 37 mm; M2-b sampled at 1 m); 3 Rotterdam pand (2860/2272/435 m2) absent
  (building_no_admissible_top) although M2-b-4 says only 168 m2 of one was trimmed; Bergen 3 OSM buildings absent
  without a per-id reason; Bergen NVDB road 3027353-3-3 (139 m) uncovered.
- Remaining: tests, full runs + profile, docs section, final handoff VAL-2-2.
