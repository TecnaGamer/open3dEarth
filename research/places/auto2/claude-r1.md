# AUTO-2 Round 1, Claude side: models and methods for building and street facts anywhere

- Author: Claude Opus (AUTO-1 session), 2026-12-09. Written without reading any other Round 1 output.
- Brief: [BRIEF.md](BRIEF.md). Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
- Companion measurement (same session): [../AUTO_FACTS.md](../AUTO_FACTS.md). Audit: [../SCALING.md](../SCALING.md).

## How the licence and size rows were checked (and what was not)
- **Hugging Face rows** (PUBLISHED, read 2026-12-09):
  - Read from `https://huggingface.co/api/models/<id>?blobs=true`.
  - Each row quotes the card front matter field `license:` ("cardData.license"), the gating flag, the total size
    of the weight files and the revision hash.
  - The card field is the publisher's declaration, not a reviewed LICENSE file.
- **GitHub rows** (PUBLISHED, read 2026-12-09):
  - Read from `https://api.github.com/repos/<repo>` (`license.spdx_id`).
  - `NOASSERTION` means GitHub could not classify the licence: usually a custom or mixed licence, and I did not read
    it.
- **Licence text**: read for one model only, `google/siglip-base-patch16-224` (`license: apache-2.0`, model card
  written by the Hugging Face team). The upstream code repository, `google-research/big_vision`, is Apache-2.0. For
  every other row, the full LICENSE text was NOT read in this round. Rows whose verdict depends on reading it are
  marked "verify".
