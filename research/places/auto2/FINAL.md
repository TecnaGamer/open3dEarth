# AUTO-2 FINAL: models and methods for automatic building and street facts anywhere

- Task: AUTO-2 round 3 (final synthesis). Role: synthesiser. Author model: Claude Opus. Date: 2026-12-09.
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
  Check verdicts: **CONFIRMED** | **WRONG** | **UNPROVEN**.
- Inputs: [BRIEF.md](BRIEF.md), [claude-r1.md](claude-r1.md), [codex-r1.md](codex-r1.md),
  [compare-r1.md](compare-r1.md) (round 2 comparison), [codex-r2.md](codex-r2.md) (round 2 adjudication, ended NOT
  APPROVED with three P1 and two P2 findings), [../AUTO_FACTS.md](../AUTO_FACTS.md), `handoffs/AUTO-1-final.md`,
  `handoffs/DEMO-16-1.md`, `handoffs/DEMO-16-final.md`, `handoffs/TORCH-1-final.md`, DESIGN.md section 15.
- Independence caveat (AGENTS.md rule 4): claude-r1, AUTO_FACTS, compare-r1 and this file are all by Claude
  models. Codex (codex-r1, codex-r2) is the only independent family. I adopt Codex's round 2 verdicts unless a
  primary source or a local measurement says otherwise. Each place where I extend or correct a verdict names
  its source (section 4.2).
- Not legal advice. Every licence statement here quotes a published grant or term. Whether a term reaches a
  downstream artifact is a decision for the user (section 10), not a finding.
- Nothing here is shipped or decided. This file proposes a plan; the coordinator and the user decide.

## 1. Findings (executive summary)
1. **No permissive, ready-made model extracts this project's fact vocabulary.** Both independent families
   reached this (DEDUCED; codex-r1.md:85, claude-r1.md:142-144). Any learned stage will be a component (detector,
   segmenter, backbone, small head) feeding rule-based fitting. It will not be an end-to-end facade model.
2. **The measured bottleneck is registration, not recognition** (LOCAL-MEASURED, AUTO_FACTS.md 5.1):
   - 71 of 100 candidate views put sky where the released wall should be.
   - 12-13 of 31 buildings had no readable view.
   - On a synthetic panorama with a correct pose, the classical extractor recovers colour, floors, bays and shop.
3. **No extractor beat the leave-one-out regional prior on any fact** (LOCAL-MEASURED, AUTO_FACTS.md 5.2). The
   prior's strength is partly an artefact of one homogeneous neighbourhood (DEDUCED). It has not been tested
   across regions.
4. **Most of the pipeline should stay rule-based** (section 6), because the evidence favours it:
   - geometry, placement, F1-F6 and the fail-closed observation loading;
   - registration as optimisation against the project's own geometry;
   - priors as counting;
   - layout fitting as a constrained fitter.
   Learning is proposed only for visual semantics: openings and categorical facts.
5. **Round 2 found that the merged plan could pass on misleading evidence.** Codex raised five findings:
   - P1: rights treated as a single "Usable" flag.
   - P1: validation gates with impossible or unmeasurable bars.
   - P1: no determinism promotion test.
   - P2: a cost pilot without stop limits or acquisition costs.
   - P2: a serial plan with no geometry rescue path and no stated geographic scope.
   Section 8 fixes each one explicitly; section 8.0 maps finding to fix.
6. **New since round 2** (LOCAL-MEASURED / PUBLISHED, section 4.2):
   - ROCm torch now exists in an isolated environment (TORCH-1), but GPU execution is untested.
   - The SigLIP size question (C24) is resolved locally.
   - The Depth Anything V2 Metric-VKITTI-Small checkpoint was fine-tuned on a non-commercial dataset, which moves it
     into the "training-data reach" group.

## 2. Requirements addressed and invariants kept
- Brief ([BRIEF.md](BRIEF.md)): work for every place, real 3D facades, local or custom models only, any model
  family. A model counts only if its outputs may be used for any purpose. Restricted models are listed separately.
- Invariants this plan keeps (DESIGN.md 15, 15.1; AUTO_FACTS.md 2):
  - **I1 Facts only change plan parameters.** The facade builder and F1-F6 are untouched. Learned stages only
    propose facts, and `load_observations` fails closed.
  - **I2 Abstention over invention.** A fact is OBSERVED only from an accepted wall association. Otherwise the wall
    carries **unknown** evidence. Its drawn value is INFERRED (prior) or INVENTED (default), and it is never
    reported as observed (section 8.6).
  - **I3 Determinism (F6).** Identical inputs, weights and environment give byte-identical canonical facts and
    packages (section 8.4).
  - **I4 Rights by artifact and use.** No artifact moves past local evaluation without a recorded rights decision
    for that exact revision and intended use (section 8.1).
  - **I5 Only OBSERVED facts feed priors.** A value the generator drew from a prior is never fed back into a prior
    (DEDUCED). Feeding it back would make the prior confirm itself.

