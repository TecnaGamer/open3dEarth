# AUTO-1 final: automatic building facts, scaling audit, model survey (Claude Opus), 2026-12-09

`<data>` = the data root. Nothing committed. No adapter code edited. Labels as in AGENTS.md. Checkpoint with the
pre-registration: AUTO-1-1.md.

## Deliverables (repo, uncommitted; all pass tools/check_public_text.py)
- `research/places/SCALING.md`: audit of each part of generation (GENERAL, PARAMETERISED or PLACE-SPECIFIC), with
  the hand work a new neighbourhood needs.
  - The file:line inventory came from a read-only sub-agent of the same family (not independent).
- `research/places/AUTO_FACTS.md`: report in the 11-section template. Contents:
  - pipeline design and stage owners;
  - the building-association problem and the S0 registration design;
  - data-derived regional priors (4.3);
  - results, and which facts are automatable, need a model, or need a human.
- `research/places/auto2/claude-r1.md`: the Claude Round 1 survey for the AUTO-2 brief (5 questions). It was written
  without reading any Codex output.
  - Licence and size rows were read from the Hugging Face and GitHub APIs on 2026-12-09. Only the SigLIP card text
    was read in full.
  - Section 6 lists what could not be verified.
- `tools/eval/auto1_facts.py`: harness, standard library only.
  - Ground truth is the canonical photo facts. CIEDE2000 is checked against published Sharma pairs.
  - Scores per fact: precision and recall with abstention, majority baseline, and a deterministic dev/test split.
- `tools/acquire/facade_facts.py`: classical extractor (numpy + Pillow). Stages: view selection with 2D occlusion,
  heading refinement, wall rectification, gate, extraction, fusion, conversion to observation facts.
- `tools/acquire/facade_facts_model.py`: SigLIP zero-shot extractor. Fast tokenizer file, safetensors,
  `local_files_only`.
- `compiler/tests/test_auto1.py`: 12 tests, OK with `envs/py`, `-W error`. Synthetic panorama fixture.
  - Fail-first: `houses.bays: 0` was silently accepted by the first harness version. The test caught it and the
    harness now fails closed.
  - Invalid fixtures are refused: wrong heading, sky-only image, occluded view, camera behind the wall, bad truth
    values, wrong kinds.

## Data root
- `<data>/auto1/scripts/a0..a4`, `<data>/auto1/work/`:
  - geom.json (2,191 posed photos in the PLACE-3 frame);
  - crops_{A,B} (PRIVATE, from CC BY-SA photos);
  - diag, pred_*, scores.json, table_{dev,test,all}.txt.
  - `old_v0/` holds the first run, which had the white-as-sky bug.
- Model: `<data>/cache/models/siglip-base-patch16-224/`.
  - revision 7fd15f06, `license: apache-2.0`, 779 MB, safetensors only;
  - SHA256SUMS and MANIFEST.json (URL, licence, hashes). The safetensors hash equals the Hub LFS hash.
  - Total downloaded: 0.78 GB.
- OWLv2 was already local (DEMO-11) and was not rerun.

## Result (LOCAL-MEASURED; 31 hand-read buildings, test split 10)
- **No extractor met a pre-registered bar, and none beat the leave-one-out regional prior.**
  - Colour CIEDE2000 median: 27 (classical, 45 % coverage) against 12 (prior).
  - Floors exact: 0.22 (classical) against 0.64 (eave-height prior) and 0.71 (regional prior).
  - Shop: calibrated SigLIP P 1.0, R 0.75, coverage 0.88, against a 0.92 majority.
- **Bottleneck: association.** 71 of 100 candidate views had sky where the pose put the wall, and 12-13 of 31
  buildings had no readable view.
  - The heading refinement found only weak peaks.
  - On a synthetic panorama with a correct pose, the extractor is right on colour, floors, bays and shop.
- **Automatable now:** floors from eave height, and regional priors from any measured sample.
- **After registration (HYPOTHESIS):** colour, floors and bays, shop.
- **Need a model plus more labels:** cornice, shutters, awning, frame, arches.
- **Need a human:** landmark massing, shopfront paint schemes, hoods, stoops, dormers, and second-reader ground
  truth.

## Machine (LOCAL-MEASURED)
- 16 threads, 62 GB RAM, heavy shared use: 43 GB swap, load 23.
- AMD RX 7900-class GPU, no ROCm torch, so everything ran on CPU.
- Runs: 2 threads, nice 19, flock `<data>/auto1/heavy.lock`. Extraction 12-18 s; SigLIP about 20 s.

## Caveats
- One reader's labels, two streets, class imbalance. n = 10 on test.
- Post-hoc steps:
  - `classical-v2` and the SigLIP calibration were designed after dev results;
  - a 6-crop sheet viewed before v2 included 2 test buildings.
  The clean rows are v1 and uncalibrated SigLIP.
- The SigLIP prompts were written before scoring, but were not in the AUTO-1-1 checkpoint.
- Ground-truth material is inconsistent: FELLS-3 had no `painted` class.
- The geometry and pose prep reuses FELLS-4's wall table; its output files carry no address fields.
- The sub-agent audit and my survey share one model family. The AUTO-2 Codex round is the independent check.

## Next
1. E1: 6-DoF pose refinement against rendered released walls (AUTO_FACTS.md 4.2, 8).
2. Rerun the harness after E1.
3. E4: a second annotator of another model family.
4. Prototype regional priors (4.3), with a cross-region test.
