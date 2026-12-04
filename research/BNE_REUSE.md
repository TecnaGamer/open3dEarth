# BNE reuse register (BACKLOG BNE-REF; 9-way classification from requirements/USER_DIRECTIVE_2026-12-03_implementation.md)

Classes: reuse directly | reuse with refinement | extract and adapt | algorithmic reference | performance/quality
baseline | regression reference | replace with better established method | new method | leave behind (engine-specific).

BNE checkout: /home/tecnagamer/Documents/BeamNG.Earth (read-only; nothing modified, built or run).
- Licence: LICENSE is MIT, "Copyright (c) 2026 TecnaGamer". Keep that notice and the permission text if any code is
  adapted.
- roadsys/Cargo.toml has no licence field. No per-file SPDX lines were found.
- Clarabel 0.11.1 (Apache-2.0, CREDITS.md:183) is used by earthfast profile_qp.rs. It carries its own notice if the
  crate is redistributed.

Evidence: a read-only survey by a sub-agent (TASK REF-1, Sonnet), file:line references below. Labels: PUBLISHED (the
BNE source as read) and DEDUCED (the classification).

## Subsystem: bridge deck / carried-road geometry (REF-1, 2026-12-03)
| BNE implementation | what it does | classification | evidence / note |
|---|---|---|---|
| roadsys/src/prof.rs | per-carriageway vertical profile, ground + structure together. Weighted LSQ with a z'' smoothing term on 5 m knots, banded LDL^T. Grade/comfort limits by penalty/active set (grade 5-10 % by class, A_MAX 0.3 m/s^2) | algorithmic reference | prof.rs:45-60, :309-325. No crossfall(s) ("flat across", deck.rs:909). REF-1's joint a/b/c fit covers the same role and adds crossfall and shape |
| earthfast/roadshape/profile_qp.rs | coupled profiles as a sparse QP with hard bounds (Clarabel). MAX_CURVATURE 0.0025 1/m | reuse with refinement (as a method) | profile_qp.rs:4-30. Hard grade/curvature bounds are the right next step for REF-1, but the venv has no QP solver and installs are not authorized |
| earthfast/roadshape/profile.rs | joint profile through the abutments, approach members, C0/C1 joins | algorithmic reference | profile.rs:78-96, :241, :1867. PyO3-bound |
| roadsys/src/endmatch.rs | deck-end lift/drop linear in s, harmonic joint blending | algorithmic reference | endmatch.rs:15-16. Superseded in REF-1 by shared rows (step 0 by construction) |
| roadsys/src/handover.rs, earthfast/roadshape/pins.rs | deck/ground hand-over on the terrain lattice; pushing the profile into the graded terrain | leave behind (engine-specific) | terrain-heightmap grading (handover.rs:29-41). Constants kept only as reference |
| earthfast/roadshape/decks.rs, roadsys/src/skew.rs | deck line from the road line, cubic Hermite end blend, skewed end lines (100 m span limit, 15 deg minimum crossing angle) | extract and adapt | skew.rs:19-24. Needed for REF-1 deck-end lines (skew is not prototyped) |
| roadsys/src/net.rs, earthfast/roadshape/lanes.rs | lane slots with width functions w_k(s), events and tapers; boundaries t_k(s) = anchor - cumsum(w) | reuse with refinement (algorithmic) | the same structure as OpenDRIVE lanes. REF-1 lanes are equal fractions (NVDB feltoversikt count) |
| roadsys/src/xsec.rs | cross-section strip template from OSM tags (LANE_MIN 2.5 / MAX 4.6 m) | reuse with refinement | xsec.rs:42-47. Tags, not a (t, z) function; no superelevation |
| roadsys/src/part.rs, earthfast/roadshape/surface.rs | strip meshing of a planar partition on canonical rows; shared row vertices | algorithmic reference | the same principle as the REF-1 shared station set. Tile clipping (tile.rs) is engine-specific |
| roadsys/src/deck.rs | deck, slab and parapets from surface faces | algorithmic reference | deck.rs:32-64 |
| earthfast/roadshape/sheet.rs, forks.rs | ramp + carriageway merged into one deck sheet; gore geometry | algorithmic reference | needed for the junction/ramp step (not prototyped) |
| earthfast/src/roadsmooth.rs | polyline corners replaced by tangent arcs (no clothoid) | replace with better established method | curvature-continuous smoothing / clothoid fit. REF-1 uses a C2 smoothing spline; NWB junction kinks remain |
| roadsys/src/geom.rs | deterministic 2D helpers (integer-mm predicates) | reuse directly (trivial) | geom.rs |
| tools/bridge_profiles.py, tools/roadsys_heights.py | deck heights of 24 named bridges vs published heights; determinism compare | regression reference / quality baseline | depends on BNE server modules |
| tools/build_de_decks.py | DOM/DGM sampling across bridge width (DE) | performance/quality baseline | acquisition only, no fit |
| superelevation / crossfall(s) / z(s,t) deck fit | not found in BNE | new method (REF-1 / PC-1) | REF-1 b(s), c(s) from PC-1 observations |

