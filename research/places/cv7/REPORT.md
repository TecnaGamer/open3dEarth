# CV-7: NAIP leaf-on cover statistics (NDVI + brightness), region level. Result: NO class passes; no hook wired

Hashes: PREREG sha256 a649770960cca2e617511034f47fbeece00f443bd89aeab6effea2dffed51e04; AMEND1 d2d895fe2f04f5c8c18baa94027a4453570ce404a40074c2a2813d608f87ed0c (post-hoc: band-order gate
replaced after B-N0 failed); AMEND2 d82d09ce9ea0b5cfb5cc776e9bda2c166fbb70f7cd7700ecc883b833c327aca1 (fixture-code bug only). Scripts `<data>/build/tmp/cv7/{prep,run,info_chm}.py`
(run.py sha256 9cf7cb3d...; results_run2.json sha256 b6a25aeb...). Labels per AGENTS.md.

## 1. Source (PUBLISHED / LOCAL-MEASURED)
USGS The National Map `USGSNAIPImagery` ImageServer (no account, key or payment). Catalogue item `m_3907644_sw_18_030_20230525`: acquisition 2023-05-25, 0.3 m, 4 band (R,G,B,NIR), USDA-FSA-APFO. It is the only
acquisition in the primary mosaic for the area. Choice: native 0.3 m (no server resampling; 0.6 m cells made locally by exact 2x2 mean), not 0.6/1 m, because the mosaic item is natively 0.3 m and the whole window is only 18.4 MB.
Window UTM 18N 362310-362840 E, 4349100-4349860 N (union of the earlier public box and the Fells extent; no finer/house-specific window). Folder `raw/naip_fellspoint_2026-12-11/`: naip_fells_utm18.tif
18 353 969 bytes, sha256 2019e1fb55ffcf4645fde436cee00f890b71610e692f53d9b898d5358ab2547f, retrieved_utc.txt (2026-12-11), export_meta.json (request + href), service.json (service metadata incl. copyright
text "USGS, USDA, The National Map: Orthoimagery", description states NAIP is public domain imagery), catalog_query.json. Size checked by HEAD before download. Licence evidence caveat: the usgs.gov copyright
page returned HTTP 403 to automated fetch, so the licence rests on the service description text plus the owner's record (11(d): NAIP US public domain), not on a re-read of the primary page. Photos/pixels: measurement only.
Band order verified (B-N0b): RGB-green cells NDVI median 0.439 vs neutral grey cells 0.071.

## 2. Pre-registered results (TEST blocks n = 81 of 176 blocks, 50 m, private zone 60 m excluded; DEV n = 81)
Selected on DEV: nv 0.30 (grid edge), tt 4, yt 40 (grid edge); water nw 20, yw 50 (only 4 DEV blocks with water). Pixel-level tree vs lidar tree F1 0.37 (P 0.40, R 0.35).
| class | median err | p90 | r | region err | bars | verdict |
| tree | 0.045 (bar 0.08 ok) | 0.227 (0.20 FAIL) | 0.206 (0.85 FAIL) | -0.022 (0.03 ok) | negative control, shift ok | FAIL |
| impervious | 0.246 (0.10) | 0.425 | -0.093 (0.80) | -0.117 | | FAIL |
| open (grass+bare) vs residual truth | 0.183 (0.10) | 0.388 | 0.17 | +0.154 (0.05) | | FAIL |
| water | 0.0 | 0.0 | n/a | -0.015 | bars hold only vacuously | NOT ACCEPTED |
Water: only 3 TEST blocks have truth water > 0.05; the classifier predicts water share 0.000 everywhere (region truth 0.021), so the median/region bars pass vacuously and the negative control (0 >= 0) is vacuous too.
An all-zero classifier would pass; I do not count it (stricter than the bars as written, stated openly). Bare: share 0.42 predicted, no bare truth exists in Fells, not claimed; it also swallows impervious
(predicted impervious 0.40 vs OSM lower-bound truth 0.51), so the impervious/bare/open split is NOT recoverable from NDVI + brightness (single-feature AUC tree vs open ground on DEV: NDVI 0.66, darkness 0.65, texture 0.49, NIR 0.44, rule 0.62;
grass predicted on open ground 3 %). Compared with CV-5's 0.49-0.52 this is a real but weak gain, far from usable. Fixtures pass after AMEND2 (grey tree 0, green tree 1.0, zero-band no-data).
Position tolerance 3 m x 8 directions: median error increase <= 0.012, region change <= 0.006 (all classes, pass): the statistics are shift-robust, the failure is not geolocation.
Determinism: two in-process runs byte-equal (assert) for every call. 40 m blocks (informational, own DEV/TEST split of 123 TEST blocks): tree med 0.049, p90 0.278, r 0.334, region -0.074: same verdict.

