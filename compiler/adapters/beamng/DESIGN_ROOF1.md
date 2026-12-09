# ROOF-1 design note: roof-owned elements (parapets, chimneys, dormers, plant boxes, pediments)

Status: written before the code and before any result (ROOF-1, 2026-12-09). Opt-in `--roof-elements [OBS]`.
Labels as in AGENTS.md. Pointer: DESIGN.md 15.6 ("dormers and chimneys need roof geometry, which the generator does
not own") and research/places/bench1/BENCH1.md rank 4 ("roof-owned elements").

## 1. Problem
- Nothing in the level stands on a roof. LIDAR-1 measured roof objects (`roof_detail`: 1,106 chimney-sized, 765
  dormer-sized, 162 larger objects in Fells Point) but recorded no position, so nothing can be built from it.
- Facades (facade.py) own walls up to the wall top, cornices and eaves. Nobody owns geometry that stands ON the roof.
  BENCH-1: parapets, pediments, dormers, chimneys and monitors are missing on the benchmark building.

## 2. Root invariants
- R1 ONE owner: `roof_elements.py` decides and draws every roof element. build.py has one hook (`RoofElements`),
  behind `--roof-elements`. facade.py, facade_tex.py, lidar_shapes.assess, ownership_exact.py, validate/policy.py
  are not touched; roof_elements only READS the facade layout records (scale class, year, wall material, wall
  planes) and lidar_shapes helpers (Cloud, Building, released_buildings).
- R2 An element sits on the roof that is DRAWN. The reference surface S of a building is the drawn roof: the
  lidar shell when the building is corrected (`--building-shapes`), else the released mesh, both read through
  `lidar_shapes.released_buildings(rel)` on the same (shaped) release the build draws. The observation file records
  a sha256 of each building's drawn mesh; the build refuses the file when any digest differs (stale shapes, another
  release). Element bases go 0.15 m below the lowest S under their footprint, so no element floats.
- R3 Evidence order: OBSERVED (lidar bumps / parapet band, measured against S) > INFERRED prior (era, class, use).
  A building that the lidar can observe gets ONLY observed elements (absence is observed too). Priors are used only
  for buildings the observation file marks unobservable (too few points, no coverage) or when no file is given.
  Pediments are prior-only (civic class); the lidar parapet measurement does not resolve a pediment.
- R4 Elements stay inside their own building: every element footprint lies inside the building footprint shrunk by
  0.02 m and outside every other building footprint. So an element can reach the lane only if the building does.
- R5 Visual only. Collision is unchanged (byte-identical collision soup), so wheel lines, ground, spawn and cameras
  are unchanged; elements are added to the build's `added_visual` set, so the package obstruction check covers them
  (one obstruction rule, build.py).
- R6 Default output byte-identical: without the flag no code path changes (measured on Rotterdam demo35 and Fells).
- R7 Deterministic: no random draws at all; iteration in sorted feature-id order; positions from geometry only.

## 3. Mechanism
### 3.1 Producer (offline, `roof_elements.py measure`; build only loads its result)
Inputs: release, points file in the release frame (`lidar_shapes` frame npz), optional shapes file + sha256 (the same
pair the build uses), building-point rule (class 6, or declared classes + last-or-only return + 2 m above ground: the
LIDAR-1 rule, `Cloud.select_building`), subset (all / even / odd point index, for held-out scoring).
Per building (sorted):
- points: building points in the footprint, not in another footprint. r = z - S(xy).
- Objects: points with r >= 0.5 m (rise_min) more than 0.6 m inside the outline, clustered on a 0.75 m grid
  (8-neighbour); >= 4 points. Per cluster: local roof offset o = median r of non-object points in a ring 1-3 m around
  it; refused when |o| > 0.5 m (drawn roof not the lidar roof there: R2) or when < 50 % of its points are single
  returns (trees, wires; only when return numbers exist). Rise = p95(r) - o. Plan = minimum rotated rectangle of the
  points padded by half the point spacing (0.5 / sqrt(density)) per side. Local slope = slope of S at the centre.
- Kind (ESTIMATE thresholds): area <= 3 m2 and longest side <= 2.5 m -> chimney (rise 0.5-5 m); slope >= 15 deg
  and area <= 12 m2 -> dormer (rise <= 3.5 m); slope < 15 deg and area <= 60 m2 -> plant box (rise <= 4.5 m);
  anything else -> not built (massing; lidar_shapes owns massing), counted.
- Parapet per exterior outline edge (>= 2 m long, >= 50 % of 0.5 m stations farther than 0.3 m from another
  footprint, S flat within 5 deg in the band): band points 0-0.75 m inside the edge with r - o_e in 0.3-2.0 m,
  where o_e = median r of points 0.75-3 m inside (|o_e| <= 0.3 m, else refused). Built when >= 60 % of 1 m stations
  have a rising point within 1 m; height = median rise.
- Observable: point density >= 2 / m2 and >= 70 % of the 1 m interior cells hold a point. Otherwise the record says
  `observable: false` and the build uses priors.
- File `o3e-roof-observations@1`: kind, version, frame, release, shapes {file, sha256} or null, subset, params,
  selection, buildings {fid: {roof_sha256, observable, density, objects [{kind, c [x, y], axis [ux, uy], size
  [a, b], rise, z_top, offset, points, single}], refused [...], parapets [{a [x, y], b [x, y], rise,
  coverage}]}}.
