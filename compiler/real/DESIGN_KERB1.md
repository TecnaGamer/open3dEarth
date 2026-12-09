# KERB-1: raised walks, curbs and curb ramps for the generic (OSM + DEM + lidar) profile; lidar curb measurement

Status: design note written before the compile code (invariant-first). Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED,
ESTIMATE, INFERRED (release kind). Builds on DESIGN_PLACE2.md and the KERB-2 lesson (DESIGN_M3T3.md section KERB-2):
kerbs are a LOCAL edit of the ONE default ground, never a second terrain model.

## 1. Problem and goal
The 1 m DEM smooths curbs away, so released streets are flush with their walks. Goal: a real curb in visible AND
collision geometry for the generic profile, with crossing ramps, junction corners, water and buildings consistent;
carriageway widths and curb heights measured from the lidar where the measurement is confident. Opt-in by region
(param `kerbs_osm`, optional input `kerb_obs`); every existing release stays byte-identical (non-manifest products).

## 2. Lidar measurement (offline, compiler/real/places/kerb_measure.py -> kerb_obs.json)
Class-2 returns only (the compiler never reads the cloud). Cross profiles of every OSM car way every 5 m, pooling
+-6 m along the way and +-14 m across; along-way grade removed by a line fit within 1.5 m of the centreline. Per side a
candidate edge e is scanned (1.5..12 m, 5 cm); lines are fitted to [e-0.3-1.5, e-0.3) and (e+0.3, e+0.3+1.2]; the step h
is the difference of the two lines at e (the curb is smeared over about +-0.3 m in the returns); the best e maximises
the error drop against one line. Accepted only with >= 10 returns per window, sigma <= 5 cm, h/se >= 8, |slopes| <= 0.12
and 5 cm <= h <= 35 cm. A way is "measured" with >= 3 accepted stations per side; per-side offsets and h are medians,
their MAD is the uncertainty. Detection is a RULE on observed returns: release kind stays INFERRED (as lidar roofs);
width_evidence = LIDAR_KERB and the uncertainty travels as attributes.
Private evaluation only (Baltimore Edge of Pavement: no licence, source date 2000; never an input).

## 3. Root invariants
- K1 (one ground): every draped level-0 vertex z is ONE pure function of (x, y) per side of a curb:
  carriageway C (road_car pieces): z_C = ground_z (unchanged); rest R (walk/cycle/steps pieces, terrain tiles, ramp
  margins): z_R = ground_z + o(x, y); ramp faces: z_ramp = ground_z + o_ramp(x, y). Shared vertices of different owners
  on the same side get identical heights because the function is pure and evaluated on the same lattice point.
- K2 (gate representation, exact gate unchanged): between DIFFERENT owners, two flat surfaces meeting along an edge
  must have dz = 0 exactly or dz > T = 50 mm everywhere along it (0 < dz <= T overlaps by micrometres in the gate's
  projection -> DOUBLE_OWNERSHIP). Therefore o >= kerb_min (60 mm) on every raised C|R edge vertex, o = 0 EXACTLY on
  every flush C|ramp vertex (lattice-key rule, not a distance test), and every taper between 0 and h lies INSIDE ONE
  owner (the ramp feature: ramp face + margin + returned faces).
- K3 (one offset function): o(x, y) = h(x, y) * w(d), d = distance to the kerb line set K (C|R edges after the
  partition), w = 1 for d <= B, linear to 0 at B + L. h = curb height of the road owning the nearest K segment (lidar
  per-way median where measured, else kerb_default). o_ramp = 0 on C-boundary vertices, else o * min(1, depth / run),
  depth = distance to K.
- K4 (walls): a kerb wall (class kerb, collision physical) on every C|R edge whose R side is raised, from z_C to the R
  side's height at both end vertices (same functions -> watertight, no taper below kerb_min), facing the carriageway;
  none within kerb_wall_clear (100 mm > T) of a building outline (would coincide with a same-facing facade).
  Returned faces of a ramp (ramp|margin edges, same owner) go to the ramp's own kerb feature.
