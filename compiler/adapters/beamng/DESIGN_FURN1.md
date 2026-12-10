# FURN-1 design note: OSM street furniture (opt-in `--osm-furniture <spec.json>`)

Role: designer+implementer, CPU only. Sections 1-4 are the design and the pre-registration; they are hashed before
any Fells build or render (hash in handoffs/FURN-1-1.md) and not edited afterwards. Results go in section 5.
Labels as in AGENTS.md. Input: research/places/osm1/REPORT.md task 2 and O2/O3 (LOCAL-MEASURED census: 45 street
lamps, 27 straight_mast; 19 benches; 9 waste baskets; 26 bicycle parkings; 23 bollards; 2 post boxes; 4 hydrants;
2 planters; 1 picnic table in the Fells box).

## 1. Audit: how point objects are produced and ruled today (read from the code, DEDUCED)
Owners of street point objects in a BeamNG build (one owner per object; each has its own opt-in flag):
- Release instances (`rel.instance_meshes`, compiler/real/assets): placed assets. Fells release: 787 `tree` rows
  only (LOCAL-MEASURED); `instances_furniture` is false for Fells, so no streetlight/bench instances exist.
- DEMO-13 `--furniture` (furniture.py, DESIGN.md 16): OSM/BGT points through `OSM_POINT_RULES` -> `KINDS`, within
  60 m of the route lane; BGT rung beats OSM within 2 m; drops `no_floor`, `under_building` (a building triangle
  > 0.3 m above the floor), `lane_envelope`, `on_asphalt_carriageway` (colliding kinds); every point kind has a
  closed box proxy; route_obstruction gate over all of it. No street lamp, bench or planter kind. Not used for Fells
  (no Fells spec); Rotterdam demo35 uses it.
- FELLS-5 `--waterfront` (waterfront.py): lantern lamps, bollards, benches from OSM node rules inside a lon/lat
  scope (the Thames St front and Broadway Square), plus lantern rows along an OSM way and bollards along barrier
  ways; same floor / building / lane rules; closed proxies (METAL lamps and bollards, WOOD benches). It skips keys
  DEMO-13 built. This IS the existing furniture owner in the Fells build (GEN-4 flag set).
- Kerb, ramp and marking owners: road.py (`--road-look`: kerb strips, kerb faces, gutters, visual only), release
  `kerb` class (curb walls, collision), MARK-2 / PAV-1 (uncommitted, other tasks): visual paint and paving only.
  None of them places point objects; no curb-ramp geometry exists today.
- Proxy-conflict rule today: collision proxies are only added by the object owners above; the released collision is
  never edited; `check --obstruction` runs over the package whenever an option adds geometry.

Root invariants for this task:
- I1 one owner per object: a node claimed by an earlier owner's rule (built OR refused there) is not drawn again; an
  object of the same family another owner built within 2 m is the same object.
- I2 an object stands on the delivered floor of open ground: not inside a building, not on a carriageway (except a
  bollard tagged as closing it), not in the lane envelope, not in a curb-ramp keep-clear, not floating or sunk by more
  than 0.2 m anywhere under its plan.
- I3 collision changes only by the declared proxies of declared hard objects; released collision untouched.
- I4 without the flag the output is byte-identical; with it, deterministic.

