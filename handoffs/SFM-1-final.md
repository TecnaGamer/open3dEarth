# SFM-1 final: OpenSfM (CPU) pilot for photo-to-wall registration on the Pendry set (Claude Opus, 2026-12-09)

Role: implementer/measurer. Nothing committed; no repository code edited. Report: research/places/sfm1/SFM1.md.
Checkpoints: SFM-1-1 (install, prereg), SFM-1-2 (input fixes), SFM-1-3 (A scored). `<data>` = private data root.

## Outcome
- Install OK on CPU (one CMake fix). OpenSfM commit cab2e0fad52ed45ab726b9ab6116ea84d29e816d. LICENSE read: BSD
  2-clause style, "Copyright (c) 2014, mapillary". GPL/LGPL in the dependency set: SuiteSparse parts (SPQR,
  UMFPACK, CHOLMOD GPL modules, ParU) linked through ceres; igraph and leidenalg (GPL, PyPI); fpdf2 (LGPL-3);
  ffmpeg/fftw in the env. 179 of 256 conda packages come from the `anaconda` channel (Anaconda terms; not read).
- **Result against the pre-registered bar: FAIL.** Primary (run B, arm S1, REG-1 held-out split, scored once):
  corner median 175.2 px [144.1-211.4], p90 222.5; 0/16 pairs within 12 px; association 0/10. REG-1 R5: 62.8 px,
  3/16. R0: 84.4 px, 0/16. C met (5/5 reconstructed); B1 and B2 fail. Run A S1: 196.4 px, 0/16.
- Cause, label-free: SfM orientation and height are good (yaw ~1-2 deg vs Mapillary, held-out wall residual 0.5-0.7
  m). The raw device GPS of the panorama sequence (the pre-registered anchor) is ~11 m off along the street. Walls
  parallel to the street cannot correct that. Earlier failures, fixed via pre-scoring addenda 1-3 (all
  label-free): the vehicle roof and the sky dominated features; GPS alignment of a near-collinear track returned
  upside-down components.
- Runtime: build ~6 min; run A pipeline ~1.5 min; run B pipeline 20 min plus ~35 min of single-threaded sky masks;
  alignment 2 s (A) to 4 min (B). CPU only, nice 19, 4 processes, heavy lock.
- Not done: dense reconstruction; per-year subset runs (B covers all years; coverage reported per year); the
  post-hoc "anchor to Mapillary computed positions" arm (denied by the permission system as beyond scope).

## Files (all private, `<data>`)
- Env `envs/opensfm`; micromamba `tools/micromamba-dl/` (sha256 701f39c0...e8bd, BSD-3); clone
  `tools/opensfm-src/`; root prefix `tools/mamba-root/`; pip cache `tools/pip-cache/`.
- Logs and licences: `logs/sfm1/` (build.sh, pip_install*.log, conda_licences.json, pip_licences.txt).
- `sfm1/prereg.md` (897ecba4...ee0e), `prereg_addendum1.md` (f00824c0...b4a5), `prereg_addendum2.md`
  (1b9fea82...16b5), `prereg_addendum3.md` (6561ed33...0833).
- `sfm1/scripts/`: s0_prep.py (datasets, priors, masks), s1_run.sh (pipeline), s2_align.py (release frame,
  levelling, S1 fit), s3_score.py (REG-1 scoring), s4_secondary.py.
- `sfm1/runs/{S,A_nomask,A_rigmask,A,B}/`: OpenSfM datasets (images symlinked).
- `sfm1/work/{A,B}/`: poses_S0/S1.json, align.json, score_*.json, secondary.json; `work/REG/` (R0/R5
  reproduction).
- `sfm1/work/montage_seq.jpg` is a PRIVATE contact sheet of photos; keep it in `<data>`.

## Exact commands (paths absolute in the scripts; D=<data>)
```
# install
MAMBA_ROOT_PREFIX=$D/tools/mamba-root CONDA_PKGS_DIRS=$D/tools/mamba-root/pkgs \
  $D/tools/micromamba-dl/micromamba-linux-64 create --no-rc -y -p $D/envs/opensfm -f $D/tools/opensfm-src/conda-linux-64.lock
$D/logs/sfm1/build.sh          # pip install -e . with CMAKE_PREFIX_PATH and TCMALLOC_LIBRARY fixed
# datasets, pipeline, alignment, scoring
cd $D/sfm1/scripts
nice -n 19 $D/envs/py/bin/python -I -B s0_prep.py A      # and B
$D/sfm1/scripts/s1_run.sh $D/sfm1/runs/A                 # and runs/B
OMP_NUM_THREADS=2 nice -n 19 $D/envs/py/bin/python -I -B s2_align.py A   # and B
OMP_NUM_THREADS=2 nice -n 19 $D/envs/py/bin/python -I -B s3_score.py B test R0 R5 S0 S1
OMP_NUM_THREADS=2 nice -n 19 $D/envs/py/bin/python -I -B s4_secondary.py B skyline
```
- Note: the s0_prep.py run for A now writes the addendum-2 masks. A_nomask and A_rigmask are kept as they were run.
- The OpenSfM Python API needs `LD_PRELOAD=$D/envs/opensfm/lib/libtcmalloc.so` (bin/opensfm sets it).

## Caveats
- One street, one panorama sequence, 10 labelled panoramas (REG-1 labels, one reader), one model family.
- Three pre-scoring addenda; dev was scored twice for the convention check (before and after levelling). Held-out
  was scored once per run.
- Similarity fit: 3 m translation prior to S0 and a sanity rule (|scale-1| < 0.1, rotation < 10 deg); low fit
  residual did not indicate a correct pose (section 6.5 of the report).
