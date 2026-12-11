# CV-8 REPORT: pinned roof / pavement colour facts sampled from clean aerial pixels (2026-12-11)

Prereg `PREREG.md` sha256 7ebfbf4a962dbc210db40246cb3bda9ad0583c594da6c77901725517c1453732 (hashed before any fact); `PREREG_AMEND1.md` (NAIP no-data and raster-extent eligibility, two code defects, no bar changed; run 1 discarded, only counts seen).
Tool `tools/colour_facts.py`; scoring `research/places/cv8/score.py`, `fixtures.py`. Outputs in `<data>/out/cv8/` (`facts/run2_{md,naip,pdok}.json`, `score_fells.json`, `score_rot.json`, `fixtures.json`). Labels LOCAL-MEASURED. CPU only, nothing fetched, no pixel in any output, private zone (60 m) excluded from every statistic, no image viewed.

## Verdict
- ROOF facts: FAIL on the pre-registered rule (one bar, RX cross-sensor, fails; every other roof bar passes in both cities).
- ROAD facts: FAIL on Fells (PK contamination, PX cross-sensor, PO surface/brick reference fail); Rotterdam replicate passes all of its bars (PC, PS, PT).
- Wiring: NOT done (rule: only if a type passes; also the flag plumbing needs `compiler/adapters/beamng/build.py`, one of the three forbidden files). No render (nothing wired). Spec in section 4.

## Results (Fells MD = 2025 leaf-off 8 cm; Fells NAIP = 2023-05-25 0.3 m; Rotterdam PDOK 2025 8 cm)
Facts documents: Fells MD 363 roofs / 20 carriageways / 65 sidewalks (sha256 7034851c83aab5953417d549b7e3c6395db50bf738a80861945a184f6f881756); NAIP 969 / 62 / 168 (bdfbbdfd0f39fbc61f0ed73a56b9b257422eeb364606ad1c8c4740daa497f4e8); Rotterdam 289 / 114 / 337 (433e9033657fee7b0f7ff939ca533f3b91b024eb9714ddfb60ea91f79c906a79). Run 2 and run 3 byte-identical for all three (bar D met). The MD mosaic covers only part of the mapped area and a feature must lie wholly inside the image, so Fells MD has just 20 eligible carriageways and 67 sidewalks.
| bar | Fells MD | Fells NAIP | Rotterdam | rule | result |
|---|---|---|---|---|---|
| RC roof coverage | 0.989 (363/367) | 1.000 | 1.000 | >=0.85 | pass |
| RS split-half dE median / p90 / within 1 step | 0.85 / 3.84 / 0.859 | 1.25 / 4.07 / 0.848 | 0.74 / 2.69 / 0.924 | 3 / 8 / 0.85 | pass (NAIP 0.848 informational) |
| RI identification AUC; wrong-building / split-half | 0.976; 25x (21.3 dE) | 0.973; 14x | 0.984; 17x | 0.75; 2.5x | pass (permuted control 0.48) |
| RT shift 1 m median / p90 | 0.97 / 6.04 | 1.85 / 8.9 | 0.97 / 6.15 | 3 / 10 | pass |
| RT shift 2 m median / p90 | 1.85 / 14.18 | 3.24 / 19.1 | 1.69 / 9.60 | 5 / 15 | pass (MD p90 14.18 close to 15; NAIP informational, p90 over) |
| RX cross sensor (n 347): dE median / p90 after ratio normalisation; Spearman luma | 16.5 / 48.9; 0.205 | | | 8 / 18; 0.6 | FAIL (all three) |
| PC coverage carriageway / sidewalk | 1.00 (20) / 0.97 | 1.00 / 0.97 | 0.95 / 0.92 | 0.80 / 0.60 | pass |
| PS split-half carriageway dE median/p90, rho | 0.71 / 1.68, 0.994 | 0.49 / 0.84 | 0.49 / 1.27 | 3 / 8, 0.6 | pass |
| PS sidewalk | 0.86 / 3.89, 0.989 | 0.98 / 3.54 | 0.66 / 1.55 | same | pass |
| PK share of kept cells under lidar height >= 2.5 m (unfiltered share) | carriageway 0.149 (0.157); sidewalk 0.432 (0.429) | | | <=0.03 and <=0.5x | FAIL |
| PT shift 1 m carriageway median/p90 | 0.71 / 4.32 | 0.41 / 1.01 | 0.58 / 2.01 | 3 / 8 | pass |
| PT shift 1 m sidewalk | 0.96 / 7.62 | 1.21 / 6.05 | 0.78 / 3.19 | 5 / 12 | pass |
| PX cross sensor carriageway (n 20): median / p90; rho | 5.5 / 32.1; -0.01 | | | 8 / 18; 0.5 | FAIL (p90, rho) |
| PX sidewalk (n 65): median / p90; rho | 10.4 / 37.2; 0.42 | | | same | FAIL |
| PO footway concrete (n 32) vs asphalt (n 12): AUC luma | 0.417 | NAIP 0.487 (54 vs 25) | | >=0.70, n >= 20 each | FAIL (n 12 < 20: not testable on MD, and AUC below chance-plus) |
| PO paving_stones+sett (n 5) vs concrete: AUC R-B; reddish facts (R-B >= 15, R > G) | 0.581; 4 (3 'paved', 1 concrete, 0 paving_stones) | NAIP 0.636 (n 49 vs 54); 18 reddish, 8 on paving_stones | | >=0.65; >=1 | AUC FAIL (existence met) |
| F fixtures, V privacy (0 zone intersections, 0 non-integer entries), D determinism | pass | | | | pass |
Roof carries per-building information beyond a region constant (identification AUC about 0.98, wrong building 13-21 dE away vs 0.7-1.3 split-half), and is stable under shifts: this is the strong positive result. 2 m inset vs 1 m inset differs by dE median 0.9-2.0.

