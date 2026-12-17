# CITY-2 | stage 2 | Codex implementer | second dispatch | 2026-12-17

## Coordinator command

DEDUCED. From the repository root on this Linux machine, in a stable checkout, with no other heavy job.
The following is **only** the full mosaic and input derivation. I did not run it. The two proof builds used
the same writer with --window fells and --window square. The region target in baltimore.json is relative
to DATA. The CLI still requires an explicit --region for city-build. No chunk build, stitch or publication here.

```bash
D="$HOME/open3dearth-data"
df -h /home
uptime
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF
nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -I -B tools/city_mosaic.py --data-root "$D" --window city -j1
```

DEDUCED. Use the identical command for restart. Allow at least 18 GB above the 100 decimal GB floor
(ESTIMATE), including retained reductions. Output `$D/derived/city2/region.json` appears last. The adjacent
receipt.json gives products by input name, source counts, missing DEM cells and fully empty 1 km blocks.
Use the *city* receipt for product registration. Never reuse proof hashes. See CITY-2-design.md for the fields,
CRS evidence and ownership rules. No data-root output or registry edit by this dispatch.

## Evidence

LOCAL-MEASURED with the staged DATA-2 and DATA-4 files. Shared machine, one core, nice 19, no parallel jobs by this
dispatch. Initial df showed 429 GiB available. Times are build wall seconds after Python imports. Linux ru_maxrss
is a high-water mark per process. RUSAGE_CHILDREN returned the same peaks as the parent for these runs, so even
adding both high-water marks as a conservative bound gives <6.94 GB. They are not simultaneous measurements.

| Window in EPSG 6347 metres | DEM / LAZ | Wall s | Python peak KiB | DEM / surface bytes | Completed restart s |
|---|---|---|---|---|---|
| Fells 362330,4349100 to 362830,4349850 | 1 / 1 | 31.42 | 3386308 | 1199126 / 2022256 | 0.16 |
| Square 361500,4348500 to 363500,4350500 | 2 / 9 | 94.57 | 3386724 | 9233174 / 16373099 | 0.19 |

LOCAL-MEASURED. Both completed restarts verified output hashes, sidecars and declarations, skipped PDAL
and kept the same region hashes (prefixes 781907f21a51 and 33ecfdb8b835). Both windows have zero empty DEM cells.
The square crosses the x36y435/436 seam and four internal LAZ grid lines. The proof OSMs are margin cuts.
Full mode copies the 419,897,294 staged bytes with a normalized sidecar and no synthetic retrieval date.

LOCAL-MEASURED. The standalone Fells and the square cut by chunks.chunk_region / verify_crops both match
all 375,000 DEM and 1,500,000 surface pixel words, CRS, transform, shape and nodata against PLACE-3.
Before intentional inner-edge building removal, 1,181 building, 395 highway and one water record match exactly
(keys, tags, WKB). Coastline records 1 vs 14 but identical sea and contributing way/187354126. The actual
inner-box crop retains 1,104 buildings after chunk_osm. This deliberate halo rule prevents whole-document equality.

LOCAL-MEASURED. Direct Fells shore matches all 4,222 deck and 2,012 band cells, flags and counts of PIER-1.
**Strict equality to held Fells shore after cropping the larger region failed.** Same six accepted keys and
cell locations, 277 differing deck records (17 flag changes, max |height change| 465 mm). Differences by key
are 273 on way/485984118, one on way/485984675 and three on way/80317907. All three cross the Fells boundary.
All original band cells retained exactly, plus five in the southernmost three rows. No tolerance added.
To isolate the cause, compiler/tests/city2_reference.py separately extracts classes 1 and 2 with the held
PDAL pipeline and runs the original shore_measure.measure over the square. All 205 pier records (22 accepted)
and 22,297 band cells match exactly. The integration test independently reindexes that reference and checks
exact equality to the crop as well as the direct held comparison. No claim that a clipped fit equals a full fit.

DEDUCED. PIER-1 clips polygons *before* plane fitting, local fill and whole-deck median fill. For example
way/485984118 changes from 7,246 to 7,525 square metres, and the deck median from 2,200 to 2,210 mm.
The four-metre band also sees water across the south cut. Keep one fit per region. Replacing cells with
held clipped observations would introduce an arbitrary measurement boundary in the city.

## Execution details, tests and review

