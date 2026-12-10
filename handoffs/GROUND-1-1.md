# GROUND-1 checkpoint 1 (2026-12-10, research/audit, read-only)

## Done (code audit, about 25 tool calls)
- Read: road.py header/outline (ROAD-1/2, FELLS-2/5/6/7/8 visual kerb, gutter, surfaces), furniture.py (zebra only for
  crossing:markings=zebra; manholes only from NL BGT `put`), build.py marking lift / marking_runs, release.py markings,
  kerb_osm.py + DESIGN_KERB1.md + handoffs/KERB-1-final.md (lidar kerbs, 167 ramps, 69 dropped), shore_surface.py /
  PIER-1, terrain.py (road grading box smooth, cross-fall NOT modelled), markings/release.py (NO and NL profiles
  only; no Fells region has derived_products.markings), scorecard ground/kerb/street/quay metrics, ACCURACY_BASELINE.
- Data located: box LAS classes 1-2 `<data>/build/tmp/kerb1/box12.las` (UTM18N m, box 362330-362830 x
  4349100-4349850); kerb_obs.json rows (xy, t, z_centre, left/right {e, h, ...}); OSM north overpass (region input);
  Mapillary manifests (3 sets, 3837 images, NO detection fields); ortho 20 tiles 120 m / 1500 px = 0.08 m GSD (MD
  iMAP terms); city GIS incl. edge_of_pavement (EVALUATION-ONLY), hydrants, signals, centreline.

## Remaining
1. Measurement script in scratchpad: density, noise, cross-slope, pothole detectability, crossing intensity
   (strips at kerb_obs stations). Run under flock + nice, python -I.
2. OSM tag counts; city GIS attribute counts.
3. Write research/places/ground1/AUDIT.md; check_public_text; hand back.

## Continuation
Scratch dir: /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad
