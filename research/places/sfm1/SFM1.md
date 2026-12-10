# RESEARCH REPORT: SFM-1, structure from motion (OpenSfM, CPU) for photo-to-wall registration on the Pendry photo set

- Task: SFM-1   Workstream: places / photo registration   Author model: Claude Opus   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- `<data>` = the private data root. Images (CC BY-SA 4.0 Mapillary), masks, reconstructions, poses and scripts stay
  in `<data>/sfm1/`; this file holds only text and numbers. Nothing committed. No GPU was used.

## 1. Executive summary
- Install: OpenSfM (OpenSfM/OpenSfM, commit cab2e0fa, 2026-11-27) built on CPU in its own micromamba env under
  `<data>/envs/opensfm` after one CMake library-path fix. LICENSE read: BSD 2-clause style, "Copyright (c) 2014,
  mapillary" (PUBLISHED, the file itself). Several dependencies are GPL or LGPL (section 5.3).
- Result: **fails the pre-registered bar.** On REG-1's held-out split (5 panoramas, 26 corners, 16 photo-wall
  pairs) the primary arm S1 (SfM + one similarity fitted to unlabelled walls and ground) has corner median
  175.2 px [95 % interval by panorama 144.1-211.4], p90 222.5 px, and 0 of 16 pairs within
  12 px (association 0/10); REG-1's R5 has 62.8 px (3/16 pairs) and the Mapillary pose R0 84.4 px (0/16). LOCAL-MEASURED.
- Why (label-free diagnosis, LOCAL-MEASURED and DEDUCED): (1) out of the box the panorama reconstruction is built on
  zero-parallax features (vehicle roof, sky); (2) GPS alignment of a near-collinear street track leaves roll free,
  and OpenSfM returned upside-down components; (3) after both were fixed, the remaining error is the raw device
  GPS of this sequence, about 11 m off along the street. Walls parallel to the street cannot fix an along-street
  offset. SfM's relative geometry was good (0.2 px reprojection, yaw within ~2 deg of Mapillary's computed heading,
  wall residual 0.6 m); its absolute anchor was not.
- For per-wall bay reading: no SfM pose here reprojects a wall to within a few pixels (0 of 16 pairs within 12 px).

## 2. Requirements and problem IDs
- Root invariant (from REG-1): a photo fact may be read only from pixels that the pose puts on the intended released
  wall. This task tests one candidate owner of the pose: SfM over the photos themselves, georeferenced by GPS, then
  aligned to the released metric frame with data disjoint from the scoring.
- User authorisation 2026-12-09 ("yes try it"): install OpenSfM in a private env; CPU only; images stay private.
- Bar reused from REG-1 / DEMO-16 (not weakened): held-out corner median <= 6 px and p90 <= 12 px on >= 8 corners on
  >= 3 buildings; plus "better than REG-1 and Mapillary" (B2).

## 3. Existing research and implementations
- OpenSfM (PUBLISHED, repository README and LICENSE, read 2026-12-09): incremental SfM, HAHOG features, spherical
  camera model, GPS priors in bundle adjustment, masks (`masks/<image>.png`, 0 = ignore), GPS-similarity alignment
  with an orientation prior (`align_orientation_prior: horizontal`). Default matcher is OpenCL (GPU); FLANN used here.
- Mapillary computes its own positions and headings from SfM over many sequences (`computed_geometry`,
  `computed_compass_angle`); the method details were not read for this report.
- REG-1 (local): skyline registration to the released geometry; held-out 3/16 pairs within 12 px, bimodal.
- No external literature beyond the OpenSfM repository was read.

## 4. Candidate approaches
- R0: Mapillary computed pose, level camera at wall base + 2.3 m (REG-1 R0).
- R5: REG-1 skyline refinement with priors (REG-1 R5).
- S0: OpenSfM pose, GPS-prior alignment (raw device GPS, altitude = released terrain + 2.3 m, dop 5 m), gravity
  levelling (addendum 3), converted to the release frame by geodesy.
- S1 (primary): S0 + one robust 7-dof similarity per component fitted point-to-plane to walls of buildings with no
  labelled corner and to released ground; points within 3 m of labelled buildings dropped (building-disjoint).
- Runs: A = the panorama sequence (64 panoramas, spherical model); B = combined (892 images: panoramas + 18
  perspective sequences, 2014-2024).

## 5. Comparative evaluation
### 5.1 Held-out split (REG-1 test; scored once per run)
Unit: 2048-px equirect px (0.176 deg). Interval = bootstrap 95 % of the median, clustered by panorama (2000
resamples, seed 1; only 5 panoramas, so wide). All 5 held-out panoramas were reconstructed and aligned in both runs.

| Run / arm | Corner median [95 % int.] / p90 (n=26, 7 bldg) | Pairs within 6 / 12 / 24 px (of 16) | Association |
|---|---|---|---|
| R0 Mapillary computed (REG-1) | 84.4 [80.9-118.0] / 130.3 | 0 / 0 / 0 | 2/10 |
| R5 REG-1 skyline | 62.8 [7.7-239.6] / 255.6 | 0 / 3 / 6 | 6/10 |
| A: S0 | 199.5 [152.7-216.9] / 251.6 | 0 / 0 / 0 | 0/10 |
| A: S1 | 196.4 [147.9-218.3] / 252.1 | 0 / 0 / 0 | 0/10 |
| B: S0 | 185.9 [141.2-210.3] / 238.4 | 0 / 0 / 0 | 0/10 |
| **B: S1 (primary)** | **175.2 [144.1-211.4] / 222.5** | **0 / 0 / 0** | **0/10** |

- Primary run = B by the pre-registered rule (all 5 held-out panoramas in one component, component 6 of B).
- Bars: C met (5/5). **B1 fails** (175.2 > 6 px; p90 222.5 > 12 px). **B2 fails**: 0/16 pairs against R5's 3/16
  and R0's 0/16; median 175.2 against 62.8 and 84.4. Verdict: "fails; stop and explain" (section 6).
- Dev split (REG-1 dev, 23 corners, 13 pairs; used for the convention check): A unlevelled S0/S1 780/786 px; A
  levelled 242/234 px; B S0/S1 234/222 px; all 0/13 pairs. R0 89.7, R5 15.3 (4/13).
- Per-panorama medians, B S1 held-out: 141.5, 158.7, 189.3, 189.8, 229.0 px; no panorama is bimodal-good as in R5.

### 5.2 Secondary numbers (label-free)
LOCAL-MEASURED. Medians with IQR and bootstrap 95 % intervals over images.
- Coverage. A: 49 of 64 panoramas in 5 components (28 in the largest).
  - B: 830 of 892 images in 15 components (698 in the largest). Perspective: 789/828 reconstructed, 691 in the
    largest. Panoramas: 41/64, only 7 in the largest.
  - Panoramas did not join the perspective block. The held-out ones form their own 11-shot component.
  - By year (reconstructed / n): 2014 7/13, 2015 18/26, 2016 147/149, 2017 83/91, 2018 286/309, 2020 289/304.
    Most sequences are 90-100 %. The 2014 sequence is 7/13; the 2015 sequence is 18/26.
- Gravity check in OpenSfM's own frame: B's largest component is upright (99.9 % of above-horizon points above the
  camera; its camera spread is 2-D). A's near-collinear panorama components came out upside down (section 6).
- SfM vs Mapillary computed pose (B, S0 / S1):
  - perspective (n 789 / 707): position 2.2 m [2.1-2.4] / 3.2 m [3.0-3.4]; yaw 1.4 deg [1.3-1.5] / 0.95 deg
    [0.90-1.04].
  - panoramas (n 41): position 15.8 m [14.8-16.7] / 14.9 m [14.0-16.3]; yaw 6.1 / 1.1 deg.
  - There is no wall truth for the perspective images, so their 2-3 m agreement with Mapillary is not an accuracy
    claim for either.
