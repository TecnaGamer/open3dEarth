# CITY-2 | Codex implementer | 2026-12-17 | design before implementation

## Ownership and contract

DEDUCED. One offline writer, tools/city_mosaic.py, alongside the other local data tools. Keep PDAL and acquisition
details out of the compiler and reader. Replace invoking the single-source PLACE-2 derivation independently in each
chunk. No VRT referencing transient data, resampling, chunk-specific measurements or change to chunk ownership.
The fixed frame in compiler/web/city/baltimore.json controls both the generator and city.plan_cores. plan uses only
the frame, city-build takes an explicit --region. The configured region_json will be a path relative to DATA.
Use the prior CITY-1 and DATA-3 plan, the R2 prerequisite note and current city README for the separate run gates.

DEDUCED. Output derived/city2/region.json, name baltimore_city, profile generic, crs_epsg 6347, vertical_epsg 5703,
survey MD_4County_D24, bbox_mm [352000000,4339000000,368500000,4360000000], params from
compiler/real/regions/fellspoint_place3_cv9r.json (including shore_surface, 3000 mm correction band, sea_level_mm 70
as the Fells tide proxy). Set instances false because the four requested inputs have no veg_obs. No kerb_obs,
photo facts, edits or viewer. source_declarations keyed per contributing file. inputs as follows.

|name|kind|source_id|file under derived/city2|
|---|---|---|---|
|dtm|dem|us.usgs.3dep.dem1m|dtm.tif|
|lidar_surface|lidar_surface|us.usgs.3dep.lpc_surface|lidar_surface.tif|
|osm|osm|org.osm.overpass|osm.json|
|shore_obs|shore_obs|us.usgs.3dep.shore_obs|shore_obs.json|

DEDUCED. Each spec includes relative path, kind, source_id, sha256. Each elevation declaration includes sha256, survey,
crs_epsg, vertical_epsg, geoid GEOID18, basis, derived_from matching the .provenance.json inputs by name and digest.
DEM also has file_crs_epsg 26918. Keep XML digests as evidence. The OSM selector for shore is an axis, as in PIER-1.
LOCAL-MEASURED. Fells acquisition manifest/query and Overpass sidecar identify PLACE-3 out body geom. DATA-2
fetch_osm_tiles.py and merge_osm_tiles.py produced the city equivalent. Its sidecar has licence text but lacks
licence_id required by real.sources.open_input. Copy the merged bytes, normalize the sidecar using its ODbL-1.0
label and retain attribution. Proofs keep just chunks.osm_precrop with the configured margin.
chunks.chunk_region crops both GeoTIFFs, reindexes shore cells, rechecks pier polygons, then removes inner-edge
crossing buildings. sources, crs_evidence, scene_osm, shore_surface, terrain and attribution consume those products.
chunks.scratch_repo and open_input require reviewed USGS parent product hashes in the registry. Hand off hashes
for that separate assignment. No change to terms, LOCAL-PROOF only.

## Grid and failure rules

PUBLISHED in the staged XML, LOCAL-MEASURED by parsing all sidecars. All 5 DEM spref gridsysn values say
NAD83 / UTM zone 18N, horizdn North_American_Datum_1983. The abstract specifies NAVD88 metres. All 277 LPC
gridsysn say NAD83(2011) / UTM Zone 18N, horizdn NAD83_National_Spatial_Reference_System_2011, altdatum
North American Vertical Datum 1988, altunits metre. PDAL metadata for 18suj620490 confirms EPSG 6347 + 5703 and
Geoid18. Neither the DEM XML nor the DEM header establishes 2011 or GEOID18. DEDUCED from shared 4County
project, the DEM's stated lidar origin and PLACE-3 median DEM minus ground of -1 mm. Use exactly the existing
crs_evidence.REALIZATIONS exception, preserving the file label with no horizontal shift. A mismatch in survey,
header, datum, units or grid refuses the product. No claim that an independent datum transform was measured.

LOCAL-MEASURED. DEM is north-up float32, 10012 square at 1 m, -999999 missing, six halo pixels per edge.
All pairwise overlaps (including corners) have max jointly valid absolute difference 0.00012779236 m, 27
validity disagreements at the x36y434/435 seam. Origin noise <0.052 mm. DEDUCED. Snap origins within 1 mm as
derive.crop_dem does, refuse larger deviations. Compare all jointly valid pairs within 0.0002 m, reject larger
differences. Prefer the nominal 10 km core, then the first valid halo by sorted name. Never average.
Preserve missing values, including outside acquisition coverage. DATA-4 COVERAGE and NOTES address the city
polygon, not the entire rectangle. No fictional terrain in the uncovered southwest corner or harbour. Report
voids. An entirely void crop fails terrain.build_field, and water exclusion may also empty a crop. These need
a separate chunk coverage decision before the full build. No implicit sea-level land fill.

DEDUCED. PDAL alone decodes LAZ to temporary LAS, no reprojection. Process bounded batches in integer mm.
Use derive.surface_raster semantics, class 1 max z per 500 mm cell, west and south inclusive, north and east
exclusive, float32 NaN when absent. Include all source files touching a window because returns can round onto a
shared line. Reduce edge contributions with the same maximum. Keep class 1/2 candidates for whole-pier
shore_measure.measure_pier and class 2 medians for the four-metre quay band. Shore indexing follows
shore_measure (north inclusive, south exclusive). Decide pier acceptance once over the region before excluding
accepted piers from water and band. Use the compiler OSM and water rules. No local tile vote on acceptance.

DEDUCED. Pin DATA-4 manifests, XML, input bytes and merged OSM. Refuse missing, duplicate, renamed, wrong-grid or
changed sources. One exclusive run lock. Bind cache to source identity, window, writer and library versions.
Write private files then fsync and rename. Hash-check completed LAZ reductions before reuse, regenerate broken or
incomplete units. Reassemble unfinished mosaics from these units. Expose region last, verify existing completed
set on resume, refuse stale versions. No pid-based ownership. Linux local filesystem only, enforce diskbudget
100 decimal GB floor before bounded writes including decoder scratch, stop resumably. Other disk users can race
checks. ESTIMATE full raw raster bytes 1.386 GB + 5.544 GB, tiled lossless DEFLATE (BigTIFF for large output),
0.42 GB OSM, tens of MB shore JSON, 12-18 GB peak including cache and one LAS. ESTIMATE 3-6 GB RSS dominated
by OSM, 30-100 minutes serial at 5-20 s per LAZ plus compression and verification. Refine with proof results.

## Acceptance

DEDUCED. Fail-first wrong CRS, missing tile and overlap mismatch fixtures plus boundaries, corruption, stale resume,
floor and config tests. Fells standalone and a surrounding 2 km square crossing both DEM and LAZ seams. Verify
pure chunk windows, sidecars, pins and declarations. Compare held Fells DEM and surface pixel bytes (including NaN),
grid, nodata and CRS exactly, not TIFF compression bytes. Compare accepted pier keys, cell indices, flags, counts
and mm heights, not provenance bytes. Report any edge or whole-pier context differences explicitly. Compare OSM
keys, tags, geometry and contributing sea by DATA-3 before inner-edge building removal. Coastline record counts
alone are not equivalent measures. Exercise real chunk_region and verify_crops. Time and record peak RSS for both
windows under nice 19, CPU 15, one worker, <=8 GB. No full-city production or publication in this dispatch.
