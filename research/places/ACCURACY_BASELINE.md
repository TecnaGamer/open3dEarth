# Accuracy baseline: five current builds on one scorecard (ACC-1, 2026-12-09)

**Tool and data.** Tool: `tools/eval/scorecard.py`, documented in `docs/ACCURACY.md`. Every number below is
LOCAL-MEASURED unless marked otherwise.

**Where the inputs live (data root, not the repository).**
- Cards: `<data>/acc1/cards/`, one `*.json`, `*.md` and `*.detail.json` per build.
- Comparisons: `cmp_*.md`.
- Side-by-side table: `table.md`.
- Command: `<data>/acc1/run_acc1.sh`.

**The scorecard reports; it does not gate.** It changes no threshold. The city Edge-of-Pavement layer is
evaluation-only. The leak check passed on every Fells card: the layer's sha256 and file name are absent from the
release manifest, provenance, build report and README.

**Determinism.** A second PIER-1 run gave byte-identical JSON (data sha256 `8abbfb88da458929`).

**Builds.**
- fells6 = FELLS-6, KERB-1 release.
- fells8 = FELLS-8, same release.
- pier1 = PIER-1 level 6.
- gen1 = GEN-1 level 7, PIER-1 release plus `--facade-scale`.
- demo35 = Rotterdam.

Cells show the value and n. "n.s." means n is too small (n < 5), so no interval is stated. 95 % intervals are in
the cards. The [lo, hi] given here are for pier1, or for demo35 where marked.

## 1. Massing, roofs, footprints (lidar: odd-index returns; the Fells shells were fitted on the even half)

| metric | fells6 | fells8 | pier1 | gen1 | demo35 |
|---|---|---|---|---|---|
| building height bias, median of per-building median (m) | +0.065 (1138) [0.053, 0.088] | same | same | same | +0.010 (237) |
| \|height error\|, lidar shells (m) | 0.021 (537) | same | same | same | 0.007 (7) |
| \|height error\|, released boxes (m) | 0.260 (601) [0.240, 0.275] | same | same | same | 0.014 (230) |
| eave / wall-top \|error\|, boxes (m) | 0.385 (451) | same | same | same | 0.016 (222) |
| eave / wall-top \|error\|, shells (m) | 0.026 (463) | same | same | same | 0.019 (7) |
| roof MAE, shells (m) | 0.169 (537) [0.158, 0.191] | same | same | same | 0.439 (7) [0.19, 0.73] |
| roof MAE, boxes (m) | 0.459 (601) [0.416, 0.500] | same | same | same | 0.135 (230) |
| roof shape MAE after removing bias, all (m) | 0.249 (1138) | same | same | same | 0.133 (237) |
| roof form agreement flat/pitched, shells | 0.809 (528) | same | same | same | 0.714 (7) |
| roof form agreement flat/pitched, boxes | 0.526 (570) | same | same | same | 0.854 (226) |
| footprint IoU, release vs lidar building cells | 0.867 (177k cells) [0.860, 0.874] | same | same | same | 0.849 (104k) |
| footprint IoU, package vs release | 0.980 | 0.980 | 0.980 | 0.980 | 0.966 |

## 2. Ground, kerbs, streets, quay

| metric | fells6 | fells8 | pier1 | gen1 | demo35 |
|---|---|---|---|---|---|
| carriageway: median gen - lidar ground (m) | +0.003 (61k cells) | same | +0.003 | same | +0.007 (57k) |
| carriageway MAE (m) | 0.018 | same | 0.018 | same | 0.036 |
| walk: median gen - lidar ground (m) | +0.097 (12.9k) [0.091, 0.102] | same | +0.099 | same | -0.009 (72k) |
| other ground: share off by > 0.3 m | 0.004 | same | 0.002 | same | 0.024 |
| kerb step: package rise - lidar step, median (m) | +0.016 (2109 sides) | same | same | same | no reference |
| kerb step \|error\|, median (m) | 0.032 | same | same | same | no reference |
| kerb edge offset \|d\|, median (m; 0.25 m sampling) | 0.125 | same | same | same | no reference |
| street width released - EoP, per-way median (m), EVAL-ONLY | +0.177 (64 ways) [0.00, 0.28] | same | same | same | no reference |
| street \|width error\|, per-way median (m), EVAL-ONLY | 0.484 (64) | same | same | same | no reference |
| stations within 0.5 m, EVAL-ONLY | 0.574 (1136) | same | same | same | no reference |
| quay band (land <= 4 m from water): median package - lidar (m) | -0.011 (2002) | same | +0.008 (2003) | same | no reference |
| quay band within 0.3 m (no surface = miss) | 0.858 | same | 0.976 | same | no reference |
| pier deck: median package - lidar (m) | -0.782 (2756) | same | +0.001 (2885) | same | no reference |
| pier deck within 0.3 m | 0.360 (2897) | same | 0.975 (2897) | same | no reference |

## 3. Facades, colour, coverage, drive

