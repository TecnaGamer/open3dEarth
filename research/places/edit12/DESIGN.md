# EDIT-12 design: roofs (procedural, one mechanism)

Labels: PUBLISHED / LOCAL-MEASURED (LM) / DEDUCED / ESTIMATE. Written before code (AGENTS.md invariant-first).

## 0. Finding that changes the task
The brief says buildings are LoD1 flat extrusions. DEDUCED+LM: that is the default, but a roof mechanism already exists:
M3-B `compiler/real/buildings_detail.py` (param `building_detail: "osm_roof_shape"`, read by `scene_no.py` compose, inherited by the
generic `OsmSceneBuilder`). LM: on a synthetic toy region with `roof:shape` = gabled/hipped/pyramidal/skillion on four boxes and that
param, the generic profile emitted `lod: LoD2-like OSM roof:shape template`, 85-109 triangles each, ridge = height tag, eave = ridge - rise,
compile 1.2 s (before this task). It already carries the exact-ownership-gate machinery (block noding, per-vertex admissibility, closed
shell check, per-block demotion to flat, reports). Writing a second roof generator would create two owners of building tops, so
**EDIT-12 extends M3-B; it does not add a parallel generator.** What M3-B lacks (and EDIT-12 adds): orientation, pitch, an
ops-only mode, lidar-top as ridge, an op, an editor preview, measurements.

## 1. Invariants
I1 One roof mechanism: tags -> `osm_eave_ridge` / `osm_roof_model` -> block mesher. An ops edit is NOT a second channel: it writes the same OSM-style
tags the generator already reads (as `height_mm` already writes `height`), so a human edit and the generator are the same procedure (owner item 15/16).
I2 Opt-in: param `roof_shapes` absent => the code path is not entered => every output byte equals a clean `git archive HEAD` copy (except code digest in manifest/release hash).
I3 Total height is preserved: ridge = building height (tag/lidar/ops); the roof rise is carved out of it (eave = ridge - rise); so height edits, step lattice, ground clearance mean what they meant.
I4 Fail closed: anything the template cannot do (shape unsupported, footprint area/oriented-box < 0.80, rise < 0.3 m, block fails the shell check) gives the LoD1 flat top, counted by reason in `report.building_detail`. Never a broken shell.
I5 Determinism: no randomness, sorted iteration, integer-mm outputs (inherited).
I6 Collision: derived from the feature mesh like every class (o3col reads `triangles`); a roofed building collides as its roofed shell, which lies INSIDE the LoD1 envelope (eave <= ridge = old top), so collision never grows. A LoD1-envelope collision option would be an adapter decision and is not implemented.
I7 Materials: walls vs roof by face normal in the painter (n_y > 0.5 = roof). Gable ends are walls. Pitch is capped at 60 deg (n_y = 0.5) so every roof face is a roof face; the op schema refuses larger pitch.

## 2. Algorithm comparison (oriented box vs straight skeleton)
| | oriented box (M3-B) | straight skeleton |
|---|---|---|
| dependency | shapely/numpy (installed) | CGAL/skgeom NOT installed (`pip list`: only shapely 2.2, numpy 2.5, trimesh 5.2); no downloads allowed; own implementation = weeks of robustness work |
| rectangle footprint | exact | identical (skeleton of a rectangle IS the hip roof) |
| L/T/U footprints | not attempted (area/box < 0.80 -> flat) | correct |
| gate admissibility | already solved (block mesher) | would need the same machinery again |
Decision: oriented box, because the two agree on the near-rectangular footprints the box accepts, and Fells is dominated by rowhouse rectangles
(measured in SCORES.md: share of buildings with area/box >= 0.80). Non-rectangular buildings keep a flat roof: honest, counted, reversible.
The straight skeleton stays a future option behind the same tag interface (I1).

