# AUTO-2 Round 2: comparison of the two Round 1 reports

- Task: AUTO-2 round 2 (comparison). Role: neutral comparer. Model: Claude Opus. Date: 2026-12-09.
- Inputs: [BRIEF.md](BRIEF.md), [claude-r1.md](claude-r1.md) ("Claude"), [codex-r1.md](codex-r1.md) ("Codex"), and for
  context [../SCALING.md](../SCALING.md), [../AUTO_FACTS.md](../AUTO_FACTS.md), `handoffs/AUTO-1-final.md`.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. Check verdicts:
  **CONFIRMED** | **WRONG** | **UNPROVEN**, each with its evidence.
- Independence caveat (AGENTS.md rule 4): the Claude report and AUTO_FACTS.md were written by the same session, and
  this comparison is also by a Claude model. Where I side with a Claude position, the evidence is a primary source
  or a local measurement, quoted below, and not agreement between same-family agents.
- Primary sources were read on 2026-12-09 through the GitHub API (`/repos/<r>` and `/repos/<r>/license`), raw
  repository files, the Hugging Face model API (`/api/models/<id>?blobs=true`) and the dataset web pages named in
  each row. Generic queries only.
- Timing note: AUTO_FACTS.md (00:42) was saved one minute before codex-r1.md (00:43) and after claude-r1.md (00:40).
  Codex cites neither AUTO_FACTS.md nor the AUTO-1 measurements and says "This report contains no new local
  measurements" (codex-r1.md:86). The comparison treats that as missing input, not as a mistake by Codex.

## 1. Points of agreement
Both reports reach these positions independently:
1. **No ready-made permissive model extracts this project's fact vocabulary.** Codex: "Insufficient evidence for a
   permissively licensed, pretrained end-to-end facade parser" (codex-r1.md:85). Claude: section 3, "a custom model
   from scratch", with inverse procedural fitting to the project's own grammar (claude-r1.md:142-144).
2. **Facade geometry and placement stay rule-based.** The compiler owns release frames, footprints, F1-F6 and mesh
   budgets. Learned parts only propose facts. Codex: codex-r1.md:15 and :69. Claude: claude-r1.md:251-258.
3. **Wrong-building association is a first-class failure mode.** Codex: "Measure wrong-building assignments
   separately" and "Fix association first if detections land on the wrong buildings" (codex-r1.md:5, :81). Claude:
   registration is the top priority (claude-r1.md:37, :238-241). They disagree on order (D1), not on importance.
4. **Abstention over invention.** Unseen or unreadable walls carry no observed fact. Codex: an "unknown" state and
   "zero observed facts on wholly unseen walls" (codex-r1.md:7, :74). Claude: a `readable` flag, abstention, and a
   test for elements emitted on unreadable walls (claude-r1.md:174, :282).
5. **Classical geometry first.** Both name COLMAP and plane fitting or rectification as the CPU baseline.
6. **The same short list of usable model candidates:** Grounding DINO Tiny (Apache-2.0), SAM 2.1 Tiny (Apache-2.0),
   Depth Anything V2 Small (Apache-2.0), MoGe-2 ViT-S normal (MIT). Base/Large Depth Anything V2 are CC BY-NC 4.0.
   All of these licence rows were re-checked and are CONFIRMED (section 3).
7. **Image-to-3D and generative layout cannot provide observed facts.** Claude: "Poor fit" (claude-r1.md:46).
   Codex: a learned generator only for "plausible fallback geometry", rejected "if any generated component becomes
   an observed fact" (codex-r1.md:55).
8. **Synthetic training data rendered by the project, with labels for free.** Both propose randomised camera,
   lighting, occlusion and materials, from project-owned or CC0 inputs (claude-r1.md:179-188; codex-r1.md:75).
9. **Hold-out by region, not only by building.** Claude: a cross-region test (claude-r1.md:232-233). Codex: "Hold
   out entire regions, building identities, capture sequences" (codex-r1.md:62).
