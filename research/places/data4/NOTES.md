# DATA-4 notes: Baltimore City stage-2 downloads (2026-12-16)

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE. `<data>` = /home/tecnagamer/open3dearth-data. Nothing here is
committed data. Approval: owner 2026-12-16 (requirements/USER_DIRECTIVE_2026-12-16_build_city.md). Coverage report written
before any product download: `COVERAGE.md` (this directory).

## 1. Question
Fetch, for the Baltimore City build, (1) USGS 3DEP lidar (cap 15 GB), (2) USGS 3DEP 1 m DEM (cap 2 GB), (3) Open Baltimore
Real Property (cap 1.5 GB), each into its own new directory, with sizes and sha256 recorded, keeping /home >= 100 GB free.

## 2. Result summary
| Product | Status | Files | Bytes | Cap | Where |
|---|---|---|---|---|---|
| 3DEP lidar MD_4County_D24 | **NOT downloaded (cap stop)** | 277 listed | 15,562,757,989 listed | 15 GB | list only: `<data>/derived/data4_2026-12-16/coverage_buf0.json` |
| 3DEP 1 m DEM MD_4County_D24 | downloaded, verified | 5 GeoTIFF + 5 XML | 1,287,754,177 (tif) | 2 GB | `<data>/downloads/city-stage2/dem1m/` |
| Real Property Information | downloaded, verified | 119 pages + 3 metadata JSON | 472,122,300 (pages) | 1.5 GB | `<data>/downloads/city-stage2/realprop/` |
| TNM API listing (metadata) | saved | 3 API pages + items.json | 5,190,341 | n/a | `<data>/downloads/city-stage2/tnm_api/` |

Downloaded in total 1.77 GB (DEM 1.288 GB + property 0.474 GB + API listing 0.005 GB). Free on /home (df -BG): 264 GB before
and 264 GB after (283,217,260,544 B = 263.8 GiB after the DEM; LOCAL-MEASURED), far above the 100 GB floor.

## 3. Lidar: why stopped (LOCAL-MEASURED from PUBLISHED API sizes)
- The newest consistent collection is MD_4County_D24 (sub-project MD_4County_2_D24, flight 2024-12-17..12-30 per tile XML,
  published 2026-04-23), the same project as the held Fells tile (`USGS_LPC_MD_4County_D24_18suj620490.laz`, whose API size
  43,047,414 B equals the held file and an HTTP HEAD).
- 277 tiles (1 km cells) intersect the city polygon (OSM relation 133345, 238.03 km2): 15,562,757,989 B = 15.56 GB decimal
  = 14.49 GiB. Over the cap if GB means 1e9 (the conservative reading taken); under it if GiB. **Decision needed** (options
  in COVERAGE.md section 2: GiB reading -> all 277; drop 14 least-overlap edge tiles -> 263 files 14,977,944,308 B, losing
  lidar on 0.53 km2 of city edge; or raise the cap to 16 GB).
- Gap: 4.90 km2 of city (SE, Patapsco outer harbour near Hawkins Point) is outside every MD_4County_D24 cell. All of it lies
  inside the stage-1 city Water polygons (DEDUCED open water; caveat: ring union ignores holes). Only Sandy 2014 QL2 covers
  part of it (2 files, 37 MB). Not needed for land.
- No checksum is published by the API (PUBLISHED absence: no md5/sha field on any item); sha256 must be computed at fetch.
- Quality level: the tile XML does not state a QL (searched); point density on the held Fells tile is about 10 pts/m2
  (LOCAL-MEASURED earlier, research/places/DATA_SOURCES.md). CRS: NAD83(2011) / UTM 18N, NAVD88 metres (PUBLISHED, tile XML).

## 4. DEM 1 m (LOCAL-MEASURED unless marked)
- 5 MD_4County_D24 tiles whose 10 km cell meets the city: x35y435, x35y436, x36y434, x36y435, x36y436. Every size equals the
  API sizeInBytes; MANIFEST.sha256 re-checked with `sha256sum -c` (0 mismatches). x36y435 sha256 equals the held PLACE-1 copy
  (efcdd4e3...): same product, unchanged since 2026-12-08.