## 3. Measurements so far (all from earlier tasks; no new model runs in this round)
| What | Result | Label and source |
|---|---|---|
| Registration with published poses | 100 candidate views tried; 29 passed the gate (A: 28); 69 failed on sky (A: 71); 12 buildings had no passing view (A: 13). Heading refinement: median offset 7 deg, weak peaks (5 reached 1.5x the median). | LOCAL-MEASURED, AUTO_FACTS.md 5.1 |
| Floors exact | classical 0.22 at coverage 0.29; eave-height geometry prior 0.64 (test 0.75); LOO regional prior 0.71 | LOCAL-MEASURED, AUTO_FACTS.md 5.2 |
| Wall colour CIEDE2000 median / p90 | classical 26.6 / 60.9 at coverage 0.45; LOO prior 11.6 / 37.7 at coverage 1.0 (different coverages) | LOCAL-MEASURED, AUTO_FACTS.md 5.2 |
| Shopfront | calibrated SigLIP P 1.0, R 0.75, coverage 0.88, accuracy 0.87; majority baseline 0.92 (24 of 26 true) | LOCAL-MEASURED; the calibration is post-hoc |
| Bay spacing median error | classical 0.71 m at coverage 0.41; LOO prior 0.22 m | LOCAL-MEASURED |
| Clean input | classical extractor right on colour, 3 floors, 2.0 m bays and shop on a synthetic correctly posed panorama | LOCAL-MEASURED, `compiler/tests/test_auto1.py` |
| OWLv2 zero-shot openings | P 0.80, R 0.28 on 10 city-model-texture walls; 8 and 27 invented elements on unreadable walls | LOCAL-MEASURED, research/demo-11-facade-layout.md:12 |
| Offline SfM re-posing | pycolmap 53/53 and 31/31 panoramas registered at 0.75 px reprojection, but corner error 25.5 px and 49.7 px median against a 6 px bar, on 4 and 2 check points (1 building each). Both fail on error and on count. | LOCAL-MEASURED, `handoffs/DEMO-16-final.md` |
| Speed (CPU, 2 threads, nice 19) | classical extraction 12-18 s for 31 buildings; SigLIP about 20 s including a 4-5 s load; OWLv2 5.7-10 s per wall | LOCAL-MEASURED |
| Machine | 16 threads, 62 GB RAM, about 43 GB swap in use, load about 20-23 (shared); RX 7900-class GPU (gfx1100) | LOCAL-MEASURED, AUTO-1, compare-r1 D8 |
| ROCm torch | torch 2.15.0+rocm10.0 in an isolated env, 6.9 GB; CPU import and matmul OK; `torch.cuda.is_available()` not queried; no GPU kernel run | LOCAL-MEASURED, `handoffs/TORCH-1-final.md` |
| SigLIP bytes | `model.safetensors` = 812,672,320 bytes (equals the Hub "813 MB"); the whole directory = 815,877,608 bytes, which `du -h` shows as 779M | LOCAL-MEASURED this round (`stat`, `du -sb`, `du -sh`) |

Caveats that bound all of the above (LOCAL-MEASURED, AUTO-1-final.md caveats):
- One reader's labels; 31 buildings; two streets of one neighbourhood.
- Test split n = 10, so one building moves a test number by 0.1.
- `classical-v2` and the SigLIP calibration are post-hoc.
- 2 test buildings were seen before v2.
- The material ground truth is ill-posed (no `painted` class).

## 4. Model families, licence verdicts and eligibility
### 4.1 Taxonomy table
Columns:
- "Code" and "Weights" give the published grant, with the round 2 verdict where one exists.
- "Training-data reach" is whether restrictive dataset terms reach the weights or their outputs. This is a
  legal question; every such row is UNPROVEN.
- "Eligibility" replaces the old "Usable" flag, using the use classes of section 8.1:
  - **EVAL** = local evaluation only, pending a decision;
  - **CANDIDATE** = grants look permissive, but promotion still needs the per-revision record;
  - **OUT** = excluded under the brief.
- Revisions are pinned only where a round recorded one. Every other row must be pinned before use.

