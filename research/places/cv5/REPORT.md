# CV-5 report: position-tolerant region statistics from the aerial orthophotos (2026-12-11)

Pre-registration `PREREG.md` sha256 6ac42179dca407c90c8dcb7e7622bff715d6e169c532518fa4ab60addcdca813 (hashed before any statistic); `PREREG_AMEND1.md` sha256
d9514440c6817af1f44602ab0628df2487d621d850b21e69b606ef12303c92f2 (after run 1, labelled). Results `results_run1.json` (sha d3c0b3b9...), `results_run2.json`
(sha fa67117c..., amended, two runs byte-equal = determinism met). Scripts `<data>/build/tmp/cv5/{lib,prep_fells,prep_rot,run,run_v1,diag}.py`. CPU only, nothing fetched, no registration attempted,
no image of the private home area viewed or used (60 m exclusion applied to all cells before aggregation; one non-private NW crop with OSM outlines was viewed to check
orientation). No pixels enter any build. Labels: LOCAL-MEASURED unless stated.

## Verdict
No statistic passes every pre-registered bar. Cover shares fail (the Fells ortho is leaf-off and colour/texture cannot separate canopy; the Rotterdam transfer is poor); pavement
colour fails (mask contamination, brick not seen, Rotterdam material classifier below the majority baseline); roof colour fails B-R4 (split-half) even after the single repair round,
and is not roof-specific (A3). Hook NOT wired (rule: only if one statistic passes). Deliverable is the spec in section 5 plus the numbers below. Compiler files untouched.

## 1. Cover shares (rule: gi/Y/T thresholds chosen on Fells DEV; Rotterdam = transfer without refit)
Chosen thresholds gv 0, tt 3, yt 60 (the edge of the grid: nothing was selectable). TEST blocks of 40 m, absolute share errors.
| class | place | n | median err | p90 | r | region err | bars | result |
|---|---|---|---|---|---|---|---|---|
| tree (lidar height >= 2.5 m, 3 returns, outside buildings) | Fells | 36 | 0.090 | 0.284 | -0.10 | -0.116 | C1: 0.08, 0.20, 0.85, 0.03 | FAIL (all four) |
| impervious (OSM union, a lower bound) | Fells | 42 | 0.289 | 0.796 | -0.29 | +0.297 | C3: 0.10, r 0.80 | FAIL (run 1 with the omitted OSM-coverage mask: 0.726, FAIL) |
| impervious (BGT roads+BAG roofs+paved) | Rotterdam | 312 | 0.317 | 0.945 | 0.17 | +0.297 | C3 | FAIL |
| vegetation total (BGT begroeid; trees over roads are not in BGT) | Rotterdam | 312 | 0.098 | 0.605 | 0.01 | +0.194 | C4: 0.10, region 0.05 | FAIL (region err; median barely under, r ~ 0, below the permuted-truth control 0.117 by 0.02 only) |
| water (BGT waterdeel 55 % of area) | Rotterdam | 312 | 0.706 | 1.0 | -0.25 | -0.453 | C2: 0.10 | FAIL (the dark-flat rule misses the bright river) |
| bare (BGT onverhard/zand eroded 0.8 m) | Rotterdam | 36 417 truth cells | precision 0.097, recall 0.098 | | | | C6: 0.6 / 0.5 | FAIL |
| grass vs tree | Rotterdam | - | - | | | | C5 | NOT TESTABLE (BGT here has only groenvoorziening/struiken; AHN4 LAZ was skipped at download, no height) |
| Fells water | - | - | - | | | | C2 | NOT TESTABLE (no class-9 returns in the lidar overlap; OSM has no water polygon) |
Fixtures C8 pass (grey -> 0 vegetation; synthetic green+texture -> tree 1.0). Control C7 (permuted truth) is not 2x worse than real for any class, so even the nominally close
numbers have no discrimination.
Why (diagnostics, DEDUCED from LOCAL-MEASURED): the Fells mosaic is leaf-off (a non-private crop shows bare trees, brown lawns) with a cool cast (mean RGB 102/104/109); the 99.9th percentile of
G - max(R,B) is 7. On DEV 2 m cells, lidar-tree vs open non-building cells give single-feature AUC 0.49-0.52 for gi, G-B, chromaticity, R-B, ExG, luminance and 1.2 m / 2 m texture: no
colour or texture rule can work on this image, so DINOv2 (not fetched, a learned model on a leaf-off image) was not tried; a leaf-on flight date would be needed. Rotterdam (2025 PDOK, greener: 22 % cells gi >= 0)
lacks a height truth, and BGT omits canopy over paving, so the vegetation comparison is biased by construction (+0.19).