- K5 (precedence): ramp candidates (role kerb_ramp) rank between road_car (2) and road_walk (4); buildings and car
  roads cut them; a ramp whose rectangle meets water, the box edge, or another ramp rectangle is not built (counted).

## 4. Owners, readers, writers
- Writers: kerb_measure.py (document); scene_osm.build_roads (width rung 0 = lidar per-side offsets when the way is
  measured, asymmetric single-sided buffers + round caps of the smaller half width); compiler/real/kerb_osm.py (ramp
  candidates and outlines before the partition; K, o, walls after it; drape functions).
- Hooks (identity when kerbs are off): scene_no.compose calls self._level0_ready() after set_shore (no-op);
  scene_no._terrain_tiles drapes with self.rest_ground_z (= ground_z); scene_no._water builds bank walls with
  self._bank_wall_mesh (= current call). scene_osm overrides them only when `kerbs_osm` is set.
- Readers of heights: buildings (base = min DEM on ring: walls reach below the raised walk; roof rule unchanged),
  bank walls (top follows the side: C shore -> ground_z, R shore -> z_R), instances (shipped meshes + kerb walls via
  Ground.kerb_tree), centrelines (z_C), BeamNG adapter (released meshes; road.py draws its visual kerb on steps
  3-30 cm), validators (shipped meshes).
- Input kind kerb_obs: pinned (PINNED_KINDS), CRS-verified (ELEVATION_INPUTS), derived_from = the laz declaration;
  terms record us.usgs.3dep@4 lists its sha256 (OSM axes recorded in the document, not as a terms input).

## 5. Crossings and kerb tags
Crossing points X = OSM footway=crossing ways and highway=crossing nodes on car ways, intersected with the carriageway
outline (car road candidates minus buildings). OSM kerb=raised on the crossing way within 3 m of X -> no ramp;
kerb=lowered / flush / no -> ramp (OSM_TAG; lowered is modelled flush, its 1-3 cm lip is below the representable T);
no tag -> ramp (INFERRED: US crossings have curb ramps; ESTIMATE). Ramp: width ramp_width (2.0 m ESTIMATE), run
ramp_run (1.8 m = 0.15 m at 1:12, ESTIMATE), margin ramp_margin (0.4 m > 2T) on three sides.

## 6. Failure cases
Partial / crash: the compiler writes products only after the gates (unchanged pipeline). Re-run: deterministic (sorted
keys, STRtree nearest with fixed geometry order, no randomness). Missing kerb_obs: rung falls through to the existing
ladder (counted); kerbs still built with kerb_default. Unmeasured / implausible measurement (width outside 2.5..25 m):
next rung, counted. Measured h < kerb_min: raised to kerb_min (INFERRED floor, counted); > kerb_max: clamped, counted.
Two ramps overlapping: second dropped. Ramp face touching an R face outside its own feature: fail closed (error).
Kerb segment near a building: no wall (counted, open step visible only against the facade). Narrow island between two
carriageways: raised (both edges are kerbs) or cut through by a ramp (both edges flush). Shore: z_R >= ground_z, so the
shore rule (> T above water) still holds. Reused IDs: ramp keys from the crossing element id + index. Stale input: the
pin and the terms product sha256 refuse a regenerated document. Rotterdam / Bergen: scene.py / scene_no paths with
no-op hooks.

## 7. Acceptance (measured)
- Exact gate OK on the Fells Point kerb variant (gate and policy files untouched).
- Rotterdam, Bergen and Fells Point place3 (kerbs off): every non-manifest product byte-identical to HEAD builds.
- Kerb walls: no wall vertex pair with 0 < height <= 50 mm (test on the release); every raised C|R edge has o >= 60 mm.
- Lidar: report measured street metres, width error vs the private reference before/after (per way median |d|).
- VAL suite before / after on Fells Point (no check may get worse except declared kerb effects, each explained).
- BeamNG adapter builds the kerb release; `run.py check --obstruction` passes on routes/fellspoint_fells1.json.
- Fail-first tests: edge_scan on synthetic profiles (step found, no step -> None, ramp -> None); width rung; kerb
  wall heights; ramp flush vertices exactly 0; deliberately invalid fixture (a 30 mm taper between owners) is rejected
  by the exact gate.