## Subsystem: buildings: roofs, parts, facades (M3-B, 2026-12-03)
(Re-added with Edit after the REF-1 overwrite; first appended ~21:33. Read-only survey by M3-B, Claude Opus.)
| BNE implementation | what it does | classification | evidence / note |
|---|---|---|---|
| tools/build_lod2_roofs.py, server/lod2roofs.py | national/state LoD2 models (DE CityGML, swissBUILDINGS3D, EE, Vienna) reduced offline to ONE record per building (roof shape code, height, roof height), joined to the map footprint; roof re-generated procedurally | replace with better established method | M3-B keeps the measured roof PLANES (3D BAG LoD2.2 RoofSurface faces) re-meshed on the scene footprint (compiler/real/buildings_detail.py). BNE's ~6 bytes/building record (PUBLISHED, its docstring) is a storage baseline for a future far-LOD record, not for the authority mesh |
| tools/lod2_classify.py | faces -> AdV roofType code (flat/skillion/gabled/hipped/...), thresholds FLAT_DEG 3, PLANE_DEG 4 | algorithmic reference | not needed while 3D BAG gives b3_dak_type plus the faces; useful later for sources with faces but no type |
| server/buildings.py plan/_roof/roof_rise | oriented box + pitch table (gabled 32, hipped 26 deg); roof:shape honoured; shape PREDICTED when untagged | algorithmic reference | M3-B uses the oriented-box template ONLY where OSM tags roof:shape (43/887 Bergen buildings, LOCAL-MEASURED). Untagged roofs are not predicted (no fabricated detail); prediction would be PROCEDURAL and is deferred |
| server/buildings.py FACADE/BAND_*/SKY_WALL | window sheets per floor band, bays per wall, era rules, lit windows at night | leave behind (engine assets) + algorithmic reference (grid rule) | M3-B carries the facade as MATERIAL-LEVEL PROCEDURAL attributes (storey height, bay spacing, emissive placeholder); no engine materials, no geometry. BeamNG stock assets are not ours to reuse |
| server/buildings.py SKIRT_M (3 m below lowest ground) | foundation skirt hiding terrain mismatch | leave behind | our base is the lowest ring ground of the single shared ground field (decision N embedding) |
Licence: MIT notice above applies; no BNE code copied by M3-B.