## 2. Roof colour (OSM footprints / BAG, shrunk 2 m, Y >= 40, gi < 8; palette k-means 5 in RGB; building-weighted class shares after A2)
| bar | Fells | Rotterdam | bar | result |
|---|---|---|---|---|
| R1 purity vs lidar roof | 0.984 | n/a | >= 0.85 | pass |
| R2 contamination (mean dE, share L1) | 0.11, 0.007 | n/a | 6, 0.08 | pass |
| R3 2 m shift (L1 median/max, dE median) | 0.020/0.037, 0.17 | 0.041/0.125, 0.61 | 0.10/0.15, 6 | pass (Rotterdam max 0.125 under 0.15) |
| R4 split-half L1 (building parity), palette dE | 0.151 (cell-weighted 0.148), 1.55 | 0.167 (0.187), 1.35 | 0.10, 8 | FAIL L1 in both cities after the one repair round |
| A3 25 m translation control (L1 median / min) | 0.092 / 0.031 | 0.160 / 0.082 | should exceed 0.10 | Fells: not roof-specific; Rotterdam marginal |
Fells table (integer RGB, permille): (53,58,66,286) (86,87,95,203) (129,128,134,159) (168,169,177,142) (207,208,215,210); class shares dark 353, mid 268, light 377, redbrown ~0. Rotterdam: (51,67,87,269)
(93,100,110,245) (125,126,129,264) (162,159,155,154) (215,212,205,68). The colour cast removes saturation (red-brown class ~0 in both), so the table says "grey tones" and little about material; the footprints
are shift-tolerant (R3, R1) but the table is nearly the colour of everything. Status: NOT a pass (R4); the second repair round on the same finding is not taken (stop rule).

## 3. Pavement colour (OSM carriageway interior / sidewalk interior in Fells; BGT polygons eroded 1 m in Rotterdam; gi < 0, T <= 8, Y >= 40)
- Fells carriageway: trimmed mean (132,127,132), P2 chroma 5 (pass), P3 dE median 0.50 / max 1.16 (pass), P4 0.72 (pass), but P5 elevated (lidar height >= 1 m) 0.194 (bar 0.10: FAIL, cars/parked).
- Fells sidewalk: trimmed mean (117,106,110), P2 R - B = 7 vs bar 20 (FAIL: owner-observed red brick is not recovered by a 1.2 m OSM strip), P3 1.7 / 3.5 (pass), P4 1.76 (pass), P5 0.505 (FAIL: half the sampled cells are trees/cars/walls, i.e. the OSM line is not on the paving).
- Rotterdam: carriageway (120,122,127), sidewalk (124,126,130) (nearly equal), P3 2.0 / 3.1 and 1.1 / 1.9 pass, P4 2.6 / 2.0 pass. P1 closed-vs-open classifier: threshold R - B >= 7 (DEV), TEST accuracy 0.455 (n=132, majority baseline 0.773, balanced 0.576): FAIL.
Shift tolerance holds for every region mean, but the means are not specific to the class (road and sidewalk differ by ~4 RGB), which is the same weakness as the roof table.

## 4. Per-statistic decision
| statistic | passes all bars | becomes a pinned region fact |
|---|---|---|
| tree / grass / bare / water / impervious shares | no | no (needs leaf-on imagery and a height or learned truth) |
| roof colour table | no (R4; A3) | no, hold as information only (grey-blue roofs; not distinguishing) |
| pavement colour | no (P1, P2, P5) | no |
Caveats: one flight per place; OSM (not compiled) geometry; footprints and lidar differ in date from the ortho (DEDUCED); sample of 327 and 319 buildings; the Rotterdam block count is large but the truth biased.

## 5. Spec if a later run passes (not implemented)
- Fact file `region_aerial_stats.json`, canonical JSON (sorted keys, no floats: integers only), schema `o3e.aerial_stats.v1`: {region, source{layer, acquisition year, tile manifest sha256, attribution string},
  method{prereg sha256, thresholds as integers}, roof{palette:[[r,g,b,permille]...<=5, sorted by luminance, permille sum 1000], class_permille:{6 names}}, pavement{carriageway,sidewalk:{palette3, trimmed_mean}},
  cover{tree,grass,water,bare,impervious in permille (sum 1000)}}, sha256 pinned in the region file as `aerial_stats: {path, sha256}` and in the terms/attribution registry (State of Maryland / Beeldmateriaal.nl CC BY 4.0).
- Compiler consumption (opt-in, default byte-identical): a region key absent -> no change (verify by `diff -rq` on the Fells release and Rotterdam demo35 as in GROUND-8). Present -> `matlib.py` only: tint the default roof and pavement palette
  entries toward the fact (clamped, quantised), never per feature, no pixels.
- Generalising: needs the city's footprints and ortho tiles with manifest; run the same registered script, require a leaf-on acquisition (record month) and a per-city colour-cast check (mean G - B of the whole tile);
  refuse (fall back to defaults) when the AUC diagnostic of canopy vs open ground (when a height source exists) is < 0.7.

## 6. Owner decisions and residuals
1. Accept that colour region statistics from the current Fells ortho are not usable (leaf-off, desaturated): fetch a leaf-on or 6-inch/other-season product, or drop the aerial for colour. 2. Approve a stronger truth for Rotterdam trees
(AHN LAZ tiles are > 1 GB; a canopy raster would do). 3. Hand control points (the other agent) are still the only route for position-sensitive facts. 4. Roof/pavement tables could be kept as unlabelled advisory data only; recommended: no.
Residuals: OSM sidewalk strips are too narrow for 3-inch masks; carriageway/parking cars inflate P5; DINOv2 not tried (not approved to be needed: rules showed no signal at all); Rotterdam bare/water rules untuned; the Fells ortho acquisition date is not in the catalog metadata.
