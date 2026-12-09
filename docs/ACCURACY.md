# How accurate is the generator? The accuracy scorecard

One tool, `tools/eval/scorecard.py`, measures a built BeamNG package against real-world references and reports the
error per dimension. Design note: `tools/eval/DESIGN_SCORECARD.md`. Current numbers:
`research/places/ACCURACY_BASELINE.md`.

The scorecard **reports**. It is not a gate, it changes no threshold, and nothing it reads from an
evaluation-only source is ever fed to a build.

## What every number carries

Each metric record (JSON) has:
- `value`, `unit`, `stat` (median, share, IoU, ...), and `better` (`lower`, `higher`, `lower_abs` = closer to 0,
  `target_1` = a ratio that should be 1).
- `n` and `n_unit` (buildings, 1 m cells, station sides, labelled sides, ...). Optionally `population`, the number
  of candidates n was drawn from.
- `uncertainty`, one of:
  - a 95 % bootstrap interval (1000 resamples; seed fixed per metric id);
  - a block bootstrap over 16 m blocks, for cell metrics, because neighbouring cells are correlated;
  - a Wilson interval, for shares;
  - `exact`, for deterministic counts;
  - `n_too_small` when n < 5. No interval is stated then.
- `evidence`: PUBLISHED, LOCAL-MEASURED, DEDUCED or ESTIMATE (AGENTS.md labels).
- `source_class`:
  - OPEN: an open reference;
  - PRIVATE: photo-derived, kept under the data root;
  - EVALUATION-ONLY: no usable licence; used only to score, never as a build input;
  - BUILD: the build's own reports.
- `evaluation_only` (true only for EVALUATION-ONLY).
- `independence`, one of:
  - `independent`: the reference was not used to build;
  - `held-out`: the other half of the same lidar flight;
  - `same-data`: the build used the same measurement;
  - `build-input`: the reference is itself an input, so the score measures how faithfully facts reach the build;
  - `consistency`: the package against its own release or reports.
- `reference`: what the number is compared with.
- `raise_confidence`: one line on what would make the number more trustworthy.
- `status`: `ok`, `no_reference` (no reference configured for this place), `refused` (inputs disagree; reason in
  `note`) or `not_applicable`. Missing references are listed, never dropped.

Records are validated before they are written. The tool exits non-zero on any of these:
- a missing or unknown label;
- n negative, not an integer, or larger than its population;
- a value with n = 0;
- an interval stated for n < 5;
- an EVALUATION-ONLY source without the mark.

## Dimensions and how each is measured

| dimension | metrics | reference | how |
|---|---|---|---|
| ownership | top_surface_match, undeclared_mismatch_m2 | release collision plus the replacements the build report declares (lidar shells, dropped trees, water surfaces) | z-buffer of the package collision at 0.25 m (what a ray from above hits) against the expected surface; match within 2 cm |
| footprint | package_vs_release_iou, release_vs_lidar_iou, lidar_support_median | release footprints; lidar building cells (LIDAR-1 rule L1, inside the lidar crop) | plan rasters at 1 m in a 3 m zone around released buildings |
| building | height_bias_m, height_abs_m, eave_abs_m (all, .shells, .boxes) | lidar, odd-index returns (held out from the shells, which were fitted on the even half) | per building: median(gen - lidar) over interior 1 m cells; eave = cells 0.5-1.5 m inside free (non-party) walls |
| roof | mae_m, shape_mae_m, form_agreement | as building | MAE; MAE after removing each building's bias; flat/pitched (> 30 % of cells steeper than 15 deg, same rule both sides) |
| ground | {carriageway, walk, other, all}_{median_m, mae_m, share_gt_0.3m} | lidar class-2 returns, odd index | 1 m cells away from buildings; class from the release surface on top |
| kerb | step_error_m, step_abs_error_m, edge_offset_abs_m | kerb_obs lidar stations (KERB-1) | largest rise in the package profile within +-1.5 m of the lidar edge |
| street | width_error_median_m, width_abs_error_m, width_within_0.5m | city Edge of Pavement polygons: **EVALUATION-ONLY** | cross-section at each kerb_obs station through the released carriageway and through the EoP union; per-way medians |
| quay | band/deck median and share within 0.3 m | shore_obs lidar cells (PIER-1) | package top at each band and deck cell; a cell with no surface (water) counts as a miss |
| facade | openings ratio, within 0.8-1.25, rows exact, bay pitch error | hand-read labels (one reader; BENCH-1, GEN-1) | per side (outward normal N/E/S/W; optional plan box for building parts), the GEN-1 eval_layouts rule |
| facade / colour | floors_exact, shop_agreement, wall_de2000_median, material_agreement | photo facts (FELLS-3/4), which are also build inputs | build report fields against AUTO-1 canonical facts; colour = palette sRGB of the drawn wall, CIEDE2000 |
| coverage | building footprint/height OBSERVED, lidar shells, facade fields observed, photo facts, kerb lidar length | release assertions and build report sources | shares |
| drive | route gaps/steps/max dz, obstruction hits, game.* | check report; game reports only when their zip sha256 equals this build's zip | counts |

The evaluation-only leak check is an assertion in the output. It confirms that the sha256 and file name of every
EVALUATION-ONLY reference are absent from four files:
- the release manifest;
- the release provenance;
- the build report;
- the README.

## Running it

From the repository root. Heavy runs go under the project lock: `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19
prlimit --as=8000000000`, 2 threads, `python -I -B`.

```
python -I -B tools/eval/scorecard.py score --build <out dir> --release <release dir> --shapes <building_shapes.json> \
  --config <config.json> --data-root <data> --out card.json --md card.md --detail detail.json
python -I -B tools/eval/scorecard.py compare before.json after.json --out cmp.json --md cmp.md
python -I -B tools/eval/scorecard.py table a.json b.json ... --names a,b,... --md table.md
```

- `--shapes` is required when the build used lidar shells. Its sha256 must equal the one in the build report.
- The config (`o3e-scorecard-config@1`) names the reference files of a place, with their licence class. The paths
  are relative to the data root. See the module docstring.
- The configs and label files used for the baseline live under `<data>/acc1/refs/`. They are not in the
  repository: some are photo-derived (PRIVATE) and some are evaluation-only.

A comparison gives, for every metric:
- the delta (B - A);
- `worse`: strictly worse in the metric's own direction, with no tolerance;
- `beyond_uncertainty`: true when both 95 % intervals exist and do not overlap.

It also lists metrics present in only one card. The `data` part of a card (metrics and assertions) is sorted, has no
timestamps, and is hashed (`data_sha256`). Two runs on the same inputs give byte-identical JSON.

## Limits (read before quoting a number)

- **Same-flight lidar.** The ground and building references come from the same lidar flight as the release DEM and
  the shells. The held-out half removes fitting bias, not survey bias.
- **Labels that are also inputs.** Photo facts and kerb/shore measurements are build inputs. Their scores show how
  faithfully the facts reach the build, not independent accuracy.
- **One reader.** The facade labels come from one reader with no second reader, and n is small. Most facade metrics
  say `n too small`.
- **Footprints and trees.** Footprint IoU counts overhanging trees and eaves as lidar "building" cells.
- **Optimistic intervals.** Kerb, street and quay intervals treat stations or cells as independent, so they are too
  narrow (each such record has a note saying so).
- **Game numbers.** Game numbers are transcribed from the game-test report summary (`o3e-game-report@1`). No
  per-sample data is on disk.