| Family | Representative artifact | Code | Weights | Training-data reach | Eligibility | Local evidence; role |
|---|---|---|---|---|---|---|
| Classical geometry and SfM | OpenCV; COLMAP/pycolmap; GLOMAP | OpenCV ≥4.5 Apache-2.0 **CONFIRMED** (C13); COLMAP "new BSD" **CONFIRMED** (C1); GLOMAP BSD-3 **CONFIRMED** (C13). The pycolmap wheel's bundled dependency terms are **UNPROVEN** (C1). | none | n/a | CANDIDATE (code); the wheel needs its own record | pycolmap 4.2.1 ran offline (DEMO-16). Rule-based core of S0. |
| Feature matching | LightGlue + ALIKED or DISK | LightGlue Apache-2.0 **CONFIRMED** (C11) | LightGlue weights Apache-2.0, ALIKED BSD-3 **CONFIRMED** (C11). SuperPoint "NONCOMMERCIAL RESEARCH USE ONLY" **CONFIRMED** → OUT. | Matcher training data not checked: **UNPROVEN** | EVAL | Not run. Candidate photo-to-render matching term in S0/D0. |
| Open-vocabulary detection | google/owlv2-base-patch16-ensemble | transformers Apache-2.0 | card `apache-2.0` **CONFIRMED** (C23) | Objects365 "available for the academic purpose only"; Visual Genome CC BY 4.0. Reach **UNPROVEN** (C23). | EVAL | Already local. P 0.80, R 0.28 (DEMO-11). Seed detector. |
| Open-vocabulary detection | IDEA-Research/grounding-dino-tiny (rev a2bb814d) | Apache-2.0 **CONFIRMED** | card `apache-2.0`; safetensors 689 MB. Codex's "692 MB" is **WRONG** (that is the `.bin`; C3). | Trained on "O365,GoldG,Cap4M": reach **UNPROVEN** (C23) | EVAL (download needs approval) | No facade measurement. 48.4 zero-shot COCO AP (C4) says nothing about facades. Comparator to OWLv2 (D2). |
| Closed-set detection | PekingU/rtdetr_r18vd | Apache-2.0 (claude-r1 card read; not adjudicated) | card `apache-2.0` | COCO image terms not checked | EVAL | Base for a custom facade detector only. |
| Promptable segmentation | facebook/sam2.1-hiera-tiny | Apache-2.0 **CONFIRMED** (C5) | Apache-2.0 **CONFIRMED** (C5); 38.9 M params | SA-1B "Research purposes only" **CONFIRMED** at the dataset level; reach **UNPROVEN** (C14) | EVAL | Not run. Mask refiner ablation in S1. |
| Semantic segmentation (ADE20K / Cityscapes) | OneFormer, UperNet, Mask2Former, SegFormer | OneFormer MIT, mmsegmentation Apache-2.0 (claude-r1) | OneFormer and UperNet `mit` but pickle-only; Mask2Former `other` (unread); SegFormer NVIDIA "non-commercially" → OUT (codex-r1 quote) | ADE20K non-commercial **CONFIRMED** (C16), reach **UNPROVEN**. Cityscapes item 3 names "models trained on it" as derivatives, item 4 bars commercial use → any Cityscapes-trained checkpoint is OUT (C15). | OUT (Cityscapes-trained, SegFormer); EVAL (ADE20K-trained MIT, after a pickle conversion by a trusted path) | Not run. Possible sky/building masks for S0. |
| Image-text embeddings | google/siglip-base-patch16-224 (rev 7fd15f06) | big_vision Apache-2.0 | card `apache-2.0` (read in full, claude-r1) | WebLi not released; no restrictive term found | EVAL → CANDIDATE after the record | Local, measured. Categorical facts after calibration. |
| Self-supervised backbone | facebook/dinov2-small | Apache-2.0 **CONFIRMED** (D3, C21) | Apache-2.0 **CONFIRMED**; 88 MB | LVD-142M not released; downstream reach **UNPROVEN** (D3) | EVAL (download needs approval) | Not run. Frozen-backbone arm of S2. DINOv3 is a custom gated licence → OUT until read. |
| Monocular depth and normals | Depth-Anything-V2-Small; MoGe-2 ViT-S normal | DA-V2 Apache-2.0; MoGe MIT plus vendored Apache-2.0 **CONFIRMED** (C2) | DA-V2 Small Apache-2.0; Base/Large/Giant CC BY-NC 4.0 → OUT (C12). Metric-VKITTI-Small card `apache-2.0`. MoGe-2 checkpoint `mit`, `model.pt` pickle (C2). | VKITTI2: "may be used for non-commercial purposes only", CC BY-NC-SA 3.0 (PUBLISHED, section 4.2) → reach **UNPROVEN**. DA-V2 relative models use "large-scale pseudo-labeled real images" whose sources were not checked here. | EVAL (relative Small; MoGe-2 after a loader review); Metric-VKITTI-Small EVAL only | Not run. Bounded geometry diagnostic D0 and S3. |
| Learned multiview | DUSt3R, MASt3R, VGGT-1B | DUSt3R and MASt3R CC BY-NC-SA 4.0 **CONFIRMED** (C8) | VGGT `cc-by-nc-4.0` (claude-r1 card) | n/a | OUT | COLMAP covers the role. |
| Point-cloud networks | Point Transformer V3 | Standalone repo "CC BY-NC 4.0 with an additional permission for research use". Codex's MIT claim is **WRONG** (D10, C6). The Pointcept framework is MIT. | `ptv3_scannet` listed MIT, 46.2 M **CONFIRMED** (C6) | ScanNet "only for non-commercial research and educational purposes" **CONFIRMED** (C7); reach **UNPROVEN** | OUT (standalone code); EVAL (Pointcept + checkpoint) once a dense scan exists | roofer (GPL-3.0, run as a separate process) and `lidar_shapes` already cover airborne roofs. |
| Inverse procedural modelling and grammar fitting | project-written constrained fitter; literature (Wu et al. 2014, Martinović and Van Gool 2013, Nishida et al. 2018) | project code | none | n/a | CANDIDATE (no third-party weights) | Literature **CONFIRMED** (C19, C20). Nishida 2018 is not a precedent for training facade CNNs purely on renders (C20, **WRONG** as that precedent; see 4.2). Rule-based fitter. |
| Generative layout | LayoutDM | Apache-2.0 **CONFIRMED** (D11) | no cleared facade checkpoint | n/a | EVAL (fallback look only) | Blinded fallback-look test at most. Never a source of observed facts. |
| Image-to-3D | TRELLIS.2; Hunyuan3D-2; TripoSR | TRELLIS.2 core MIT, but its stack includes nvdiffrast ("research or evaluation purposes only") and DINOv3 and RMBG-2.0 under separate terms; needs an NVIDIA GPU with ≥24 GB **CONFIRMED** (C9, D9). Hunyuan3D-2 "DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA" **CONFIRMED** (C10). | as code | n/a | OUT | Object-centric, invents unseen sides, breaks F2/F3 (DEDUCED). |
| Diffusion textures | FLUX.1-schnell, SDXL-Turbo, PixArt | claude-r1 card values, not adjudicated | Apache-2.0 gated (FLUX, 57.8 GB); non-commercial (SDXL-Turbo); RAIL (PixArt) | n/a | OUT on fit | Invents detail; conflicts with F6. |
| Classical texture synthesis | image quilting, procedural, CC0 assets | project code | none | Each CC0 asset verified individually | CANDIDATE | In use (CC0 Bricks051). |
| Custom project model | frozen DINOv2-small + head, or a 3-8 M model from scratch | project MIT | rights = training data + backbone rights | Inherits every input's terms (section 8.1) | Decided by the G0 record per checkpoint | S2, only if S1 conditions hold. |

### 4.2 Verdicts I checked, corrected or extended (this round)
- **C24, SigLIP size: UNPROVEN (Codex) → CONFIRMED (both figures), LOCAL-MEASURED.**
  - `stat` gives `model.safetensors` = 812,672,320 bytes. That matches the Hub's "813 MB".
  - `du -sb` gives 815,877,608 bytes for the whole model directory. `du -sh` prints `779M` (MiB).
  - The handoff's "779 MB" is the directory's disk usage in MiB, mislabelled as MB. The weights did not differ.
- **D8 and C25, GPU: superseded by TORCH-1 (LOCAL-MEASURED).**
  - An isolated `<data>/envs/torch/venv` holds torch 2.15.0+rocm10.0 with a hash-pinned lock.
  - CPU import and matmul pass.
  - No GPU call has run. `tools/eval/gpu_smoke.py` exists with a busy-slot guard; its matmul path is untested.
  - Codex's "CPU-first" verdict still holds as a starting point: GPU throughput and correctness are **UNPROVEN**.
