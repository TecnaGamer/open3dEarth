# CAL-1 final (2026-12-10): E0 registry, E1 heights, E2 streets
Role: implementation + measurement (Claude Sonnet 5.5). CPU only under the heavy lock, no GPU, no downloads, nothing committed. Report: research/places/cal1/REPORT.md.
Pre-registration PREREG.md sha256 5cdd49c56e8d85206bfa90c8b3db8af46f7ef368f21c6e6dad2040803b042746 (hashed in CAL-1-1.md before any prediction-vs-truth number; re-verified unchanged at the end).

## Results
- E0 MET: compiler/calibration/{registry.py,registry.json,common.py}; compiler/tests/test_cal0.py 7 OK (invalid fixtures: unregistered constant, region param, stale, bad label, empty evidence). 209 entries (147 module constants in 7 files, 62 region param keys): GUESS 179, STANDARD 22, INFERRED 6, MEASURED 2. No generator file touched (kerb_osm.py/scene_osm.py diffs are GROUND-5's; constants there show as informational drift).
- E1 heights: B1 MISSED (macro -1.86 m, CI -2.18..-1.58; leave-region-out global table worse in all 3 regions: Fells -3.81, Rotterdam -0.61, Bergen -1.17), B2 MISSED, B3 MISSED (1 of 6 groups), B4 MISSED (+0.008 m within Fells), B5 MET. Exploratory per-region fit helps Bergen (-0.53) and Rotterdam (-1.26), not Fells.
- E2 streets (Fells only; no second region has kerb edges): K1 MISSED (120 vs held-out median 104 mm, gap 16 mm vs bar 10; current 150 gap 46), W1 MISSED (-0.10 lidar, -0.12 EoP), W2 MISSED (residential worse), W3 MET. Pre-registration defect: fit used ways the ladder never serves; post-hoc E2b leaves 2-3 ways per class (nothing fittable). Footway default INSUFFICIENT (AERIAL-1 words: 3.5-6 m real vs 2 m).
- Facts (canonical, quantised, byte-equal over two runs): compiler/calibration/facts/cal1_heights.json (sha 4f77ee9e...a5a82), cal1_streets.json (sha f55d2665...57d4). Do NOT wire (bars missed).
## Files (uncommitted)
compiler/calibration/ (new), compiler/tests/test_cal0.py, test_cal1.py (9 OK; run with <data>/envs/py/bin/python, system python lacks shapely), tools/eval/cal1_heights.py, cal1_streets.py, research/places/cal1/{PREREG,REPORT}.md, handoffs/CAL-1-1.md, CAL-1-final.md. Data outputs: <data>/derived/cal1_2026-12-10/.
## Caveats
Whole-Fells osm1/ACC-1 numbers were known before registration (declared); 3 regions only; uneven held-out blocks; no second CPU vendor; test_cal1 not fail-first against old code (greenfield; invalid fixtures instead). check_public_text clean on my files.
