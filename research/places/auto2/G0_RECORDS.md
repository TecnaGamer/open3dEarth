# G0 rights records (FINAL.md 8.1): MODEL-1 detector pilot

Written by MODEL-1 (Claude Opus, measurer), 2026-12-09. One record per artifact and exact revision. Use classes as
in FINAL.md 8.1: U1 local evaluation; U2 PRIVATE build input; U3 OPEN facts; U4 redistribution of weights or
binaries; U5 training input; U6 pooled priors; U7 synthetic renders. **Undecided means not eligible.**

Labels: PUBLISHED = I read the primary text at the pinned revision in this task. CARRIED = taken from FINAL.md or an
earlier handoff, not re-read by me. DEDUCED = my reading.

Decision basis for every row below: user decision 2026-12-09 item 2
(`requirements/USER_DIRECTIVE_2026-12-09_decisions.md`): weights trained on research-only data "may be used for
local evaluation and pilots; shipping their outputs is decided per exact revision in the G0 rights record, never
assumed". This file grants U1 only. It decides nothing beyond U1 for any weights.

## R1. OWLv2 base, patch 16, ensemble
- Artifact: `google/owlv2-base-patch16-ensemble`, Hub revision `cfd3195ba4ea9592eec887ded089f4c08eff231d`.
- Files used: `model.safetensors` 619,918,824 bytes, sha256
  `e1e130b9e404cf91a75ad45644c1da9d7fa5284085eecc864266a6923efb99e7` (local copy from 2026-12-07; equals the Hub LFS
  sha256 at this revision, queried 2026-12-09), plus config, preprocessor and tokenizer files. No pickle files.
- Weights grant (PUBLISHED, card front matter at this revision): `license: apache-2.0`.
- Card on intended use (PUBLISHED): "The model is intended as a research output for research communities." This is
  a statement of intent, not a licence term (DEDUCED).
- Declared training data (PUBLISHED, card at this revision): the CLIP backbone "was trained on publicly available
  image-caption data"; heads "fine-tuned on publicly available object detection datasets such as COCO and
  OpenImages". The card's data section ends "(to be updated for v2)", so it may not describe v2 training.
- Training data per FINAL.md 4.1 (CARRIED, C23): Objects365 "available for the academic purpose only"; Visual Genome
  CC BY 4.0. Reach into weights or outputs: UNPROVEN.
- Code that runs it: `transformers` 5.27.0 (see R3).
- Use classes: U1 **eligible** (user decision item 2). U2 undecided. U3 undecided. U4 undecided (grant permits it,
  training-data reach unproven). U5 undecided. U6 undecided. U7 not applicable.
- Decided by: MODEL-1 applying the recorded user decision, 2026-12-09. U2-U6 need a separate decision.

## R2. Grounding DINO Tiny
- Artifact: `IDEA-Research/grounding-dino-tiny`, Hub revision `a2bb814dd30d776dcf7e30523b00659f4f141c71`
  (lastModified 2024-05-12).
- Files used: `model.safetensors` 689,359,096 bytes, Hub LFS sha256
  `1a2412ef99bd74bcd3c2a246fa1e48581f8889a1300c9051974741314fc042f3`, plus config, preprocessor and tokenizer files.
  `pytorch_model.bin` (pickle) not downloaded. Hashes after download: see the model directory's SHA256SUMS on the
  LAN PC; they are copied into `handoffs/MODEL-1-final.md`.
- Weights grant (PUBLISHED, card front matter at this revision): `license: apache-2.0`. Hub API `gated: false`.
- Upstream code grant (PUBLISHED, GitHub licence API for IDEA-Research/GroundingDINO, 2026-12-09): `Apache-2.0`
  (licence file blob `f1460f5e`). Not used to run the model here; `transformers` is.
- Declared training data: the card at this revision states none (PUBLISHED: absent). Per FINAL.md 4.1 (CARRIED,
  C23) "O365,GoldG,Cap4M": Objects365 terms as above; reach UNPROVEN.
- Use classes: U1 **eligible** (user decision item 2). U2-U6 undecided. U7 not applicable.
- Decided by: MODEL-1 applying the recorded user decision, 2026-12-09.

## R3. Runtime environment (Windows LAN PC, `C:\open3d\venv`, built by WIN-1)
Licence fields read from each installed distribution's metadata at the exact installed version (PUBLISHED,
2026-12-09):
| Package | Version | Licence field |
|---|---|---|
| transformers | 5.27.0 | Apache 2.0 License (LICENSE file in dist-info) |
| torch | 2.14.1+cu130 | Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND MIT |
| torchvision | 0.29.1+cu130 | BSD |
| safetensors | 0.8.0 | Apache Software License |
| tokenizers | 0.23.3 | Apache Software License |
| huggingface_hub | 2.6.0 | Apache-2.0 |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| pillow | 13.0.0 | MIT-CMU |
| others (deps) | as installed | MIT, BSD, Apache-2.0, ISC, PSF-2.0, MPL-2.0 AND MIT (tqdm) |
- **Bundled binaries inside the torch wheel** (LOCAL-MEASURED file list in `torch\lib`): NVIDIA CUDA 13 runtime
  (cudart, cuBLAS/cuBLASLt, cuFFT, cuRAND, cuSOLVER, cuSPARSE, nvrtc, nvJitLink, CUPTI) and cuDNN 9. Their terms
  (NVIDIA licence agreements) were **not read** in this task, and torch's licence field does not cover them.
- Use classes: Python packages with the permissive fields above: U1-U4 per the FINAL.md 8.1 code default.
  Bundled NVIDIA binaries: U1 **eligible** (local use, as already done in WIN-1); U4 undecided (not eligible).
  Nothing here is redistributed.

## R4. Inputs: wall crops
- Derived from Mapillary panoramas already local (CC BY-SA 4.0 per image, per the existing terms records), rectified
  by project code. The private building is excluded.
- Use classes: U1 eligible. Crops stay in the data root and `C:\open3d\data` on the LAN, never in the repo. Facts read
  from them follow user decision item 1 (OPEN with attribution) only if the producing model's U3 row is eligible,
  which it is not (R1, R2). So any fact from this pilot is U1 only.

## Not run, and why
- No other detector was considered for this pilot. FINAL.md 5 rank 3 names exactly these two.
- SAM 2.1 Tiny (FINAL rank 3 ablation) was not part of this task's brief; no record written.
