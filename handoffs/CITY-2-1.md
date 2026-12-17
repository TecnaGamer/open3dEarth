# CITY-2 | checkpoint 1 | Codex implementer | 2026-12-17

LOCAL-MEASURED. Read the requested directives, designs, handoffs, region, producers and crop/reader contracts.
Stage 1 in CITY-2-design.md preceded the implementation. All 282 XMLs checked. Max jointly valid DEM overlap
difference 0.128 mm, 27 validity disagreements. Fells PDAL decoder smoke check vs held surface, zero differing
pixel words. 429 GiB free on /home, nice 19, affinity 15, one worker. Outputs in excluded .scratch-city2 only.

LOCAL-MEASURED. First test run failed on absent tools.city_mosaic. First four tests now pass. Implemented writer,
config target, initial resume checks. PDAL failed without HOME, setting HOME to the private work directory fixed
it. Standalone proof in progress. No full city run, remote actions, registry edits or commits.

DEDUCED. DEM NAD83 realization and GEOID18 remain declared as for PLACE-3. Full output requires terms records
and handling entirely void chunks. Open question for coordinator is disposition of those chunks.
Next, finish the two measured proof windows, check region and real crops against Fells, strengthen invalid fixture,
restart and floor tests, rerun regressions, public text and self-review. From repo root set D=$HOME/open3dearth-data
and S=$PWD/.scratch-city2. Run one window W=fells then W=square with
`nice -n 19 taskset -c 15 "$D/envs/py/bin/python" -I -B tools/city_mosaic.py --data-root "$D" --window "$W" --proof-root "$S/$W" -j1`.
Use new proof roots for changed plans.

## Additional checkpoint from the concurrent Codex session • ~25 calls

LOCAL-MEASURED. My earlier checkpoint, tests and stage-1 design at these shared names were replaced
during concurrent CITY-2 work. Their writer was retained as the only producer. I removed only my own
superseded drafts. At the checkpoint I had checked 282 XMLs, all LAS headers and every DEM seam,
written the design before coding, observed the initial missing-module failure and begun small-window
verification. LAZ headers all agree on 6347 + 5703 Geoid18, 3,491,000,020 points in total.
Failed attempts in my session include read-only mkdir under DATA, and laspy unable to decompress
one point with zero backends in envs/py. I have no exception to invoke PDAL or write proof data
elsewhere. DEDUCED use tools/city2_verify.py to inspect the other session's bundles read-only with
envs/py. Open issues include output-root and decoder approval, terms review and all-void chunks.
Continue both proof windows as in CITY-2-verification.md before any full-size approval.

## Continuation • verification complete

LOCAL-MEASURED. See CITY-2-verification.md for the serial checks, proofs, measurements and gates.
Standalone Fells exact. Surrounding square matches raster and OSM expectations. Strict shore crop fails
on 277 deck cells and 5 additional quay cells. A control remeasurement using the square's retained returns
and OSM but restricted to Fells geometry matches all held cells. Five independent fixture tests passed.
DEDUCED. Keep the strict failure visible. Resume only after coordinator disposition of the data-root,
decoder and shore scope. No city mosaic started.