10. **Determinism:** pinned weights with hashes, fixed seeds and thresholds. Codex adds byte-identical canonical
    facts on repeat runs (codex-r1.md:64). Claude: claude-r1.md:222-223.
11. **Licence of the training data is separate from the licence of the weights.** Mapillary CC BY-SA reach is
    unresolved in both reports.

## 2. Disagreements and differences in recommendation
**D1. What runs first: registration, or detection on aligned images.**
- Claude: "S0 registration (classical optimisation, no learning) ... Pass when the AUTO_FACTS.md gate pass rate
  exceeds 0.7, and the DEMO-16 corner bar is met" (claude-r1.md:238-241).
- Codex: "The best first experiment is local window, door, shopfront and balcony detection on a street image aligned
  to a known building wall" (codex-r1.md:5). Rank 1 is "Classical registration and layout fitting plus Grounding
  DINO Tiny" (codex-r1.md:52).
- Local evidence (LOCAL-MEASURED, AUTO_FACTS.md 5.1): with published poses, 71 of 100 candidate views fail the gate
  on sky, and 12-13 of 31 buildings have no readable view. Codex's experiment assumes an "aligned" image, which does
  not exist today. On ordering, the local measurement supports Claude. Codex already makes association a condition
  of its plan (codex-r1.md:81).
- Still UNPROVEN: that registration *can* reach its bar. DEMO-16 refined poses reached a 25.5 px and 49.7 px median
  against a 6 px bar (handoffs/DEMO-16-final.md:10-13, LOCAL-MEASURED). That is the main falsification risk for D1.
- Test: E1/S0 as pre-registered (AUTO_FACTS.md 4.2), scored on two streets.

**D2. Which detector to seed with: OWLv2 or Grounding DINO Tiny.**
- Claude: "OWLv2 seed now; custom head later" (claude-r1.md:262). OWLv2 is already local and measured (DEMO-11:
  P 0.80, R 0.28 on 10 walls, research/demo-11-facade-layout.md:12, CONFIRMED in that file).
- Codex: Grounding DINO Tiny, with SAM 2.1 Tiny as an ablation (codex-r1.md:52).
- Neither report has a facade measurement for Grounding DINO. Its 48.4 zero-shot COCO AP is real (see C4), but
  Codex itself says COCO AP "gives no estimate of shopfront or facade-opening accuracy" (codex-r1.md:32).
- UNPROVEN. Test: both detectors on the same registered crops after S0. Score opening P/R and floors/bays exact with
  the AUTO-1 harness. Grounding DINO needs a 689 MB download (needs approval).

**D3. Custom model: frozen pretrained backbone or random initialisation.**
- Claude: "frozen DINOv2-small (Apache-2.0, 88 MB) plus a small head"; from scratch "only worth it if the
  pretrained-backbone path fails on licence grounds" (claude-r1.md:208, :219-220).
- Codex: "Train from random initialization ... 3-8M parameter encoder-decoder", aiming at "a permissively releasable
  checkpoint" (codex-r1.md:34, :76).
- The licence premise: DINOv2 code and weights are Apache-2.0 (CONFIRMED: dinov2 README, "DINOv2 code and model
  weights are released under the Apache License 2.0"; HF `facebook/dinov2-small` `license: apache-2.0`, 88,249,960
  bytes). Its LVD-142M training data is not released, and I found no restrictive term on it. Whether undisclosed
  training data can reach a fine-tuned head is a legal question: UNPROVEN.
- The accuracy premise is UNPROVEN on both sides.
- Test: one ablation on the same synthetic set and the same held-out real facades. Arm A is frozen DINOv2-small
  plus a head; arm B is a 3-8M encoder-decoder from scratch. Report accuracy at matched coverage, CPU training time
  and CPU inference time.