## 3. Roof parameters (tags = the one interface)
| edit field | tag written | meaning |
|---|---|---|
| roof.shape: flat, shed, gable, hip, pyramidal | roof:shape = flat, skillion, gabled, hipped, pyramidal | mansard/gambrel/round are NOT editable (M3-B maps mansard to hipped; kept for OSM tags, not offered) |
| roof.height_mm | roof:height (m) | rise, ridge above eave |
| roof.pitch_deg (5..60) | roof:angle (deg) | rise = run * tan(pitch); run = half width (gable/hip/pyramidal) or width (skillion). Exclusive with height_mm. Default (neither): 30 deg (M3-B ESTIMATE) |
| roof.orientation_deg (0..359) | roof:direction (deg) | gable/hip: ridge azimuth (compass, region grid north; 0 = N-S ridge). skillion: DOWNSLOPE azimuth. pyramidal: ignored. Absent: ridge along the long side of the minimum rotated box (OSM "along") |
OSM `roof:orientation=along|across` is also read (across = ridge perpendicular to the long side). In OSM, `roof:direction` for gabled means the slope direction (ridge perpendicular); the editor's `orientation_deg` is the ridge azimuth, so the writer converts roof:direction = (ridge az - 90) mod 360 for gable/hip (the reader adds 90 back) and writes the downslope azimuth unchanged for shed. A hipped roof's ridge always runs along the long side of its (rotated) box: the direction only turns the box (a near-square box becomes a pyramid).
Default shape with no tag: none -> LoD1 flat (this is the I2 rule). Mode `roof_shapes: "tags"` honours tags of every building; `"ops"` honours only buildings whose roof was set by an op (marker tag `o3e:roof_edit`, never exported). `building_detail: "osm_roof_shape"` keeps its old meaning (all tags).

## 4. Heights
If plan rule is `lidar_roof*` (generic profile only) the lidar p70 is the ridge (it already contains the roof), not the eave; otherwise M3-B rules unchanged (`height` tag = ridge, `building:levels` = eave, else LoD1 top = eave). Eave >= ground max + min_roof_above_ground (inherited lift).

## 5. Op (o3e.ops/2): `building.set` with `set.roof`
`set.roof = {shape (required), pitch_deg | height_mm (exclusive, optional), orientation_deg (optional)}`. Schema version 2 (a file is written as 2 when any op uses it; a v1 file with `roof` is OPS_UNKNOWN_FIELD at parse). `roof` is ONE conflict field ("roof"): two ops setting it on one building = OPS_CONFLICT; it composes with height/levels/roof_colour/material.set. Replaces nothing. The region must enable `roof_shapes`, else OPS_NOT_ENABLED (like tree ops). A roof that cannot be realised (flat fallback) is not an error: the feature carries `roof_fallback` = reason and the editor shows it.
Height interplay: height_mm/levels edits set the ridge (I3); roof only carves the rise.

## 6. Editor
Preview = server route `/api/roof-preview` calling the SAME Python (`osm_eave_ridge`, `osm_roof_model`, mesher on a one-building block) vs a JS port. Evidence rule: a port is a second implementation of I1 (the thing I1 forbids); a route is exact by construction and the fidelity measured vs the compile is only the neighbour/gate adjustments (SCORES.md, 20+ Fells buildings). Compile route already shows the real result.

## 7. Failure cases
partial write / crash: ops file unchanged (existing atomic writer). Reused ids: key binding unchanged (building keys never rebind). Stale: fp tolerance unchanged. Missing building: OPS_ORPHAN. Two roof ops: OPS_CONFLICT. Flag off: OPS_NOT_ENABLED. Block shell fails: whole block demoted to flat per existing ladder, counted. Multi-part/holes footprint: area/box test + shell check decide, else flat.

## 8. Acceptance criteria
A1 flag-off compile of toy and Fells window byte-identical to `git archive HEAD` copy (features.arrow, visual.glb, collision.o3col; manifest/release hash differ only by code digest).
A2 every roofed building shell: every undirected edge used by exactly 2 triangles with opposite direction (watertight), no triangle with n_z < -0.01 on roof, ridge z = base + height within 1 mm, eave z = ridge - rise within 1 mm.
A3 mutant checks: deliberately broken meshes (dropped triangle, flipped triangle, shifted roof vertex) are detected by the checker.
A4 ops: schema/bind/merge/conflict/v1-parse tests; compile of toy with roof ops shows the template attributes.
A5 Fells: counts over all buildings of roofed / flat-by-reason; preview-vs-compile fidelity on >= 20 buildings; compile time overhead measured.
