# CITY-2 • read-only stage 2 verification • Codex implementer • 2026-12-17

LOCAL-MEASURED. During this session a second CITY-2 dispatch replaced my design note, tests and
checkpoint at their shared filenames and implemented the same task in tools/city_mosaic.py. I retained
that sole writer, discarded only my superseded drafts, and contributed tools/city2_verify.py and
compiler/tests/test_city2_verify.py. The other dispatch changed the city config and produced proof
bundles under ignored repository scratch. I inspected these files read-only. No installation, download,
PDAL execution, full-area generation or commit in this session. The checker uses only envs/py.

## Evidence and limitations

LOCAL-MEASURED. Writer SHA256 a46092aa9322004de35903730ddc55fbb7d51531c525611b804d75478c248cd1
appears in both plans. Proof region SHA256s are
781907f21a51da8e3be490beb4f70c8ebb4ba782669a785cccc8cc6e3fbbc069 (Fells) and
33ecfdb8b8356f4068f58247bd9420641495b850b9a7be4943a5eb6b1b4b25cb (2 km square).
Five new tests pass, including deliberately invalid DEM zone, missing LAZ, absent vertical CRS,
overlap mismatch, and an altered shared corner. My initial pre-implementation test failed on
missing module. CITY-2-design.md documents the production mechanism. My earlier candidate second
window across four DEMs was superseded by the enclosing square, which also tests the held crop.

LOCAL-MEASURED. All 277 lidar WKT headers, in addition to all 282 XMLs, were inspected.
One common WKT states 6347 + 5703 and Geoid18, format 6 at 0.01 m, zero offsets.
All 5 DEM XMLs state NAD83 UTM 18N and NAVD88 metres. None says 2011 or a geoid.
DEDUCED. The 26918 → 6347 realization and GEOID18 are explicit survey assumptions for DEM,
supported by shared project identity. They cannot be confirmed from the DEM XML alone.

LOCAL-MEASURED. I checked the plans, product and sidecar hashes, declarations, raw inventories,
native DEM windows and OSM precrops. A separate south-up reassembly from the cached point reductions
matches every pixel of both surfaces, including source-boundary maxima. Every class-1 literal point
sampled from the raw LAZ chunk starts is bounded above by the corresponding cached value. These
are 149 out of 203 literal points in Fells and 1,219 out of 1,801 on the square. This is a sparse
raw-data check, not a second full decoder. Both Fells windows match all 375,000 DEM and 1,500,000
surface pixel words in PLACE-3. The OSM reader matches all 1,181 buildings, 395 highways, 1 water
feature and the contributing sea polygon and way before chunk edge building removal.

LOCAL-MEASURED. The square [361500,4348500,363500,4350500] m spans 2 DEM and 9 LAZ tiles.
4,000,000 DEM samples and 16,000,000 surface samples checked, 9,413,045 finite surface pixels.
The entire square agrees with PIER-1 on the selected returns. The other dispatch's separate
reference.json also matches all 205 pier records (22 accepted), 22,297 band rows and grid.
Standalone Fells matches 6 accepted piers, 4,222 deck rows, and 2,012 quay rows exactly.

**LOCAL-MEASURED. The strict square → Fells shore crop fails.** Same accepted keys and deck
locations, but 277 changed rows (273 on way/485984118, one on way/485984675, three on way/80317907).
Largest height change 465 mm. Of the 273 on the first pier, 219 are flag-2 fills as its deck median
moves from 2,200 to 2,210 mm. All 2,012 original quay cells match, five more lie on the last three
rows. Holding the square's retained returns and OSM source fixed, selecting the Fells box and rerunning
PIER-1 reproduces every held pier and quay cell. The verifier deliberately exits 1 on the pure crop.
DEDUCED. Pier fitting and band selection depend on the extent before measurement. Keep whole-pier
decisions for the city unless the coordinator requires exact local remeasurement. The existing
chunk_shore_obs just reindexes. No tolerance, Fells-only patch or compiler change was applied.

## Reproduction and gates

LOCAL-MEASURED. On the original proof roots run from the repository, one command at a time.

```sh
D="$HOME/open3dearth-data"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF
df -h /home
uptime
nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -IB tools/city2_verify.py "$D" fells --proof-root .scratch-city2/proof-fells -j1
nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -IB tools/city2_verify.py "$D" square --proof-root .scratch-city2/proof-square -j1
```

LOCAL-MEASURED. The other dispatch reports generation in CITY-2-2.md at 31.42 and 94.57 s,
3,386,308 and 3,386,724 KiB peak Python RSS. These measurements are theirs. Serial read-only
cross-check timings here are separate, noisy under contention. Fells took 34.341 s at 3,406,612 KiB peak RSS.
The square including diagnostic
remeasurement took 77.519 s at 3,434,128 KiB peak RSS. Both checks pinned to CPU 15, nice 19.
ESTIMATE. 277 tiles at the marginal proof rate (63.15 s per 8 extra tiles) give about 36 min
before city OSM and compression overhead. Allow 45–100 min, 12–18 GB peak disk and 3–6 GB RAM.
Full-size RSS is unproven. Maintain 100 decimal GB free on /home and the 8 GB RSS limit.

DEDUCED. Hold full production. The sandbox refused mkdir under DATA and envs/py has no LAZ
backend. The other dispatch's writer invokes the existing envs/pdal executable, outside this
dispatch's authorized environment, and currently targets derived/city2, outside DATA/city2.
Obtain explicit decoder approval and correct or separately authorize the output target before
launch. The final line in the following block is the exact command for approval. Its preceding guard checks the originally authorized output target.
It fails closed with the current configuration. Do not run until coordinator approval.

```sh
D="$HOME/open3dearth-data"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF
df -h /home
uptime
nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -IB -c 'import json,sys; sys.exit(json.load(open("compiler/web/city/baltimore.json"))["region_json"]!="city2/region.json")' &&
nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -IB tools/city_mosaic.py --data-root "$D" --window city -j1
```

DEDUCED. Registry evidence for the three USGS parent products and treatment of all-void chunks
remain separate city-build gates. plan uses the frame alone. No completed full region exists.