- SfM vs REG-1 R5 (18 panoramas, B S1): position 13.3 m [11.7-14.1], yaw 11.0 deg [6.9-14.8], dz -1.8 m.
  R5 vs Mapillary computed: 6.0 m, 5.0 deg (REG-1's southward move).
- Raw device GPS (the pre-registered prior) vs Mapillary computed, by sequence:
  - panorama sequence: median offset 11.1 m west (|d| 13.9 m);
  - perspective sequences: |d| 0.5-9.6 m.
- Skyline residual median on the 18 panoramas that have all arms (REG-1 score, 1024 px; R5 was fitted to it):
  R0 55.6, R5 12.8, B S0 29.1, B S1 24.9 px. SfM orientation and height beat R0's on this measure, but the
  along-street error remains (section 6.3).
- Wall residual on held-out (labelled) buildings' walls (never in the fit), median |point-to-plane|:
  - A comp 0: S0 0.60 m (n 461), S1 0.66 m (n 423);
  - B comp 6: S0 0.59 m (n 87), S1 0.51 m (n 250);
  - B largest: S0 0.63 m (n 8205), S1 0.70 m (n 7823).
  - Sub-metre residuals coexist with 150-230 px corner errors: facade points slide along parallel walls without
    any residual cost. This residual cannot see along-street error.

### 5.3 Install, licences and cost
- OpenSfM LICENSE (read): BSD 2-clause style, "Copyright (c) 2014, mapillary". pyproject: `license = BSD`.
  The repository's `licenses.csv` is stale (lists 2017-era versions). PUBLISHED.
- Conda env from the repository's `conda-linux-64.lock` (256 packages; 179 from the `anaconda` channel, 77 from
  conda-forge), licences read from `conda-meta` (`<data>/logs/sfm1/conda_licences.json`). PUBLISHED (package metadata):
  - permissive: ceres-solver 2.2.0 BSD-3-Clause; opencv/libopencv 4.13.0 Apache-2.0; eigen 5.0.1 MPL-2.0;
    gdal 3.13.1 MIT; proj 9.8.1 MIT; numpy 2.2.5 BSD-3-Clause; openblas 0.3.33 BSD-3-Clause; glog/gflags BSD-3;
    metis 5.1.0 Apache-2.0; gperftools BSD-3.
  - copyleft that OpenSfM's native code links through ceres: SuiteSparse 7.10.1 (LGPL-2.1+ AND BSD-3 AND GPL-2.0+
    AND Apache-2.0), libcholmod (LGPL-2.1+ AND GPL-2.0+), libspqr and libumfpack GPL-2.0+, libparu GPL-3.0+.
  - others in the env: ffmpeg LGPL-3.0+, fftw GPL-2.0, geos LGPL-2.1, laszip LGPL-2.1+, gcc runtime GPL-3 with
    the GCC exception.
- PyPI packages installed by `pip install -e .` (45; `<data>/logs/sfm1/pip_licences.txt`): igraph GPL,
  leidenalg GPL-3.0+, fpdf2 LGPL-3.0, rerun-sdk MIT OR Apache-2.0, opencv-python Apache-2.0 (classifier empty in
  metadata), flask BSD-3, pyarrow Apache-2.0, pyproj MIT.
- DEDUCED (not legal advice): local use for measurement is unaffected. Shipping OpenSfM binaries, or a tool linked
  against this ceres/SuiteSparse build, would carry GPL obligations unless ceres is rebuilt without the GPL
  SuiteSparse parts. igraph/leidenalg are GPL Python imports. The `anaconda` channel packages fall under Anaconda's
  repository terms (not read here).
- micromamba binary: BSD-3-Clause (mamba LICENSE read), sha256 701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd.
- Install notes: the first build linked the system `/usr/lib/libtcmalloc.so` (newer glibc) and failed; fixed with
  `CMAKE_PREFIX_PATH=<env>` and `SKBUILD_CMAKE_DEFINE=TCMALLOC_LIBRARY=<env>/lib/libtcmalloc.so`. The Python API
  segfaults without libtcmalloc preloaded (the `bin/opensfm` wrapper preloads it). GPU avoided: FLANN matcher, an
  empty `OCL_ICD_VENDORS` directory, `OPENCV_OPENCL_DEVICE=disabled`. Disk: env 2.4 GB, package cache 1.1 GB, clone
  151 MB plus build.