- **C12 extended: Depth-Anything-V2-Metric-VKITTI-Small (PUBLISHED, fetched 2026-12-09).**
  - The Virtual KITTI 2 page says: "The Virtual KITTI 2 Dataset may be used for non-commercial purposes only". It
    names CC BY-NC-SA 3.0 (https://europe.naverlabs.com/proxy-virtual-worlds-vkitti-2/).
  - The checkpoint's `apache-2.0` card therefore sits on non-commercial fine-tuning data. It belongs with SAM 2.1,
    OWLv2 and PTv3 in the training-data-reach group, not in a clean group.
  - The Depth Anything V2 abstract (arXiv 2406.09414) says relative models are taught "via the bridge of large-scale
    pseudo-labeled real images". The sources of those images were not checked this round: **UNPROVEN**.
- **P1 determinism citation: CONFIRMED (PUBLISHED, fetched 2026-12-09).**
  - The PyTorch page for `torch.use_deterministic_algorithms` says: "This setting alone is not always enough to make
    an application reproducible."
- **C20, Nishida et al. 2018: not re-verified by me.**
  - The PDF exceeded the fetcher's 10 MB limit, and saving it locally would be a download, which is not authorised.
  - I rely on Codex's reading only in the conservative direction: no published precedent is claimed here for
    training facade or window CNNs purely on project renders. If Codex's reading were wrong, the plan would not
    change.
- **P1 impossible bar: CONFIRMED and broader than stated (DEDUCED from AUTO_FACTS.md 4.4 and 5.2).**
  - "Accuracy ≥ majority + 0.1" gives these bars on the all-31 distribution:
    - shop: 0.92 + 0.1 = 1.02, impossible;
    - cornice: 1.02, impossible;
    - awning: 0.96, near-impossible at n = 7;
    - frame: 0.94, near-impossible at n = 19.
  - Section 8.2 replaces this bar.
- All other Codex round 2 verdicts were checked for internal consistency against compare-r1.md and the quoted
  sources. I found no further error.
  - D1, D3-D7, D9-D12, C1-C11 and C13-C23 are used as stated.
  - Where compare-r1 and codex-r2 agree (for example C6 and C15), the evidence is the quoted primary text, not
    the agreement.

## 5. Ranked options
Ranked by expected accuracy gain per effort, given section 3 (ESTIMATE). "Rule" marks rule-based work.

| Rank | Option | Why | Falsified by |
|---|---|---|---|
| 1 | **S0 registration (Rule)**, with a competing bounded geometry diagnostic D0 | Every photo fact depends on it. It is the measured bottleneck and needs no new model. | Fails the restored DEMO-16 bar and the association gate on both pilot streets after the preregistered search range (section 8.2) |
| 2 | **Data-derived regional priors (Rule: counting with partial pooling)** | The strongest predictor measured. Works with zero photos. Replaces hand-written style sets. | E5: a prior built in another region is worse than the generic default on held-out buildings (section 8.6) |
| 3 | **Opening detection on registered crops plus a constrained fitter (Rule)**: OWLv2 (local) against Grounding DINO Tiny, each with and without SAM 2.1 Tiny | Floors and bays drive the generator's structure. Detection recall is the known weakness (R 0.28). | Neither detector beats the geometry prior plus classical CV at matched precision on a fresh holdout (section 8.2) |
| 4 | **Calibrated small classifiers for categorical facts** (SigLIP now; a DINOv2-small head later) | Cheap per fact. Shop already reached P 1.0 at R 0.75. | Calibrated thresholds fail to transfer to the fresh holdout, or the imbalance-aware gate fails |
| 5 | **Custom facade parser** (frozen DINOv2-small + head against a 3-8 M model from scratch; layout record against masks + fitter; `facade.py`-only synthetic data against an added independent procedural family) | Only if association is sound and the residual is missed classes, boundaries or throughput | Fails to beat rank 3/4 and the priors on the fresh, geographically grouped holdout at matched coverage |
| 6 | **Sensor-specific geometry add-ons** (monocular depth and normals, COLMAP multiview, lidar fitting; point networks only with a dense scan and a permissive code path) | Only for measured residuals | Its ablation does not improve wall assignment, dimensional error or coverage on its sensor subset |
| Out | Image-to-3D, diffusion textures, learned layout generators as fact sources | Licence (section 4.1) and fit: they invent unseen geometry | A layout generator may enter only as a fallback look, and only if a blinded equal-budget test prefers it. It never produces OBSERVED facts. |

## 6. What stays rule-based (and why)
Evidence-based, not taste:
- **Facade geometry, placement, F1-F6, release-frame binding, fail-closed loading.**
  - Owned by the compiler; learned parts only propose (I1).
  - Both independent families agree (codex-r1.md:69, claude-r1.md:251-258).
- **Registration (S0): optimisation against rendered released walls, lidar and a GNSS prior.**
  - A learned matcher (LightGlue + ALIKED) may supply correspondences as one term.
  - The pose decision itself stays an optimisation with explicit residuals.
- **Regional priors: empirical distributions with partial pooling (AUTO_FACTS.md 4.3).**
  - Counting already beat every extractor (LOCAL-MEASURED).
  - Clustering is added only if it beats the plain group distribution on held-out buildings.
- **Floors from eave height (geometry prior).** 0.64-0.75 exact with no photo (LOCAL-MEASURED).
- **Wall colour from pixels of a correctly associated, rectified crop.** Classical extraction is right on clean
  input (LOCAL-MEASURED synthetic test). The failure is association.
- **Layout fitting: a constrained fitter from detections or masks to the `o3e-facade-layout@1` record.**
  - Inverse procedural modelling restricted to the project's own grammar (DEDUCED).
- **Roofs from airborne lidar (roofer, `lidar_shapes`).** PTv3 adds nothing measured, and its standalone code is
  non-commercial.
- **Texture tiling from CC0 assets and classical synthesis.**

## 7. Risks
| Risk | Where it bites | Control in this plan |
|---|---|---|
| Rights: a permissive weights card over restrictive training data (SA-1B, O365, ScanNet, ADE20K, VKITTI2) | Any shipped fact or checkpoint | G0 eligibility record per revision and use (8.1). Default: EVAL only. |
| Rights: CC BY-SA photo facts shipped OPEN, against AUTO_FACTS' PRIVATE rule | Existing DEMO-19 facts; future automatic facts | User decision (Q1). PRIVATE by default for new automatic facts until it is decided. |
| Wrong-building association passes the gate | Every photo fact | Labelled negatives and association precision (8.2, S0a) |
| Overfit to one neighbourhood (US rowhouses, homogeneous) | Priors, thresholds, detectors | Fresh holdout grouped by region, building and capture sequence; E5 cross-region; explicit scope statement (8.6) |
| Contaminated evaluation (one reader, post-hoc v2, test buildings seen) | Every reported number | Old 31 buildings demoted to dev; fresh labels made before any run; independent readers and adjudication (8.2) |
| Hallucinated detail | Detectors and generators | Zero OBSERVED facts on walls labelled unseen or unreadable; unknown carried as unknown (8.6) |
| Non-determinism (threads, kernels, backend, library updates) | Reproducible builds (F6) | Promotion test with a pinned environment and byte-identical canonical facts and packages (8.4) |
| Cost on a shared, swapping PC | Every arm | Preregistered stop limits and acquisition inventory (8.5) |
| Pickle checkpoints execute code on load | MoGe-2, OneFormer, UperNet, DA-V2 metric `.pth` | Safetensors only, or a conversion by a trusted path, reviewed before loading |
| Prior feedback loop | Priors | I5: only OBSERVED facts feed priors |

## 8. Staged plan
### 8.0 How each round 2 finding is fixed
| Finding | Fix | Section |
|---|---|---|
| P1 rights unresolved; "Usable" flag | Gate G0: an eligibility record by exact revision and use class, covering code, weights, dependency binaries, imagery, labels, crops, training, exported facts, pooled priors, packaged assets and synthetic renders. The DESIGN/AUTO_FACTS OPEN/PRIVATE conflict goes to the user. | 8.1 |
| P1 misleading or impossible validation | S0a labels (wall/view pairs, visible portion, explicit negatives). The full DEMO-16 bar restored. Preregistered per-street pass rules. Fresh holdout grouped by region, building and sequence. Independent adjudication. Metric references. Matched operating points. Accepted and end-to-end scores. An imbalance-aware gate. | 8.2 |
| P1 no determinism test | Gate R: pinned environment, canonical serialisation, threshold-margin abstention, repeated-run byte identity, fault injection, atomic publication by manifest, backend requalification | 8.4 |
| P2 cost pilot | Gate C: acquisition inventory, preregistered time, memory, swap and disk limits, end-to-end CPU cost including failures, render and training cost, scale-up rule | 8.5 |
| P2 rescue path and scope | D0 geometry diagnostic runs beside S0. Prior seed sources and support thresholds. Pilot claim scope. Separate evaluations for aerial, lidar and street details. Unknown coverage carried as unknown evidence. | 8.3, 8.6 |

Order:
- G0 (decision) and S0a (labels) start now.
- S0b and D0 run together.
- P (priors) runs in parallel throughout.
- Gate C runs before any arm that needs a new artifact or more than the stop limits.
- S1, then S2 if its conditions hold, then S3 per residual.
- Gate R and G0 must pass before **any** automatic fact enters a build, whichever stage produced it.

### 8.1 G0: rights eligibility (fixes P1 rights)
**Use classes** (an artifact can be eligible for some and not others):
- U1 local evaluation, never leaves the machine;
- U2 PRIVATE build input;
- U3 OPEN facts in the public repo or packages;
- U4 redistribution of weights or binaries;
- U5 input to training a project model;
- U6 input to pooled priors;
- U7 synthetic renders used as training data.

**Record** (one per artifact, before it moves past U1):
- artifact id and exact revision (git commit, Hub revision hash, or wheel sha256);
- quoted grant for the code;
- quoted grant for the weights;
- declared training data and its quoted terms;
- dependency binaries and their terms (for example the pycolmap wheel's bundled libraries, the ROCm user-space
  wheels from TORCH-1);
- for each use class U1-U7: eligible, not eligible, or undecided;
- who decided, and the date.
Undecided means not eligible. The record is a project file owned by the licence workstream. This report proposes
its shape; it does not write it.

**Decision rows the user must cover** (the recorded decision, Q1-Q2 in section 10):
| Artifact type | Default until decided | What decides it |
|---|---|---|
| Code (project and third-party) | U1-U4 if Apache/MIT/BSD/CC0 at the pinned revision | Quoted licence at that revision |
| Weights | U1 only | Weights grant plus the training-data question (Q2) |
| Dependency binaries (wheels, ROCm user-space) | U1 only | Bundled licence files of the exact wheel |
| Imagery (Mapillary CC BY-SA 4.0 per image; other sources per their terms) | U1, U2 | Per-image grant (C17 says some Mapillary content can carry other terms) and Q1 |
| Labels and crops | U1, U2 (crops are adaptations of the photos) | Same as their imagery; labels written by the project are project-owned, but the crops they point to are not |
| Training a project model | U1 experiments only | Every input's terms; ShareAlike or NC inputs block U4 until decided |
| Exported facts | PRIVATE (U2) for new automatic facts | Q1 (does ShareAlike reach a fact read from a CC BY-SA photo?) |
| Pooled priors | The most restrictive class among their inputs | Input classes: register (per register), OSM (ODbL: whether statistics are a derivative database is undecided), photo facts (Q1) |
| Packaged assets | As today (OPEN-only flag exists) | `--facade-observations-open-only` already drops PRIVATE facts at load |
| Synthetic renders | Procedural-only renders (random `facade.py` layouts, CC0 assets verified per asset, no place data): U1-U7 eligible. Renders of compiled real worlds: U1 only. | The input audit of that world (OSM ODbL, registers, aerial imagery, lidar terms) |

**The OPEN/PRIVATE conflict.** DESIGN.md:332 says "The DEMO-19 photo facts are OPEN (Mapillary, CC BY-SA 4.0 ...)".
AUTO_FACTS.md:54 says CC BY-SA-derived facts "stay PRIVATE until share-alike reach is resolved". These cannot both
be the rule.
- This report does not edit either document.
- It recommends that new automatic facts default to PRIVATE until the user decides Q1.
- The adapter owner then aligns DESIGN.md 15.1 with the recorded decision.

**Pass:** a record exists for every artifact on the promotion path, with the intended use class eligible.
**Falsified (rights plan fails):** the user or a legal reading decides that a training-data term reaches the
outputs of a model on the path. Then the fallback is a project model trained only on U7-eligible procedural renders
plus U5-eligible real labels.

### 8.2 S0a, S0b, S1, S2 validation gates (fixes P1 validation)
**S0a: association ground truth (labels before any S0 run).**
- Sample:
  - the ~100 AUTO-1 candidate views;
  - plus explicit negatives:
    - adjacent walls visible in the same panorama;
    - views whose projection is shifted by one house;
    - views of walls labelled not visible;
  - plus building-only records with no imagery.
- Per view: the intended wall id and whether it is actually shown; the visible u-interval (portion); occlusion;
  projected eave corners; readable yes/no.
- Two readers of different families label independently, for example a human and a non-Claude model, or Codex and
  Gemini.
  - A third party adjudicates disagreements: the user or a third family. Who it is depends on Q4.
  - Report agreement per field. Bars are only meaningful up to that agreement.
- Validate the scorer first on deliberately wrong associations, wrong corners and wrong provenance (fail-first).
- Freeze the label file by sha256 before S0b runs.

**S0b: registration (Rule), gated by the full DEMO-16 bar and by association.**
- **Restored DEMO-16 bar** (`handoffs/DEMO-16-1.md` lines 27-34 and A1). Per street:
  - error in equirectangular pixels at 2048 px width;
  - at least 8 check points not used in fitting, over at least 3 buildings;
  - median ≤ 6 px and p90 ≤ 12 px;
  - camera height above lidar ground median 1.2-3.0 m with IQR ≤ 0.3 m per sequence. S0 solves a per-sequence height
    offset, so this applies.
- **Support rule:** a street that cannot supply 8 check points on 3 buildings is **NOT EVALUABLE**, not passed.
  DEMO-16 found only 6 corner observations in 36 viewed candidates (LOCAL-MEASURED), so this is a real risk. The S0a
  corner labels should be sized to meet it before running.
- **Association gate:** precision of accepted wall associations against S0a, with coverage. Plus zero accepted
  associations on the explicit-negative set.
  - Codex's 98 % is a production target. It cannot be shown at pilot size (DEDUCED, rule of three): with zero
    errors, a one-sided 95 % bound of 0.98 needs about 150 accepted associations (3/n ≤ 0.02).
  - Pilot pass: point precision ≥ 0.95, zero negative-set acceptances, and the coverage reported.
  - The 98 % production claim waits for n ≥ 150.
  - Also report the gate pass rate (≥ 0.7), but it is not an association measure.
- **Per-street preregistration:**
  - Both pilot streets must pass independently.
  - If only one passes, nothing is promoted. A third street, named before the run, decides whether the method
    generalises.
  - If neither passes, S0 is falsified within its preregistered search range, and D0 (8.3) and abstention carry on.
- **Uncertainty:** building-clustered bootstrap intervals for every rate; per-street numbers, never only pooled ones.

**S1 and S2: extractor and model gates.**
- **Fresh holdout, grouped.**
  - New buildings that no designer has seen, labelled (S0a method) before any extractor runs on them.
  - Splits are grouped by region, then building, then capture sequence. All views of a building, and all images of
    a capture sequence, fall in one split.
  - The 31 FELLS buildings become dev only: one reader, post-hoc v2, 2 test buildings seen.
- **Independent adjudication:** as S0a, per fact.
- **Matched operating points:** detectors are compared at equal precision (or equal coverage), with the same crops,
  classes, visibility labels and matching rule (D2).
  - A prior has full coverage and no opening-instance precision. It is compared on fact endpoints (floors, bays,
    colour), not on instance P/R (D6).
- **Two scores for every arm:**
  - (a) accepted-prediction accuracy at its coverage;
  - (b) end-to-end accuracy over all buildings, falling back to the prior on abstention.
  - Promotion needs (a) to meet its bar **and** (b) to beat the prior alone, with a building-clustered interval
    that excludes zero gain.
- **Imbalance-aware categorical gate** (replaces "≥ majority + 0.1"; fixed before scoring):
  - balanced accuracy ≥ 0.8;
  - each class's recall ≥ 0.7;
  - at coverage ≥ 0.6;
  - with at least 5 held-out buildings in the minority class.
  - Below that support the fact is **NOT EVALUABLE** on that set, and is neither passed nor failed.
  - The numbers are ESTIMATE starting values. They must be fixed before the holdout is scored and never lowered
    afterwards.
- **Continuous facts:** floors exact ≥ 0.8; colour CIEDE2000 median ≤ 10 and p90 ≤ 20; bays median ≤ 0.3 m
  (AUTO_FACTS.md 4.4, unchanged).
- **Metric gates** (opening centre ≤ 0.15 m median, Codex) apply only where an independent metric reference
  exists: lidar facade points, multiview triangulation verified against lidar, or survey. Elsewhere they are NOT
  EVALUABLE, not assumed.
- **Hallucination gate:** zero OBSERVED facts on walls labelled unseen or unreadable; blank-wall false positives
  reported per stratum.
- **S2 conditions to start:** S1 shows association is sound (S0 passed) and the residual is missed classes,
  boundaries or throughput.
- **S2 ablations:** D3 (frozen DINOv2-small head against scratch), D4 (record-direct against masks + fitter, with
  an irregular-facade stratum, reporting schema losses separately from extraction misses) and D5 (hold out one
  procedural family; independent procedural families against `facade.py`-only). All use equal image budgets and
  the same G0-eligible data.

### 8.3 D0: bounded geometry diagnostic as a rescue path (fixes P2 rescue)
- **When:** D0 runs beside S0b, not after S1/S2. It starts as soon as S0b reports a residual on the S0a labels.
- **What it does:** it decomposes the residual into heading, position along and across the street, camera height
  and pitch/roll. These are the AUTO_FACTS.md 4.2 hypotheses.
- **Candidates, cheapest first:**
  1. Lidar ground height under each camera against the wall-base height (Rule; no model, no download).
  2. COLMAP multiview per sequence, anchored with corner and sky-line terms instead of lidar-only ICP. Lidar-only ICP
     slid 25 m along the street in DEMO-16.
  3. Monocular depth and normals (DA-V2 Small, MoGe-2) for camera-to-facade distance. Each needs download approval
     and a G0 U1 record.
- **Bound:** a fixed agent-time and CPU budget under the gate C limits. Scoring uses the same S0a labels and the same
  bar as S0b.
- **Outcomes:**
  - Whichever arm passes feeds S1.
  - If none passes, photo facts abstain. Coverage then comes only from priors and the geometry prior, and the walls
    carry unknown evidence (8.6).

### 8.4 Gate R: determinism promotion test (fixes P1 determinism)
**Pin:**
- code commit;
- the environment lock with hashes (the TORCH-1 style of lock);
- weights sha256;
- input manifest digest (photo ids and bytes, poses, release frame digest);
- preprocessing parameters;
- thresholds;
- thread counts (`OMP_NUM_THREADS` and torch intra/inter-op);
- the backend (CPU, or a named GPU stack);
- seeds;
- sort orders and tie-break rules.

**Canonical facts:**
- sorted keys and sorted buildings;
- quantised values (for example rgb as integers, metres to mm, confidences to 1e-4);
- no timestamps inside the canonical part.

**Threshold-margin abstention:** a decision whose score lies within a preregistered margin of its threshold
abstains. A float difference at the last bits can then never flip a fact (DEDUCED mechanism; the margin size is to
be measured).

**Test** (in a qualified environment):
- N ≥ 3 repeated runs of the full chain (registration, extraction, fusion, facts file, `run.py build` package)
  from clean caches.
- Pass only if the canonical facts are byte-identical and the package hashes are identical.

**Fault injection, each with an expected outcome:**
- a stale release frame → rejected at load (exists);
- a decision at the threshold edge → abstains;
- a kill mid-write → no partial file visible; write to a temporary file, fsync, then rename;
- a retry → identical output by manifest identity;
- two concurrent writers → one wins under `flock`, the other refuses;
- a reused building id across releases → rejected by the frame digest.

**Publication:** complete artifacts only, atomically, named by manifest identity.

**Requalification:** any change of backend, library version, thread count or weights re-runs gate R and the S1
holdout. CPU and GPU results are not assumed equal: PyTorch says the deterministic setting "alone is not always
enough" (section 4.2).

**Falsified:** the same pinned input gives different canonical facts on a rerun. Promotion then stops until the
source is found.

### 8.5 Gate C: cost pilot with stop limits (fixes P2 cost)
**Inventory** (LOCAL-MEASURED where stated):
| Artifact | Status |
|---|---|
| SigLIP base | local |
| OWLv2 | local (DEMO-11) |
| CPU torch 2.15 env | local (`<data>/envs/demo11`) |
| ROCm torch env | local (TORCH-1), 6.9 GB, GPU untested |
| pycolmap 4.2.1 | local (DEMO-16) |
| roofer | local |

Not local; each needs approval (size from the Hub API in rounds 1-2, PUBLISHED):
| Artifact | Size |
|---|---|
| Grounding DINO Tiny | 689 MB |
| SAM 2.1 Tiny | 156 MB |
| DINOv2-small | 88 MB |
| Depth Anything V2 Small | 99 MB |
| MoGe-2 ViT-S normal | 141 MB, pickle |
| LightGlue + ALIKED | size not checked |
| fresh-holdout street imagery | size to be estimated before asking |

**Preregistered stop limits per arm** (ESTIMATE starting values, fixed before the pilot):
- wall-clock ≤ 2 h on 2 threads at nice 19 under the shared heavy-job lock;
- peak RSS ≤ 8 GB;
- abort if swap use grows more than 2 GB above its level at start;
- new disk ≤ 5 GB per arm;
- GPU only with the slot guard of `tools/eval/gpu_smoke.py`, 8 GB VRAM cap.
- Check the load before each run (AGENTS.md rule 13). An arm that hits a limit is reported as "over budget", not
  extended silently.

**Measure on CPU first, end to end:**
- per building: views tried, registration (including failed attempts), crop I/O, prompts, masks, cache misses and
  fusion;
- batch-1 p50/p95 and throughput;
- peak RAM.
- GPU numbers come only after the smoke test passes, and are reported separately.

**Training and render cost, measured on a small sample:**
- render 100 procedural crops;
- cache 200 DINOv2-small features;
- one epoch of a 3-8 M model on 1k crops.
- Extrapolate with Codex's formulas (codex-r1.md:76; ESTIMATE 7-70 render-hours and 6-28 GPU-hours for 50k
  crops × 20 epochs) and Claude's (3-8 CPU-hours to cache features for 100k crops).

