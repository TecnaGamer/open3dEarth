# DEMO-11 final (researcher + feasibility experiment, opus)

Report: `research/demo-11-facade-layout.md`. Checkpoints: DEMO-11-1 (pre-registered criteria), DEMO-11-2.

## Result (LOCAL-MEASURED, 12 walls, one annotator who also built the extractor)
- No method met the pre-registered bar (P and R >= 0.8, floors 10/12, bays 9/12).
- City-model source, 10 readable walls, same-type IoU >= 0.3: classical P 0.50 R 0.45; OWLv2 (Apache-2.0, CPU)
  P 0.80 R 0.28; post-hoc hybrid P 0.58 R 0.45, bays 6/7, floors within 1 7/10. Punched-window walls (post-hoc):
  hybrid P 0.90 R 0.81. Modern/ribbon/balcony walls: P 0.17 R 0.11. Balconies: best R 0.43 at P 0.15.
- 2/12 walls unreadable from the city model; the classical method still emits 8 and 27 elements there (needs a gate).
- Mapillary 360 photos: sharp enough, but the published poses are off by metres. Raw projection shows the target
  facade on 2/6 walls; NCC pose search did not converge; SIFT homography rejected on 10/10 pairs.
- AHN4: 1-6.6 points per m2 on walls; per-wall protrusion depth visible (w07 balconies 1.0-1.5 m), not per element.

## Assumptions and caveats
- GT v1 has a known error on w09 (ribbon windows annotated as separate windows); kept as written.
- Hybrid and the facade-kind split were designed after seeing v1 scores: optimistic.
- Licence rows come from a sonnet sub-agent reading pages through a summarising fetch tool. Only the OWLv2 card was
  re-checked locally.
- RD conversion for lidar: whether pyproj used the RDNAPTRANS grid was not checked (about 1 m absolute ESTIMATE).

## Files (data root, nothing committed)
- `demo11/scripts/s1..s10`, `demo11/work/{selected.json, rect/, gridview/, gt/gt_v1.json (+sha256, time), overlay/,
  layout_{classical,owlv2,hybrid}.json, score_*.json, register.json, lidar.json}`.
- venv `envs/demo11` (1.6 GB: CPU torch 2.15, transformers 5.27, opencv 5.1, laspy+lazrs). Model
  `models/owlv2-base-patch16-ensemble_2026-12-07/` (0.62 GB, MANIFEST.json with revision and sha256, safetensors only).
- No scripts copied to `tools/`: experiment grade; reuse from the data root for E1-E4.

## Next (report section 8)
E1 offline SfM re-posing of the panorama sequences; E2 readability gate; E3 fitting grammar parameters instead of
boxes; E4 CMP-trained segmenter against OWLv2 (GPU only with coordinator approval). DEMO-10 could accept an optional
layout record per wall with `readable` and per-element `provenance` (report section 7).
