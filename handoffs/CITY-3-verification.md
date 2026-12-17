# CITY-3 | coordinator hand-back | 2026-12-17

DEDUCED. The two mechanisms are available for review. The production inputs remain
unexamined. No approval of actual XML terms, publication or full-city launch is implied.
Keep the original CITY-2 producer, region, plan, inputs, raw manifests and checkout stable.
Use the separate CITY-3 view. See CITY-3-design.md for ownership and alternatives.

## Coordinator sequence after CITY-2 has finished

DEDUCED. Use a clean dedicated local run checkout containing CITY-3, the CITY-2
producer versions and the original terms registry. The production identity includes
the exact environment, PDAL executable hash and producer module digests. The script
only hashes that executable. It uses no decoder or network. Run after checking load
and free space. Keep TMPDIR on a suitable local volume outside the producer directory.
The following commands describe the later coordinator procedure only.

```bash
D="$HOME/open3dearth-data"
P="$D/envs/py/bin/python"
R="$D/derived/city2/receipt.json"
V="$D/derived/city3"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF
nice -n 19 taskset -c 15 "$P" -I -B tools/city_register.py "$R"
```

DEDUCED. Review the displayed source catalogue, OSM endpoints and every group of
access and use constraints. The review SHA256 covers these, the base registry and
the exact checked receipt (which pins the manifests through plan.json). If the
evidence supports every field below, supply the displayed digest as REVIEWED. Do
not use the digest as automatic consent. Missing or contrary facts require review
of the affected record before proceeding. No runtime flag can admit proof products.