**D4. What the model predicts: the layout record directly, or masks then a fitter.**
- Claude: "Not free text. The target is the generator's own layout record" (claude-r1.md:168-176).
- Codex: "Predict semantic masks and opening centers or corners". A "constrained fitter" then turns them into
  wall-space evidence (codex-r1.md:76, :69).
- Trade-off (DEDUCED):
  - Claude's target can be checked directly against hand facts, but cannot express what the grammar lacks.
  - Codex's target can express irregular facades, but adds a fitting stage with its own failure modes.
- UNPROVEN. Test: on the same held-out set, score record-direct against masks-plus-fitter. Use a stratum of
  irregular facades (FELLS-3 noted facts the schema cannot express).

**D5. Synthetic data from the project generator only, or from independent procedural families too.**
- Claude: "Run `facade.py` with those layouts and render each wall" (claude-r1.md:182).
- Codex: "Generate independent procedural families with irregular openings, blank walls and alternate floor heights
  to avoid teaching the model that the current compiler's typical layouts are universal" (codex-r1.md:75).
- This is a real gap in Claude's plan. A model trained only on `facade.py` output can learn to output only layouts
  `facade.py` can draw.
- UNPROVEN whether it matters in practice. Test: hold out one grammar family in training. Measure the drop on it and
  on the irregular real stratum.

**D6. Which baseline a learned stage must beat.**
- Claude: it must "beat the leave-one-out regional prior, not only the majority class" (claude-r1.md:230-231).
- Codex: "≥10 percentage points more visible-opening recall than classical CV at matched precision", compared with
  "the current rule-only output" (codex-r1.md:74, :73).
- Local evidence (LOCAL-MEASURED, AUTO_FACTS.md 5.2): the LOO regional prior beat every extractor. Colour CIEDE2000
  median 11.6 for the prior against 26.6 classical; floors 0.71 for the prior against 0.22 classical. A gate that
  only beats classical CV would pass systems that lose to the prior.
- The comparison is not decided on taste: both baselines should be required (section 5).

**D7. Acceptance gates: numbers and what they measure.**
- Codex proposes: ≥98 % precision on accepted wall association; ≥95 % opening-class precision; +10 pp recall;
  ≤0.15 m median centre error; zero observed facts on unseen walls (codex-r1.md:74).
- Claude / AUTO-1 pre-registered (AUTO_FACTS.md 4.4): binary facts accuracy ≥0.8 at coverage ≥0.6 and ≥ majority
  + 0.1; floors exact ≥0.8; colour median ≤10 and p90 ≤20; bays ≤0.3 m. For S0: corner bar plus a gate pass rate
  ≥0.7.
- They measure different things.
  - Claude's S0 gate pass rate is not association correctness. AUTO_FACTS.md 6 admits "A view that passes but is
    shifted by one house reads the neighbour. This is not measured."
  - Codex's association precision fills that gap. But no association ground truth exists yet, and no metric
    reference exists for the 0.15 m bar (DEDUCED from AUTO_FACTS.md 5 and 6).
- UNPROVEN whether Codex's numbers are attainable. Test: label which building each of the ~100 candidate views
  shows, plus projected corners, by an annotator of another model family. Then compute association precision for
  the current gate and for S0.

**D8. Compute: CPU first, or GPU first.**
- Claude: "Every speed below is for the CPU with 2 threads"; Stage B "needs a GPU ... ROCm torch: a dependency
  install, which needs approval" (claude-r1.md:28, :215-217).
- Codex: "Evaluate on the GPU first and measure CPU batch-1 separately"; training estimated in "6-28 GPU-hours per
  run" (codex-r1.md:32, :76).
- Local check (LOCAL-MEASURED 2026-12-09, this session):
  - `lspci` shows a Navi 31 card.
  - `/opt/rocm` exists (version file reads `10.1.0`), and `rocminfo` lists `gfx1100`, "AMD Radeon RX 7900 XTX".
  - The system `python3` has no torch.
  - Load average was about 20 on 16 threads, with 41 GB of swap in use.
