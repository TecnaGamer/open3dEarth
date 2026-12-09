# FELLS-2: ground, walk and cycle surfaces, kerb fit, rowhouse balconies (BeamNG adapter)

Scope: the opt-in `--road-look` path (road.py, called from build.py) and the midatlantic_rowhouse facade style.
Nothing in the compiler, the release or the collision changes. Labels as in AGENTS.md.

## What the release carries (Fells Point release a8717c2f, LOCAL-MEASURED)
- Terrain: 25 tile features, all `material=ground` with `class_note` "DTM ground not owned by another level-0 feature"
  (scene_no), drawn `o3e.mat.soil`: 70.3 k m2, which is everything that is not road, building or water.
- Walk and cycle ways: class `road`, with `osm_highway` (footway, path, steps, pedestrian, cycleway) and the OSM
  `osm_surface` tag where mapped. The generic profile gives them `walk_default(pavement)` (paving_block) or
  `walk_default(bike_path)` (asphalt_red) whatever the tag says (concrete 60, paving_stones 33+4, asphalt 16, sett
  14+1, wood 2, paved 17+2, none 27).
- Dropped by the compiler (needed, not added: each would be a new level-0 area class and new ownership splits, not
  small): OSM `landuse=grass` (1 area, 43 m2, in the box), `place=square` (2,469 m2, the square at the water),
  `amenity=parking` (17, two tagged sett), `man_made=pier` (14, 7,527 m2 the largest), `leisure=*`,
  `area=yes` highways. So "grass only where mapped" can only use mapped classes the release has (BGT grass, etc.).

## Invariants
- S1 One decision per drawn surface: `RoadLook.feature_surface` (per road/footway feature) and
  `RoadLook._ground_parts` (per triangle of unclassified ground). The build only asks `surface_parts`; it draws each
  released triangle exactly once, with the decided material (a swap, never an overlay copy; replaces the ROAD-2
  sett/brick overlay).
- S2 Inputs are release attributes and the country (release lane tables, else the frame datum). No place constant.
- S3 Only what the release does not know is inferred: a mapped OSM surface tag is OBSERVED and wins; a classified
  terrain (grass, yard, paved ...) is never touched; only `material=ground` terrain is decided.
- S4 Without a country rule (unknown country, or a country not in COUNTRY_GROUND) walk defaults and ground stay as
  released. Red cycle asphalt is kept only in RED_CYCLE_COUNTRIES (NL), and kept when the country is unknown.
- S5 Visual only: collision, ground types and the route check are unchanged.
- K1 Kerb atlas: whole gutter repeats per kerb period; a non-multiple period is fitted by scaling the gutter grain
  within GUTTER_STRETCH_MAX (15 %), else the build refuses (as before).
- B1 midatlantic_rowhouse guesses no balconies in any family; an observed balconies fact still places them.

## Ground rule (US; ESTIMATES, all applied surfaces INFERRED)
A triangle of unclassified ground is decided when the share of buildings plus released road/walk surfaces in the
120 m square around it (about two city blocks) is at least 0.5 (raster 1 m; water and empty cells excluded). It then continues the surface of
the nearest walk way within 4 m if that surface is a paving (sidewalk, sett, brick, paving_block, concrete), else
the country default (US: cast concrete sidewalk panels, 5 ft). [Changed by FELLS-8, docs/ROAD_LOOK.md 13: decided per
ground pocket from the walks on its border, the 4 m reach cut exactly; whole triangles drew stair-stepped edges.] The pattern direction is the nearest road/walk
feature's long axis (within 20 m). Below the share the ground stays as released (soil).

## Failure cases considered
- A palette material the release's materials.json lacks: the decision falls back to the released material (counted
  in `surfaces_kept_palette_missing`).
- Rotterdam (BGT): terrain is classified, country NL: no decision at all, so the package must be byte-identical.
- Rural releases: low built-up share keeps soil. Mixed releases: decided per triangle, not per release.
- Shared vertices with different pattern directions: decided ground triangles get their own vertices.
- A mapped grass area the compiler dropped (Fells Point: 43 m2) is drawn paved: residual until the release carries it.

## Acceptance (compiler/tests/test_fells2.py; fail-first on HEAD 8fdd8db: 8 of 9 fail)
granite_curb over a 1.1 m road set builds; US ground and walks paved by tag or country, grass kept, open land soil;
no asphalt_red outside NL; NL and unknown country keep red and soil; drawn triangle count equals the plain build
(no copies) and collision/route lines are identical; deterministic; no guessed balconies.