- Cost (LOCAL-MEASURED, 4 processes, nice 19, shared machine): build about 6 min; run A (64 panoramas) about 1.5 min
  for the pipeline plus 1-2 s alignment; sky masks about 6 s per 2048x1536 image in pure numpy (the slowest step of
  B). Run B (892 images): sky masks about 35 min single-threaded; pipeline 20 min (features 549 s,
  matching 502 s, tracks 7 s, reconstruction 145 s); alignment about 4 min. Peak memory well under the caps.

## 6. Failure modes and limitations
All LOCAL-MEASURED unless marked; found without labels, in this order.
1. **Zero-parallax features dominate panoramas.** Unmasked run A: 94 % of points more than 60 m from every camera.
   The lower ~40 % of every panorama is the capture vehicle's roof, which is fixed to the camera. With the vehicle
   masked (addendum 1), 99 % of observations were still on points more than 500 m away (median about 900 m) at
   0.4 px reprojection error: sky and cloud features. The reconstruction was in effect rotation-only, and only
   28 points lay within 3 m of a released wall. Root-cause rule (addendum 2): mask sky (REG-1 classical sky mask,
   dilated 3 px) and vehicle on every image. After it the median observation distance was 34 m.
2. **Upside-down components.** In OpenSfM's own frame, components 0 and 2 of run A had mean camera up
   (0.01, 0.07, -0.997) and (-0.07, 0.01, -0.997), and component 1 lay on its side. Their above-horizon
   observations were never above the camera (0 %, against 100 % in the upright components). DEDUCED cause: the
   camera centres of a street pass are nearly collinear (singular values 307 / 8.3 / 0.3 m), so the GPS similarity
   leaves roll about the track free, and the `horizontal` prior (camera x axis horizontal) also holds upside down.
   Fix: per-component gravity levelling (addendum 3). After it, yaw was within 1.3-2.6 deg of Mapillary's computed
   heading and pitch and roll within about 2 deg on component 0. Levelling moved off-axis cameras by up to 12.4 m.
3. **Along-street GPS bias (not fixed; this is the failure).** The pre-registered prior is the raw device position.
   For the panorama sequence, Mapillary's computed position is a median 11.1 m west of it (|d| 13.9 m). Other
   sequences: 0.5-9.6 m. The SfM poses inherit this offset: S0 is 13.4 m from R5 (n 18). With the street's facades
   all parallel, the S1 wall fit constrains across-street position, height and tilt but not along-street position.
   Its 3 m prior then keeps the GPS value. A 13 m along-street error at 15-30 m range is the observed 150-230 px.
4. **Fragmentation.** Run A: 49 of 64 panoramas in 5 components (28 in the largest). Every component needs its
   own anchor, and short components (4-5 shots) have poorly fixed roll and position.
5. **The wall fit can be fooled.** Before levelling, an upside-down component still fitted to 0.42 m median
   residual, presumably by putting mirrored facades onto the opposite row. One component collapsed (scale 0.21,
   rotation 47 deg); a sanity rule (|scale-1| < 0.1, rotation < 10 deg) was added before scoring. Low fit residual
   is not evidence of a correct pose.
6. Scope: one street, one 2018 panorama sequence; 10 labelled panoramas; one reader's labels (REG-1); one model
   family. Dev was scored twice (convention check before and after addendum 3).

## 7. Cross-system dependencies
- Reuses REG-1 labels (`corners_v2.json`, sha256 1d7b7789...f3a), scoring (`r5_score.err_px`, pair and association
  rules) and scene; the wrapper reproduces REG-1's table exactly (R0 84.4/130.3 px, R5 62.8/255.6 px, 3/16, 6/10).
- Frame: the PLACE-3 release frame (the frame of the FELLS-4 facts), via `compiler/coordinates.py`.
- No repository code was edited. The OpenSfM env is separate from `<data>/envs/py`.