- So the ROCm runtime is installed, but no ROCm torch build has been found (AUTO-1-final.md). Codex's "GPU first" is
  not runnable today without an unauthorised install. It may become runnable with one wheel install, which is a
  smaller step than Claude's wording implies.
- UNPROVEN: GPU throughput on this shared PC. Test (after approval): install ROCm torch in a separate env, then time
  DINOv2-small and SAM 2.1 Tiny forward passes on 200 crops against CPU at 2 threads.

**D9. Image-to-3D as a comparator.**
- Claude: none fits (claude-r1.md:109).
- Codex: TRELLIS.2 is "Useful as a research comparator", with the full stack "pending review" (codex-r1.md:39).
- Settled by primary sources for the brief's usable bar (see C9): **NOT USABLE.** The stack depends on a
  non-commercial renderer and two custom-licence models, and requires an NVIDIA GPU with at least 24 GB. Its value as
  a research comparator is not a licence question, but it cannot run on this PC.

**D10. Point-cloud networks (PTv3).**
- Claude: little added over roofer and `lidar_shapes`; weights "trained on indoor and driving datasets whose terms
  are often non-commercial" (claude-r1.md:147-149).
- Codex: "MIT code and a release explicitly listing the ScanNet checkpoint as MIT"; test it where dense scans defeat
  plane fitting (codex-r1.md:36, :54).
- The licence half is settled (C6): the code claim is WRONG for the PTv3 repository, the checkpoint MIT claim is
  CONFIRMED, and the ScanNet data terms are non-commercial (CONFIRMED). The accuracy half is UNPROVEN.
- Test: no data here yet. Only relevant once a dense terrestrial or mobile scan of a test street exists.

**D11. Generative layout: which family, and how much value.**
- Claude: House-GAN and HouseDiffusion, "No value for facades" (claude-r1.md:152-153).
- Codex: LayoutDM (Apache-2.0 code, CONFIRMED by API) for fallback arrangements, rank 4, behind a blinded comparison
  (codex-r1.md:38, :55).
- These are different representatives, not a real conflict. Both say no permissive facade checkpoint exists. Codex's
  blinded-comparison test is the right falsifier; it applies to fallback looks, not to accuracy.

**D12. CMP Facade dataset.**
- Claude: "CC BY-SA on the official page ... Usable for fine-tuning if share-alike ... is accepted" (claude-r1.md:199-200).
- Codex: "Hold CMP ... until rights for the exact images and annotations are established", since CMP was
  "assembled from multiple sources" (codex-r1.md:46).