## Subsystem: terrain (M3-T, 2026-12-03; re-added after the REF-1 overwrite, from M3-T's own reading of the BNE files)
| BNE implementation | what it does | classification | evidence / note |
|---|---|---|---|
| server/heightmap.py; docs/ARCHITECTURE.md "TerrainBlock probes" | near-field drivable ground = ONE engine TerrainBlock heightmap, 1024 x 1 m world-locked lattice (was 2 m), 16-bit quantised; physics only, own meshes drawn over it | leave behind (engine-specific) | heightmap.py module docstring; ARCHITECTURE.md:42, :69-80 (single block, power of two, flat). A terrain-first raster that roads are graded into (the directive says not to reproduce terrain-first / patch-on-patch grading). Nothing copied |
| server/farfield.py (ADAPT_*, NEAR_FINE_*); native/earthfast/src/lib.rs rtin_mesh / rtin_core (~:6600) | far tiles: right-triangulated irregular network (martini-style RTIN) per (2^k+1)^2 grid within ADAPT_EPS = 0.04 x vertex spacing; near level stays on the 2 m lattice; NEAR_FINE prototype samples 0.5 m and simplifies at 0.1 x spacing (physics stays 2 m) | algorithmic reference + performance/quality baseline | farfield.py:112-128 comments (PUBLISHED there: 75-85 % fewer triangles on flat tiles, 25-35 % in Yosemite, ~0.06 spacing error). Not reused: RTIN has no constrained edges (feature boundaries / ownership arrangement) and needs 2^k+1 tiles. M3-T keeps the idea (error-driven density) at authority level, collision included: plane-residual refinement noded into the level-0 arrangement (compiler/real/terrain_adaptive.py) |
| server/farfield.py SSE_* / Built.err_n (~:352-374, :968) | screen-space LOD from a per-tile geometric error along the normal | algorithmic reference (deferred, PLN-2) | relevant to the LOD note in compiler/real/DESIGN_M3T.md; not implemented |
| server/farfield.py `built.normals` (~:675, :959) | far tiles carry per-vertex normals (earthfast) | regression reference | M3-T adds visual-only crease normals to visual.glb (compiler/real/normals.py) |
Licence: BNE MIT (notice above); no BNE code copied; RTIN/martini is a public algorithm (martini ISC).

## REF-2 (2026-12-03, appended by TASK REF-2; no BNE code read again or copied in this task)
Use of the REF-1 rows above in the production refline integration (compiler/real/refline/integrate.py,
DESIGN_REF2.md). DEDUCED unless marked.
- Shared-row strip meshing: kept as the core mechanism (deck, approach, slab, fascias and abutment walls on ONE node
  grid). The new part BNE has no counterpart for (as recorded by REF-1): cutting an existing exact level-0 arrangement
  by the group's contact region with canonical corner points/heights and inserting the conformed corners into the
  strip boundary, because the exact gate has no area floor.
- Lane width functions: REF-2 stores lanes as a semantic lane table (type, side, width, basis OBSERVED/INFERRED);
  the geometry stays one cross-section. BNE's lane geometry was not needed.
- Vertical profile QP / deck-end Hermite rules: not used. The joint robust fit z(s, t) (REF-1) already makes the
  landing continuous; deck ends are section bounds on the same rows.
- Licence: unchanged (BNE MIT, notice above). Nothing copied.

## M3-T2 (2026-12-03, appended by TASK M3-T2; no BNE code read or copied in this task)
Terrain mesh: greedy error-bounded TIN (Garland-Heckbert insertion, public algorithm; the same family as
delatin/pydelatin (MIT); RTIN/martini (ISC) is the BNE-side reference recorded by M3-T above). Implemented
in numpy + GEOS Delaunay (compiler/real/terrain_tin.py, DESIGN_M3T2.md); no third-party TIN library installed
(installs remain gated; `triangle` is non-free for commercial use, CGAL GPL/LGPL review needed, scipy not in the
env). Difference from RTIN: arbitrary (Delaunay) triangles, no 2^k+1 tiles, bound checked exactly at every observed
pixel centre, all TIN edges noded into the feature arrangement so the delivered mesh IS the TIN. Licence: n/a.