**Scale-up rule:**
- The projected cost per 1,000 buildings and the one-time training cost are reported to the user.
- No arm scales beyond the pilot without that approval (Q3).

### 8.6 Geographic scope, priors and unknown evidence (fixes P2 scope)
**What the facade pilot can support:**
- claims about street-facing walls visible in street-level panoramas;
- in the pilot neighbourhoods;
- for the facts and strata actually labelled.
It supports no claim about rear walls, roofs, other building types or other regions.

**Separate evaluations are assigned for:**
- **Aerial imagery** (nadir and oblique): roofs, footprints, tree cover; upper walls only from calibrated obliques
  that resolve them. Its own labels; record ground sampling distance, date and registration error (codex-r1.md:22).
- **Airborne lidar:** eaves, roof planes, mass. This already exists in roofer and `lidar_shapes`; evaluate it against
  its own references.
- **Dense terrestrial or mobile scans:** wall planes, setbacks, protrusions. Only when such a scan exists; this is
  where PTv3 or Pointcept could be tested.
- **Street details** (kerbs, markings, furniture): their own source and geometry contract (DESIGN.md street
  sections). This is not covered by facade gates.

**Regional priors (P, parallel):**
- **Seed sources**, each with its licence class (G0 U6):
  - register facts (per register);
  - OSM tags (ODbL);
  - the eave-height geometry prior (project-derived from lidar under its terms);
  - photo facts (PRIVATE until Q1).
  - Only OBSERVED facts count (I5).