| metric | fells6 | fells8 | pier1 | gen1 | demo35 |
|---|---|---|---|---|---|
| openings per side, generated / read, median (labelled sides) | 3.85 (4, n.s.) | same | same | 1.14 (4, n.s.) | no labels |
| sides within 0.8-1.25 of read openings | 0.00 (4, n.s.) | same | same | 0.25 (4, n.s.) | no labels |
| window rows exact | 0.25 (4, n.s.) | same | same | 0.50 (4, n.s.) | no labels |
| bay pitch generated - read, median (m) | -3.64 (4, n.s.) | same | same | -1.57 (4, n.s.) | no labels |
| storeys equal to photo read (build-input facts) | 0.710 (31) | same | same | 0.742 (31) | no facts configured |
| shop ground floor equal to photo read (build-input) | 1.000 (26) | same | same | same | no facts configured |
| wall colour CIEDE2000, photo read vs drawn palette, median (build-input) | 6.54 (21) [3.18, 8.01] | same | same | same | no facts configured |
| wall material brick/painted agreement (build-input) | 0.696 (23) | same | same | same | no facts configured |
| buildings drawn from a lidar shell | 0.460 (1179) | same | same | same | 0.020 (354) |
| facade buildings with a photo fact | 0.026 | same | same | same | 0.065 |
| facade storeys from an observed source | 0.140 | same | same | 0.142 | 0.266 |
| facade use from an observed source | 0.022 | same | same | same | 0.893 |
| car-way length with a lidar-measured kerb | 0.781 (117 ways) | same | same | same | no reference |
| ownership: package top = release (+ declared replacements) | 0.9999 | same | same | same | 0.9997 |
| ownership: area differing by > 2 cm (m2) | 28.8 | 28.8 | 28.8 | 28.8 | 131.6 |
| route gaps / steps / obstruction hits | 0 / 0 / 0 | same | same | same | 0 / 0 / 0 |
| game: lane points reached (FELLS-6 zip only) | 0.998 (1398) | n/a | n/a | n/a | n/a |
| game: pier west strip drop over 30 m (m) | 0.90 (2, n.s.) | n/a | n/a | n/a | n/a |

## 4. Before/after flags (`compare`: strict, no tolerance)

- **fells6 -> fells8:** 0 worse, 0 improved. FELLS-8 changed only visual ground edges and the level id; collision
  and every scored field are unchanged.
- **fells8 -> pier1:** 10 improved, 5 worse.
  - Improved: quay deck -0.78 -> 0.00 m; within 0.3 m 0.36 -> 0.98 (beyond the intervals); band within 0.3 m 0.86
    -> 0.98; ground shares > 0.3 m.
  - Worse: ground median offsets of 0.000-0.001 m (carriageway, other, all, walk) and observed feature-height share
    -0.001. All of them are within the intervals.
- **pier1 -> gen1:** 0 worse, 6 improved. The improvements are openings ratio, sides in band, rows exact, bay pitch
  error, storeys exact, and observed storeys. All facade-label metrics have n = 4: not significant.

## 5. Short reading

1. **Massing.** Lidar shells are close to the lidar on the held-out half: median \|height error\| 2 cm, roof MAE
   0.17 m. The released LoD1 boxes are not:
   - +0.26 m median bias;
   - roof MAE 0.46 m;
   - only 53 % agree on flat vs pitched.

   Rotterdam's 3D BAG boxes score 0.01-0.14 m. They are themselves derived from AHN lidar, so that is not an
   independent test.
2. **Ground.** Ground under the carriageway matches the lidar to about 2 cm MAE. Fells walks sit about 0.10 m
   ABOVE the lidar ground. The likely cause (DEDUCED) is the KERB-1 band raise of h on top of a DEM that already
   holds the walk level (KERB-1 residual "DEM's own smeared curb is not removed"). This is the largest systematic
   ground error found.
3. **Kerbs and streets.**
   - Kerb step heights agree with the lidar stations (+1.6 cm median), but only as a same-data check.
   - Released carriageway widths are +0.18 m wide (median per way) against the 2000 city layer, with \|error\|
     0.48 m. This agrees with KERB-1's own +0.09 / 0.56 m on a different estimator.
4. **Quay and piers.** PIER-1 brought them from 0.78 m low (64 % of deck cells off) to 0.00 m (98 % within 0.3 m).
   This is a same-data check: the decks were built from the same lidar document.
5. **Facades.** These are the weakest and least certain dimension.
   - Labelled sides: 4, from one reader. n is too small for an interval.
   - Openings: the generator drew 3.9x too many on the benchmark sides; GEN-1 brings it to 1.1x.
   - Bay pitch: still 1.6 m too small.
   - Photo facts are build inputs, so 71-74 % storeys exact and CIEDE2000 6.5 measure how facts survive the build
     (palette snapping, the storey fit), not independent accuracy.
6. **Coverage.** Coverage is low where accuracy is unknown:
   - Fells: 2.6 % of buildings have a photo fact, and 2.2 % an observed use.
   - Released heights are asserted INFERRED for every building, even where lidar shells replace them in the
     package.

## 6. Caveats

- **Same-flight lidar.** The ground and building references come from the same flight as the release DEM and the
  shells. The odd-half holdout removes fitting bias only.
- **Trees.** Tree canopy over roofs and eaves raises lidar "building" cells. This affects the footprint IoU and the
  roof MAE of small buildings.
- **Optimistic intervals.** Kerb, street and quay intervals treat stations or cells as independent, so they are
  optimistic.
- **Game numbers.** The game numbers are a transcription of a summary, not per-sample data.
- **Rotterdam references.** Rotterdam has no kerb, shore, street or facade-label references configured. Its lidar
  crop covers 237 of 354 buildings.
- **Benchmark labels.** The BENCH-1 side labels needed plan boxes (b1_pkg rule) to exclude courtyard walls. The
  first run without the x bounds counted 336 instead of 212 openings on the west wing.
