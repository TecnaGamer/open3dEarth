# ACC-1 final: one accuracy scorecard for built BeamNG packages, 2026-12-09

**Run context.** Role: designer and implementer (evaluation tooling). Model: Claude Opus. Nothing committed, no
GPU. Generator, gates, facade.py, place_evidence.py, terms and roof code were not edited. `<data>` = the data root.
Labels as in AGENTS.md. Checkpoints: ACC-1-1.md (design), ACC-1-2.md (code).

## Files (uncommitted, all mine)

New in the repository:
- `tools/eval/scorecard.py` (score / compare / table);
- `tools/eval/DESIGN_SCORECARD.md` (design note, written before the code);
- `docs/ACCURACY.md`;
- `compiler/tests/test_acc1.py` (21 tests);
- `research/places/ACCURACY_BASELINE.md`;
- `handoffs/ACC-1-{1,2,final}.md`.

The data root holds no repository files:
- reference files `<data>/acc1/refs/` (`config_fells.json`, `config_rotterdam.json`, `facade_labels_fells.json`
  (PRIVATE, one reader), `game_fells6.json` (transcribed from handoffs/FELLS-6-gametest.md));
- cards and comparisons in `<data>/acc1/cards/`;
- the run script `<data>/acc1/run_acc1.sh`.

## What it does

**Metrics.** 61-69 metrics per build across 12 dimensions:
- ownership;
- footprint;
- building;
- roof;
- ground;
- kerb;
- street;
- quay;
- facade;
- colour;
- coverage;
- drive.

**What each metric record carries, and what the validator refuses.** Each record carries:
- an evidence label;
- n, and a population where one applies;
- an uncertainty: a bootstrap, a 16 m block bootstrap, a Wilson interval, `exact`, or `n_too_small` when n < 5;
- a licence class (`EVALUATION-ONLY` is marked);
- independence: independent, held-out, same-data, build-input or consistency;
- a reference;
- a one-line `raise_confidence`.

The validator refuses a bad label, a bad n (negative, non-integer, above its population, or with a value at
n = 0), an interval stated for n < 5, and an unmarked evaluation-only metric.

**Other guarantees.**
- **Leak check.** The sha256 and file name of each EVALUATION-ONLY reference must be absent from the release
  manifest, provenance, build report and README (OK on all Fells cards).
- **Compare.** Per-metric delta, `worse` with no tolerance, and `beyond_uncertainty`.
- **Determinism.** The output is deterministic: a repeat PIER-1 run was byte-identical, data sha `8abbfb88da458929`.

## Results (detail in ACCURACY_BASELINE.md)

- **Lidar shells.** \|height error\| 0.021 m, roof MAE 0.17 m. The released LoD1 boxes have bias +0.26 m, roof
  MAE 0.46 m and flat/pitched agreement 0.53.
- **Footprints.** Footprint IoU against the lidar 0.867 (Fells) and 0.849 (Rotterdam).
- **Ground.** Carriageway ground MAE 0.018 m.
- **Fells walks 0.10 m above the lidar ground (new finding).** The likely cause (DEDUCED) is the KERB-1 raise added
  on top of a DEM that already holds the walk.
- **Kerbs and streets.** Kerb step +0.016 m (same data). Street width against the EoP layer (EVAL-ONLY) +0.18 m
  median, \|error\| 0.48 m (64 ways).
- **Quay and pier.** Pier deck -0.78 m (fells6/8) -> 0.00 m (pier1/gen1); within 0.3 m 0.36 -> 0.98.
- **Facades.** n = 4, too small: openings ratio 3.85 -> 1.14 with GEN-1, bay pitch -3.6 -> -1.6 m. These numbers
  reproduce GEN-1's own side tables exactly.
- **Photo facts (build inputs).** Storeys exact 0.71 / 0.74; wall CIEDE2000 6.5.
- **Comparisons.**
  - fells6 -> fells8: 0 worse.
  - fells8 -> pier1: 10 better, 5 worse. Every worse flag is a ground median change of 0.000-0.001 m or a
    coverage share change of 0.001, all inside the intervals.
  - pier1 -> gen1: 6 better, 0 worse.

## Tests and fail-first

