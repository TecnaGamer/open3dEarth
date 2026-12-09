# FELLS-5 design note: waterfront and ground details from a data file (`--waterfront <spec.json>`)

Status: implemented (FELLS-5, 2026-12-08). Opt-in; without the flag nothing below runs. Labels as in AGENTS.md.

## Problem (DEDUCED from FELLS-2/3 handoffs and the renders)
A waterfront stretch reads wrong at driver height: the paving is grey concrete where the place has red brick, the
carriageway has setts but not the old rail tracks set in them, the water's edge is a bare concrete wall, there are
no lamp posts, bollards or benches, and the water is a saturated flat blue. The release carries none of these
details (no lamp instances, OSM area tags dropped, one water material), so they must come from open data first
(OSM nodes and ways) and then from street photos read by eye, recorded in a data file outside the repository.

## Root invariants
- W1 Collision ownership is unchanged except for closed proxies of objects a car would hit (lamp posts, bollards,
  benches, railings), added under a declared groundType. Paving swaps, rails, coping and water are visual only.
- W2 Nothing this module makes may enter the lane envelope: each object is refused when closer to the lane path
  than `check.CLEAR_HALF_W_M + LANE_MARGIN_M + its radius` (counted), and everything it made (visual and collision)
  then goes through `check.route_obstruction`; any hit refuses the build. The package check (`--obstruction`)
  runs as for every geometry option.
- W3 One owner per decision, no second copy:
  - the drawn surface of a released walk feature or ground triangle stays decided in ONE place,
    `road.RoadLook.surface_parts`. The waterfront file only supplies OVERRIDES (feature by OSM key, ground by
    polygon), applied there before the existing rules. Without `--road-look` the file's surfaces are refused
    (fail closed, not silently ignored);
  - the water material swap is owned here (`Waterfront.water_parts`); build.py asks it once per water feature;
  - object placement (positions, lane gate, collision) is owned here, reusing furniture.py shapes and geometry
    helpers (no copy of its rules). An OSM object that `--furniture` already built is skipped (counted).
- W4 Fail closed on input: spec kind, every source sha256, a declared licence class, a label on every item from
  the allowed set, known kinds and looks only, gauge only from the OSM tag (no default).
- W5 Data-driven and general: no coordinates, place names or ids in code. Items are keyed by OSM id (resolved
  through the release's `external_keys`, so the same file works on any release of the area, whatever its feature
  numbers) or by WGS 84 positions converted through the release's own coordinate record (furniture.georef).
  An OSM key absent from a release is counted, not an error (a smaller release).
- W6 Deterministic (sorted iteration, no randomness outside seeded texture noise). Default output byte-identical.
- W7 Licence: photo-derived facts are PRIVATE (CC BY-SA photos); the file lives in the data root. The build
  report and README name the file's sha256, its licence class and attribution line, never photo pixels.

## Mechanism (what each item does)
| item | position | look | collision |
|---|---|---|---|
| surface override, feature (`osm`) | release feature with that OSM key | road.py look (brick, sett, sidewalk, boards) | unchanged |
| surface override, ground (`osm_area` or `polygon_lonlat`) | unclassified-ground triangles whose centroid lies inside | same | unchanged |
| rails (`osm_rules`) | OSM ways (railway=*), gauge from the `gauge` tag; drawn only over the released carriageway | two grooved rail heads, flush (+12 mm, like kerb bands) | none |
| point rules (`osm_rule`) | OSM nodes inside `scope_lonlat` | kind table (lantern lamp, bollard, bench) | closed proxy |
| points (`lonlat`) | photo-read position | kind table | closed proxy |
| rows (`along_osm_way`) | evenly spaced along an OSM way, offset to one side by the released road half width + `kerb_offset_m` | kind table | closed proxy |
| lines (`osm_rule` or `lonlat_line`) | OSM barrier ways (bollard rows by spacing) or photo-read railing polylines | bollards / railing | closed proxy |
| coping | top edge of the released `bank_wall` inside `scope_lonlat` | granite band on the land side + face over the wall top | none |
| water | every released water feature | harbour water look (dark, low roughness, ripple normal map) | none (water is not collidable, I4) |

| surface colours (`surface_colours`) | per look (sett, brick, sidewalk) and the kerb stone | measured mean linear albedo from photo patches; the look is drawn "varied" (below) | unchanged |

Measured colours and variation (added on coordinator feedback: colours not accurate, surfaces flat):
- The data file carries `surface_colours.<look>.lin_rgb` (LOCAL-MEASURED photo patch medians, ESTIMATE as albedo; the
  photo ids and per-photo values are in the file). road.py matches each generated texture's mean to it
  (`_match_mean`), and the kerb atlas's stone band likewise. Measurement script and method: handoff section 3.
- A look with a measured colour is drawn by `road.varied_maps`: one 2048 px texture over `VARIED_SCALE` base periods
  (sett 8 m, brick 6.4 m, sidewalk 6.1 m), low-frequency patches periodic over the tile, per-stone / per-panel tone,
  darker joints, and micro relief in the normal map (setts domed, sidewalk broom grain, brick set relief plus grain).
  UVs use the same period (`RoadLook._period`). Without a measured colour the looks are exactly as before.
- Not done: wear along wheel paths. The look UVs are world-anchored per feature, so a texture cannot know where the
  wheel paths are; it needs a per-vertex mask or a second UV set (not in the package format here).

Ground polygons replace the material of whole terrain triangles by centroid (about 2 m triangles): the swapped
outline is jagged at that scale. Clipping would add T-junctions with untouched neighbours; not done.

## What this replaces
Nothing existing: furniture.py keeps its tables; road.py keeps its rules (overrides are a new optional input).
A compiler area class for OSM squares, piers and grass is NOT needed for this stretch: the square's paving is a
visual swap here. The proper place for area surfaces is still a release area class (FELLS-2 residual).

## Failure cases considered
- spec edited after a build: the sha256 of the spec is in the build report; sources are sha256-checked.
- OSM key in the file but not in the release (other release extent): counted per item, nothing drawn.
- OSM key that resolves to a carriageway when a walk was meant: the override applies to whatever feature carries
  the key; the file says what it expects (`expect_class`), a mismatch refuses.
- rail way off the carriageway (buried or removed track): those samples are not drawn (counted).
- object under a building, no floor, or in the lane envelope: not built (counted); lane gate over all output.
- both `--furniture` and `--waterfront` naming the same OSM node: built once (furniture first).
- polygon with fewer than 3 vertices, unknown look or kind, missing label: refused.

## Acceptance (measured, see handoffs/FELLS-5-final.md)
- tests fail on the pre-FELLS-5 code and pass after (test_fells5.py);
- build exit 0, references OK, route pass, `run.py check --obstruction` exit 0 on both releases;
- default Fells build and Rotterdam demo35 build byte-identical to HEAD;
- renders before/after of the stretch.
