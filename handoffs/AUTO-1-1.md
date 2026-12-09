# AUTO-1 checkpoint 1 (researcher/designer/prototype, Claude Opus), 2026-12-09

`<data>` = the data root. Nothing committed. No adapter code edited.

## Done
- Read AGENTS.md, DESIGN.md 15-15.7, FELLS-3/4 finals, DEMO-11/16 finals, direction-review SYNTHESIS, PLACES.md.
- Audit inventory by a read-only sub-agent (Explore, same model family; DEDUCED from code, not independent): every area
  classified GENERAL / PARAMETERISED / PLACE-SPECIFIC with file:line. To be written up in research/places/SCALING.md.
- Machine (LOCAL-MEASURED 2026-12-09 00:24): 16 threads, 62 GB RAM (31 GB used, 43 GB swap used), load 23;
  AMD Radeon RX 7900-class GPU, no CUDA, no ROCm torch in any env; CPU torch 2.15 in `<data>/envs/demo11`.
- Poses: `<data>/auto1/scripts/a0_geom.py` -> `<data>/auto1/work/geom.json`: 2,191 photos of both Fells Point
  downloads (140 panoramas 2048x1024, 2,051 flat) in the PLACE-3 release frame (= the frame of the FELLS-4 facts file),
  plus the FELLS-4 wall table (1,179 buildings).
- Ground truth: `<data>/derived/fells4_2026-12-08/facade_observations.json`: 31 buildings with photo facts
  (floors 31, shop 26, wall 23, frame 19, houses 17, cornice 12, shutters 8, awning 7, wall_layout 6, arches 5).
- Harness written: `tools/eval/auto1_facts.py` (stdlib only; CIEDE2000; per-fact P/R, coverage, majority baseline).
- Model downloaded: `<data>/cache/models/siglip-base-patch16-224/` (rev 7fd15f06, Apache-2.0 card, 779 MB,
  safetensors only, SHA256SUMS + MANIFEST.json; safetensors hash equals the Hub LFS hash). OWLv2 (Apache-2.0) is
  already local from DEMO-11 (`<data>/models/owlv2-base-patch16-ensemble_2026-12-07`).

## Pre-registration (written before any extractor output was scored)
- Hold-out: `test` = sha256(feature id) mod 3 == 0 (harness `split_of`); thresholds below are fixed a priori; any
  change after seeing dev scores is reported as post-hoc, and test is scored once per method version.
- View selection: per building the street-facing wall with photos; up to 3 views; 4-40 m; front cos >= 0.5;
  score = cos x pixels per metre; 2D occlusion by other released walls: >= 80 % of rays clear.
- Rectification: sample the released wall plane (u, z) at 20 px/m into the photo (equirect or pinhole, hfov 66 deg
  ESTIMATE, pitch 0); camera height 2.3 m (pano) / 1.6 m (flat) above the wall base.
- Readability gate per view: >= 90 % samples inside the image, sky-like <= 15 %, vegetation-like <= 25 %; else abstain.
- Classical rules: wall colour = largest of 3 k-means clusters of upper-wall pixels (dark, sky and green removed),
  median over views; material brick if hue <= 40 or >= 345 deg, S >= 0.25, V <= 0.80, else painted; shop if
  ground-band dark share >= 0.40 and >= 1.25 x upper dark share; floors = number of dark bands (>= 0.6 m high);
  bay spacing = median distance between column-darkness peaks (>= 0.9 m apart).
- Bars for "automatable now" (held-out): binary fact accuracy >= 0.8 at coverage >= 0.6 AND >= majority baseline
  + 0.1; floors exact >= 0.8; colour CIEDE2000 median <= 10 and p90 <= 20; bay spacing median error <= 0.3 m.
- Variants: A raw published pose; B per-photo heading search (+-20 deg) maximising horizontal gradient at
  projected building corners. Model: SigLIP zero-shot prompts on the rectified crop.

## Remaining
Extractor (tools/acquire/facade_facts.py), SigLIP extractor, test, run dev then test, SCALING.md, design doc,
final handoff. Continuation: write the extractor reading `<data>/auto1/work/geom.json`; run with
`flock <data>/auto1/heavy.lock nice -n 19` and 2 threads.
