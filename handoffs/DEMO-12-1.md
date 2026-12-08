# DEMO-12 checkpoint 1: design note (implementer, opus), written before any extractor code

## Problem and root invariant
Generated facades (DEMO-10) draw wall colour, floors, bays, shop and frames at random from a style table, and the
table leans grey (LOCAL-MEASURED on the DEMO-10 all-generated build: brick_grey 33 + concrete 31 + brick_dark 25 +
render_white 58 = 147 of 354 buildings neutral; brick textures carry about 21% grey mortar, which washes them out at
distance). Invariant to keep: a building fact may be labelled OBSERVED only when a measurement on that building passed
a gate chosen before scoring; every fact carries its source, ids and licence class, and PRIVATE-derived facts can be
dropped per building so a build without them is possible.

## One mechanism
- Observation step (data root, not the repo): one file, kind `o3e-facade-observations@1`, per building
  `{feature_id, bag_id, facts: {name: {value, confidence, source, ids, licence, label}}, walls: [...]}`.
  Facts: wall_colour (sRGB) + material (brick/render/concrete/glass), floors, bay_m, win_frac, shop, frame,
  construction_year, usage. Sources: city textures (PRIVATE, decision AB), BAG/3DBAG (public registers), OSM (ODbL).
- Compiler: new flag `--facade-observations FILE` (needs `--facades`) and `--facade-observations-open-only`
  (drops every fact whose licence is PRIVATE). Facades._plan draws exactly as before, then replaces a drawn value
  with an observed one; the record and build report say which facts were observed and from what.
  This replaces nothing: without the flag the plan is the DEMO-10 draw (byte-identical apart from the palette fix).
- Observed colour -> a wall material from a bounded palette (named WALL_TYPES entries, nearest in CIELAB within the
  material class); material count stays bounded.
- Palette fix (allowed change to `--facades` output): warmer, more varied fallback wall table; less grey mortar.

## Failure cases
Wall not textured or painted with a roof/neighbour (gate: coverage, depth agreement); shadowed wall (use lit pixels,
stated correction); feature id or segment change (key by feature id + BAG id + plane); stale observation file (record
release frame digest; refuse a mismatch); PRIVATE fact leaking into an open-only build (test); colour bin outside
palette (nearest); floors from observation that do not fit the eave (fit_floors' 2.6-4.2 m storey rule still applies).

## Validation plan (to be pre-registered in checkpoint 2 before the extractor exists)
>= 30 walls chosen by geometry only (seeded), hand-annotated from rectified city-texture views plus Mapillary where
present: floors, bay count, colour family, material, shopfront, frame colour, readable. Bars per fact fixed before
scoring; facts below the bar fall back to the style table (or to open data where that scores better).