- **Support thresholds:**
  - n_min per (cell, era, building type) group is preregistered (ESTIMATE start: 5 buildings).
  - The pooling constant k is fitted on dev buildings, never on the holdout.
  - The hierarchy is: neighbouring cells, then region, then country, then global, then the generic default labelled
    INVENTED.
  - Every drawn value carries its support count and level.
- **E5 cross-region test:** on a second place with its own labels.
  - Existing NL annotations (DEMO-11/12) can seed it only if their licence class allows; otherwise new labels are
    needed.
  - Falsified if a prior built elsewhere is worse than the generic default.

**Unknown evidence through the compiler** (a proposal for the adapter owner; no schema is changed here):
- The observation step writes, per wall, an evidence state: OBSERVED, INFERRED or UNKNOWN.
- UNKNOWN walls carry a reason: no candidate view, gate failed, association ambiguous, occluded, or not evaluated.
- `o3e-facade-observations@1` fails closed on unknown facts. Carrying this therefore needs either a version bump or a
  sidecar coverage file bound to the same release frame. This is a reversible design choice for the adapter owner.
- The generator still draws geometry for UNKNOWN walls from priors (INFERRED) or defaults (INVENTED).
- The build report counts walls by evidence state and reason.
- Evaluation counts UNKNOWN as abstention, never as correct.

