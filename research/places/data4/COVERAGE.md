# DATA-4 coverage report: USGS 3DEP lidar + 1 m DEM over Baltimore City (written 2026-12-16, before any product download)

Labels: PUBLISHED (API / metadata as served) | LOCAL-MEASURED | DEDUCED | ESTIMATE. `<data>` = /home/tecnagamer/open3dearth-data.

## 1. Method
- TNM Access API `https://tnmaccess.nationalmap.gov/api/v1/products` (public, no key), bbox = DATA-1 city bbox
  (-76.72423, 39.18302, -76.51674, 39.3841), datasets `Lidar Point Cloud (LPC)` and `Digital Elevation Model (DEM) 1 meter`.
  Script `tnm_list.py`; raw API pages + `items.json` in `<data>/downloads/city-stage2/tnm_api/{lpc,dem1m}/`.
- City boundary: OSM relation 133345 (Baltimore, boundary=administrative, admin_level 6) taken from the stage-1 merged OSM
  file (`<data>/downloads/city-stage1/osm/city_osm.json`, ODbL), projected to EPSG:6347. Area 238.03 km2 (LOCAL-MEASURED;
  the city's published total area is about 92 sq mi = 238 km2, consistent). Bounds EPSG:6347 [352404, 4339808, 368236,
  4359451], inside the CITY-1 frame [352000, 4339000, 368500, 4360000] m.
- Tile footprints: lidar = 1 km USNG cells from the tile name (`18suj eee nnn`, all city tiles in square UJ); DEM = 10 km
  cells from the name (`x<E/10 km>y<N/10 km of the north edge>`; checked on the held Fells tiles). Script `coverage.py`;
  per-file output `<data>/derived/data4_2026-12-16/coverage_buf0.json` (url, bytes, dates, cell, data bbox, city overlap).
- Checksums: the API gives **no checksum** (no md5/sha field on any of the 795 items, PUBLISHED absence). Only
  `sizeInBytes` is given; it matched the held Fells LAZ (43,047,414 B) and an HTTP HEAD content-length (LOCAL-MEASURED). The
  HTTP ETag is an mtime-size tag, not a content hash. sha256 is therefore computed locally at download.

## 2. Lidar (LPC): products intersecting the city bbox (PUBLISHED, API 2026-12-16)
| Project / sub-project | files in bbox | bytes | publication | notes |
|---|---|---|---|---|
| **MD_4County_D24 / MD_4County_2_D24** | 368 | 20,845,412,309 | 2026-04-23 | flight 2024-12-17..12-30 (tile XML), same as the Fells tile |
| Sandy_Supplemental_MD_PA_QL2_LiDAR / MD_PA_SandySupp_2014 | 137 | 9,818,732,645 | 2016-06-30 | 2014, QL2 |
| legacy / MD_BALTIMORE_2008 | 120 | 4,502,666,874 | 2014-09-16 | 2008 |
| MD_Central_Processing_D24 / MD_Central_Processing_2_D24 | 43 | 4,921,814,555 | 2026-04-01 | south edge only (39.18-39.24 N) |
| VA_UpperMiddleNeck_2018_D18 | 16 | 591,538,490 | 2020-08-17 | SW corner only |
| legacy / MD_STATEWIDE_2004 | 92 | 319,758,985 | 2014-09-16 | 2004 |

Chosen collection: **MD_4County_D24** (newest, same project and flight as the held Fells lidar and DEM, so all products agree).
- Tiles whose 1 km cell intersects the city polygon: **277 files, 15,562,757,989 B** (= 14.49 GiB). 207 cells lie fully
  inside the city; 70 are edge cells (14 of them hold < about 0.1 km2 of city each). Tile sizes 1.3-117 MB, median 59.7 MB.
- The rest of the 368 (91 files, 5.28 GB) lie only in the bbox corners outside the city: not needed.
- **Gap**: 4.90 km2 of the city is outside every MD_4County_D24 cell, in 2 parts, both in the SE: [366000-367966 E,
  4342000-4345000 N] 3.90 km2 and [365000-366000, 4345000-4346000] 1.00 km2 (Patapsco outer harbour / Hawkins Point waters).
  The whole gap lies inside the stage-1 city Water layer polygons (rings unioned, holes not honoured, so a small island
  would be missed: LOCAL-MEASURED with that caveat) -> DEDUCED: open water, no land points lost. Only the 2014 Sandy QL2
  project covers part of it (2 files, 37,156,712 B, 1.25 km2). MD_Central_Processing_D24 does not cover it.