## 2. Mechanism (ONE authoritative path)
### 2.1 Input
`--osm-furniture SPEC` (kind `o3e-osm-furniture@1`): one or more `osm-overpass-json` sources with sha256 (fail closed:
kind, format, sha256, JSON only), optional `corridor_m` (default 60, the DEMO-13 convention). Fells spec: the
release's own extract raw/osm_fellspoint_north_2026-12-08/overpass.json (sha256 9b3a459e...d989).
### 2.2 Ownership (replaces "anyone may draw a lamp": the new module is the LOWEST rung)
Order: release instances > DEMO-13 furniture > FELLS-5 waterfront > FURN-1. FURN-1 refuses a node whose key another
owner's rule claims (`owned_by_<owner>`) and a node within 2.0 m of an object of the same family another owner built
(`duplicate_of_<owner>`). Families: street_lamp = waterfront lantern_lamp = release streetlight; bench; bollard;
waste_basket = DEMO-13 bin; bike_stands (incl. bike_post) = DEMO-13 bike_stands; post_box; hydrant; picnic_table;
planter. The hook in build.py runs after `--furniture` and `--waterfront` and passes their objects.
### 2.3 Table (OSM tags -> kind; first match; anything else not drawn and counted by reason)
indoor=yes / location=indoor|underground -> not drawn (`indoor`). highway=street_lamp with lamp_mount absent,
straight_mast or post_top -> street_lamp (other mounts not drawn). amenity=bench -> bench (backrest tag). amenity=
waste_basket -> waste_basket. amenity=bicycle_parking: stands or untyped -> bike_stands (hoops = capacity/2, 1..6),
bollard -> bike_post, other designs not drawn. barrier=bollard -> bollard. amenity=post_box -> post_box.
emergency=fire_hydrant with type pillar or absent -> hydrant. man_made|amenity=planter -> planter.
leisure=picnic_table -> picnic_table (material stone/concrete -> stone colour).
### 2.4 Shapes, materials, collision (INVENTED shapes, ESTIMATE sizes, flat procedural colours)
street_lamp = the FELLS-5 lantern post (one lamp shape in the level: black iron plinth, shaft, four-sided lantern,
cap, finial; 3.9 m), no light source, glass not emissive. bench = the FELLS-5 timber bench on iron frames. Others:
cylinders/boxes/tubes from furniture.py primitives. Colours: black iron, dark green (bin), US blue (post box),
brick red (hydrant), timber, stone. Every object gets ONE closed box proxy over its plan (10 triangles; METAL, WOOD
for bench/planter/picnic table), following the DEMO-13 and FELLS-5 convention that every point object a car would
hit collides. Per-object visual triangle caps: street_lamp 250, bench 100, bike_stands 220 (6 hoops), picnic_table
60, waste_basket 60, hydrant 70, post_box 40, bollard 40, bike_post 40, planter 30 (exceeding = design error, build
refused).
### 2.5 Placement gates (in this order; each drop counted per kind and reason)
1 outside_corridor (lane distance > 60 m); 2 owned_by_*; 3 duplicate_of_*; 4 duplicate_node (same family within
0.5 m of an object already placed here; lower id kept); orientation = OSM direction tag, else towards the nearest
carriageway vertex (DEDUCED); plan = centre + 4 plan corners; 5 inside_building (centre under a released building
triangle > 0.3 m above the floor) / overlaps_building (a plan corner); 6 outside_release (no collision at the centre)
/ no_floor; 7 floor_step (a plan corner without floor, or floor span under the plan > 0.2 m); base z = the lowest
floor under the plan; floor = the released collision only (not other options' proxies); 8 on_carriageway (centre or
corner over an up-facing surface of a released class-road feature that is not a walk, within 1 m of the base;
bollards tagged motor_vehicle|access|vehicle=no exempt); 9 ramp_keepclear (not bollards: centre within 0.9 m of a
kerb=lowered|flush or highway=crossing node); 10 lane_envelope (lane distance < 1.1 + 0.3 m + plan half-diagonal);
11 overlaps_object (centre within the plan radius of an object already placed here). Then route_obstruction over
all visual + collision triangles made here; any hit refuses the build.
### 2.6 Labels in the report
positions PUBLISHED (OSM); kinds from tags; lamp style: lamp_mount tag where tagged, else INFERRED (the post-top
lantern OBSERVED on the FELLS-5 front and in the owner references); shapes INVENTED; sizes ESTIMATE; orientation tag
or DEDUCED. Output is OSM-derived (ODbL; ODBL-1 parked).

