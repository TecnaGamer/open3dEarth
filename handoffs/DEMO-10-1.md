# DEMO-10 checkpoint 1 (implementer, opus)

## Done (read-only investigation)
- Read AGENTS.md, docs/DATA_AVAILABILITY.md, adapter DESIGN.md, build.py, release.py, level.py, mesh.py, check.py,
  ortho.Drape.take, handoffs/DEMO-9-final.md, test_demo2/7/9 fixtures.
- Release (reg4 rot): 354 buildings, all `o3e.mat.facade_generic`; usage UNKNOWN on all; no construction year;
  `floors` (INFERRED) on 144; `facade_storey_mm`/`facade_bay_mm` on 346; roof_type slanted 304 / horizontal 36.
  LOCAL-MEASURED.
- Building visual: 531k tris; truly vertical walls (|nz| < 0.001) 83k tris, 549k m2; 180k tiny near-vertical
  (0.02-0.2) roof-step tris (57k m2, median 0.09 m2) high on the roofs; no down-facing faces.
- CC0 sets usable: facade_brick (Bricks051, red brick, grey mortar, 1.25 m), concrete, roof_tile(_dark), masonry.
- Street photos (2 contact sheets): mostly post-war brick blocks (tan, red, brown, grey) with many balconies, grey
  render/concrete offices with window bands, a few pre-war red brick / white render rows with white sash frames,
  dark stone plinths, shopfronts with black awnings.

## Plan
New `compiler/adapters/beamng/facade.py`, flag `--facades [STYLE_SET]`; DESIGN.md section 15; test_demo10.py.
Walls rebuilt from the released vertical wall triangles (plane groups, 2D region, band clipping with window holes);
windows placed only where the element rect + margins is inside the region (exact area test), not blocked by any
building mass 0.5 m in front, above terrain. Few shared materials: ~8 tiling wall textures + 1 detail atlas
(+ roughness) + roof tile.

## Continuation
Write DESIGN.md 15, facade.py, wire into build.py/run.py, tests, builds, renders.