## 9. What would falsify each recommendation
| Recommendation | Falsified by |
|---|---|
| Registration first (S0) | Both pilot streets fail the restored DEMO-16 bar or the association gate after the preregistered search range, and D0 finds no correctable residual |
| Rule-based geometry and fitting | A learned record-direct predictor beats masks + fitter and the rule fitter on the fresh holdout with fewer invariant failures (D4) |
| Regional priors as the default appearance source | E5: a prior built elsewhere loses to the generic default; or a learned extractor beats the prior end to end on the fresh holdout |
| OWLv2 as the seed detector | Grounding DINO Tiny beats it at matched precision on the same registered crops (D2) |
| Calibrated small classifiers | Thresholds do not transfer from dev to the fresh holdout (already seen for material and frame), or the imbalance-aware gate fails |
| Custom parser (S2) | It fails to beat S1's best arm and the priors at matched coverage on the grouped holdout; or an unseen procedural family shows a large drop (D5) |
| Frozen DINOv2 over scratch | The scratch arm matches it at matched coverage with lower total cost, including feature caching (D3) |
| Procedural-only synthetic data is enough | The synthetic-trained head is below calibrated SigLIP or classical CV on held-out real facades |
| Apache/MIT weights acceptable for shipped facts | Q2 decided against (training-data terms reach outputs) |
| Abstention over invention | Coverage below 0.3 at the precision bar on a fresh street; or any OBSERVED fact on a wall labelled unseen |
| CPU first | The GPU smoke and gate C show GPU arms within the stop limits, with requalified determinism, at much lower cost |
| Image-to-3D and diffusion out | A permissively cleared stack appears, runs on this hardware, and passes a blinded test while keeping F2/F3. This is unlikely to change the fact role. |