## 3. Failure cases and how each is handled
- Object inside a building: gate 5 (centre or corner), bar B2 measured independently against OSM building polygons.
- On the carriageway: gate 8; bar B3. Bollard closing a street: allowed only when tagged so.
- Floating / sunk over lidar ground: gate 7 + base = lowest floor; bar B4 against the no-flag build's collision.
- Duplicate with an existing furniture owner (waterfront in Fells; DEMO-13 elsewhere; release instances): 2.2; test
  fixtures (same key, and 1 m from another owner's object) must be refused.
- Kerb / crossing-ramp overlap: gate 7 (plan straddling the kerb step) and gate 9 (keep-clear); no ramp geometry
  exists, so the rule protects the real ramp positions.
- Tile borders: the Collector splits triangles by tile; the proxy goes to its centroid's tile; a test puts a lamp
  across a seam and counts every triangle.
- Partial writes / crashes: the build writes into a temporary sibling and renames (unchanged); spec errors fail
  before geometry. Stale/mismatched data: sha256 check. Reused IDs: OSM node key dedupe across sources (first source
  name wins). Determinism: sorted by (kind priority, node id), no randomness. Cross-platform: numpy float64 only.
- Facade relief (cornices, GEN-4 columns) near a wall is not tested against (known residual).

## 4. Pre-registered bars (fixed before any Fells build or render; not lowered afterwards)
Level o3e_fellspoint_17 built into <data>/out/furn1 with the GEN-4 flag set (TEX-1 flags + `--material-library`
`--facade-order`) plus `--osm-furniture <data>/derived/furn1_2026-12-10/osm_furniture.json`; baseline = the same
tree and flags without `--osm-furniture` (<data>/out/furn1_base). Evaluation script reads the OSM extract, the
route lane (route.json), build_report.json and the packages.
- B1 emission: for each supported kind, emitted / eligible >= 95 % (and overall). Eligible = OSM nodes the table maps
  to the kind, lane distance <= 60 m, minus (a) nodes claimed by another owner (owned_by_* / duplicate_of_*, reported
  separately with what that owner built), (b) centre inside an OSM building polygon of the extract or tagged indoor,
  (c) outside_release. Every other drop (carriageway, floor step, ramp, lane, overlaps, duplicate_node) is a miss.
- B2 buildings: 0 emitted objects with centre inside an OSM building polygon of the extract (independent check) and
  0 with a plan corner under a released building roof.
- B3 carriageway: 0 emitted objects with centre or plan corner on a released non-walk class-road surface, except
  bollards tagged motor_vehicle|access|vehicle=no.
- B4 ground: for every emitted object, its lowest visual vertex is within 0.2 m of the floor of the baseline
  build's collision at its centre, and the floor under each plan corner is within 0.2 m of it.
- B5 triangles: level visual triangles (all tiles, dae.read_dae) rise <= 1.0 % over the baseline (number stated);
  every object within its per-kind cap (2.4).
- B6 collision: collision triangles = baseline + exactly 10 per emitted object; baseline collision a subset per tile;
  `check --obstruction` exit 0 and pass with no new exclusion; `check --zip` ok.
- B7 identity: without the flag, (i) Fells same flags: tree without FURN-1 edits vs tree with them, `diff -rq`
  empty; (ii) Rotterdam demo35 flag set (as GEN-4): `diff -rq` empty.
- B8 determinism: a second flagged Fells build is byte-equal (`diff -rq` empty on the output directory files that
  the build writes; zip sha256 equal).
- B9 tests: test_furn1 fails on HEAD (module absent) and passes after; test_demo13, test_fells5, test_demo2 pass.
- B10 look (one reader, renders of Broadway Square streets and the Thames St front): lamps and furniture stand on
  the walk, upright, not floating, not in walls; anything absurd is reported as a miss.
Stop rule: one build-look-fix round; thresholds are not tuned after seeing results.

## 5. Results
(added after scoring; sections 1-4 unchanged since the hash 1e1ef440...edaefd, re-verified at the end. LOCAL-MEASURED
unless labelled. Evaluation script <data>/build/tmp/furn1/eval_furn1.py, result eval2.json/eval2.txt.)
- Level <data>/out/furn1/o3e_fellspoint_17.zip, sha256 a007e4d4071d393cdb3785527167d31927cc1a113e9a73f4e7f54696fb2c8146,
  build 244.1 s wall (round 1: 286.8 s). Built by FURN-1: street_lamp 3, bollard 11, waste_basket 4, bike_stands 4,
  bike_post 4, planter 2, bench 1, post_box 1, picnic_table 1, hydrant 0 (31). The FELLS-5 waterfront owner built
  lantern_lamp 37, bollard 60, bench 17 in the same level; FURN-1 left it 28 lamps, 16 benches, 1 bollard
  (owned_by_waterfront); 40 nodes are outside the 60 m corridor.
- B1 NOT MET: overall 31 / 43 eligible = 72.1 %. Met: street_lamp 3/3, bench 1/1, bollard 11/11, planter 2/2,
  picnic_table 1/1. Missed: bike_stands 4/8, bike_post 4/7, waste_basket 4/7, post_box 1/2, hydrant 0/1. All 12
  misses are `on_carriageway` (11) or `floor_step` (1): the node's centre lies ON a released car-road surface
  (diag_road.py). Either in-street placements (bike corrals in the parking lane are common in Baltimore;
  HYPOTHESIS), OSM position error, or released road widths that are too wide (an ESTIMATE in the release). Not tuned.
  Keys are in build_report.json `osm_furniture.dropped`.
- B2 met: 0 centres in an OSM building polygon, 0 plan corners under a released roof.
- B3 met: 0 objects on the carriageway (no closing bollard was in the corridor).
- B4 met: 31 / 31 objects have their lowest vertex within 0.2 m of the baseline collision floor at the centre and
  at all 4 plan corners.
- B5 met: level visual triangles 2,208,156 -> 2,209,998 (+1,842, +0.083 %; bar 1.0 %); all objects are within
  their caps; per-object counts match the report.
- B6 met: collision 438,320 -> 438,630 (+310 = 10 x 31). The baseline collision is a subset in every tile.
  `check --obstruction`: exit 0, pass. `check --zip`: ok, level identity ok.
- B7 met: without the flag, `diff -rq` is empty for (i) Fells with the same flags, tree without the FURN-1 edits vs
  tree with them, and (ii) Rotterdam demo35, base tree vs new tree.
- B8 met: a second flagged build gives an empty `diff -rq` and the same zip sha256.
- B9 met: test_furn1 errors on HEAD (module absent: 1 error) and passes after (13 tests). test_demo13 (14),
  test_fells5 (13) and test_demo2 (14) pass.
- B10 met, by eye, with caveats. Software renders are in <data>/build/tmp/furn1/r2_pairs/ (baseline above,
  flag below); they are NOT the game. The lamps (black post-top lanterns), the 11-bollard row on Broadway Square,
  the bins, the blue post box, the bench, the planters and the stone chess table stand upright on the walks. None
  floats and none is in a wall. Round 1 had a view error: the broadway_south camera was inside a building. I moved
  the camera; the level was not changed.
- Fix round (one): the report gained `dropped` (key, kind, reason per refused node) for review; geometry unchanged.
- Still wrong / residual: few new lamps (FELLS-5 already owns the Thames/Broadway front); the eligible set is
  small (n = 1..11 per kind); the on-carriageway misses need a look at the photos; facade relief near walls is not
  checked; lamp height is fixed at 3.9 m (ESTIMATE); colours are INVENTED; the output is OSM-derived (ODbL; ODBL-1
  parked).
