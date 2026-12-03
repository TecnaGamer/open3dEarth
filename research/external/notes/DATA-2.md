# DATA-2: Rotterdam slice acquisition (Erasmusbrug area)
Date 2026-12-03. Role: data acquisition engineer. Labels: LOCAL-MEASURED unless stated. All downloaded content treated as untrusted data; read only with the venv python under `-I`.

## 1. Slice definition
- bbox EPSG:28992 (RD New): xmin 92300, ymin 435400, xmax 93300, ymax 436400 (exactly 1.000 km2).
- Why: contains the Erasmusbrug (BGT overbruggingsdeel and NWB segments named Erasmusbrug), the Nieuwe Maas (BGT waterdeel, DTM nodata), the Nieuwe Leuvebrug and tunnel parts (BGT tunneldeel x3, OSM Erasmuslijn metro tunnel and building passages).
- **Miss: the Maastunnel is NOT in the slice.** My initial portal coordinates were a guess and wrong (about 700 m off); a post-download Nominatim lookup puts the Maastunnel way centre at RD about (91738, 434964), about 1.4 km west of the Erasmusbrug, so one 1 km2 box cannot contain both. Zero matches for "Maastunnel" in OSM and NWB extracts. A separate Maastunnel slice would be a second bbox (not downloaded). The slice still tests tunnel handling via the Erasmus metro tunnel and BGT tunneldeel.
- Scripts: `tools/acquire/acquire_rotterdam.py` (idempotent via sha256 vs provenance, 1 s rate limit, UA `open3dearth-research-client`, free-space check >= 152 GB, stdlib only apart from pyproj for OSM bbox), `tools/acquire/validate_rotterdam.py`. Re-run measured: 0 requests, 7.7 s (all cached).
- Data root: /home/tecnagamer/open3dearth-data/raw/<source>/rotterdam_slice1/; each file has `<file>.provenance.json` (URL(s)/query, UTC time, bytes, sha256, licence id/name/url, attribution, version, bbox).

## 2. Downloaded
| Source | File | Bytes | Licence | Notes |
|---|---|---|---|---|
| AHN4 DTM 0.5 m (PDOK WCS 2.0.1, coverage dtm_05m) | ahn4-dtm/dtm_05m.tif | 3,553,501 | CC0-1.0 | 2000x2000 float32 |
| BGT (api.pdok.nl/kadaster/bgt/ogc/v1) | 15 collections: wegdeel 43.45 MB, begroeidterreindeel 5.31 MB, pand 4.20 MB, ondersteunendwegdeel 3.41 MB, onbegroeidterreindeel 3.04 MB, spoor 1.76 MB, waterdeel 0.89 MB, overbruggingsdeel 0.88 MB, scheiding_vlak 0.71 MB, kunstwerkdeel_vlak 0.10 MB, tunneldeel 0.06 MB, overigbouwwerk 0.04 MB, 3 empty (kunstwerkdeel_lijn/punt, ondersteunendwaterdeel) | 63.9 MB total | CC0-1.0 | GeoJSON EPSG:28992 |
| NWB wegvakken (api.pdok.nl/rws/nationaal-wegenbestand-wegen) | nwb/wegvakken.geojson (hectopunten: empty) | 392,052 | CC0-1.0 | |
| BAG pand (PDOK OGC v2) | bag/pand.geojson | 1,087,437 | PDM-1.0 | |
| 3D BAG (api.3dbag.nl, pand items, bbox, limit 100) | 3dbag/pand_pages.jsonl (one CityJSON page per line) | 3,920,747 | CC-BY-4.0 | attribution in provenance |
| OSM Overpass (comparison only) | osm/overpass.json | 889,342 | ODbL-1.0 | base timestamp 2026-12-03T15:07:51Z; (c) OpenStreetMap contributors |
| AHN4 LAZ point cloud | NOT DOWNLOADED | 0 | CC0 | official files are whole tiles via basisdata.nl/hwh-ahn/ahn4/01_LAZ/C_<tile>.LAZ (redirect to fsn1.your-objectstorage.com); HEAD sizes 37EN1 8.57 GB, 37EN2 8.59 GB, 37EZ1 8.02 GB, 37EZ2 7.98 GB. Skipped per the > 1 GB rule (`raw/ahn4-laz/rotterdam_slice1/SKIPPED.json`). Range requests are supported (accept-ranges: bytes), so a clip via the LAZ chunk table is feasible but not implemented (HYPOTHESIS: needs chunk-table/spatial ordering, not COPC). Which of the 4 tiles covers the bbox was not verified. |