## 8. Recommended experiments and acceptance criteria (set BEFORE running)
- Pre-registration `<data>/sfm1/prereg.md`, sha256 897ecba44f9bf268f86673e69917c524c395d08451f1a0c4fb832b214a06ee0e,
  frozen before any reconstruction. Addenda, each frozen before the held-out split was scored:
  - 1 (sha256 f00824c0...b4a5): vehicle mask on panoramas; drop one indoor photo.
  - 2 (sha256 1b9fea82...16b5): root-cause rule replacing 1: mask sky and vehicle on every image.
  - 3 (sha256 6561ed33...0833): gravity levelling of each component.
  - All three were found and justified without labels. Addendum 3 was found after the dev split was scored for
    the allowed convention check; dev was scored twice (before and after levelling).
- Bars: C coverage >= 4/5 held-out panoramas; B1 median <= 6 px and p90 <= 12 px; B2 S1 beats R5 (3/16 pairs,
  62.8 px) and R0. The one coverage-triggered tuning round was not triggered.
- Next experiments, if any (criteria to set before running): see section 9.

## 9. Recommendations supported by evidence
- Do not adopt SfM-with-raw-GPS as the registration owner for per-wall facts. On this street it is worse than both
  REG-1 R5 and Mapillary's computed poses (held-out 0/16 pairs; median 175 px against 63 and 84). LOCAL-MEASURED.
- SfM did deliver what REG-1 lacked: orientation and height without a skyline. Yaw is within about 1-2 deg of
  Mapillary's computed heading after levelling, pitch and roll within about 2 deg, the skyline residual better than
  R0, and the held-out wall residual 0.5-0.7 m. What it lacks is an along-street anchor. DEDUCED: the two methods
  fail on complementary degrees of freedom. A combination is the HYPOTHESIS to test next, not a conclusion.
- If SfM is pursued (each needs its own pre-registration; none was run here):
  1. Anchor with Mapillary computed positions instead of raw device GPS, keeping the held-out protocol. (A post-hoc
     arm for this was blocked in this task as beyond scope.)
  2. Add along-street constraints from data not used in scoring: cross-street and side walls, kerb and
     road-marking lines, or REG-1's skyline cost restricted to the along-street dof.
  3. Mask sky and capture rig on every Mapillary image as standard. Level every component, or reject any whose
     above-horizon points fall below the camera.
  4. Link panoramas to perspective sequences (here they stayed separate): match panoramas as cube faces or crops
     with a perspective model.
- Per-wall bay reading: needs about 6 px (1 deg; 0.2-0.5 m at 10-30 m, about a third of a 1.8 m bay). DEDUCED from
  the unit. No arm here meets that on the held-out split. R5's three good panoramas (7-14 px) come closest.
  Insufficient evidence that any tested method is ready for bay reading.

## 10. Unresolved questions
- Is the ~11 m along-track offset a GPS time lag specific to this 2018 rig, or common to Mapillary raw positions?
  Measured here on one sequence only (other sequences: median |computed - raw| 0.5-9.6 m).
- Does Mapillary's computed position, used as the SfM anchor, reach the bar? Not run (section 9).
- Would cross-street walls, kerbs or road markings constrain the along-street offset? Not tested.
- Licence of the conda `anaconda` channel packages (179 of 256): Anaconda's terms apply to that channel; not read
  here; not legal advice.

## 11. Primary-source references
- OpenSfM repository, https://github.com/OpenSfM/OpenSfM, commit cab2e0fad52ed45ab726b9ab6116ea84d29e816d, accessed
  2026-12-09; LICENSE (BSD 2-clause style, Mapillary 2014); README; doc/building.md, doc/using.md, doc/dataset.md.
- micromamba, https://github.com/mamba-org/micromamba-releases (latest release binary, sha256 701f39c0...e8bd,
  matches the published .sha256), licence BSD-3-Clause from https://github.com/mamba-org/mamba LICENSE, accessed
  2026-12-09.
- Mapillary images and metadata via the Graph API (CC BY-SA 4.0; creators recorded per image in the private
  manifest). Attribution: Mapillary contributors.
- Local: handoffs/REG-1-final.md; research/places/bench1/BENCH1.md; `<data>/reg1/scripts/`.