| Fields requiring judgement | Evidence to compare |
|---|---|
| USGS licence_id, licence_url, attribution_required, attribution, note, caveat, evidence.ref and evidence.label | PUBLISHED as recorded in research/places/data4/NOTES.md §6 and compiler/terms/registry.json us.usgs.3dep@3 and us.usgs.3dep-shore@1. See the per-tile XML accconst and useconst for all contributors and [USGS credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) cited there. The general policy was not re-read in this dispatch. |
| Applicability to the three products, product.label and product.basis, raw sidecar licence_id and attribution, sufficiency of each modification note | DEDUCED from the matching survey, transformations in tools/city_mosaic.py and actual reviewed constraints. Check modification disclosure, absence of endorsement and disclaimer conditions. Confirm shore uses OSM as a selector and retains OSM obligations. No new public-domain determination. |
| OSM licence_id, attribution, share_alike and decision_status | PUBLISHED as recorded by org.osm@1 citing [OSM copyright](https://www.openstreetmap.org/copyright) and the owner decision in that record. Keep credit and ODbL conditions. Distribution packaging remains held. |
| Eligibility for inherited crop terms | PUBLISHED owner decision in compiler/terms/derived_products.json, accepted.window_crop dated 2026-12-15. DEDUCED applicability only after parent registration and unchanged window/reindex checks. |

DEDUCED. All IDs, file labels, hashes, counts, catalogue URLs, modification inputs and
grid coordinates are mechanical. Keep status, source coverage, versions, decisions and
permissions unchanged. The tool adds no rights. Preserve review.json with the run.
No inferred acquisition timestamps or assertions about how individual tiles travelled.

```bash
nice -n 19 taskset -c 15 "$P" -I -B tools/city_register.py "$R" --reviewed "$REVIEWED"
```

DEDUCED. This repeats inspection, snaps the normal default-density plan, then writes
a new private sibling directory via Linux FICLONE and atomic rename. It requires
the DATA-4 coverage_buf0 catalogue and the DATA-2 osm_tiles manifest. Failure before
rename leaves no completed view. An abrupt exit can leave private .city3-* staging
files which are never reused. A completed view refuses replacement. No simultaneous
writers. A changed review or source needs a fresh view and work tree. Reflinks share
extents initially. Disk guard checks metadata headroom and preserves the 100 decimal
GB floor subject to independent writers. No fallback that copies the entire raw corpus.

DEDUCED. Have the coordinator put V/registry.json and V/snapshots/<registry SHA256>.json
at the matching compiler/terms paths **only in the isolated run commit**. Keep all
older snapshots. Verify the reported registry SHA256. The main tree must retain its
original registry. A working-tree overlay alone fails. Use that pinned checkout for
plan, build, restart and stitch. Preserve the default DATA location because the
chunk compile subprocess uses the compiler default. Use the CLI for CITY-3. The
legacy Python city.city_build function remains pinned by CITY-2 and does not apply
the sparse plan. Frame-only plan still provides the original estimate.

```bash
nice -n 19 taskset -c 15 "$P" -B -m compiler.web plan --data-root "$D" --region "$V/region.json" --table
```

DEDUCED. Only after the coordinator's other launch gates pass, use city-build
with the same --region and --data-root, plus --work under DATA outside both views.
Reuse identical arguments on restart. Use city-stitch with that same region, data
root and work. No change to site publication, reader readiness or launch authority.

## Coverage, stale runs and residuals

DEDUCED. coverage.json is the explicit list of active and void snapped boxes. The
three new registry products pin the prepared region, which pins coverage.json and
the provenance files. The CLI verifies the partition against plan_cores, carries the
region pin on active rows into jobs and run.json and disables re-snapping. The stitch
checks the same rows and passes the expected names into the locked stream. Jobs
and stores are still checked independently. The sealed index binds the choice by
store_plan_sha256 and exposes sparse nodes only. It does not expose private input
paths or a public map of skipped chunk IDs. Missing referenced objects are errors.

DEDUCED. OSM content means the generic compiler's building, highway, water,
coastline and pier geometry intersecting the work box. Unsupported tags alone do
not generate scene geometry. Any shore cell or finite surface sample keeps a job.
A DEM-empty box with other content, including water geometry, remains active and
may still fail terrain compilation. The same applies to water exclusion removing
all valid cells. Never infer coverage from kilometre statistics, delete a job after
an error, or manufacture elevations. Investigate mixed cases before a long run.
The reviewed run and checkout must stay private and immutable. No fault injection
against hostile file swaps, power loss, or full-city timing and memory measurements.
ESTIMATE production preparation can exceed 3 GB due to CITY-1 whole-OSM decoding.

## Local validation

LOCAL-MEASURED. Initial new-suite collection failed on the missing coverage import.
Two subsequent negative tests failed before the changed-sidecar and reused-run
checks were implemented. The CLI rejected proof-square under isolated Python
(exit 2). The synthetic positive path uses the real CITY-2 declaration writer and
small real GeoTIFFs with a reduced frame and mock inventory. It checks FICLONE,
interruption before exposure, wrong review, every receipt field, all four declared
inputs, recursive attribution, real window crops and scratch registry expansion.
Git archive input was a synthetic tar and the CLI scheduling call a capture.
The format-2 test runs the actual stitch and scan on three synthetic stores with
the fourth intentionally absent, verifies the sealed store plan, sparse tile and
child references, then removes a required store and verifies refusal. No browser
execution or live compile. No protected files or production data changed.

LOCAL-MEASURED. Final serial command from the repo under one worker thread for
OpenBLAS, OMP and GDAL, with PROJ_NETWORK=OFF and PYTHONDONTWRITEBYTECODE=1.

```bash
export TMPDIR="$PWD/.scratch-city2/tmp"
nice -n 19 taskset -c 15 "$P" -m pytest -p no:cacheprovider -q compiler/tests/test_city3.py compiler/tests/test_city1.py compiler/tests/test_city2.py compiler/tests/test_city2_verify.py
```

LOCAL-MEASURED. 69 passed in 38.86 s. Four laspy layout deprecation warnings and
one existing intentional float overflow warning in the store round trip. Wrapper
RUSAGE_CHILDREN peak 156,588 KiB (maximum, not sum across processes). Public text
check on all seven changed/new files and git diff --check clean.