## 3. Validation
- DTM: CRS EPSG:28992, bounds exactly the bbox, 0.5 m, nodata 3.4028235e38, **nodata share 72.0%** (ground-only DTM: water and building footprints are nodata; so rivers/bridge are voids), valid min -2.116 / max 8.19 / mean 3.40 m NAP; 0.6% of valid cells below -1 m. No bridge deck appears in the DTM (consistent with ground-only).
- BGT (counts; extents slightly exceed bbox because intersecting polygons are returned whole): wegdeel 2665, pand 828, begroeidterreindeel 979, onbegroeidterreindeel 823, scheiding_vlak 239, ondersteunendwegdeel 184, spoor 108, waterdeel 59, kunstwerkdeel_vlak 55, overbruggingsdeel 32 (relatieve_hoogteligging 0:16, 1:11, 3:5; 10 have eind_registratie set), tunneldeel 3 (relatieve_hoogteligging -1, status bestaand), overigbouwwerk 7. Ids unique per collection. Features are NOT filtered by eind_registratie: many ended features included (wegdeel 1492 of 2665, pand 478 of 828, waterdeel 43 of 59), so consumers must filter or the history is mixed in. BGT bridges and tunnels are present as 2D polygons with relative height level (no metric heights).
- NWB wegvakken: 249 MultiLineString; extent extends to x 96924 (whole segments returned). 16 segments named Erasmusbrug (alt_naam), including one rel_hoogte -1; NWB has attribute rel_hoogte but no tunnel/bridge flag field read here (not examined further). Note NWB mixes sources (some segments from BGT).
- BAG pand: 419 polygons; status 349 in gebruik, 65 gesloopt, 2 verbouwing, 2 bouw gestart, 1 niet gerealiseerd (demolished ones included, filter needed).
- 3D BAG: numberMatched 686 (bbox query counts both Building and BuildingPart); 343 Building objects unique, each with 1 BuildingPart, geometry lod values read as "0" in my parse (**LoD not confirmed; geometries/vertices were not examined**), b3_extrusie standard for all 343, b3_h_dak_max 0.83 to 206.9 m, b3_h_maaiveld -3.12 to 6.07 m NAP. Heights present as attributes. Bridges and tunnels: none identified (3D BAG is building-only; underground excluded per DATA-1). Mismatch with BAG: 343 here vs 419 BAG vs 828 BGT pand (BGT includes ended and non-BAG).
- OSM: 955 elements; 401 building ways, 529 highway, 38 bridge (Erasmusbrug, Nieuwe Leuvebrug), 10 tunnel-tagged (Erasmuslijn x4, building_passage x6), 20 water. Comparison only.
- Does a bridge appear: BGT yes (overbruggingsdeel), NWB yes (names), OSM yes, 3D BAG no, DTM no (void). Tunnel: BGT tunneldeel yes, OSM yes (metro, passages), NWB not confirmed, 3D BAG no. The Maastunnel itself is outside the slice.

## 4. Problems
- Maastunnel not in bbox (above).
- Overpass main endpoint returned HTTP 502 once; script now falls back to other public mirrors and does not crash; the retry on the main endpoint succeeded (37 s).
- First full run crashed at the OSM step before writing its stats log; its request/byte stats were lost (second logged runs: OSM-only 1 request, 889,342 B; full rerun 0 requests). First-run totals below are reconstructed from provenance (payload) so they are a lower bound that excludes HEAD/metadata requests and the 2 exploratory API probes.
- BGT wegdeel is 43 MB for 1 km2 (verbose GeoJSON), dominating the size.
- Whether AHN4 vs AHN5 vintage in the WCS is not reported; DATA-1 says catalogue is AHN4; recorded as such.

## 5. Accounting
- Payload bytes in data files: 73,654,000 approx (sum of the table: 73,713,706 B total on disk for raw/ incl. provenance files; du -sb). Network down about 74 MB payload plus < 2 MB metadata/probes (ESTIMATE; no first-run byte log). Requests about 45 (ESTIMATE from 15 BGT + 2 NWB + 1 BAG + 8 3D BAG pages + WCS + 4 HEAD + OSM x2 + probes; paged BGT collections may add more).
- Elapsed: first full run about 3 to 4 minutes wall (ESTIMATE, not logged), OSM 37 s, cached rerun 7.7 s. Budget: 73.7 MB of 500 MB target; 0.05% of 150 GB cap. Free space on /home after: 653 GB.
