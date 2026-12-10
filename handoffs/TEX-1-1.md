# TEX-1 checkpoint 1 (2026-12-09)

Role: designer+implementer, Claude Opus. Nothing committed. `<data>` = the data root.

## Done
- Audit of the ROOF-1 Fells build (`<data>/out/roof1/build_report.json` materials, LOCAL-MEASURED):
  - walls: 23 wall colours, all brick types share ONE CC0 structure (Bricks051, modern orange-red, recoloured);
    painted brick uses the same rough brick relief; render/concrete procedural; per-building colour already drawn
    per building (family table), no within-colour variation.
  - trims (sills, lintels, cornices, stone base): flat solid atlas cells (`solid_stone_light`, ...), no texture.
  - railings: atlas `rail_bars` is a LIGHT grey bar pattern (real Fells/benchmark balconettes are black iron).
  - flat roofs: `roof_flat` = Asphalt010 proxy (dark asphalt) on every up-facing roof; steep generated roofs:
    `roof_tile_dark` (RoofingTiles013A); roof elements flat colours.
  - streets: setts (Belgian block) ALREADY drawn procedurally by road.py where OSM says sett/cobblestone
    (12,900 m2 + 1,975 m2), brick walks procedural, sidewalks procedural; not a library gap.
- ambientCG API queried (official API v2 full_json); thumbnails looked at (scratchpad only). Chosen candidates:
  Bricks097 (old red, weathered), Bricks005 (clean red), Bricks042 (mixed multicolour), PaintedBricks003 (smooth
  painted), Bricks008 (light ashlar / sandstone: limestone proxy), RoofingTiles003 (square slate), PaintedPlaster017
  (white plaster). Size estimate 2K-JPG zips about 172 MB (cap 1.5 GB).

## Remaining
1. Fetch into `<data>/raw/materials_new_2026-12-09/` (own dirs), sha256, CC0 check per asset page, manifest.
2. `matlib.py` opt-in `--material-library ROOT`: wall structure set + deterministic tint per building
   (observed > ortho class (none in Fells) > prior), slate for steep roofs; dark iron rail cell only under the flag.
3. Fail-first test, Rotterdam demo35 identity, Fells build `<data>/out/tex1` (o3e_fellspoint_12), check, render.

## Open questions
- Registry: no ambientCG record exists in compiler/terms/registry.json; a record for SRC-1 is needed (report it).
