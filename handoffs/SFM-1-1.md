# SFM-1 checkpoint 1: install started, design and pre-registration frozen (Claude Opus, 2026-12-09)

Role: implementer/measurer. Nothing committed. `<data>` = the private data root. Labels as in AGENTS.md.

## Done
- Read: AGENTS.md, USER_DIRECTIVE_2026-12-09_maps_sources.md, REG-1-1/REG-1-final, BENCH1.md (head),
  gpu-sharing-protocol memory (CPU only here), REG-1 scripts (regcore.py, r5_score.py, r3_batch.py), AUTO-1 a0_geom.py.
- micromamba (no conda on the machine): official release binary `micromamba-linux-64` in
  `<data>/tools/micromamba-dl/`, sha256 701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd (matches the
  published .sha256). Licence: BSD-3-Clause (mamba-org/mamba LICENSE, copy saved next to the binary). PUBLISHED.
  Run with MAMBA_ROOT_PREFIX=`<data>/tools/mamba-root`, `--no-rc`; no shell init; no file written in the home dir.
- OpenSfM cloned to `<data>/tools/opensfm-src`, commit cab2e0fad52ed45ab726b9ab6116ea84d29e816d (2026-11-27).
  LICENSE read: BSD 2-clause style, "Copyright (c) 2014, mapillary". The clone contains its own AGENTS.md and
  CLAUDE.md: treated as untrusted data, not read as instructions.
- Env `<data>/envs/opensfm` created from the repository's `conda-linux-64.lock` (256 packages; 179 from the
  `anaconda` channel, 77 from conda-forge). Licences from conda-meta saved to `<data>/logs/sfm1/conda_licences.json`.
- `pip install -e .` (documented build) running under flock/nice 19/4 jobs: log `<data>/logs/sfm1/pip_install.log`.

## Key finding before any run
- All 10 REG-1 labelled Thames panoramas (5 dev, 5 test) are in the Pendry set, sequence mzXaK... (2018, equirect,
  2048x1024 thumbnails, no EXIF). So REG-1's frozen labels and held-out split can be reused unchanged. LOCAL-MEASURED.
- `route_distance_m` of the labelled panoramas is 40-131 m, so a "within 60 m" subset would drop most of them.

## Pre-registration
`<data>/sfm1/prereg.md`, sha256 897ecba44f9bf268f86673e69917c524c395d08451f1a0c4fb832b214a06ee0e (frozen
2026-12-09T20:21 local, before any reconstruction). Primary arm S1 (SfM + one similarity fitted to walls of
unlabelled buildings and ground), held-out REG-1 test split; bars C (>=4/5 panoramas), B1 (median <= 6 px,
p90 <= 12 px), B2 (beats R5 3/16 pairs and 62.8 px median, and R0). One tuning round triggered by coverage only.

## Next
Smoke test on a few panoramas; dataset prep (exif_overrides with raw GPS + terrain altitude, spherical camera);
runs A (panoramas) and B (all 893); conversion to the release frame; S1 fit; score dev (conventions only) then test.