## 3. What failed and why (DEDUCED unless stated)
- B-N0 as written (lidar-tree vs building NDVI diff >= 0.15) failed at 0.116 (tree 0.221, building 0.105), run stopped, AMEND1 replaced it with a truth-free band-order gate (the one repair round). Stays on record as FAIL.
- Post-hoc information only (not a bar): the NAIP tree share agrees with the ETH-style canopy window (`raw/chmv2_fells/window_0320100330`, 162 blocks, share of CHM >= 3 m): r 0.72 (rule) / 0.73 (NDVI >= 0.3 share), median error 0.06-0.08, whereas the lidar tree truth agrees
  with neither (r 0.26 vs NAIP, 0.13 vs CHM). So the lidar-tree truth (class-1 returns >= 2.5 m, >= 3 per 2 m cell, no class 5 in the file, earlier epoch, non-canopy objects such as unmapped sheds, boats and cranes) is the weak link of B-C1/B-C3 (HYPOTHESIS, supported by the
  CHM agreement; the CHM is itself a satellite/ML product, not independent ground truth, and its date and epoch are not recorded locally). Per rules this is a second repair on related findings: I STOP and do not re-score with a CHM truth. WorldCover is not local, not tested.
- Impervious truth is a lower bound (driveways/yards unmapped) and `bare` is unvalidated; the impervious bar failure is therefore partly truth, partly rule, not separable without a better truth.

## 4. Rotterdam replicate: NOT TESTABLE locally
`raw/ortho_rotterdam` and `raw/pdok-luchtfoto-mark1` come from the PDOK RGB layer (`luchtfotorgb`): no NIR. A PDOK CIR layer fetch is outside the 11(d) approval, so it was not fetched. What generalises (HYPOTHESIS): NDVI needs a NIR band; any
country with a 4-band open ortho (NAIP-like; PDOK publishes a CIR layer; Norway's NIR availability unchecked) could use the same rules, but thresholds fitted here (NDVI 0.30, texture 4 on a 0.6 m, 8-bit-stretched NAIP) are NAIP-specific and would need refit.

## 5. Fact format and compiler consumption (spec only; no hook wired)
Since no class passes, nothing ships. Spec if a later class passes: `o3e.cover_region.v1` JSON, integer-only (rule thresholds as integers: nv_milli, tt, yt, nw, yw; cell_mm 600; per-block x_mm,y_mm,size_mm and tree/grass/imperv/water/bare permille summing to 1000,
floor with remainder to the largest class), canonical sorted-key compact JSON, file sha256 pinned in a registry entry with the NAIP tif sha256, attribution "Imagery: USGS/USDA NAIP (public domain)". Consumed opt-in (a pinned region file path in the profile/CLI) by a new module
(not kerb_osm.py/scene_osm.py) as a region-level vegetation-share prior; default output byte-identical by construction. No code in compiler/ touched, so Fells release and Rotterdam demo35 diffs were not run (nothing to verify).

## 6. Owner decisions
1. Accept: aerial cover shares (ortho and NAIP) fail; tree canopy location comes from lidar/OSM/CHM, not imagery. Recommended.
2. Or authorise one NEW pre-registered round (not a patch) with a better tree truth (e.g. lidar first-return canopy height with a lidar-derived building mask and the 2020-ish CHM as a second reference) and a NAIP earlier/later-summer date, expected gain: tree share only, since impervious/grass/bare are not separable by NDVI + brightness (AUC 0.62-0.66).
3. Rotterdam: authorise a PDOK CIR window fetch (size-check first) if a NIR replicate is wanted; otherwise drop.
## 7. Residuals
Single acquisition (late May, possibly early-leaf); lidar epoch unknown; OSM impervious lower bound; only one site (Fells); grid-edge DEV optima (nv 0.30, yt 40); licence primary page not re-read (403); privacy: private zone excluded before aggregation, no Fells image viewed, no addresses in repo files.
