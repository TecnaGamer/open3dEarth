# SFM-1 checkpoint 2: OpenSfM installed and running; two input fixes (pre-registered addenda); no score yet

Claude Opus, 2026-12-09. Nothing committed. `<data>` = private data root. Labels as in AGENTS.md.

## Install (done)
- First `pip install -e .` failed: CMake picked the system `/usr/lib/libtcmalloc.so` (newer glibc symbols) over the
  env's. Fixed with CMAKE_PREFIX_PATH=env and `SKBUILD_CMAKE_DEFINE=TCMALLOC_LIBRARY=<env>/lib/libtcmalloc.so`
  (`<data>/logs/sfm1/build.sh`); second build OK. Python deps from PyPI by the documented install (45 dists; licences
  in `<data>/logs/sfm1/pip_licences.txt`).
- OpenSfM's default matcher is OPENCL_HAMMING (GPU). Runs use `matcher_type: FLANN`, an empty OCL_ICD_VENDORS dir,
  OPENCV_OPENCL_DEVICE=disabled; no GPU. The Python API segfaults unless libtcmalloc is preloaded (bin/opensfm does it).
- Smoke (6 panoramas): 6/6 reconstructed, 20 s. Convention check: OpenSfM spherical pixel->bearing equals REG-1's
  label ray to 5e-6 px (LOCAL-MEASURED), so REG-1's err_px is used unchanged.
- Scoring wrapper reproduces REG-1 exactly: held-out R0 84.4/130.3 px 0/16; R5 62.8/255.6 px 3/16, assoc 6/10.

## Failed configurations (kept, label-free diagnosis)
- runs/A_nomask: 59/64 panoramas, but 94 % of points > 60 m from every camera. Cause: the lower 40 % of each
  panorama is the vehicle roof (fixed to the camera).
- runs/A_rigmask (addendum 1, sha256 f00824c0...b4a5): still 99 % of observations on points > 500 m away (sky and
  clouds); 28 wall points within 3 m; S1 fit impossible.
- Root cause (addendum 2, sha256 1b9fea82...16b5): zero-parallax features (rig + sky) dominate. One mask rule for all
  images: not sky (REG-1 sky mask dilated 3 px) and, for panoramas, rows < 620.

## Current
- runs/A (addendum 2): 49/64 panoramas in 5 components; observation distance median 34 m; reprojection 0.2 px
  median. All 10 labelled panoramas in component 0 (28 shots). S1 fit on comp 0: shift (-2.9, -6.4, -1.6) m,
  yaw 1.2 deg, scale 0.997; final wall/ground |r| median 0.42/0.42 m on 129/315 points. Held-out (labelled
  buildings') wall residual: S0 0.68 m (n 53) vs S1 0.69 m (n 40): not improved.
- Sanity rule added before scoring: S1 is rejected for a component if |scale-1| >= 0.1 or rotation >= 10 deg
  (comp 1 had scale 0.21, rot 47 deg; it has no labels).
- runs/B: masks being generated (background), then the full pipeline.

## Next
Dev score of A (conventions only), B run, primary per prereg, held-out score once, secondary s4, report.
