# MODEL-1 checkpoint 1: pre-registration (Claude Opus, measurer), 2026-12-09

Written before any detector ran on any crop in this task. `<data>` = data root. Nothing committed.
Scripts and outputs: `<data>/model1/` (scripts, work). Remote: `C:\open3d` on the Windows LAN PC (`<win-ip>`).

## Done so far
- Read AGENTS.md, both 2026-12-09 directives, FINAL.md 4, 5, 8.1, 8.2, 8.5, AUTO-1, REG-1, WIN-1 and TORCH-1 finals.
- Windows PC checked (read-only): no busy signal, RTX 3060 12 GB idle, C:\open3d 3.39 GB, no job.txt.
- G0 primary sources read: OWLv2 card at rev cfd3195b (local copy, `license: apache-2.0`); Grounding DINO Tiny
  card at rev a2bb814d (Hub, `license: apache-2.0`, safetensors 689,359,096 bytes, LFS sha256 1a2412ef...42f3);
  upstream GroundingDINO repo licence Apache-2.0 (GitHub API); Windows venv dist-info licence fields.

## Frozen design (not changed after this point; any change is reported as post-hoc)
**Buildings:** the AUTO-1 hand-read set minus the private building's two feature ids. Split = AUTO-1 `split_of`
(dev 19, held-out 10 minus 1 private = 9). This is NOT a fresh holdout in the FINAL 8.2 sense (one reader, AUTO-1
post-hoc steps, 2 test buildings seen). Results are dev-grade evidence only.

**Crops (registration source, per building, first that exists):**
- Stratum R: AUTO-1 candidate views from panoramas accepted by the frozen REG-1 R5 rule (skyline median <= 14.5 px
  and alternative-basin ratio >= 1.15) whose R5 gate passed; rectified with the R5 pose. Max 3 views.
- Stratum A: otherwise, AUTO-1 views that passed the AUTO-1 gate with heading refinement (variant B); rectified with
  the published pose plus the B heading offset. Association NOT verified (AUTO-1 found sky-in-wall on 71/100).
- Neither: abstain (prior fallback in the end-to-end score).
- Rectification 40 px/m, wall base to eave, wall u-range. Valid mask kept.
- Negatives (hallucination stratum): for each stratum-R view, an above-roof crop (z1+4 m to z1+4+min(6, wall height),
  same u-range, R5 pose), kept only if inside share >= 0.9 and classical sky share >= 0.9. Any surviving detection
  there is a false positive.

**Detectors (zero-shot, fp32, CUDA on the Windows RTX 3060, batch 1):**
- OWLv2 google/owlv2-base-patch16-ensemble rev cfd3195b: queries "a window"->window, "a door"->door,
  "a shop window"->shopfront, "a storefront"->shopfront; score >= 0.15 (DEMO-11 value).
- Grounding DINO IDEA-Research/grounding-dino-tiny rev a2bb814d: text
  "a window. a door. a shop window. a storefront."; box_threshold 0.30, text_threshold 0.25; label -> class by
  substring ("shop" or "storefront" -> shopfront, else "door" -> door, else "window" -> window, else dropped).
- Both: per-class NMS IoU 0.3; drop boxes with < 50 % valid pixels.
- Geometry filters (metres): window w 0.4-3.0, h 0.5-3.5; door w 0.6-2.5, h 1.6-3.5, bottom < 1.0;
  shopfront w >= 1.0, bottom < 1.5, top <= 6.0.

**Facts per view:**
- floors = clusters (tol 1.0 m) of opening centre heights, +1 if the lowest opening bottom > 4.5 m.
- upper windows = window centre >= 3.5 m. Rows = clusters (tol 1.0 m). bays = mode of row counts (ties -> smaller).
- bay_spacing_m = median of adjacent-centre gaps within upper rows, gaps in [1.0, 5.0] m.
- shop = True if any shopfront; False if none and the 0-3 m ground band has valid share >= 0.8; else abstain.
- Fusion over views: floors and bays median_low, spacing median, shop majority (tie -> True).

**Scoring:** `tools/eval/auto1_facts.py` (floors exact, bays exact, bay spacing abs error and house bays, shop P/R)
on dev and held-out, private excluded; plus shop balanced accuracy and per-class recall. Baselines: geometry prior
(floors from eave height, AUTO-1 `pred_prior.json`) and regional-prior LOO (recomputed with the private building
excluded). End-to-end = detector, falling back to regional-prior LOO on abstention.
Gates (FINAL 8.2, not lowered): floors exact >= 0.8; bay spacing median abs error <= 0.3 m; shop balanced accuracy
>= 0.8, each class recall >= 0.7, coverage >= 0.6, and >= 5 held-out minority buildings or NOT EVALUABLE
(held-out has 1 non-shop building, so shop is NOT EVALUABLE before running). Promotion also needs end-to-end to
beat the prior with a building-clustered interval excluding zero.
**Determinism:** 3 separate process runs per arm; canonical facts (sorted keys, m to 0.01, scores to 1e-4) and
canonical detections must be byte-identical (sha256). Seeds fixed, deterministic algorithms on,
CUBLAS_WORKSPACE_CONFIG=:4096:8, cudnn.benchmark off.
**Limits:** each GPU job <= 15 min; VRAM fraction 10/12 (<= 10 GB); busy check before and every <= 5 s while running,
stop within 30 s; job note C:\open3d\job.txt during each job; C:\open3d total < 8 GB. Linux side: flock, nice 19,
2 threads, prlimit 8 GB.

## Continuation
Write G0_RECORDS.md; download Grounding DINO safetensors-only files into an empty dir; copy OWLv2 local files
(sha256-verified) to C:\open3d\models; build crops; run; score; final handoff.
