# HGT-1 final: building height facts (opt-in `--height-facts`), 2026-12-10

Role: implementer (Claude Opus).
- Nothing was committed or pushed. No GPU, no downloads.
- G6 and lidar_shapes.py are untouched (git diff empty). Attribution terms are untouched.
- Design note and results: compiler/adapters/beamng/DESIGN_HGT1.md. Sections 1-4 were pre-registered with sha256
  67636a5c...7862, hashed at 2026-12-10T05:56:12Z, before any code, build or render, and re-verified unchanged at
  the end.
- Checkpoints: HGT-1-1 to HGT-1-4.
- Private local build: it contains the FELLS-6 PRIVATE photo facts, as in GEN-4.

## Mechanism
- New module compiler/adapters/beamng/height_facts.py. It is the one owner of:
  - the lidar wall-top reduction R and the decision rule (producer `height_facts.py run`);
  - the fail-closed loader;
  - `HeightedRelease`: one scalar moves a building's top ring, in visual and collision; XY and topology unchanged;
  - the ATTR-4 credit path: `facades.buildings[].observed.height` plus credits and sources.
- Hook in build.py (about 12 lines) and run.py (flags `--height-facts` and `--height-facts-sha256`; needs
  `--facades`).
- File format: `o3e-facade-observations@1` with the single fact `height`, in metres above the released base.
  - INFERRED automatic facts only for buildings refused by G6 alone, and only if:
    - the walls are homogeneous: at least 80 % of the measured edge length is within 1.0 m of the median;
    - at least 70 % of the edge length is measured;
    - the building is a single-extrusion release;
    - the value is plausible and not above the lidar top;
    - the gain over the box is more than 1.0 m;
    - the re-extruded box has no lane hits.
  - OBSERVED hand overrides go through the same checks plus agreement with the lidar within 1.0 m.

## Results (LOCAL-MEASURED; DESIGN_HGT1.md section 5)
- Changed: only f-o3e-default-0000000597 (industrial), 10.56 -> 8.10 m (-2.46 m). Its wall-top error went from
  2.45 to 0.44 m and its roof MAE from 2.29 to 1.63 m.
- Refused: 0043 Pendry, 0689 and 1969 (HGT_MULTI_PART; 1969 at 0.79, not retuned); 0136, 0254 and 2101
  (stepped releases).
- B1 Pendry head within 1.0 m of 20.2 m: MISSED, as predicted before the build. The head stays 13.34 m. The Pendry
  is a head (about 20 m) plus a wing (about 8 m) under one id, and a single scalar would raise the wing walls by
  about 12 m.
- B2-B11 met:
  - B2: the wall-top error improves (2.45 -> 0.44 m).
  - B3: the roof is at its target within 0.001 m.
  - B4: only 0597's layout and its 4 tiles differ; collision triangle counts are equal per tile.
  - B5: NOFLAG vs REF and Rotterdam demo35 `diff -rq` are both empty.
  - B6: HGT vs HGT2 `diff -rq` is empty.
  - B7: obstruction 0/6,488 hits, pass; the zip check is ok.
  - B8: triangles +0.118 % for the level, max tile +1.41 %.
  - B9: test_hgt1 28 OK; fail-first on HEAD; related suites OK.
  - B10: no gate changed.
  - B11: the credits are in the report and the README.
- Fix round: the first HGT build failed closed on ROOF-1 R2 (stale roof digest for 0597), a reader this design
  missed. The fix was data only: the roof observations were re-measured on the heighted release with the unchanged
  `roof_elements.measure` (`<data>/build/tmp/hgt1/roof_remeasure.py`); only 0597's record changed.
- Level: `<data>/out/hgt1/o3e_fellspoint_15.zip`, sha256
  16f77d9c712ddcc1841272c5336ff8de9164f525c41807b5d28c95d3253bdda2 (166.6 MB). The compile step took 243.4 s
  (NOFLAG 267.2 s). One earlier attempt was killed by the coordinator's SIGSTOP pause; its timing is invalid.

## Open
1. The Pendry needs a part split (lidar height zones or OSM parts): new mesh authority, so an owner decision.
2. compiler/terms/attribution.json has no reviewed `usgs_3dep` fact_sources mapping. Until it exists, ATTR-4
   attribution on a height-fact level fails closed (FACT_SOURCE_UNKNOWN).
3. `roof_elements.py measure --height-facts` (code), so that the scratch re-measure is not needed. PAV-1 was editing
   roof_elements.py.
4. A rule for stepped releases (scale per level?) is a design question; it was not done.

## Commands (repository root; D=<data>; scripts in `$D/build/tmp/hgt1/`)
```
$D/envs/py/bin/python -I -B compiler/adapters/beamng/height_facts.py run --release <REL> \
  --points $D/derived/lidar1_2026-12-08/work/frame.npz --shapes <PIER-1 shapes> --shapes-sha256 <sha> \
  --route $D/out/gen4/route.json --source-json $D/derived/hgt1_2026-12-10/source_usgs3dep.json \
  --out $D/derived/hgt1_2026-12-10/height_facts.json          # under flock -w 1800 /tmp/o3e-heavy.lock nice -n 19
$D/build/tmp/hgt1/run_hgt1.sh snap failfirst ref noflag rot   # trees, fail-first, REF/NOFLAG, Rotterdam identity
(cd <new_tree> && python roof_remeasure.py ...)               # fix round: roof obs on the heighted release
$D/build/tmp/hgt1/run_hgt1.sh hgtb hgt2b diffs check zipcheck
(cd <new_tree> && python eval_hgt1.py <REL> <height_facts> $D/out/hgt1_noflag $D/out/hgt1 <frame.npz> <shapes> eval.json)
$D/build/tmp/hgt1/render_hgt1.sh $D/out/hgt1
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_hgt1.py
```
Deletable: `$D/out/hgt1_ref`, `hgt1_noflag`, `hgt1_det`, `hgt1_ident`, and `$D/build/tmp/hgt1/{base,new}_tree`.

## Files (uncommitted)
- New: compiler/adapters/beamng/height_facts.py, DESIGN_HGT1.md, compiler/tests/test_hgt1.py,
  handoffs/HGT-1-{1,2,3,4,final}.md.
- Modified (my hunks only; PAV-1 also has hunks in these files): compiler/adapters/beamng/build.py, run.py.