## 10. Open questions for the user (real decisions only)
1. **Q1, photo-derived facts:** may facts read from CC BY-SA 4.0 street photos ship OPEN, with or without
   ShareAlike attribution? Or do they stay PRIVATE? This decides the DESIGN.md 15.1 and AUTO_FACTS conflict. It also
   decides whether priors pooled from photo facts can be OPEN.
2. **Q2, training-data reach:** for weights with permissive cards trained on research-only data, which use classes
   do you accept? This covers SAM 2.1 (SA-1B), OWLv2 and Grounding DINO (Objects365), DA-V2 Metric-VKITTI-Small
   (VKITTI2), and PTv3 ScanNet. The proposed default is U1 local evaluation only; U2/U3 per artifact after your
   decision. Your answer also decides whether S2 must avoid such backbones altogether.
3. **Q3, acquisitions and compute:**
   - Approve, or refuse, each download in 8.5: Grounding DINO Tiny 689 MB, SAM 2.1 Tiny 156 MB, DINOv2-small 88 MB,
     DA-V2 Small 99 MB, MoGe-2 141 MB, and imagery for a fresh holdout street once sized.
   - Approve the first GPU smoke run on the shared GPU slot.
   - Approve the stop limits as the budget for the cost pilot.
4. **Q4, ground truth:** who adjudicates reader disagreements, you or a third model family? Is a second region's
   labelling (E5) worth its cost now, or after S0?

## 11. Primary-source references (accessed 2026-12-09)
- Round 2 primary sources: as listed with each verdict in [codex-r2.md](codex-r2.md) and [compare-r1.md](compare-r1.md)
  section 3. They are not re-listed here.
- Virtual KITTI 2 terms: https://europe.naverlabs.com/proxy-virtual-worlds-vkitti-2/ (fetched this round).
- Depth Anything V2 abstract: https://arxiv.org/abs/2406.09414 (fetched this round).
- PyTorch `torch.use_deterministic_algorithms`:
  https://docs.pytorch.org/docs/main/generated/torch.use_deterministic_algorithms.html (fetched this round); notes:
  https://docs.pytorch.org/docs/main/notes/randomness.html#reproducibility.
- Project files: `handoffs/AUTO-1-final.md`, `handoffs/AUTO-1-1.md`, `handoffs/DEMO-16-1.md`,
  `handoffs/DEMO-16-final.md`, `handoffs/TORCH-1-final.md`, [../AUTO_FACTS.md](../AUTO_FACTS.md),
  `compiler/adapters/beamng/DESIGN.md` 15 and 15.1, research/demo-11-facade-layout.md.
- Not re-verified this round: Nishida et al. 2018 PDF (over the fetch size limit); the controlling SA-1B text from
  Meta's download flow; CMP's third-party source chain (D12); the bundled licences of the pycolmap and ROCm wheels.