### 3.2 Builder (`RoofElements`, the one hook in build.py)
- Loads the file (fail closed: kind, frame, release, shapes sha, roof digests). Classes: the facade layout's
  `scale.class` and observed year when facades ran, else `facade.scale_class` on the release attributes.
- Observed elements: boxes with a flat top (chimney: brick with a 0.06 m stone cap ring omitted; plant box: metal
  grey), dormers (box with a front face downslope and a shallow pitched cap), parapets (0.25 m thick strip on the
  edge, outer face 0.02 m inside the outline, coping colour by wall material).
- Priors (INFERRED; only R3 cases):
  - chimney: domestic, year < 1940 or unknown, footprint <= 400 m2: one stack 0.6 x 1.0 m, 1.2 m above S, on the
    longest shared (party) edge 0.4 m inside, at its middle; no shared edge: at the polygon's pole of inaccessibility.
  - plant box: commercial class or non-residential use, flat roof >= 400 m2: 1 per 600 m2 (max 4), 3 x 2 x 1.5 m,
    spaced along the long axis, >= 3 m inside the outline.
  - dormer: domestic, year < 1900, a drawn plane >= 25 deg with eave >= 4 m: one per 4.5 m, 1.3 m wide, 1.6 m high.
  - parapet: civic or commercial, flat drawn roof: exterior edges, 0.9 m.
  - pediment (all buildings, prior only): civic class, flat at the front edge, front >= 15 m. Front = the merged
    collinear facade walls carrying a door, longest; width = front / 3, rise = tan 15 deg x width / 2, depth 0.5 m.
- Materials: 5 flat-colour materials (`o3e_v_roof_{brick,stone,metal,slate,render}`), so at most 5 extra geometries
  (draw calls) per tile.
- Lane rule: elements are added to `added_visual` (build.py's own check), and the builder drops nothing silently:
  an element outside R4 is refused and counted in the report.

## 4. Failure cases
- Drawn roof differs from the lidar roof (LoD1 kept buildings, G6-refused shells): bumps are measured relative to the
  local lidar roof (ring offset); elements refused where |offset| > 0.5 m; the whole roof that rises above S is a
  large cluster -> "massing, not built".
- Trees over roofs, wires, birds: single-return share, min points, rise caps; trees in leaf-off clouds mostly give
  multiple returns. Residual risk stated in the report.
- Neighbour walls taller than this roof: their points lie in the other footprint and are excluded; the 0.6 m outline
  band excludes wall-top returns from objects.
- Party walls: no parapet on shared edges (the neighbour roof meets it); a rowhouse chimney prior sits on them.
- Roof overlap with collision / obstruction: R4 + R5; the package obstruction check runs on elements.
- Wheel clearance: collision unchanged (R5), measured by comparing collision triangle counts and the wheel lines.
- Mesh budget: about 10 triangles per box, 12-16 per dormer, 8 per parapet edge; bar <= 60 triangles per building
  and <= 5 extra geometries per tile.
- Stale observation file (other shapes, other release): refused (R2). Missing file with the flag: priors only, said
  in the report.
- Determinism: R7; the test builds twice and compares bytes.
- Cross-platform: pure numpy/shapely; outputs rounded to 1 mm before writing.

## 5. Acceptance (bars fixed before scoring; not lowered)
- A1 Default identity: Rotterdam demo35 flag set and the Fells flag set without `--roof-elements`: diff -rq empty.
- A2 Held-out placement (Fells; Rotterdam AHN if the crop covers the buildings): elements placed from even-index
  points vs bumps detected (same rule) on odd-index points, matched within 1.0 m (chimney) / 2.0 m (plant box,
  dormer): precision >= 0.75 and recall >= 0.65 for chimneys + plant boxes on observable buildings. This measures
  stability of the mechanism against held-out returns, not truth from an independent source (stated).
- A3 Prior skill (descriptive, no bar): prior chimneys / plant boxes vs all-point bumps on observable buildings.
- A4 Mesh cost: triangles and extra geometries per 1,000 buildings; bar above.
- A5 `check --obstruction` passes on the Fells build with the flag; collision triangle count equal to the build
  without the flag.
- A6 Visual: renders of rowhouse roofs and the benchmark building, looked at, described honestly.
- Fail-first tests on synthetic fixtures: HEAD has no module (import fails); deliberately invalid inputs (stale
  digest, element outside footprint, tree-like cluster) are refused.

## 6. Changes after the first look (recorded; no bar changed)
- Debug run on 41 Fells buildings (before any scoring): a cluster whose points pass r >= 0.5 m against the drawn
  roof can sit on a locally higher roof (ring offset 0.3-0.5 m) and rise only 0.2 m above it. Such clusters are now
  refused ("below rise_min above the local roof"): a bump is >= 0.5 m above the LOCAL lidar roof, as section 3.1
  and A2 define it.
- First Fells build (before any visual check or scoring of the build): 87 observed chimneys and 48 plant boxes
  were refused "no height above the drawn roof": the top was S(centre) + offset + rise, which on a slope can be
  below the drawn roof at the box's upslope corners. The top is now the observed p95 top minus the local offset
  (the observed absolute top, moved with the drawn roof). Pediments: 6 of 6 were refused by R4 because the merged
  front line lay on a projecting pavilion face; the pediment is now set back in 0.1 m steps (up to 3 m) to the
  first face whose centre third is roof, and the inward side is taken from the footprint, not from a probe point.
