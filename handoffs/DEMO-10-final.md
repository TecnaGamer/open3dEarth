# DEMO-10 final: generated facades, the bottom rung of the walls ladder (implementer, opus)

## Result
- New opt-in flag `run.py build --facades [STYLE_SET]` (default `temperate_brick`; also `rendered`). Owners
  `compiler/adapters/beamng/facade.py` (walls, plan, elements, report) and `facade_tex.py` (textures);
  DESIGN.md section 15. Without the flag the output is byte-identical (see below).
- Buildings without a photo mesh get a facade built from their released wall planes: bays fitted to each wall,
  floors fitted to the eave, distinct ground floor (doors; shopfronts with fascia and some awnings on street-facing
  walls), 8 wall materials (5 brick colours recoloured from the CC0 Bricks051 structure, 2 renders, concrete),
  modelled frames + mullions + sills + lintels on floors 0-1, reveals + painted-frame glass + sills above, balconies
  (slab + railing, or French), plinth, string courses, cornice/coping along horizontal wall tops, steep roofs tiled.
- Works from a footprint/height/roof only: inputs are the released walls and roofs, road surfaces (street-facing),
  delivered ground, and attributes when present (`floors`, `usage`, construction-year keys). Regional style = one
  parameter table (`STYLE_SETS`, `FAMILIES`).

## Layout record separate from the builder (coordinator direction, decision AD)
- Record format **`o3e-facade-layout@1`** (one per building; a build writes the set, kind `o3e-facade-layout@1-set`, to
  `<out>/facade_layouts.json`, not packaged). Spec: DESIGN.md section 15. Walls are keyed by plane (outward unit
  normal, offset) and u range in a wall frame (u along the wall, v = z, w outward, release-frame metres); each
  element = `{type, u, v, depth, material, ...}` with types window, balcony_door, door, shop, shop_door, balcony,
  band (plinth/course/cornice/fascia), awning; materials are detail-atlas cell names.
- The builder (`Facades._build`) reads only the record. `Facades.generate(layouts={fid: record})` drives it from a
  supplied (e.g. photo-derived) layout. A record wall is matched to one released segment (1 deg, 3 cm); openings not
  inside the wall region are rejected and counted, so a supplied layout cannot cut a wall open; `check_layout`
  fails closed. Tested: JSON round trip rebuilds identical meshes; a window over a gable rake is rejected.
- Real depth on all floors: every window and balcony door has a reveal (0.12-0.20 m), a modelled frame ring with
  mullion/transom, a projecting sill and (by family) a lintel. Floors 0-1 close the frame's inner sides (6 cm
  proud); higher floors have the ring 3 cm proud without inner sides.
  - Cost (LOCAL-MEASURED, facade-only run): painted upper floors -> modelled +565k tris; the sides trim gives back
    205k, net about +360k on the all-generated slice.

## Builds (LOCAL-MEASURED, `<data>/out/demo10/{mixed,generated}`, level `o3e_rotterdam_demo10`, DEMO-9 command + `--facades`)
- Both: references OK; route pass; lane obstruction pass; facade lane clearance pass; 0 rejected; 10 generated
  materials (8 walls, detail atlas, roof tile).
- mixed (with `--replacements`):
  - rungs: 253 photo mesh, 101 generated.
  - 2 724 686 visual tris = **+1 016 005** vs DEMO-9 (1 708 681).
  - 17 440 windows, 6 570 balconies, 308 doors, 359 shop bays, 88 awnings.
- generated (no `--replacements`, which already switches photo meshes off; verified: 354/354 generated):
  - 3 646 411 visual tris = **+1 566 316** vs the same build without `--facades` (2 080 095).
  - This is about 4% over the 1.5M target. Proposed LOD (not built):
    - first step: `MODELLED_FLOORS` (painted frames above floor k, already in builder and record), about -20 tris
      per window;
    - better: a second, cheaper DAE detail level (painted frames, no reveals) at distance. This needs LOD support
      in dae.py; the BeamNG LOD naming is documented, but how the game switches LODs is unverified.
- Flag off: byte-identical to HEAD (`git archive`) on the full DEMO-9 command, 408 files, re-checked after the
  last change.
- Build time about 5.5-6 min (was about 5); facade layout+build about 100 s of it.

## Tests (all pass)
- test_demo2 14, test_demo4 12, test_demo6 14, test_demo7 12, test_demo9 18, new test_demo10 25.
- test_demo10 covers:
  - default path untouched and byte-identical; collision identical; deterministic;
  - rung per building and labels; photo-mesh rung;
  - edge check: an independent 3D check against the released wall triangles, with a fail-first fixture (region
    test patched off -> violations on gable and roof step detected);
  - F2 area invariant (wall + openings == released wall area);
  - party walls blind below the neighbour; all optional elements forced on;
  - floors fit the eave; shops on the street side only; balconies >= 2.5 m above ground; lane guard;
  - materials power-of-two; atlas cells disjoint; unknown style refused;
  - layout round trip, record format with modelled depth on every floor, a bad supplied layout rejected, a
    malformed record refused.

## Defects found and fixed during the work
- A sill poked into a neighbour below its roof; plinth and string courses ran along blind party walls (bands were
  not mass-probed); both are now probed.
- Released walls split into thin triangles made about 800k wall tris; walls are now emitted as exact band
  rectangles, with triangle clipping only where needed.
- A released 2 cm sliver plane could cover openings; openings are now also cut from near-coplanar slivers.
- Rounded normals in the record failed plane matching; normals are now stored at 1e-7 and matched within 1 deg.

## Renders (`<data>/out/demo10/renders/`, numpy renderer from DEMO-7, not the game)
- 2x2 panels: photo | current DEMO-9 | mixed | all generated. Files:
  - v1-v4 (DEMO-9 photo views);
  - g158, g340, g488, g589, g747 (on generated buildings in the mixed build);
  - s160_R, s330_L, s700_R (side views).
- Reviewed: reads as brick, render and concrete blocks with framed windows, shop plinths with fascias and striped
  awnings, light-railed balconies and cornices.
- Known renderer artefact: blue patches near the camera, where triangles crossing the near plane are dropped.
- Unverified in game: atlas mip bleeding at distance; railings are opaque panels (no alpha); frame read at speed.

## Labels
- INVENTED: all appearance (materials, colours, layout, frames, balconies, awnings, cornices).
- INFERRED: family and era (roof form + height), use (no attribute in this release).
- Release attribute: `floors` (itself INFERRED by the compiler) where it gives a 2.6-4.2 m storey.
- Street photos were only looked at for palette and proportions; no pixels used.

## Files (nothing committed)
- New: `compiler/adapters/beamng/{facade.py, facade_tex.py}`, `compiler/tests/test_demo10.py`.
- Changed: `compiler/adapters/beamng/{build.py, run.py, DESIGN.md}`.
- Handoffs: `handoffs/DEMO-10-{1,2,3,final}.md`.