- Each tile's vendor metadata XML (thor-f5.er.usgs.gov WAF) is stored beside it (closes the ATTR-3 "DEDUCED terms" basis for
  DEM tiles: the DEM XML carries the same use-constraint text, see section 6).
- Raster: GeoTIFF float32, 10012 x 10012 px at 1 m (10 km + 6 m overlap each side), nodata -999999, CRS **EPSG:26918**
  (NAD83 / UTM 18N, unrealised NAD83; the lidar is NAD83(2011) and the build frame is EPSG:6347: sub-metre datum-realisation
  difference, DEDUCED; the held Fells DEM had the same CRS and the pipeline already uses it). Vertical NAVD88 (PUBLISHED, XML).
  Source dates 2024-11-17..2024-12-31, publication 2026-05-11 (PUBLISHED, XML/API).
- City coverage (4 m sampling, `dem_cover.py` -> `<data>/derived/data4_2026-12-16/dem_cover.json`): valid pixels on
  225.78 km2 of 238.03 km2. All 12.62 km2 of NoData inside the city is in tile x36y435 and lies wholly inside the stage-1
  Water polygons (0 m2 on land; same ring-union caveat) -> DEDUCED: NoData = open water (harbour/Patapsco), not land.
- Not taken: the 2 y437 tiles north of the city (714.9 MB) and the other projects (MD_Central_Processing_D24, Sandy 2014,
  VA_UpperMiddleNeck 2018): different epochs, not needed for land coverage.

## 5. Real property
- Item `64110b108565433d8da40dd0e422064e` "Real Property Information" -> FeatureServer
  `https://baltegis.baltimorecity.gov/mapping/rest/services/CityView/RealProperty_OB/FeatureServer/0` ("Property
  Information", polygons). Item modified 1797252708000 ms = 2026-12-14 (UTC) (PUBLISHED; the "Info Updated" field holds the refresh date).
- Fetch: the DATA-1 `fetch_stage1.py` pattern (paged by OBJECTID, 2,000 per page, Esri JSON, outSR 4326, >= 0.6 s between
  requests, no authentication, 0 retries needed). 237,518 features = the id list = the returnCountOnly count; ids unique;
  every page wkid 4326; 0 features without geometry. 472,122,300 B of pages (pre-fetch ESTIMATE about 0.50 GB). sha256 of
  all 122 files re-checked (MANIFEST.json and MANIFEST.sha256, `sha256sum -c` 0 mismatches).
- **Fields: 76 of 81.** Excluded by choice (data minimisation, reversible with one command): OWNER_1, OWNER_2, OWNER_3,
  OWNER_ABBR, MAILTOADD (owner names and mailing addresses; the map never needs owner identities). Verified absent in every
  page. Kept fields still include the parcel site address (FULLADDR etc.), sale price/date and deed references: raw rows must
  never be copied into the public repo or published; derive only per-building facts (year, area, use).
- Fill (LOCAL-MEASURED): YEAR_BUILD > 0 on 198,268 records (83.5%); quantiles min 1754, 5% 1900, median 1925, 95% 1996,
  max 2025. STRUCTAREA non-zero on 170,083 (71.6%). Records are parcels (incl. condo units and vacant lots), not buildings: a
  parcel-to-footprint join is needed for construction year per building.

## 6. Terms (record only; NOT registered in the licence registry: the coordinator does that)
- USGS 3DEP (lidar and DEM): "USGS-authored or produced data and information are considered to be in the U.S. Public
  Domain." PUBLISHED, https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits (as quoted and read by
  ATTR-3 on 2026-12-09; not re-read today). Per-tile XML use constraints (PUBLISHED, DEM XMLs downloaded today and the held
  lidar XML): "Acknowledgement of the originating agencies would be appreciated in products derived from these data. Any
  user who modifies the data is obligated to describe the types of modifications they perform. User specifically agrees not
  to misrepresent the data, nor to imply that changes made were approved or endorsed by the USGS." Access constraint: "None.
  Any downloading and use of these data signifies a user's agreement to comprehension and compliance of the USGS Standard
  Disclaimer." Existing registry record: us.usgs.3dep@3.
