# MODEL-1 final: first model pilot, zero-shot opening detection on wall crops (Claude Opus, measurer), 2026-12-09

Nothing committed. No repo code edited. `<data>` = data root. Labels as in AGENTS.md; LOCAL-MEASURED unless marked.
Pre-registration: `handoffs/MODEL-1-1.md`, written before any detector ran. Changes after it are marked POST-HOC.

## 1. Deliverables
- `research/places/auto2/G0_RECORDS.md`: G0 records R1 (OWLv2), R2 (Grounding DINO Tiny), R3 (Windows runtime, with
  the bundled NVIDIA binaries) and R4 (crops).
  - Both weights cards say `license: apache-2.0` at the pinned revision (PUBLISHED).
  - Training-data reach is UNPROVEN.
  - **U1 only**, under user decision item 2. U2-U6 are undecided, which means not eligible. No pilot output may enter
    a build.
- Scripts, in `<data>/model1/scripts/`:
  - `m0_crops.py` builds the crops;
  - `w_detect.py` is the Windows GPU job;
  - `m1_facts.py` turns detections into facts and scores them.
- Outputs, in `<data>/model1/work/`:
  - `manifest.json` (crop sha256s);
  - `det/det_{owlv2,gdino}_run{1,2,3}.json`;
  - `pred_*.json` and `results.json`.
  - The crops are PRIVATE (derived from CC BY-SA photos) and stay on the LAN.
- Windows LAN PC (`<win-ip>`):
  - models are in `C:\open3d\models\owlv2-base-patch16-ensemble_cfd3195b` and
    `C:\open3d\models\grounding-dino-tiny_a2bb814d`, with a `SHA256SUMS` file;
  - crops and detections are in `C:\open3d\data\model1`.
  - `C:\open3d` is now 4.71 GB in total (limit 8 GB). No `job.txt` was left behind.

## 2. Weights (sha256 pinned)
- OWLv2 `google/owlv2-base-patch16-ensemble`, rev `cfd3195b`, `model.safetensors` sha256 `e1e130b9...99e7`.
  - Copied from the local DEMO-11 copy.
  - The hash equals the Hub LFS hash at that revision, and the Windows-side hash matches.
- Grounding DINO Tiny `IDEA-Research/grounding-dino-tiny`, rev `a2bb814d`, `model.safetensors`
  689,359,096 bytes, sha256 `1a2412ef...42f3`.
  - Downloaded into an empty directory with revision-pinned URLs. Safetensors only; no pickle files.
  - The hash equals the Hub LFS hash.
  - New download: 0.69 GB. Size estimate made first: 1.32 GB for both models.

## 3. Setup (as pre-registered)
- **Buildings:** the 29 AUTO-1 hand-read buildings, minus the private building: dev 20, held-out 9.
  - The held-out set is AUTO-1's `split_of` test set. **It is not a fresh holdout under FINAL 8.2**: one reader, and
    AUTO-1 had post-hoc steps that saw 2 test buildings. Every number below is dev-grade evidence.
- **Pose and crop source:**
  - Stratum R: REG-1 R5 poses on R5-accepted panoramas whose R5 gate passed. 13 buildings, 3 of them held-out.
  - Stratum A, used where no R view exists: AUTO-1 variant-B gated views. Association is unverified. 10 buildings.
  - No usable view: 6 buildings.
  - Crops: 40 px/m, up to 3 views per building, 40 wall crops in total.
  - Negatives: 18 above-roof crops. Each has a classical sky share of at least 0.9.
- **Detectors:** zero-shot, fp32, batch 1, on the RTX 3060.
  - Queries: window, door, shop window and storefront.
  - Thresholds: OWLv2 score >= 0.15. Grounding DINO box threshold 0.30, text threshold 0.25.
  - Fixed rules turn the boxes into floors, bays, bay spacing and shop. The rules are in MODEL-1-1.md.
- **Guards:**
  - busy check before each job and every 5 s during it; none was triggered;
  - job note written during each job;
  - VRAM fraction 10/12;
  - BelowNormal priority.
  - Every job took under 25 s.

## 4. Results
Held-out has n = 9 buildings and is not fresh. Dev has n = 20.

**Floors (exact match)**

| Arm | Held-out accepted (cov) | Held-out end-to-end | Dev accepted (cov) | Dev end-to-end |
|---|---|---|---|---|
| OWLv2 | 0.57 (0.78) | 0.67 | 0.69 (0.80) | 0.75 |
| Grounding DINO | 0.00 (0.56) | 0.44 | 0.14 (0.70) | 0.30 |
| Grounding DINO argmax, POST-HOC | 0.20 | 0.56 | 0.69 | 0.75 |
| Regional prior (LOO) | 0.78 | n/a | 0.65 | n/a |
| Geometry prior (eave) | 0.75 (0.89) | n/a | 0.58 | n/a |

**Bay spacing (median absolute error, m)**

| Arm | Held-out accepted (cov) | Held-out end-to-end | Dev accepted (cov) | Dev end-to-end |
|---|---|---|---|---|
| OWLv2 | 0.49 (0.83) | 0.59 | 0.21 (0.82) | 0.21 |
| Grounding DINO | no coverage | 0.17 (all prior) | no coverage | 0.22 |
| Grounding DINO argmax, POST-HOC | no coverage | 0.17 (all prior) | 0.21 | 0.21 |
| Regional prior (LOO) | 0.17 | n/a | 0.22 | n/a |
| Geometry prior (eave) | n/a | n/a | n/a | n/a |