- **Training-data terms** are often stricter than the weights' licence. Where a row repeats DEMO-11's survey
  (`research/demo-11-facade-layout.md` section 4, a sub-agent's summary), it says so; those rows are unverified here.
- **Machine** (LOCAL-MEASURED 2026-12-09):
  - CPU: 16 threads. RAM: 62 GB, of which about 31 GB is used and 43 GB of swap is in use: a shared PC.
  - GPU: an AMD Radeon RX 7900-class card. No CUDA. No ROCm build of torch in any project environment.
  - The CPU torch 2.15 environment is `<data>/envs/demo11`. Installing ROCm torch would be a dependency install,
    which is not authorised now.
  - Every speed below is for the CPU with 2 threads at `nice 19`, unless it is marked otherwise.
- **Usable vs restricted**: "Usable" means the weights' licence is Apache-2.0, MIT, BSD or CC0. Non-commercial,
  RAIL-type, "community" or custom licences are listed separately in section 2.9, as the brief asks.

## 1. Question 1: which model families could extract the facts or the structure
Everything in this section is DEDUCED from what each family outputs, unless it is labelled otherwise.

| Family | Input | What it could give the pipeline | Fit |
|---|---|---|---|
| Pose refinement and registration (classical optimisation, feature matching, SfM) | street photos + released walls / lidar | **Associating a photo with a building**: which pixels belong to which facade. This is the stage that fails first. | Highest priority (AUTO_FACTS.md 5: 71 of 100 candidate views fail on vertical misregistration, LOCAL-MEASURED) |
| Open-vocabulary detection (OWLv2, Grounding DINO) | rectified facade crop | Windows, doors, shop windows, awnings, shutters as boxes. Floors and bays come from clustering the boxes. | Good seed. OWLv2 is precise but low-recall (DEMO-11 P 0.80 R 0.28, LOCAL-MEASURED on 10 walls) |
| Closed-set detectors (DETR, RT-DETR) | crop | Nothing out of the box (COCO classes). A base for a custom facade detector. | Custom training only |
| Promptable / class-free segmentation (SAM 2.1) | crop + box or point prompts | Exact opening masks from detector boxes; occluder masks (cars, trees) | Useful refiner |
| Semantic segmentation (ADE20K-trained: Mask2Former, OneFormer, UperNet, SegFormer) | photo | Sky / building / window / door / tree / car masks. Sky and building masks would drive registration. | Licence or pickle problems (section 2.3) |
| Image-text embeddings (SigLIP, CLIP) | crop | Categorical facts by zero-shot prompts (shopfront, material, cornice, shutters, awning) | Measured here: needs calibration, and still loses to the regional prior (AUTO_FACTS.md 5) |
| Self-supervised backbones (DINOv2) | crop | Features for a small trained head (facade parsing, material) and for retrieval of similar facades | Best base for a custom model |
| Monocular depth / normals (Depth Anything V2 Small, MoGe-2) | photo | Relative or metric depth and normals: facade plane, occluders in front, balcony and oriel depth, registration constraints | Plausible helper, unmeasured |
| Multi-view reconstruction (COLMAP/pycolmap, GLOMAP, DUSt3R/MASt3R/VGGT) | photo sequences | Camera poses and sparse or dense points that can be aligned to lidar | COLMAP works offline here (DEMO-16, LOCAL-MEASURED); the learned ones are restricted |
| Image-to-3D / single-view reconstruction (TripoSR, TRELLIS, Hunyuan3D, SF3D) | one object image | A closed mesh of an object | Poor fit: object-centric, not metric, invents unseen sides, breaks F1-F6 |
| Inverse procedural modelling (grammar fitting to images or points) | rectified facade (+ depth) | Directly the generator's parameters (floors, bays, element types, symmetry) | Best target representation; few usable implementations |
| Learned shape grammars / neural procedural models | many facades | Grammar priors per region | Research stage |
| Point-cloud and roof networks (Point Transformer V3, PolyFit, roofer) | lidar | Roof planes, roof type, dormers, wall protrusions | The classical tools already in use (roofer, lidar_shapes) cover most of this |
| Generative layout models (House-GAN, HouseDiffusion; road-graph generators) | graph constraints | Floor plans or street graphs | Little value: OSM gives streets almost everywhere; floor plans are not needed for facades |
| Diffusion for textures (FLUX, Sana, SD-family) | prompt or exemplar | Wall and material textures | Mostly restricted, or too large for this PC; also non-deterministic |
| Classical texture synthesis (image quilting, Wang tiles, procedural) | exemplar or CC0 material | Tileable wall textures | Fits today; already used (CC0 bricks, procedural render) |
| Classical CV (colour clustering, projection profiles, edge statistics) | rectified crop | Wall colour, floors and bays from repetition, shop band | Measured here: works on clean synthetic input, fails under misregistration |

## 2. Question 2: licence, size, speed, input, maturity
Speeds are ESTIMATE unless they are labelled LOCAL-MEASURED. "Size" is the size of the weight files in the Hugging
Face repository; where safetensors and a pickle copy both exist, it is the safetensors size.

### 2.1 Image-text and backbones
| Model | Weights licence (card `license:`) | Code | Size | Speed here | Notes |
|---|---|---|---|---|---|
| google/siglip-base-patch16-224 (rev 7fd15f06) | `apache-2.0` (card read) | big_vision `Apache-2.0` | 813 MB | **LOCAL-MEASURED**: load 4-5 s; about 0.15-0.2 s per 224 px crop, 2 threads (about 90 crops in about 16 s) | Downloaded (`<data>/cache/models/siglip-base-patch16-224`, SHA256SUMS). Training data WebLi: not released. |
| google/siglip2-base-patch16-224 | `apache-2.0` | big_vision | 1,501 MB | ESTIMATE about 2x SigLIP | Over the 1 GB per-model cap of this task; not downloaded |
| facebook/dinov2-small / -base | `apache-2.0` | dinov2 `Apache-2.0` | 88 / 346 MB | ESTIMATE 0.05-0.3 s per crop | Best backbone for a custom head |
| facebook/dinov3-vits16 | `other` (`dinov3-license`), gated "manual" | `NOASSERTION` | 86 MB | n/a | Custom licence, needs an account: excluded until it is read |
| openai/clip-vit-base-patch32 | no `license:` field on the card | (openai/CLIP is MIT: not re-read) | 605 MB (pickle only) | n/a | Excluded: the licence is not declared on the card; DEMO-11 noted a card saying deployed use is out of scope (verify) |

### 2.2 Detection
| Model | Weights licence | Code | Size | Speed here | Notes |
|---|---|---|---|---|---|
| google/owlv2-base-patch16-ensemble | `apache-2.0` | transformers | 620 MB | LOCAL-MEASURED (DEMO-11): 5.7-10 s per wall, 2 threads | Already in `<data>/models/`. Precise, low recall. |
| IDEA-Research/grounding-dino-tiny | `apache-2.0` | GroundingDINO `Apache-2.0` | 689 MB | ESTIMATE similar to OWLv2 | Training data includes O365 (academic-use terms, per DEMO-11; verify) |
| PekingU/rtdetr_r18vd | `apache-2.0` | transformers | 81 MB | ESTIMATE about 0.2-0.5 s per image on CPU | COCO classes only: a base for a custom facade detector |
| facebook/detr-resnet-50 | `apache-2.0` | detectron2-style, `Apache-2.0` | 167 MB | ESTIMATE about 1 s | Slower to fine-tune than RT-DETR |
| microsoft/Florence-2-base | `mit` | remote code | 463 MB | ESTIMATE 1-3 s | Needs `trust_remote_code` (executing downloaded code: must be read first); DEMO-11 notes a native port (verify) |
| Ultralytics YOLO | n/a | `AGPL-3.0` | | | Excluded (copyleft for an MIT project) |

### 2.3 Segmentation
| Model | Weights licence | Code | Size | Notes |
|---|---|---|---|---|
| facebook/sam2.1-hiera-tiny / -small | `apache-2.0` | sam2 `Apache-2.0` | 156 / 184 MB | Class-free masks from prompts. Training data SA-1B is research-only per DEMO-11 (verify whether that binds outputs). ESTIMATE 1-3 s per image on CPU. |
| shi-labs/oneformer_ade20k_swin_tiny | `mit` | OneFormer `MIT` | 477 MB, pickle `.bin` only | ADE20K images are non-commercial research (DEMO-11; verify). Loading a pickle executes code: needs a safetensors conversion by a trusted path. |
| openmmlab/upernet-convnext-small | `mit` | mmsegmentation `Apache-2.0` | 328 MB, pickle only | Same ADE20K and pickle caveats |
| facebook/mask2former-swin-tiny-ade-semantic | `other` | Mask2Former `MIT` | 190 MB | Custom weights licence: verify before use |
| nvidia/segformer-b0-finetuned-ade-512-512 | `other` (NVIDIA) | SegFormer `NOASSERTION` | 15 MB | Excluded: NVIDIA research licence (DEMO-11) |

### 2.4 Depth, normals, geometry
| Model | Weights licence | Code | Size | Notes |
|---|---|---|---|---|
| depth-anything/Depth-Anything-V2-Small-hf | `apache-2.0` | Depth-Anything-V2 `Apache-2.0` | 99 MB | Relative depth. **Base and Large are `cc-by-nc-4.0`** (Base checked: excluded). ESTIMATE about 0.5-1 s per 518 px image on CPU. |
| Ruicheng/moge-2-vits-normal | `mit` | MoGe `NOASSERTION` (mixed: verify) | 141 MB, pickle `.pt` | Metric point map + normals. Pickle caveat. |
| Intel/dpt-hybrid-midas | `apache-2.0` | | 490 MB pickle | Older relative depth |
| Intel/zoedepth-nyu-kitti | `mit` | ZoeDepth `MIT` | 1,380 MB | Over the 1 GB cap; indoor/driving training data (verify) |
| apple/DepthPro-hf | `apple-amlr` | | 1,904 MB | Excluded (Apple research licence) |
| prs-eth/marigold-depth / -normals v1-1 | `openrail++` | Marigold `Apache-2.0` | 7.7 GB | Excluded: RAIL-type; too large |
| facebook/VGGT-1B | `cc-by-nc-4.0` | vggt `NOASSERTION` | 5.0 GB | Excluded |
| naver/DUSt3R ViT-L | no `license:` field | dust3r `NOASSERTION` | 2.3 GB | Excluded until read (I recall CC BY-NC-SA for the code: unverified) |
| COLMAP / pycolmap; GLOMAP | n/a | colmap `NOASSERTION` (BSD-style, verify); glomap `BSD-3-Clause` | n/a | Classical. pycolmap ran offline here: 53/53 panoramas registered (DEMO-16, LOCAL-MEASURED). |
| LightGlue + ALIKED | weights: verify per feature | LightGlue `Apache-2.0`; ALIKED `BSD-3-Clause` | small | Feature matching for photo-to-photo and photo-to-render. SuperPoint/SuperGlue weights from Magic Leap carry a non-commercial licence (`NOASSERTION` on GitHub; verify): avoid them. |

### 2.5 Image-to-3D
| Model | Weights licence | Size | Notes |
|---|---|---|---|
| stabilityai/TripoSR | `mit` | 1,677 MB (pickle `.ckpt`) | Object-centric. Over the cap. |
| microsoft/TRELLIS-image-large | `mit` | 3,299 MB | Over the cap. I believe its kernels need CUDA (unverified). |
| tencent/Hunyuan3D-2 | `other` (`tencent-hunyuan-community`) | 74.9 GB repo | Excluded (custom licence; I recall territorial limits: unverified) |
| stabilityai/stable-fast-3d | `other` (`stabilityai-ai-community`), gated | 4.0 GB | Excluded |

Verdict (DEDUCED): none of these fits.
- They give one watertight object with invented back faces and no metric scale.
- Facades must keep the released walls exactly (DESIGN.md 15, F2/F3).
- The direction review reached the same conclusion: `research/direction-review-2026-12-07/SYNTHESIS.md`, "Gaussian
  splats and image-to-3D are a poor fit". That is the same project's prior, not independent evidence.

### 2.6 Diffusion and texture synthesis
| Model | Weights licence | Size | Notes |
|---|---|---|---|
| black-forest-labs/FLUX.1-schnell | `apache-2.0`, gated "auto" (account) | 57.8 GB repo | Usable licence. Impractical on this CPU; needs an account. |
| Efficient-Large-Model/Sana_600M_512px_diffusers | `apache-2.0` on the card | 16.5 GB repo | The card says Apache, but NVIDIA's Sana licence may differ: verify the LICENSE file |
| stabilityai/sdxl-turbo | `other` (`sai-nc-community`) | 42 GB | Excluded (non-commercial) |
| PixArt-Sigma-XL-2-512-MS | `openrail++` | 2.4 GB | Excluded (RAIL) |
| stabilityai/stable-diffusion-2-1-base | API refused without credentials (2026-12-09) | | Known to be OpenRAIL++ (unverified now): excluded |

Classical texture synthesis is the usable path:
- image quilting (Efros and Freeman, SIGGRAPH 2001);
- procedural materials;
- CC0 libraries, already used by the project (DESIGN.md 15, CC0 bricks).
Diffusion adds invented detail and run-to-run variation, which conflicts with determinism (F6).

### 2.7 Inverse procedural modelling and learned grammars (literature; no weights checked)
Venues are from memory: titles and venues are PUBLISHED but not re-fetched this round, so check them before citing.
- Müller, Zeng, Wonka, Van Gool, "Image-based procedural modeling of facades", SIGGRAPH 2007. Detects repetition
  and fits a split grammar.
- Teboul et al., "Parsing facades with shape grammars and reinforcement learning", IEEE TPAMI 2013.
- Martinović, Van Gool, "Bayesian grammar learning for inverse procedural modeling", CVPR 2013.
- Wu, Yan, Dong, Zhang, Wonka, "Inverse procedural modeling of facade layouts", ACM TOG (SIGGRAPH) 2014.
- Nishida, Bousseau, Aliaga, "Procedural modeling of a building from a single image", Computer Graphics Forum
  (Eurographics) 2018. CNNs trained on **synthetic renders of procedural buildings** predict grammar parameters.
  This is the direct precedent for section 3 (verify the details).
- Code availability and licences for these: insufficient evidence (not checked).

Fit (DEDUCED): the project already has the grammar. The facade generator's layout record (DESIGN.md 15, decision AD)
is a parameter vector. Fitting that record to a rectified crop is inverse procedural modelling restricted to our own
grammar, which avoids learning a general grammar.

### 2.8 Point clouds, roofs, layouts
- **Point Transformer V3** (Pointcept, code `MIT`):
  - Weights are trained on indoor and driving datasets whose terms are often non-commercial (unverified).
  - It adds little over the classical roof tools for this project.
- **PolyFit** (`GPL-3.0`) and **roofer** (`GPL-3.0`, already in `<data>/envs/roofer`):
  - Run as separate tools: the GPL binds their code, not the meshes they output (DEDUCED, not legal advice).
- **House-GAN** (`NOASSERTION`) and **HouseDiffusion** (`NOASSERTION`):
  - Trained on RPLAN floor plans (I recall non-commercial terms: unverified). No value for facades.
- **Street-layout generators:** OSM gives a road graph almost everywhere, so a generator only matters where OSM is
  empty (SPECULATION about need).

### 2.9 Restricted or unclear (not usable as things stand)
- **Non-commercial:** Depth-Anything-V2-Base/Large (`cc-by-nc-4.0`), VGGT-1B (`cc-by-nc-4.0`), sdxl-turbo
  (`sai-nc-community`).
- **RAIL-type:** Marigold v1-1 and PixArt-Sigma (`openrail++`).
- **Custom licence:** DepthPro (`apple-amlr`), SegFormer (NVIDIA, `other`), Mask2Former-ADE (`other`), DINOv3
  (`dinov3-license`, gated), Hunyuan3D-2 and stable-fast-3d.
- **Copyleft:** Ultralytics (`AGPL-3.0`).
- **Licence not declared or not read:** DUSt3R/MASt3R (`NOASSERTION`) and CLIP (no card licence).

## 3. Question 3: a custom model from scratch
### 3.1 What it should predict (DEDUCED)
Not free text. The target is the generator's own layout record and facts, per rectified facade:
- floors and storey heights;
- bay centres;
- per-cell element type (window, door, shop, blind);
- wall colour and material;
- band elements (cornice, course, fascia);
- a `readable` flag (abstention).
A model that outputs this record can be checked directly against hand-read facts (tools/eval/auto1_facts.py) and
fed to the builder unchanged (DESIGN.md 15, decision AD).

### 3.2 Training data we can legally make
1. **Synthetic facades with free labels** (HYPOTHESIS that this transfers; precedent: Nishida et al. 2018):
   - Sample random fact vectors (floors 1-8, bays, element types, colours, materials, shop or not, cornice kinds,
     shutters, awnings).
   - Run `facade.py` with those layouts and render each wall frontally and at oblique street-level poses.
   - Augment heavily: lighting, shadows, CC0 textures, random occluders (cars, trees, poles from CC0 assets),
     perspective error, blur, JPEG.
   - The labels are exact because the record is the label.
   - Licence: our own code and CC0 assets give OPEN data (DEDUCED).
   - Weakness: the domain gap to real photos. The current renderer draws flat colours
     (`tools/beamng/render_package.py`); the BeamNG or web viewer renders are better.
2. **Our own compiled worlds as pose ground truth:**
   - Render the released walls (a building-id and depth image) at each photo's pose.
   - Pairs of a real photo and a perturbed pose give training and test data for a **registration** model or
     optimiser.
   - The rendered side is OPEN data. The photo side carries the photo licence (Mapillary CC BY-SA 4.0: share-alike
     reach unresolved, FELLS-3).
3. **Hand-read facts:**
   - FELLS-3/4: 31 buildings with photo facts. DEMO-11: 12 annotated walls (Rotterdam city-model textures, PRIVATE).
   - Too few to train on. Keep them for validation only.
4. **Open datasets:**
   - CMP Facade: about 606 images, CC BY-SA on the official page, per DEMO-11 (verify). Usable for fine-tuning if
     share-alike on weights or outputs is accepted.
   - ECP, Graz50 and others: no licence found (DEMO-11).
   - Mapillary Vistas and Cityscapes: from memory, non-commercial research terms (verify).
   - ADE20K images: non-commercial research (DEMO-11; verify).
   - OSM building tags (`building:levels`, `building:material`, `building:colour`, `roof:shape`, ODbL): weak labels
     at world scale, with uneven coverage and quality (DEDUCED).

### 3.3 Model size and training cost on this PC (ESTIMATE)
**Stage A:** frozen DINOv2-small (Apache-2.0, 88 MB) plus a small head.
- Head outputs: row and column profiles, per-cell class, colour, cornice/shop flags. A few hundred thousand to a
  few million parameters.
- Cache the backbone features once: about 0.1-0.3 s per 448 px crop on 2 CPU threads (ESTIMATE from parameter
  count, not measured). That is about 3-8 h for 100k synthetic crops.
- Train the head on the cached features on CPU in minutes to hours.

**Stage B:** fine-tune the backbone. This needs a GPU.
- The AMD card would need ROCm torch: a dependency install, which needs approval.
- Running on a shared PC: unmeasured.

**From scratch** (no pretrained backbone): a U-Net or small ViT of 5-30 M parameters, trained on 100k-1M synthetic
images. That is GPU-days (ESTIMATE). Only worth it if the pretrained-backbone path fails on licence grounds.

Determinism: fixed seeds, frozen weights with sha256, and CPU inference. An identical input then gives identical
facts (DEDUCED; DESIGN.md F6 asks this of the generator).

### 3.4 Validation
- **Primary metric:** tools/eval/auto1_facts.py against hand-read facts, with a held-out split.
- **Each reading needs a second annotator from a different model family:**
  - FELLS-3/4 had one reader, so its labels have unknown error.
  - Agreement between two models of the same family is not independent (AGENTS.md rule 4).
- **Bars set before scoring** (as in handoffs/AUTO-1-1.md). They must beat the leave-one-out regional prior, not
  only the majority class, because on a homogeneous street the prior is strong (AUTO_FACTS.md 5).
- **Cross-region test:** train on one region's synthetic and real data and test on another place's hand readings.
  A model that only works where it was tuned fails the goal.
- **Readability calibration:** coverage against accuracy curves. Shipping a fact requires its precision at the
  chosen coverage.

### 3.5 Staged plan (each stage gated on the previous stage's measurement)
1. **S0 registration** (classical optimisation, no learning):
   - Align each photo to a render of the released walls: sky line plus vertical corners plus a lidar depth check.
   - Pass when the AUTO_FACTS.md gate pass rate exceeds 0.7, and the DEMO-16 corner bar is met (median <= 6 px,
     p90 <= 12 px).
2. **S1:** rerun the classical extractor and the calibrated zero-shot extractor on the registered crops, with the
   same harness and split.
3. **S2:** a generator-driven synthetic dataset (10k first) plus a frozen DINOv2-small head that predicts the layout
   record. Validate on the hand-read set.
4. **S3:** a second region's hand readings, by a reader of another model family, plus OSM-tag weak labels at scale.
5. **S4:** regional priors learned from extracted facts (AUTO_FACTS.md 4.3) replace the hand-written style sets.
   Validate by predicting held-out buildings' facts from their neighbours.

## 4. Question 4: what stays rule-based, where learning pays most
**Stays rule-based** (DEDUCED):
- facade geometry and every placement invariant (F1-F6, DESIGN.md 15);
- the observation mechanism and loading that fails closed;
- roofs from lidar (classical fitting: roofer, lidar_shapes);
- road and ground (OSM plus DEM);
- texture tiling from CC0;
- the regional prior as statistics over measured facts (counting is enough);
- photo registration as optimisation against our own geometry.

**Gain per effort** (ESTIMATE, ordered):
1. **Registration** (classical, possibly helped by a sky/building segmenter or monocular normals). Every fact
   depends on it, and it is the measured bottleneck.
2. **Opening detection or segmentation** for floors and bays (OWLv2 seed now; custom head later). Floors and bays
   drive the generator's structure.
3. **Calibrated zero-shot or small heads** for categorical facts: shop, cornice, shutters, awning, frame. Each is
   cheap, but needs enough labels to calibrate.
4. **Colour:** classical, once the crop is right. Exposure and white balance remain: albedo from uncalibrated
   photos is an ESTIMATE at best.

**Low or negative value:** image-to-3D, diffusion textures, generative layouts.

## 5. Question 5: risks and what would falsify each recommendation
| Recommendation | Risk | Falsified by |
|---|---|---|
| Registration first | Poses may be too wrong for local optimisation (DEMO-16: metres of position error; ICP degenerate along streets) | S0 fails the gate-rate and corner bars on two streets after a pre-registered search range |
| Apache/MIT models only | Training-data terms (SA-1B, O365, WebLi, ADE20K) may bind use despite the weights' licence | A legal reading that dataset terms reach the outputs; then use the synthetic custom model (S2) instead |
| Synthetic-to-real custom head | Domain gap: rendered facades do not look like photos | S2 head below the calibrated SigLIP or classical baseline on held-out real facades |
| Learned regional priors | Bias toward the region where readings exist; homogeneous streets make the prior look strong (the LOO prior won here) | A cross-region test where the prior trained elsewhere is worse than the generic style default |
| Zero-shot categorical facts | Prompt bias (uncalibrated SigLIP said "no shop" for most shops, AUTO_FACTS.md 5); thresholds fitted on few negatives | Calibrated thresholds that do not transfer from dev to test (already seen for material and frame_light here) |
| Abstention over invention | Coverage too low to matter | Coverage below 0.3 at the precision bar on a fresh street |
| Determinism | Non-deterministic CPU kernels or library updates | The same input and weights hash giving different facts on rerun |
| Hallucinated detail | A model that "fills in" unseen elements | Elements emitted on facades the gate marks unreadable (DEMO-11 saw 8 and 27 made-up elements on unreadable walls) |

## 6. What I could not verify (for the adjudicator)
- The full LICENSE text of every model except SigLIP base.
- Training-data terms in all cases.
- CPU speeds of every model except SigLIP (measured here) and OWLv2 (DEMO-11).
- Whether TRELLIS needs CUDA.
- DUSt3R/MASt3R, CLIP, Hunyuan3D and Sana licence details.
- The venues and details of the literature in 2.7.
- Whether share-alike from CC BY-SA photos or CMP reaches facts or trained weights.
