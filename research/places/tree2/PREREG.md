# TREE-2 pre-registration (written before any CHMv2 detection number was computed)

TASK TREE-2, 2026-12-10. Labels as in AGENTS.md. Only the raster window fetch (shape, dtype, value range 0-17 m,
acquisition dates) had been looked at when this was written; no detection, no comparison to any city record.

## Data (LOCAL-MEASURED facts already seen)
CHMv2 tile 0320100330 (129.5 MB, over the 100 MB pre-approval, so NOT downloaded whole). Only a 686 x 956 pixel window
over the project box (+60 m margin) was read by HTTP range requests (COG, 512 px blocks) and saved at
<data>/raw/chmv2_fells/window_0320100330/chm_window.tif (55 KB). uint8 metres, EPSG:3857, pixel 1.194 m (about 0.93 m on
the ground at this latitude). Acquisition dates inside the box: 2019-03-12 (78 %), 2019-10-05 (22 %).

## Detector (fixed)
D1 (primary): 3x3 box mean of the raster (nodata none), local maximum in a 3x3 window (strict > on earlier neighbours,
>= on later, so plateaus give one peak), smoothed height >= H.
D2 (alternative): same smoothing, local maximum in a 5x5 window.
Positions: peak pixel centre transformed to EPSG:6347 (the region CRS). Height = smoothed value at the peak.
Fixed physical refusals (same as TREE-1 R0 fail-safes, from the release): peak on a released road surface or within 0.3 m
of a released building footprint is not a candidate.

## Truth and scoring (identical to DESIGN_TREE1 section 2; city layer offline only, aggregate counts only)
M1 truth T: 346 live records (excluded pit / vacant-stump / zero records, as TREE-1). M2 scope E: inside the convex hull
of ALL city records buffered 10 m; outside E = unscored. Street zone Z15 (primary, comparable to TREE-1): <= 15 m from a
released road centreline. Z6 (secondary, task wording): <= 6 m from a released road surface. M3 match radius 3.0 m,
recall by greedy one-to-one matching to T inside E (and inside Z15). M4 split: 100 m checkerboard in the region CRS,
(floor(x/100)+floor(y/100)) even = development, odd = held-out. Frozen rule file sha256 recorded before held-out numbers.
Rule family (grid, conjunctions): detector in {D1, D2}; H in {3,4,5,6,7,8,10,12} m; building clearance in {0.3, 2, 4} m;
row support (other candidates 4-15 m away within 20 deg of the local centreline direction) in {none, >=1, >=2};
street zone in {Z15, Z6}. All 288 (2*8*3*3*2) enumerated.
Choice rule on development half: dev precision >= 0.90, >= 25 admitted; most dev matches; ties fewer conditions then higher
thresholds. None => INSUFFICIENT EVIDENCE, held-out half not computed.
Bars: held-out precision >= 0.90 with >= 15 admitted AND recall (one-to-one, T in E and Z15) >= 0.25. Wilson 95 %
reported, not a bar. Heights: bias = median(candidate h - register TREE_HT) over matched pairs, for TREE_HT read as metres
and as feet (unit not asserted; ESTIMATE). Baselines (from DESIGN_TREE1 / TREE-1-final): lidar base 0.34 street zone, best
rule 0.56 (14/25) dev, OSM-confirmed kept 7/18 = 0.39.
Reported also without any rule: all D1 / D2 candidates by half and zone (base rates), and the 1 m-quantised-height caveat.

## Addendum A1 (EXPLORATORY, written after the zero-shift base rates and a registration diagnostic were seen)
Seen before this addendum: zero-shift base precision of all height>=3 candidates in E and street zone is 0.04-0.07 (below
the 0.34 lidar base), and sampling the CHM at the register points shows a likely map-to-register offset of about 3-6 m
(mean CHM at truth 1.76 m unshifted vs 3.83 m at a (-3,+6) m shift on a 3 m grid, over all truth points). The pre-registered
zero-shift analysis stays the PRIMARY result and is a failure. A1 is a second, exploratory analysis: one global translation
(1 m grid, +-12 m, maximising the fraction of DEVELOPMENT-half truth points with CHM 3x3 max >= 3 m) is fitted on the
development half only; candidate positions are shifted by it; the same grid and choice rule are run on the development half;
the rule is frozen (sha256 recorded) before the held-out half is evaluated. A1 numbers are labelled EXPLORATORY and cannot
by themselves change the primary verdict; a use of an offset in any build would need a registration source independent
of the city layer (the city layer is never a build input).