## Subsystem: vegetation, street furniture, instancing, materials (M3-V, 2026-12-03; appended with Edit)
Read-only survey by a sub-agent (TASK M3-V-BNE, Sonnet, Explore). File:line refs are PUBLISHED (as read); the classes
are DEDUCED. No BNE code was copied. BeamNG stock assets (trees, poles) are referenced at runtime and never
redistributed (CREDITS.md:163), so they are not reusable.
| BNE file:line | mechanism | class | M3-V use |
|---|---|---|---|
| server/vegetation.py:10-14, 58 | trees = local maxima of the CHMv2 canopy model (1.2 m), >= 3 m (TREE_MIN_M) | algorithmic reference | compiler/real/assets/canopy.py: maxima on an OBSERVED CHM (AHN4 class 1 0.5 m; Hoydedata DOM-DTM 1 m), min 3 m, height-dependent window, crown flooding |
| vegetation.py:65, 979 | CROWN_SPACING 0.5 crown radii; deterministic hash tie-break | algorithmic reference | integer key = height * 2^23 + raster tie (deterministic) |
| vegetation.py:68-96 | species groups by climate/leaf-type share | reuse with refinement (deferred) | species_class stays `unknown` (no species source on disk); contract slot kept |
| vegetation.py:127-135 | road clearance, street trees in sidewalks | extract and adapt | trunk relocated off carriageways within min(crown r, 3 m), else dropped (reported) |
| vegetation.py:84-110 | far clumps on an 18 m grid | performance baseline (LOD) | LOD note in DESIGN_M3V.md, not implemented |
| server/furniture.py:29-52 | EU lamp spacing 25-60 m by road class; LAMP_CURB_M 0.5 | algorithmic reference | Bergen PROCEDURAL streetlights at 30 m, 1.0 m offset (labelled PROCEDURAL) |
| server/citylamps.py:11-26 | lamp catalogue 9.0 m; collision covers the post only | algorithmic reference | streetlight asset 9 m; collision = per-feature pole proxy only |
| mod trees.lua:37, 67; cdae.py:532-598 | tree colliders only within 200 m of a car; small separate collision meshes | regression reference (cost) | M3-V ships one 8-sided trunk proxy per tree in the authority (24 tris); foliage VISUAL-ONLY |
| server/surface.py:55-69 | ground material -> BeamNG groundmodel names | leave behind (engine-specific) | compiler/real/materials.py: engine-independent classes (physics, permeability, drainage, friction class); no coefficients |
| cdae.py:389-447; roadmesh.py:444 | per-mesh tangents, world-space tiling (11 m) | algorithmic reference | UV0 world-space planar convention recorded in materials.json (consumer computes); tangents MikkTSpace by consumer |

## Subsystem: building parts and roof steps (M3-B2, 2026-12-03; appended with Edit, read-only, no BNE code copied)
Read by M3-B2 (Claude Opus) in BNE server/buildings.py. Line refs are PUBLISHED (as read); classes are DEDUCED.
| BNE file:line | mechanism | 9-way class | M3-B2 use |
|---|---|---|---|
| server/buildings.py:4855-4885 (PARTS_COVER_MIN 0.5, PARTS_COVER_MIN_H 2.5, PARTS_GROUND_M 0.5) | an OSM building with `building:part`s is drawn as its parts. The outline is also drawn when the parts cover < 50 % of it (grid samples) | algorithmic reference | the coverage test is a useful guard for a future OSM-parts reader. Bergen has 0 `building:part` elements in the local extract (LOCAL-MEASURED), so nothing is built from it |
| server/buildings.py:5205-5335 (`_parts_drawn`, sky_body, heightless part fills to the building height within PART_FILL_TOL_M 1.0) | every part is its own independent prism; the outline prism can stand under the parts (overlapping volumes) | leave behind (renderer-only) | an exclusive-ownership authority cannot ship overlapping or back-to-back part solids. M3-B2 keeps ONE feature per pand. Parts are lineage (3D BAG face ids in `roof_part_ids`) and steps are one constructed ramp surface (compiler/real/DESIGN_M3B2.md) |
| server/buildings.py:4723 sky_body, :7264 SKY_PARTS_MIN_M 150 | far-view simplification: low buildings' parts collapsed to one body | performance/quality baseline (far LOD) | not used. A far-LOD product could collapse parts the same way. The authority mesh keeps them |
| server/buildings.py:1664 _walls (floor bands, bays, plinth on slopes) | facade quads with window sheets | leave behind (engine assets) + algorithmic reference (grid) | unchanged from M3-B: facade stays VISUAL-ONLY / MATERIAL-LEVEL attributes (`facade_content_class`) |
| SKIRT_M 3.0 (buildings.py:44) | foundation skirt below the lowest ground | leave behind | decision N embedding (base at the lowest ring ground) is kept |
No BNE mechanism closes a stepped roof inside one exclusive owner. BNE's renderer does not need that invariant.