## Interpretation (DEDUCED unless labelled)
1. Within one image the sampler is stable, shift tolerant, discriminating and deterministic, in both cities with no refit. Rotterdam passes everything it was tested on.
2. Cross-image agreement fails (roofs rho 0.2): the Maryland and NAIP images do not give the same per-building roof tone ordering. Candidate causes, NOT separated here (no repair round was run): NAIP absolute horizontal accuracy is metres, not the 0.3 m the CV-6 hand points showed for the MD ortho (HYPOTHESIS: a NAIP shift larger than the 2 m shift tolerated by the 1 m inset would scramble roofs of small buildings); different date/exposure; leaf-on tree cover of 2023 over roofs (green filter drops green cells but not shaded ones). Because the same sampler is stable per image, the facts are best read as 'what this image shows', not as image-independent truth.
3. PK failure is partly a bar-design defect to be stated honestly: lidar n_high counts any return >= 2.5 m in a 2 m cell, so road cells beside facades, cars, lamp posts, poles and winter branches (leaf-off MD: no green to reject) all count; the filter changed the share only from 0.157 to 0.149 / 0.429 to 0.432, i.e. the colour rules do not remove height contaminants in a leaf-off image. The fact medians are nonetheless robust (split-half and shift pass), so whether the contamination matters for the colour is not shown by this bar (a median is insensitive to a minority); I do not relax the bar.
4. PO: the owner's brick-sidewalk observation is not reproduced as a clean statistic: OSM surface tags are sparse (5 paving_stones/sett sidewalk facts in MD), the AUC 0.58 (MD) / 0.64 (NAIP) are below the 0.65 bar, and the few reddish facts are mostly on 'paved' or untagged ways. NAIP shows 8 of 18 reddish facts on paving_stones ways (about 16 % of that group vs 4 % of concrete), a weak signal, informational only.
5. Coverage in the MD mosaic is limited by the 'feature wholly inside the image' rule; a clip-to-image rule would give many more carriageways but is a change after seeing counts (amendment) and was not run.

## Specification: opt-in consumption (not wired)
- Input: the facts document (schema `o3e_colour_facts_v1`, sha256 pinned on the command line like other `--*-sha256` facts, e.g. `--colour-facts PATH --colour-facts-sha256 HEX`); keys are source feature keys (`way/<osm id>`, `pand/<id>`, `wegdeel/<id>`), re-keyed to compiled ids with `tools/remap_ids.py` as for shapes and height facts; the compiler fails closed on a bad hash, unknown schema, key not in the build (warn only), or colour step != 0.02.
- Region parameter / flag: default OFF; when OFF no code path reads the document, so the release is byte-identical (verify by `diff -rq` on the Fells release and Rotterdam demo35 as in `handoffs/GROUND-8-final.md`).
- Roofs: in `compiler/adapters/beamng/matlib.py` `MaterialLibrary.roof(fid, ...)` (today returns the slate name or None) a colour fact would add a per-building tint applied to the roof material the same way the COLOR-2 brick tint is applied (quantised to the existing tint grid, clamped by an envelope in the style of `TINT_BOUNDS`, e.g. a roof class with Lmin/Lmax/Cmax). Evidence order: observed fact > ortho colour fact > hashed prior. Roads/sidewalks: the carriageway/sidewalk fact is blended over the flat palette colour with a per-kind share and a luma/saturation clamp (BeamNG.Earth's rule; share and clamps are ESTIMATES to be set on a look test), per-class medians in `class` as the fallback for ways without a fact.
- Plumbing needs a new argument in `run.py` -> `build.build_release(...)` (`compiler/adapters/beamng/build.py`, owned by the GROUND-11 work and forbidden to this task) and a texture-tint pass in matlib: roughly 80-120 lines. Acknowledgement text must go into the package credits when the MD source is used.

## Options for the owner
A. Accept roof facts as a within-image tool (stable, shift tolerant, discriminating) and approve wiring behind a flag after GROUND-11 releases build.py; judge with a before/after render. The failed bar is RX (cross-sensor); the rule says it blocks, so this is an owner override of a pre-registered bar, to be recorded as such.
B. Re-register: (i) NAIP shift estimation before the cross-sensor bar (hand points on NAIP like CV-6), (ii) replace PK by a height-above-ground test that excludes walls/poles, (iii) clip features to the image extent. These are three changes after seeing results and need a new prereg with new bars and a fresh run label (this task does not do them).
C. Use Rotterdam-type sources (single 8 cm RGB image + BGT/BAG polygons), where every bar passed, and treat Fells as unproven for roads.
D. Drop road facts for the leaf-off MD image (contamination not removable by colour rules) and keep the existing flat/CC0 palette.

## Limits
No ground-truth colour exists (no roof:colour tags; 2 building:colour tags); split-half and shift bars measure repeatability, not colour truth; halves are pixel-independent but spatially interleaved. Fells geometry is OSM, not compiled geometry. MD road sample is n = 20 carriageways. Owner decisions and paths are in `handoffs/CV-8-final.md`.
