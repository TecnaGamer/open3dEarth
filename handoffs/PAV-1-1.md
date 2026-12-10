# PAV-1 checkpoint 1 (diagnosis done, before design note / code), 2026-12-10

Role: implementer (Claude Opus). Nothing built, nothing committed. `<data>` = data root. Labels as in AGENTS.md.

## Done (evidence, LOCAL-MEASURED unless labelled)
- Pavilion = OSM way/336297032 `building=kiosk` (no other tags) = release feature f-o3e-default-0000001190
  (INFERRED LoD1 extrusion, roof 7.4 m z, base 2.10). Shape rung: kept LoD1 ("G1 coverage 0.66 < 0.7"); lidar top
  9.56, 116 overhang points outside the footprint.
- GEN-4 build: facade.py draws it as a domestic brick_red box (scale "domestic", 61 m2 < 800; windows, 2 doors,
  cornice); released flat roof at 7.39; ROOF-1 adds an OBSERVED plant_box (the cupola) and a parapet (the eave edge).
- Lidar (frame.npz, LIDAR-1 building rule): a clean pyramid/hip roof, eave about z 6.4 (4.2 m above the plaza),
  apex cells 7.7 (cupola hides the true apex), cupola cells 9.3-9.4 at about (26.3, -199.3); roof plan about 9 x 9 m.
  The lidar roof centre is about 2 m NORTH of the released (OSM) footprint centre (footprint south 2 m has no roof
  points): an OSM/lidar registration offset for this building.
- Paving: the Broadway Square polygon is OSM way/221350779 `place=square` (no surface tag); it is NOT a released
  feature. Inside it: untagged sidewalk ways (US default -> concrete `sidewalk` look) and unclassified ground pockets
  (continue the bordering walk: sidewalk / paving_block). Surrounding sidewalks are tagged `surface=paving_stones`
  (-> grey `o3e.mat.paving_block`); some already have OBSERVED brick facts in the FELLS-7 waterfront file.
- Baseline brick share inside the square polygon (minus kiosk), GEN-4 package: 2.6 % (sidewalk look 83 %, sett 9 %)
  (`<data>/build/tmp/pav1/plaza_gen4.json`, script `eval_plaza.py`).

## Plan (remaining)
design note DESIGN_PAV1.md (+ hash) -> pavilion.py (producer + builder), paving rules + facts in a new module feeding
road.py overrides -> flags in build.py/run.py -> tests test_pav1.py (fail-first on HEAD) -> producer run -> build
o3e_fellspoint_14 into <data>/out/pav1 -> checks -> renders -> one fix round -> PAV-1-final.md.
