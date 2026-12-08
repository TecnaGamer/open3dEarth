# DEMO-12 checkpoint 5: scored; most image facts FAIL their bars; observation file written; build running

## Thresholds (frozen before scoring)
`<data>/demo12/work/thresholds.json` (+ .sha256), set on NON-GT walls only (explore_0..2.png). Colour calibration
`calib.json` from non-GT buildings: sun azimuth ~135 deg at capture; shadow gain RGB (2.23, 2.27, 2.05), 70 buildings.

## Scores vs gt_v1 (LOCAL-MEASURED, 36 walls, 20 readable; `score_v1.json`)
| fact / source | result | bar | verdict |
|---|---|---|---|
| wall gate: unreadable rejected | 12/16 = 0.75 (readable kept 18/20) | 0.80 | FAIL |
| colour family, city v1 | 6/21 = 0.29 | 0.75 | FAIL |
| material, city v1 | 5/21 = 0.24 | 0.80 | FAIL |
| material class, city v3 (2nd attempt, labelled) | 6/13 = 0.46 | 0.80 | FAIL |
| floors exact: city / OSM levels / 3DBAG bouwlagen | 2/5, 0/1, 1/9 (within 1: all) | 0.80 | FAIL |
| bays exact, city | 7/10 (answers on 10 of 16) | 0.70 | PASS (at the bar, n=10) |
| window proportion within 0.12 | 4/6 | 0.70 | FAIL |
| shop: city / BAG winkelfunctie / OSM POI | acc 0.73/0.77/0.71, precision 0.5/0.5/0.33 | 0.85 + 0.80 | FAIL |
| frame light/dark, city | 0/12 (says dark; GT all light) | 0.80 | FAIL |

Why colour fails (visual, LOCAL-MEASURED): the aerial texture is hazy: lit brown brick reads pale greige
(L* 78-85, C* 4-8), shadowed brick reads neutral grey; the v1 "brighter half" rule picked white trim. A mapping from
texture colour to real colour needs paired texture/photo samples (photo poses are off, DEMO-11).
3DBAG b3_bouwlagen (= the release `floors`) is +1 against in-plane window rows on 8 of 9 GT walls.

## Observation file (data root)
`<data>/derived/demo12_facade_obs_2026-12-07/facade_observations.json`: construction_year from BAG bouwjaar (OPEN,
register value) on 354 buildings; bay_m (PRIVATE, city texture) on 110. Nothing else passed.