- Real Property Information: catalogue item licenseInfo "This work is licensed under a Creative Commons Attribution 3.0
  Unported License" (https://creativecommons.org/licenses/by/3.0/), accessInformation "City of Baltimore" (PUBLISHED,
  https://www.arcgis.com/sharing/rest/content/items/64110b108565433d8da40dd0e422064e?f=json, saved as realprop/item.json
  2026-12-16). Matches research/places/LICENCES_BALTIMORE.md row "Real Property Information". Credit "City of Baltimore".
- OSM city boundary used only for the coverage measurement (ODbL, stage-1 file); not redistributed.

## 7. Surprises / residuals
- Lidar list total (15.56 GB) is just over the 15 GB cap and the config ESTIMATE (250-280 tiles, 11-15 GB): 277 tiles fit
  the tile estimate, but the median tile is 59.7 MB, above the 43 MB Fells tile.
- The 4County lidar and DEM leave SE harbour water uncovered (4.9 km2 lidar, 12.6 km2 DEM NoData): the city region needs a
  water fill rule there (sea level / water polygons), not more downloads.
- DEM CRS is EPSG:26918, not 6347 (see section 4).
- Real property carries owner names and mailing addresses (excluded at fetch) and site addresses/sales (kept; must stay
  local). 16.5% of parcels have no YEAR_BUILD (vacant lots and others: not analysed).

## 8. Scripts (this directory; run with `nice -n 19 <data>/envs/py/bin/python -I`)
`tnm_list.py` (API listing), `tnm_summary.py` (per-project totals), `coverage.py` (city polygon vs tile cells; writes
coverage json), `fetch_files.py` (curl, 1 connection, resume, size == API check, sha256 manifest, cap and 100 GB floor
checks), `dem_cover.py` (valid-pixel coverage), `fetch_realprop.py` (paged REST, personal fields excluded),
`check_realprop.py` (post-download verification). Each product dir holds `fetch_log.txt` and `MANIFEST.sha256`
(+ `MANIFEST.json` for realprop, `files.json` for DEM).

## 9. Continuation (lidar, once decided)
`nice -n 19 <data>/envs/py/bin/python -I fetch_files.py <data>/derived/data4_2026-12-16/coverage_buf0.json lpc
MD_4County_D24 <data>/downloads/city-stage2/lidar --cap-bytes <approved bytes> --with-xml` (for option 2 a min-overlap
filter must be added first; the script takes every tile touching the city). Expect about 15.6 GB, 1 connection.

## AWS Requester Pays route (2026-12-16, coordinator)
LOCAL-MEASURED: the owner's AWS account (new experience, later upgraded and advanced features activated) first could not read `usgs-lidar` (us-west-2): the managed region policy denied S3 there. After the owner added `s3:GetObject` and `s3:ListBucket` to the `UsWest2Partitional` statement's `NotAction` list of the organization's region policy (kept on purpose for future downloads), the read-only listing worked.
- Layout: `Projects/MD_4County_D24/MD_4County_{1,2}_D24/LAZ/` holds 6,276 objects (about 470 GB for the whole project); our 277 city tiles are a subset with the same file names; bucket sizes equal the API sizes for all 277.
- Content: one already-fetched tile (50,996,722 B) fetched again from the bucket has the same sha256 as the free USGS copy.
- Fetch: `research/places/data4/fetch_s3.py` (profile name only, no credentials in the repo) fetched the 214 tiles still missing (11,763,860,646 B) at about 17 MB/s in about 12 minutes (the free route managed about 200 KB/s), each verified against the API size, sha256 appended to MANIFEST.sha256, vendor XML via curl. Result: 277 of 277 .laz present with sizes equal to the API, 277 .xml, 554 manifest lines with no duplicates, 10 random files re-hashed and matching.
- Cost: upper bound USD 1.06 (0.09 per GB, free allowance ignored; PUBLISHED AWS pricing, not verified here); the actual charge is on the owner's AWS billing page and is not visible from here.
