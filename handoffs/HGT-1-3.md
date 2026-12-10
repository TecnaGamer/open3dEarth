# HGT-1 checkpoint 3 (2026-12-10)

## Done
- compiler/adapters/beamng/height_facts.py (new): read_facts (loader), extrusion test, HeightedRelease, apply,
  credit (ATTR-4 path), readme_lines, producer (edge_tops = reduction R, edge_stats, decide, produce, CLI `run`).
- build.py hook (import, 2 kwargs, `--height-facts needs --facades`, HF.apply after LS.apply, report section,
  HF.credit after fac.generate, README lines); run.py flags `--height-facts`, `--height-facts-sha256`. 14 changed
  diff lines in build.py, all mine (PAV-1 had no tracked edits at snapshot time).
- compiler/tests/test_hgt1.py: 28 tests OK on the working tree; fail-first on HEAD: ImportError (no height_facts).
- Producer run (LOCAL-MEASURED, 3 s): `<data>/derived/hgt1_2026-12-10/height_facts.json` sha256
  fee45330c8482753de7d6be672758b5b1e6693a947b2bc6b46172f66a4fa47b2. 7 candidates (G6-only): 1 fact (0597 industrial:
  box 10.56 -> 8.10 m, homogeneity 0.957); refused: 0043 Pendry HGT_MULTI_PART (homog 0.338, median 11.70),
  0689 MULTI_PART (0.707), 1969 MULTI_PART (0.79), 0136/0254/2101 HGT_RELEASE_NOT_SINGLE_EXTRUSION.
- Concern to report (not a pre-registered bar): 0597's roof has higher interior parts (lidar levels up to about 13 m
  above base); lowering the box to the 8.1 m wall top lowers that roof volume too -> measure roof MAE before/after.

## Running
`<data>/build/tmp/hgt1/run_hgt1.sh` steps ref noflag hgt hgt2 diffs check zipcheck rot (output builds.out).

## Next
Evaluate B2-B8/B11 (eval script), renders of Pendry front and 0597, results into DESIGN_HGT1.md section 5,
HGT-1-final.md.