## Subsystem: kerbs (M3-T3, 2026-12-03; appended with Edit, read-only, no BNE code copied)
Read by M3-T3 (Claude Opus). Line refs PUBLISHED (as read); classes DEDUCED.
| BNE file:line | mechanism | 9-way class | M3-T3 use |
|---|---|---|---|
| tools/widecorpus/checks.py:199-220 `curb_metrics` | delivered-mesh kerb census: steep faces (abs n_z < 0.45), exposed height above terrain, `kerb_high_faces` (> 0.22 m), `kerb_in_lane_lips` (low steep faces >= 0.75 m inside a lane), `kerb_overhang_faces` (steep and down-facing) | regression reference | M3-T3 kerbs are vertical faces between the carriageway and rest TINs (compiler/real/kerbs.py); the same three counts are measured on the release (handoffs/M3-T3-final.md) as a regression census. Our construction cannot produce in-lane lips (kerb edges are carriageway boundary edges only) |
| tools/widecorpus/compare.py:14-32 (UNITS / REVIEW_LIMIT for kerb_* metrics) | per-metric review limits for corpus comparisons | algorithmic reference | not adopted: our kerb limits are policy (validate.policy walk_step_max_m 0.25, construction kerb range 0.04-0.25 m) |
BNE kerb heights are procedural (renderer assets); M3-T3 kerb heights are OBSERVED from AHN4 where both sides are observed (else INFERRED default = LOCAL-MEASURED median 0.083 m).

## Subsystem: registry street furniture and trees (M3-V2, 2026-12-04; appended with Edit, read-only, no BNE code copied)
Read by M3-V2 (Claude Opus); no new BNE files read beyond the M3-V rows above (server/furniture.py, server/citylamps.py,
vegetation.py). Classes DEDUCED.
| BNE file:line | mechanism | 9-way class | M3-V2 use |
|---|---|---|---|
| server/furniture.py:29-52 (as M3-V) | procedural lamps / benches along roads by spacing rules | algorithmic reference (fallback only) | M3-V2 prefers OBSERVED registry objects (BGT paal lichtmast, OSM street_lamp / bench / traffic_sign / natural=tree). Spacing-rule lamps remain only in Bergen (no lamp register) and are suppressed within 25 m of any emitted instance |
| server/citylamps.py:11-26 (as M3-V) | collision on the post only | algorithmic reference | kept: PHYSICAL proxies only for trunks, poles, lamps, sign posts; benches are VISUAL-ONLY line features (no collision, no ownership claim) |
No BNE mechanism merges several observation sources into one identity; M3-V2 uses the identity ledger (one canonical source key per object, precedence BGT > OSM > AHN detection; supporting keys as attributes).