DEDUCED. Linux flock is passed through exec to PDAL so a surviving child excludes another writer. PDAL
requires HOME, set to the private output directory along with TMPDIR. LAZ files undergo opaque SHA-256
verification. Only PDAL interprets their headers and compressed points. laspy reads temporary uncompressed
LAS, removed after each tile. Bounded batches preserve centimetres as integer mm. Cache records bind the
plan, source name and digest to a payload digest. Fsynced atomic steps, a new assembly after interrupted
raster writes and a final region marker prevent partial reuse. Existing completed products are verified
against the receipt, independent of raw tile retention. Damaged final outputs or stale plans refuse reuse.
Keep the run directory private and the staged inputs and tool environment immutable throughout the run.
The plan covers writer, key producer modules, versions, executable and inputs, not every shared library.
Unrelated writers can consume space between checks. No abrupt machine power loss test.

LOCAL-MEASURED. Fail-first import failed before the tool existed. Unit tests exercise missing input,
wrong horizontal and missing vertical CRS, duplicate and changed identities, core and halo precedence,
pairwise overlap errors, boundary returns, corrupt/partial cache, write interruption, floor, concurrent
lock, stale plan and config path through city_build with build_run mocked. Test suites test_city2,
test_city1 and test_data2_plan ran 45 tests successfully. Existing suite emitted subprocess ResourceWarning
and float narrowing RuntimeWarning. Integration uses the real crop and declaration readers, without bypassing
or altering the terms registry. USGS products were tested before registration, not compiled.

DEDUCED. Reproduce locally with a fresh excluded S on the same disk and the D and exports above. Keep
all proof and temporary output below S. The scratch paths used here were .scratch-city2/proof-fells
and .scratch-city2/proof-square. Only this session's writer and tests are described. A concurrent CITY-2
session added a separate verifier and appended to the first checkpoint. I did not run that verifier.

```bash
S="$PWD/.scratch-city2"
export TMPDIR="$S"
city2_python() { nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -I -B "$@"; }
for w in fells square; do
    city2_python tools/city_mosaic.py --data-root "$D" --window "$w" --proof-root "$S/proof-$w" -j1
done
city2_python compiler/tests/city2_reference.py "$D" "$S/proof-square"
city2_python compiler/tests/test_city2_windows.py "$D" "$S/proof-fells" "$S/proof-square"
city2_python -c 'import sys,unittest;sys.path.insert(0,".");unittest.main(module=None)' compiler.tests.test_city2 compiler.tests.test_city1 compiler.tests.test_data2_plan
```

## Full-size estimates and outstanding gates

ESTIMATE. Incremental eight tiles plus extra square work took about 63 s. At about 8 s per tile,
277 tiles take roughly 37 minutes before larger OSM geometry, raster assembly, shore fitting, checksums
and contention. Allow 50-100 minutes, 4-7 GB peak RSS, 12-18 GB peak disk including caches. The square
compression rates extrapolate to about 2.2 GB of final rasters, with 6.93 GB uncompressed. Full-city
memory and time are unmeasured. No concurrency assumed.

LOCAL-MEASURED. Before edge snapping, 23 of 1,400 default-plan boxes and seven of 824 DATA-3 density-plan
boxes end at or west of 359994 m and at or south of 4339994 m. These miss all five DEM footprints.
DEDUCED. The southwest rectangular extension outside the city is not in the acquisition. Other all-void
boxes may occur over water. terrain.build_field refuses all-missing data. The coordinator needs a reviewed
empty-chunk or coverage policy and registered product hashes for dtm, lidar_surface and shore_obs before
city-build. The current CLI also plans with default density even if plan was inspected with --density.
chunk_shore_obs rereads the parent OSM per chunk and chunk_safe_flags still names held Fells OSM for
US markings. These downstream issues and reader/readiness gates remain separate. No invented elevations,
source substitutions, vegetation, additional property inputs or edits to the chunk engine.

LOCAL-MEASURED. Final independent square reference pass, 103.29 s and 1,413,244 KiB peak Python RSS.
Two direct derive.crop_dem core windows matched all 4,000,000 DEM pixels. Re-binning the nine freshly
decoded clouds directly into the full 2 km frame with derive.surface_raster matched all 16,000,000
surface pixels, including NaN words. PIER-1 on 14,616,206 eligible returns reproduced every square
pier record and band observation again. This comparison shares the original data and PDAL decoder.

DEDUCED. Dispatch clarification for the coordinator. The parallel first-dispatch CITY-2-verification.md
used an earlier path guard and lacked PDAL authorization. This second dispatch explicitly authorized PDAL
decoding and the excluded scratch location. I chose DATA/derived/city2 for the coordinator command to
follow the existing derived input convention. No production directory was created. Use the configuration
path and command in this note for this writer. The separate review's strict shore finding still stands.