- The page statement is CONFIRMED: "This work is provided under Attribution-ShareAlike license", 606 images
  (https://cmp.felk.cvut.cz/~tylecr1/facade/). Codex's concern is whether the assemblers held the right to licence
  third-party source images: UNPROVEN. Check: the CMP technical report's source list, then each source's terms.

## 3. Claims checked against primary sources or local measurements
| # | Claim (report) | Verdict | Evidence |
|---|---|---|---|
| C1 | COLMAP licence: "BSD-3-Clause" (Codex), "NOASSERTION (BSD-style, verify)" (Claude) | **CONFIRMED** BSD 3-clause text | `api.github.com/repos/colmap/colmap/license` -> `LICENSE`: "The COLMAP library is licensed under the new BSD license ... Building COLMAP with these dependencies may affect the resulting COLMAP license." Codex's link `COPYING.txt` now returns 404 (the file is `LICENSE`). The dependency caveat matters for prebuilt pycolmap wheels: check their bundled licences. |
| C2 | MoGe code "MIT with vendored Apache-2.0 DINOv2" (Codex); "NOASSERTION (mixed: verify)" (Claude) | **CONFIRMED** (Codex) | `microsoft/MoGe` `LICENSE` holds the MIT text followed by the Apache-2.0 text. HF `Ruicheng/moge-2-vits-normal`: `license: mit`, only `model.pt` 140,550,416 bytes, so Claude's pickle caveat is also CONFIRMED. |
| C3 | Grounding DINO Tiny "692 MB safetensors" (Codex), 689 MB (Claude) | **WRONG** (minor, Codex) | HF API: `model.safetensors` 689,359,096 bytes; `pytorch_model.bin` 691,914,602 bytes. `license: apache-2.0`, not gated, rev a2bb814d. |
| C4 | GroundingDINO-T 48.4 zero-shot COCO AP (Codex) | **CONFIRMED** | GroundingDINO README table: "48.4 (zero-shot) / 57.2 (fine-tune)". Code `Apache-2.0` (API). |
| C5 | SAM 2.1 Tiny: Apache-2.0 code and checkpoints; 38.9 M; 91.2 FPS; 76.5 J&F (Codex) | **CONFIRMED** | sam2 README: "The SAM 2 model checkpoints ... are licensed under Apache 2.0"; the table row is 38.9 / 91.2 / 76.5; "Speed measured on an A100 with torch 2.5.1, cuda 12.4" and compiled. HF size 155,908,064 bytes. |
| C6 | PTv3: "MIT code and ... ScanNet checkpoint as MIT", 46.2 M, 77.6 % mIoU (Codex) | **WRONG** for the code; **CONFIRMED** for checkpoint, size and score | `Pointcept/PointTransformerV3` `LICENSE` = "Attribution-NonCommercial 4.0 International". The README says "The code is released under CC BY-NC 4.0 with an additional permission for research use". NOTICE: commercial use "requires a separate commercial license". The model-zoo row is "`ptv3_scannet` 46.2M ... MIT". The `Pointcept/Pointcept` framework is `MIT` (API), and its table has "PTv3 ScanNet ... 77.6%". Codex conflated the two repositories. |
| C7 | PTv3 weights' training data "often non-commercial" (Claude, unverified) | **CONFIRMED** for ScanNet | ScanNet TOS (PDF linked from the ScanNet README): "Researcher shall use the Database only for non-commercial research and educational purposes." Whether those terms reach MIT-labelled weights is UNPROVEN (legal). |
| C8 | DUSt3R "CC BY-NC-SA for the code: unverified" (Claude) | **CONFIRMED**, and MASt3R too | `naver/dust3r` and `naver/mast3r` `LICENSE`: "licensed under the Creative Commons Attribution-NonCommercial-ShareAlike 4.0 license". |
| C9 | TRELLIS.2: 4B, MIT core, ≥24 GB NVIDIA, dependency terms pending (Codex); TRELLIS needs CUDA, unverified (Claude) | **CONFIRMED**; the "pending" licence question is settled as **NOT USABLE** under the brief | TRELLIS.2 README: "An NVIDIA GPU with at least 24GB of memory is necessary"; "This model and code are released under the MIT License"; nvdiffrast and nvdiffrec "governed by its own License". nvdiffrast `LICENSE.txt`: "'non-commercially' means for research or evaluation purposes only". HF `TRELLIS.2-4B/pipeline.json` loads `facebook/dinov3-vitl16-pretrain-lvd1689m` (`dinov3-license`, gated manual) and `briaai/RMBG-2.0` (`bria-rmbg-2.0`, gated). Claude's statement was about TRELLIS v1, which was not re-checked. |
| C10 | Hunyuan3D-2 "territorial limits: unverified" (Claude) | **CONFIRMED** | `Tencent-Hunyuan/Hunyuan3D-2` `LICENSE`: "THIS LICENSE AGREEMENT DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA". The project's NL region is in the EU. |
| C11 | SuperPoint weights non-commercial; LightGlue Apache-2.0; ALIKED BSD-3 (Claude) | **CONFIRMED** | LightGlue README: "The pre-trained weights of LightGlue and the code ... are released under the Apache-2.0 license ... SuperPoint follows a different, restrictive license ... ALIKED was published under a BSD-3-Clause license." Consequence: use LightGlue with ALIKED or DISK, not SuperPoint. |
| C12 | Depth Anything V2: Small Apache-2.0, Base/Large/Giant CC BY-NC 4.0 (both) | **CONFIRMED** | DA-V2 README: "Depth-Anything-V2-Small model is under the Apache-2.0 license. Depth-Anything-V2-Base/Large/Giant models are under the CC-BY-NC-4.0 license." HF: Small `apache-2.0`, 99,173,660 bytes; Metric-VKITTI-Small `apache-2.0`, a `.pth` pickle. |
| C13 | OpenCV ≥4.5 Apache-2.0 (Codex); LayoutDM Apache-2.0 (Codex); GLOMAP BSD-3 (Claude) | **CONFIRMED** | GitHub API `spdx_id`: opencv `Apache-2.0`, layout-dm `Apache-2.0`, glomap `BSD-3-Clause`. The "≥4.5" version boundary itself was not re-read. |
| C14 | SA-1B "research-only per DEMO-11 (verify)" (Claude); not raised by Codex | **CONFIRMED** at the level of the dataset terms; reach to Apache-2.0 SAM weights is **UNPROVEN** | Meta's dataset page and a published SA-1B Dataset Research License copy (found by web search; the Meta downloads page did not render to the fetcher) give research use only. The page should be opened in a browser and the clause quoted before this is cited as final. |
| C15 | Cityscapes non-commercial (Codex; Claude "from memory") | **CONFIRMED**, and stronger than either report says | Cityscapes licence: "made freely available ... for non-commercial purposes"; item 4: "you may not use the dataset or any derivative work for commercial purposes". Item 3 names "models trained on it" as derivative works. So any checkpoint trained on Cityscapes is excluded. |
| C16 | ADE20K images non-commercial (Claude, via DEMO-11) | **CONFIRMED** | ADE20K terms: "Researcher shall use the Database only for non-commercial research and educational purposes." This bears on Claude's OneFormer and UperNet ADE rows: weights are MIT but trained on NC data, the same open question as C7 and C14. |
| C17 | Mapillary images CC BY-SA (both) | **CONFIRMED** (indirect) | The help page returned HTTP 403 to the fetcher. A web search summary of the same page and Mapillary's 2014 blog post agree on CC BY-SA 4.0. The search also shows Mapillary's Terms of Use allow other terms, including BY-NC-SA, for some content: check per image source. |
| C18 | arXiv 2309.15523 is "facade parsing research" (Codex) | **CONFIRMED** | Wang, Zhang, Zhang, Li, Li, Nakashima, "Improving Facade Parsing with Vision Transformers and Line Integration", 2023. Codex's 3-8 M parameter target is its own ESTIMATE, not taken from this paper. |
| C19 | arXiv 1308.0419 (Codex); Wu, Yan, Dong, Zhang, Wonka 2014 (Claude) | **CONFIRMED** | arXiv: "Inverse Procedural Modeling of Facade Layouts", same five authors, first posted 2013-08-02. |
| C20 | Nishida, Bousseau, Aliaga, CGF (Eurographics) 2018; "CNNs trained on synthetic renders of procedural buildings" (Claude) | Venue **CONFIRMED**; training detail **UNPROVEN** | CGF 37(2), DOI 10.1111/cgf.13372 (search results; Eurographics diglib). The abstract could not be fetched (PDF over size limit, HAL blocked). Check: open the PDF and quote the training-data section. The method is also interactive (the user gives a silhouette), which limits it as a precedent for full automation. |
| C21 | DINOv2 Apache-2.0 (Claude) | **CONFIRMED** | See D3. The README's "FAIR Noncommercial Research License" line refers to XRay-DINO only, not DINOv2. |
| C22 | Codex citation DESIGN.md:330 as "Documented photo pose issue" | **CONFIRMED** | DESIGN.md:333-334: "buildings were identified by eye because the photo poses are metres off". |
| C23 | OWLv2 P 0.80 / R 0.28 (Claude) | **CONFIRMED** (project file) | research/demo-11-facade-layout.md:12 and :104. HF `google/owlv2-base-patch16-ensemble` `apache-2.0`, 619,918,824 bytes. The terms of its detection training data (O365 / VG) were not checked in either report: UNPROVEN, check the OWLv2 model card "training data" section. The same check applies to Grounding DINO (O365, claude-r1.md:72). |
| C24 | SigLIP size "813 MB" (claude-r1.md:62) against "779 MB" (AUTO-1-final.md:41) | Not a conflict | HF `model.safetensors` = 812,672,320 bytes = 775 MiB. One figure is decimal MB, the other is likely a disk-usage figure. Check `du -b` on the cached file. |
| C25 | "No ROCm build of torch" (Claude) | **CONFIRMED** in substance, with a correction | See D8. The ROCm runtime exists system-wide and sees gfx1100, so the missing piece is a torch wheel, not the whole ROCm stack. |

Project-internal inconsistency found while checking, outside both reports: DESIGN.md:331-332 says "The DEMO-19 photo
facts are OPEN (Mapillary, CC BY-SA 4.0 ...)". AUTO_FACTS.md:54-55 says facts derived from CC BY-SA photos "stay
PRIVATE until share-alike reach is resolved". One of the two documents' owners must reconcile this; it decides
whether automatic facts can ship OPEN.

## 4. What only one report covers
**Only Claude:**
- Local measurements: machine state, SigLIP CPU speed, and the AUTO-1 results that show association as the
  bottleneck and the regional prior as the strongest predictor.
- **Data-derived regional priors** that replace hand-written style sets (AUTO_FACTS.md 4.3). Codex has nothing on
  this, and it is the only automatable appearance source that measured well here.
- Wider licence sweep: CLIP, SigLIP/SigLIP2, DINOv3, RT-DETR, DETR, Florence-2 (with the `trust_remote_code` risk),
  Ultralytics AGPL, OneFormer/UperNet/Mask2Former/SegFormer, DepthPro, Marigold, VGGT, DUSt3R, TripoSR, TRELLIS v1,
  Hunyuan3D-2, SF3D, diffusion texture models (FLUX, Sana, SDXL-Turbo, PixArt).
- Pickle-format risk (loading `.bin`, `.pt` or `.ckpt` executes code).
- A second annotator of another model family for ground truth (E4); calibration that did not transfer.
- GPL tools (roofer, PolyFit) run as separate processes.

**Only Codex:**
- Inputs by sensor: nadir and oblique aerial, airborne against terrestrial or mobile point clouds, with acceptance
  conditions for each (codex-r1.md:21-23). Claude does not treat aerial imagery, which the brief asks for.
- A three-state evidence record (observed / inferred / unknown); keep a richer experiment record and emit only
  current-schema fields (codex-r1.md:15).
- Adversarial tests: perturbed poses, swapped adjacent buildings, conflicting capture dates, reused IDs, interrupted
  writes, atomic publication under an input-manifest digest, CPU/GPU drift near thresholds (codex-r1.md:61-64).
- Independent procedural families against generator bias (D5).
- Explicit association and geometric-error gates (D7).
- Training and rendering cost arithmetic with stated assumptions (codex-r1.md:76).
- Licence excerpts for Apache, MIT, BSD and CC0 (codex-r1.md:27).
- USGS 3DEP as public-domain lidar; Poly Haven CC0 terms.
- Street details (kerbs, markings, furniture) through the same hand-off (codex-r1.md:69).

## 5. Merged draft recommendation and staged plan
Status: a draft for the coordinator. Disagreements stay marked [Dn], and each gate names its test. Nothing here is
decided on taste.

**Recommendation (DEDUCED from the measurements and checks above):**
1. No learned stage ships facts until association is measured and fixed. Both reports allow this. The local data
   (71/100 sky failures) makes it first in practice [D1].
2. Every learned stage must beat **both** the LOO regional prior and the geometry prior (Claude), **and** classical
   CV at matched precision (Codex) [D6].
3. Data-derived regional priors go ahead in parallel as the non-learned appearance source (Claude only, not disputed
   by Codex).
4. Licence screen for candidates, from the checks in section 3:
   - **Usable:** SAM 2.1 Tiny, Grounding DINO Tiny, OWLv2, SigLIP, DINOv2-small, Depth Anything V2 Small, MoGe-2
     ViT-S (pickle), LightGlue + ALIKED/DISK, COLMAP, GLOMAP, OpenCV.
   - **Out:** TRELLIS.2 stack, DUSt3R/MASt3R, PTv3 code, Hunyuan3D-2, any Cityscapes-trained checkpoint, SuperPoint.
   - **Open:** whether research-only training data (SA-1B, ScanNet, ADE20K, O365) reaches permissively licensed
     weights or their outputs. This needs the licence workstream, not an engineering decision.

**Stages, each gated on the previous one:**
- **S0a. Association ground truth (from Codex step 1, Claude E4).**
  - For the ~100 FELLS candidate views, label which building each view shows, the projected corners, and
    visible/unknown, by an annotator of another model family.
  - Validate the scorer on deliberately wrong associations.
  - Output: association precision for the current gate (the baseline).
- **S0b. Registration (Claude S0, classical, CPU).**
  - Gates: the DEMO-16 corner bar (median ≤6 px, p90 ≤12 px), gate pass rate ≥0.7 on two streets, and association
    precision on the S0a labels. Codex proposes ≥98 % as a pilot number; attainability is UNPROVEN [D7].
  - Falsified if, after a pre-registered search range, it fails on both streets (DEMO-16's 25-50 px is the warning).
  - If it fails, Codex's fallback is to abstain on ambiguous association. Coverage then falls, and the priors carry
    appearance.
- **S1. Re-measure on registered crops.**
  - Arms: classical, calibrated SigLIP, OWLv2 and Grounding DINO Tiny [D2], each with and without SAM 2.1 Tiny
    masks.
  - Baselines: the LOO prior, the geometry prior and the current rule-only output.
  - Bars: AUTO_FACTS.md 4.4, plus Codex's opening P/R and blank-wall false-positive tests.
  - The Grounding DINO download (689 MB) needs approval.
- **P (parallel). Regional priors (AUTO_FACTS.md 4.3).**
  - Validate cross-region (E5) on a second place, read by another-family annotator.
  - Falsified if a prior trained elsewhere is worse than the generic default.
- **S2. Custom model, only if S1 shows that association is sound and the residual is missed classes, boundaries or
  throughput (both reports).**
  - Run as ablations, not choices:
    - frozen DINOv2-small head against a 3-8 M model from scratch [D3];
    - layout record against masks plus fitter [D4];
    - `facade.py`-only synthetic data against an added independent procedural family [D5].
  - Time CPU first (cache 200 DINOv2 features; one epoch of the small model on 1k crops; render 100 crops). GPU work
    only after an approved ROCm torch install [D8].
  - Gate: beats S1's best arm and the priors on geographically held-out real facades.
- **S3. Geometry add-ons only for measured residuals (both).**
  - Monocular depth and normals for registration or occlusion failures.
  - COLMAP multiview where sequences overlap.
  - Point networks only after a dense scan exists and a permissive code path is found (PTv3 code is CC BY-NC) [D10].
- **Out of scope:** image-to-3D [D9] and diffusion textures (both reports). Learned layout generators only as a
  blinded fallback-look test (Codex rank 4) [D11].

**Open items for the coordinator:**
1. Approve or refuse the ROCm torch install [D8] and the Grounding DINO download [D2].
2. Send the training-data-reach question (C7, C14, C16, C23) and the OPEN/PRIVATE photo-fact inconsistency to the
   licence workstream.
3. Before citing them, have someone open the Nishida 2018 PDF (C20), the SA-1B licence page (C14) and the CMP
   source list (D12).