- `compiler/tests/test_acc1.py`: 21 OK. test_auto1 is also OK (scorecard imports auto1_facts).
- Deliberately invalid fixtures, all detected:
  - a shifted footprint gives IoU 70/130 and is flagged worse;
  - a building raised by 1 m gives +1.0 m bias and 0 shape error;
  - an out-of-range n is refused (n = -1, n = 1.5, bool, above the population);
  - an unmarked evaluation-only metric is refused;
  - a leaked EoP sha in a manifest gives assertion ok = false;
  - a duplicate metric id is refused;
  - a changed metric definition is refused in compare.
- **Fail-first on my first version.** `make_metric` used int(n), so n = 1.5 silently became 1. The test failed
  (1 of 21) and the code was fixed.
- **Bugs found on real data before the final run.**
  - The package footprint rule used physics materials: buildings and roads share `concrete`. It was refused at
    first, then gave IoU 0 because the release terrain has holes under buildings. It now uses height >= 2 m above
    the filled non-building release surface.
  - BENCH-1 sides needed x bounds to exclude courtyard walls (336 -> 212 openings on the west wing).
  - Missing-reference stubs now carry the same ids, units and directions as the measured metrics.
- `python3 tools/check_public_text.py` is clean on every file I wrote.

## Caveats (not dropped)

- **Same-flight lidar.** The ground and building lidar is the same flight as the DEM and the shells. The odd-half
  holdout removes fitting bias only.
- **Not independent.** The kerb, quay and photo-fact scores are same-data or build-input checks.
- **Rotterdam boxes.** The Rotterdam boxes come from 3D BAG, which is derived from AHN, so they are not an
  independent test.
- **One reader.** The facade labels come from one reader with n = 4 read sides. The market-hall side is the side
  holding its longest wall (assignment rule DEDUCED).
- **Optimistic intervals.** Kerb, street and quay intervals treat stations or cells as iid (each record has a note
  saying so).
- **Material mapping.** Render is counted as "painted" (DEDUCED).
- **Footprint IoU.** It counts tree canopy and eaves as lidar building cells.
- **Game numbers.** They are a transcription of a summary; only the FELLS-6 zip matches by sha256.
- **Not covered.** No Rotterdam kerb, shore, EoP or label references. A census-scale facade label set, a second
  reader and held-out facts are the next steps for confidence.

## Exact commands (repository root)

```
D=<data>   # the data root
$D/acc1/run_acc1.sh fells6 fells8 pier1 pier1b gen1 demo35 compare     # heavy steps inside under the lock
# one card by hand (what the script runs):
flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000 env OMP_NUM_THREADS=2 \
  O3E_TEST_TMP=$D/build/tmp $D/envs/py/bin/python -I -B tools/eval/scorecard.py score --build $D/out/pier1/beamng \
  --release $D/out/pier1/compile/releases/342b8ba885c142ee59d39797104897ab55180ba8a2759dda42cc6d0f749480c4 \
  --shapes $D/derived/pier1_2026-12-09/shapes/building_shapes.json --config $D/acc1/refs/config_fells.json \
  --data-root $D --out $D/acc1/cards/pier1.json --md $D/acc1/cards/pier1.md --detail $D/acc1/cards/pier1.detail.json
$D/envs/py/bin/python -I -B tools/eval/scorecard.py compare $D/acc1/cards/fells8.json $D/acc1/cards/pier1.json \
  --out $D/acc1/cards/cmp_fells8_pier1.json --md $D/acc1/cards/cmp_fells8_pier1.md
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_acc1.py
```

Release dirs:
- fells6/fells8: `<data>/out/kerb1/run2/releases/fc705d18...`;
- pier1/gen1: `<data>/out/pier1/compile/releases/342b8ba8...`;
- demo35: `<data>/out/reg4/rot/releases/da5521ef...`.

One scorecard run takes about 45 s CPU and under 3 GB.

## Next (suggested)

1. Fix or confirm the 0.10 m walk offset. It is a compiler/KERB owner question: subtract the DEM's own curb before
   raising.
2. Label 20+ facade sides with a second reader of another family. Score facts held out of a build.
3. Add Rotterdam references (BGT kerb lines evaluation-only, AHN held-out ground).
4. Run the scorecard on the ROOF-1/GEN-2/GEN-3 builds and attach the compare output to their hand-backs.