**Shop**

| Arm | Held-out | Dev |
|---|---|---|
| OWLv2 | 7/7 correct on the buildings it covered, including the 1 non-shop building; balanced accuracy 1.00 | balanced accuracy 0.95 |
| Grounding DINO | balanced accuracy 0.92 | balanced accuracy 0.82 |
| Regional prior (LOO) | balanced accuracy 0.50 | balanced accuracy 0.50 |

- **Gates (FINAL 8.2, not weakened). No arm passes any evaluable gate.**
  - Floors needs exact >= 0.8: OWLv2 0.57 and Grounding DINO 0.00 on held-out. **FAIL.**
  - Bay spacing needs median error <= 0.3 m: OWLv2 0.49 m on held-out. **FAIL.** Grounding DINO has no coverage.
  - Bays (exact count) is **NOT EVALUABLE**: 2 held-out buildings have truth, and neither got a prediction.
  - Shop is **NOT EVALUABLE**: there is 1 non-shop building in held-out and 1 in dev; the gate needs at least 5. This
    was known before the run.
  - Instance precision and recall of openings are **NOT EVALUABLE**: there are no per-opening labels.
- **End-to-end against the prior (building-clustered bootstrap, 2,000 resamples, seed 0):**
  - OWLv2 floors on held-out, against the regional prior: -0.11, CI [-0.44, +0.22].
  - OWLv2 floors on held-out, against the geometry prior: -0.25, CI [-0.63, +0.25].
  - OWLv2 bay spacing on held-out: 0.27 m worse, CI [-0.54, -0.02]. **This is significantly worse.**
  - Dev floors: +0.10, CI [-0.15, +0.35].
  - No promotion condition is met.
- **Registration matters (dev, OWLv2 bay spacing):**
  - stratum R: median error 0.18 m (n = 6);
  - stratum A: 0.99 m.
  - On held-out, stratum R has n = 2 (0.12 m and 0.78 m), which is too small for any claim.
- **Hallucination on the sky negatives:**
  - OWLv2: 0 of 18 crops had a detection, and 0 raw boxes reached 0.15.
  - Grounding DINO: **18 of 18** crops kept a whole-crop "shop window" box (49 raw boxes).
  - On wall crops, Grounding DINO often merged phrases into one label (for example "a window a shop window"). Under
    the pre-registered substring rule those became shopfronts, so it found almost no windows.
  - Grounding DINO with these prompts and thresholds is unusable zero-shot. The POST-HOC argmax relabelling fixes dev
    floors but not held-out, and is not a pre-registered result.
- **Determinism:**
  - For each arm, 3 separate GPU processes gave byte-identical raw detections (full float JSON) and byte-identical
    canonical facts (sha256 equal).
  - Rebuilding the crops gave a byte-identical manifest.
  - This is **not** a full gate R. Registration was not rerun, no package was built, no faults were injected, there
    was no CPU/GPU cross-check, and only one environment was used.

## 5. Cost (LOCAL-MEASURED unless marked)
- **GPU (RTX 3060, fp32, batch 1):**
  - per image p50 0.29 s, p95 0.30-0.35 s, first image about 0.6-0.7 s;
  - model load 2.5-2.8 s;
  - 58 images in about 17 s per run.
- **Memory:**
  - peak VRAM allocated: 0.83 GB (OWLv2) and 2.1 GB (Grounding DINO); reserved 0.9 and 4.4 GB;
  - peak RSS on Windows: 1.4 and 1.7 GB.
- **Crops (Linux CPU, 2 threads, nice 19):** 2.8 s for all 27 buildings, peak RSS 163 MB.
- **Per building (ESTIMATE):**
  - detection: about 0.45 s of GPU time (1.5 views);
  - crops: about 0.1 s of CPU time;
  - registration: REG-1 R5 took 20-25 s of CPU per panorama, with 47 % accepted. It dominates, at about 25-50 s per
    building.
  - For 1,000 buildings: about 8 min of GPU, and about 7-14 CPU-hours for registration (ESTIMATE).
  - The model is not the cost bottleneck.

## 6. Does this justify scaling? No.
- Neither detector met a gate on held-out. OWLv2 end-to-end did not beat the priors, and on bay spacing it was
  significantly worse.
- The positive dev signal only appears on registered (stratum R) crops. Held-out has only 3 such buildings: n is far
  too small to support any claim.
- **Next, in order:**
  1. A fresh held-out set (S0a method, two readers of different families) with at least 5 non-shop buildings.
     Registered views only.
  2. Per-opening box labels on a crop sample, so instance precision and recall can be measured.
  3. Keep OWLv2 as the seed detector: it is deterministic, cheap and had zero sky hallucinations.
  4. Drop zero-shot Grounding DINO unless its prompts are reworked on dev and rerun on a fresh holdout.
  5. Fix the association problem (REG-1 next steps) before any scale-up.

## 7. Caveats
- One reader's labels, two streets, one non-shop building per split.
- Stratum A crops can show the wrong wall.
- Stratum R crops still span parts of neighbouring facades: in the 0743 sample, two houses are visible.
- The private building was excluded everywhere: no crops, no copies, no scores.
- Thresholds are the pre-registered zero-shot values; nothing was tuned on dev.
- I viewed one dev crop before running (sanity check) and one dev overlay after.
