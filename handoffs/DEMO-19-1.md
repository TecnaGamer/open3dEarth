# DEMO-19 checkpoint 1: inputs read, plan (observer+implementer, opus)

## Done
- Read AGENTS.md, facade.py (`load_observations`, `_plan`, `_observe`, layout code), DESIGN.md 15/15.1/17,
  research/demo-16-photo-poses.md, handoffs/DEMO-14b-final.md, DEMO-12-3 (GT used city textures: not reused).
- Visibility ranking: `<data>/derived/demo14_shapes_2026-12-07/work/table.txt` (rank 1-10: 02469, 02551, 02679,
  02614, 02364, 02352, 02516, 02673, 02349, 02479; then 02480, 02477, 02585, 02481, 02695 ...).
- Photos: manifest 382 records, 330 images on disk (2048 px; panos 2025, perspective 2015/2019/2020).
- demo12 obs file: 354 OPEN construction_year (BAG) + 110 PRIVATE bay_m (city texture).

## Plan
1. Identification sheets (scratchpad / `<data>/demo19/work`, never the repo): per target building, photos near it,
   a view toward the building (pano reprojection or perspective photo) next to a flat-colour render of the released
   model from the Mapillary position, buildings labelled. Identify by eye (neighbours, roof outline, order).
2. Read facts by eye per building; record image ids; leave out unsure ones.
3. If needed: narrow opt-in fact(s) (e.g. balconies, window bands) in facade.py with tests; no rng draw when absent.
4. Merge into `<data>/derived/demo19_facade_obs_2026-12-07/facade_observations.json`; build out/demo19 with demo17
   flags; package check; before/after renders; honest comparison.

## Continuation
Next: write `<data>/demo19/scripts/sheets.py`, view sheets for the top-10 buildings.