- City outside the per-tile data bboxes (actual point extents as published): 9.73 km2 (the 4.90 km2 gap + water edges of
  edge tiles; DEDUCED, water without returns).

**Cap check (lidar cap 15 GB):** 15,562,757,989 B is **over 15 GB (decimal, 15e9)** by 562,757,989 B, and under 15 GiB
(16,106,127,360 B). The directive does not say which unit. Rule taken: decimal GB (conservative) -> **STOP: lidar NOT
downloaded; owner/coordinator decision needed.** Options (DEDUCED from the per-file list):
1. Read the cap as GiB (14.49 GiB < 15 GiB): download all 277 files, 15.56 GB.
2. Drop the 14 edge tiles with the least city overlap: 263 files, 14,977,944,308 B (under 15e9); loses lidar on 0.53 km2
   of city edge (the 1 m DEM still covers it).
3. Raise the cap to 16 GB for the 277 files (+ optional 37 MB of Sandy 2014 tiles for 1.25 km2 of the water gap; not
   recommended: different epoch, water only).

## 3. DEM 1 m: products intersecting the city bbox (PUBLISHED, API 2026-12-16)
| Project | files in bbox | bytes | publication |
|---|---|---|---|
| **MD_4County_D24** | 7 | 2,002,668,164 | 2026-05-11 |
| MD_Central_Processing_D24 | 4 | 918,541,270 | 2026-04-04 |
| MD_PA_SandySupp_2014 | 5 | 676,897,751 | 2020-03-30 |
| VA_UpperMiddleNeck_2018_D18 | 3 | 109,512,973 | 2021-12-21 |

Chosen: MD_4County_D24 tiles whose 10 km cell intersects the city: **5 files, 1,287,754,177 B** (x35y435 282,072,339;
x35y436 369,277,593; x36y434 4,467,201; x36y435 239,202,063 (already held from PLACE-1, sha256 efcdd4e3...); x36y436
392,734,981). The 2 y437 tiles (4360-4370 km N, 714.9 MB) are north of the city (city max N 4359451) and are not needed.
Cells cover 100% of the city polygon (0 m2 uncovered). The x36y434 file is only 4.47 MB, so it is mostly NoData
(DEDUCED): the DEM likely has the same SE water gap as the lidar; to be measured after download (valid-pixel coverage).
**Cap check (DEM cap 2 GB): 1.29 GB, within. Proceeding.** (All 7 tiles would be 2.003e9 B, just over 2e9: not taken.)

## 4. Real property (Open Baltimore) pre-download record (PUBLISHED, 2026-12-16)
- Catalogue item `64110b108565433d8da40dd0e422064e` "Real Property Information", owner baltimore_city, Feature Service
  `https://baltegis.baltimorecity.gov/mapping/rest/services/CityView/RealProperty_OB/FeatureServer/0` ("Property
  Information", polygons, maxRecordCount 2000, formats JSON/geoJSON/PBF, native SR wkid 102685 / 2248).
- licenseInfo: "This work is licensed under a Creative Commons Attribution 3.0 Unported License" (link
  https://creativecommons.org/licenses/by/3.0/); accessInformation "City of Baltimore".
- Record count 237,518 (returnCountOnly). 81 fields, incl. YEAR_BUILD, STRUCTAREA, USEGROUP, ZONECODE, DHCDUSE1-4,
  DWELUNIT, PROPDESC, BLOCKLOT, FULLADDR; **personal fields** OWNER_1, OWNER_2, OWNER_3, OWNER_ABBR, MAILTOADD.
- Size ESTIMATE: 2,111 B/feature (200-feature sample with WGS84 geometry) x 237,518 = about 0.50 GB (cap 1.5 GB: within).
- Fetch rule chosen (data minimisation, reversible): all fields EXCEPT the five personal owner/mailing fields; the map needs
  construction year, use and area, never owner identities. A full re-fetch is one command if ever wanted.

## 5. Disk
`df -BG /home` before downloads: 264 GB free. Planned now: DEM 1.29 GB + property about 0.5 GB -> about 262 GB free after
(far above the 100 GB floor). Lidar (if approved) 15.6 GB -> about 246 GB free.