## Subsystem: bridge structures, clearance and the bridge regression hard list (BRG-1, 2026-12-04; appended with Edit)
Read by BRG-1 (Claude Opus): docs/BRIDGE_CLEARANCE.md, docs/BRIDGE_JUNCTION_VALIDATION.md, docs/TAIWAN_BRIDGE_LEVELS.md,
and the bridge entries in CHANGELOG.md. Read-only; no BNE code read or copied. References are PUBLISHED (as read).
The classes are DEDUCED. The corpus is in compiler/tests/fixtures_brg1/ (DESIGN_BRG1.md section 5).
| BNE item | mechanism / issue | 9-way class | BRG-1 use |
|---|---|---|---|
| docs/BRIDGE_CLEARANCE.md | 6 m + 0.15 m headroom below the lowest girder (fixed 1.2 m slab + 1 m girder); a 20 m corridor around a crossing; logs "clearance below target" instead of forcing | algorithmic reference + regression reference | our clearance is a declared crossing relation with a per-feature requirement (basis recorded). Keeping the target with a log is the right stance. The fixed slab/girder depth is not reused: the depth must come from evidence |
| docs/BRIDGE_JUNCTION_VALIDATION.md + server/tests/fixtures/bridge_fork_swiss.md | independently sloped short bridge parts at a fork overlap at different heights (spread 0.36 m); fixed by a shared triangulated surface for 3-8 short parts <= 60 m | regression reference; leave behind (the eligibility heuristics) | fixture ramp_merge_on_deck. Our target is a road-link/junction model on shared rows. Finding (LOCAL-MEASURED): compiler/validate geometry/continuity do not flag a cross-feature same-level overlap; ownership_exact must |
| docs/TAIWAN_BRIDGE_LEVELS.md (#866) | the highest mapped level was applied to a whole bridge range, which removed deck-over-deck clearance | regression reference | fixture stacked_levels_along_ramp (levels per s-section on ONE reference line; the invalid "promoted" variant is detected) |
| CHANGELOG 1.5.0 "Real bridge types" (FHWA NBI + Wikidata: truss, arch, suspension, cable-stayed, movable) | type-driven structure generation | algorithmic reference; the source idea to evaluate (Wikidata licence UNVERIFIED here) | DESIGN_BRG1 taxonomy and L3. Types only from a cited source, never predicted (R4) |
| CHANGELOG #65 (Port Mann drawn as the arch it replaced) | stale structure type | regression reference | contract conflicts[] and built_year provenance |
| CHANGELOG: tower leg in the lanes; stays/arches kept clear of lanes | member-envelope intrusion | regression reference | fixtures cable_stayed_pylon, tied_arch, through_truss (envelope_intrusion via validate.clearance.min_separation) |
| CHANGELOG #138/#142, #271 | short bridge filled into the DEM at deck height: the road under it dips or humps | regression reference | fixture dem_filled_underpass. LOCAL-MEASURED: our robust single-source fit fails (6.26 m), so class-level rejection is needed |
| CHANGELOG #324, #311/#345/#364, #370, #1024, #949 | road deck on the rails; rails across a road under a rail bridge; rail viaduct spikes | regression reference | fixtures road_over_rail_sparse_obs, rail_over_road |
| CHANGELOG PR #409 (river bridges hold real clearance; lift/bascule towers) | water clearance | regression reference | fixture bridge_over_water (navigational clearance NOT_CHECKED in validate: xfail) |
| CHANGELOG "Bridge approaches from lidar" (US), "Smoother exits on bridges", "Medians on bridges", "Sidewalks on bridges" | lidar approach heights; pointed ramp separation; median barrier vs separate decks; sidewalks carried across | algorithmic reference | approach_grade_break, varying_width_deck; medians/sidewalks are lanes of the carried road (REF-2 lane table, MARK-1) |
| CHANGELOG "falling through a bridge that loads late", "slow down before bridges still loading" | streaming / collision readiness | leave behind (engine/runtime) | not a compiler concern (consumer streaming) |
| CHANGELOG #739 "lines at bridge ends fan out to the full width" | marking/deck-width mismatch at deck ends | regression reference (MARK scope) | handed to MARK-1: markings come from the lane table on the same z(s, t) |
Licence: BNE MIT (notice above); nothing copied. BNE CHANGELOG issue numbers refer to GitHub issues not read here.

## MARK-1 road markings (appended 2026-12-04, TASK MARK-1; design compiler/real/DESIGN_MARK1.md)
| BNE file:line | mechanism | 9-way class | MARK-1 use |
|---|---|---|---|
| server/markings.py:15-101 `Style` / STYLES (NL = DE with 3/9 rural, NO = yellow centre + yellow left edge) | per-country colour, widths, dash (line, gap) by road class / urban-rural | algorithmic reference | compiler/real/markings/conventions.py keeps a registry with a basis label per value; NO values from the N302 2015 hearing draft (PUBLISHED-DRAFT), NL values SECONDARY (from BNE's own doc, which BNE labels secondary) or ESTIMATE; nothing taken as authoritative from BNE |
| server/markings.py:161-231 `lane_plan` | lines across a carriageway from OSM lane tags (offsets, role centre/lane/twltl, solid from change:lanes / bus lanes) | reuse with refinement (algorithmic) | lanes.from_osm + model.boundary_role: same roles, but from an explicit lane table (lane ids, directions, evidence) so NVDB codes and OSM tags share one path; change:lanes / twltl / overtaking not yet ported (MARK-2) |
| native/earthfast/src/groundpaint.rs:191-230 `dash_pieces`; server/lanesections.py + lanesections.rs `lane_runs` (phase = metres before start) | dashes cut along the polyline with a phase from the road start so dashes meet across tiles | algorithmic reference | generate.dash_intervals: integer-mm, phase anchored at s = 0 of the road key's reference line (not the OSM way start / tile), tested for tile invariance |
| server/markings.py:261-343 `gores`, :380-478 stop/wait/give-way lines, :525-590 arrows | junction/ramp rules (gore stripes 12 m, stop line before crosswalks, arrows at 12/45 m) | algorithmic reference (MARK-2) | MARK-1 emits arrows from turn:lanes (positions ESTIMATE); stop/give-way only from observed controls (none on disk); gores deferred to MARK-2 |
| tools/probes/markprobe.py | overlay dz vs drawn ground (min/p1/p50/p99, negatives = z-fighting), coverage, cost | regression reference | markings/check.py on_surface measures dz against the DELIVERED support triangles; MARK-1 drape splits at triangle edges so dz is ~0 by construction rather than a lift policy |
| tools/build_lane_tags.py | OSM lane-level tags (turn:lanes, change:lanes, placement, lanes:forward/backward) as shards | leave behind (planet sharding/runtime) | MARK-1 reads the regional OSM extract directly |
| docs/research/2026-10-28-road-markings-standards.md | standards summary (MUTCD, TSM, RMS, ...; NL brief, secondary) | algorithmic reference | used only to list candidate NL patterns (3-9, 9-3, 1-3, 1-1, 3-3) pending research/prompts/MARK-1-DR1 |
No BNE mechanism ties a marking to lane identity with a stable ID or to an exact (non-lifted) drape on the delivered surface; both are new in MARK-1.

## BRG-2 bridge type / supports / clearance pieces (appended 2026-12-04, TASK BRG-2; design compiler/real/DESIGN_BRG2.md)
No BNE file was read again and nothing was copied. The rows refer to the BRG-1 entries above, as read there. Classes
are DEDUCED.
| BNE item (from BRG-1 rows) | BRG-2 decision | 9-way class |
|---|---|---|
| CHANGELOG 1.5.0 "Real bridge types" (NBI + Wikidata drive type generation) | Types come only from an inventory or tag, by exact code-list match, with per-fact licence metadata. A LiDAR above-deck signature may give a coarse exposed-system type only at >= 8 pts/m2. A flat deck never yields slab/girder/box (bridges/structure_type.py) | algorithmic reference; the type-from-geometry route is left behind |
| CHANGELOG #65 (stale type drawn) | Every disagreement between inventories, tags and signatures is a conflicts[] entry with its precedence. Equal-rank disagreement -> unknown | regression reference |
| docs/BRIDGE_CLEARANCE.md (fixed slab + girder depth, 6 m target) | A clearance VALUE needs a kind (structural / signed / navigation_reference / dynamic), a reference level and a datum. A requirement (policy) is never a clearance value (bridges/clearance.py) | algorithmic reference; fixed depths left behind |
| CHANGELOG PR #409 (river clearance; lift/bascule towers) | movable comes only from an inventory, and part-polygon flags are promoted only at >= 95 % coverage of the carried s-range. Towers alone never imply movable | regression reference |
| (no BNE counterpart found in the BRG-1 reading) | Deterministic support-station DP with near-optimal intervals; supports are measured only with a stable vertical return; evenly spaced piers are never claimed | new in BRG-2 |
