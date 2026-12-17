# TASK CITY-4 | designer + implementer | 2026-12-17

LOCAL-MEASURED. HEAD 3e35fd8. Read REV-CITY-2, CITY-2/3 handoffs, DATA-2/4 notes,
city planner, producer, registration, CLI, coverage, engine, shore reader and tests.
The staged merged OSM SHA256 is 3193673e5b9f1388cfd2616502b23b82b265a5e5b44c2740eacbd89648eeeac8.
Relation 133345 is Baltimore, boundary administrative, level 6, 74 outer ways and a label.
DATA-4 used this same ODbL source. Density at derived/data2_2026-12-15/density_osm.json
has SHA256 2ce76b5a65a5b06319a51f29e30ed0b5cd9ae142d866e12e01f264a1eae254ac.

## Invariants and order

DEDUCED. First F4. Registration verifies the canonical code map in the recorded plan
against the measured production code-map digest, then verifies all non-code fields and
the receipt as before. This replaces comparison to live consumer code. Neither echoing
arbitrary plan hashes nor rebuilding the mosaic is acceptable. Keep producer unmodified.
Fail first on consumer drift, reject tampered history even with an updated receipt.
Only after this passes, F3. The single source for shore pier presence and building
selection is the same unfiltered whole-element precut when supplied. Reuse the temporary
file for the path-based readers before building removal, clean on failure. Legacy calls
without a cut keep their parent semantics. Both lazy passes must produce the same crop
bytes, including accepted pier decisions and reindexed cells. Prove with a missing parent,
dual-tag pier, and Fells comparisons. Raster sidecars still record the current code hash.

DEDUCED. Registration owns the review boundary. Require a separate regular file under
reviews with affirmative decision, reader, date and exact review SHA256 in addition
to the echo. Pin a copy, check for changes before rename. Label inferred raw leaf facts
DEDUCED with that digest. No approval by the implementer. Preserve Linux private staging,
disk guard, atomic rename, receipt and registry checks. Concurrent changes or restarts
must fail closed. No new review authority, power-loss guarantee or platform fallback.

DEDUCED. Coverage owns one partition of the entire DATA-3 grid. Pin path and digest
before DensityGrid reads it, regenerate plan_cores on reopen, check unrounded project RSS
against scheduler budget and owner ceiling. Bind boundary identity to the exact merged
OSM and relation, reject incomplete or invalid rings. Project to EPSG 6347. Compare the
final snapped work box including halo by disjointness, retain touches and crossings.
No centre test, rectangular approximation or geometry trimming. Put outside_city, void
and active rows in coverage.json under the existing registry/region pin. Apply CITY-3
empty-window tests only inside. Report active all-nodata conflicts, never synthesize
terrain or convert failures into void. Check harbour sea votes, ground and real counts.
Plan, build, job table, run, stitch and manifest must all agree on required active rows.
Refuse ops also on registered path. Test stale files, missing/duplicate/reused names,
wrong review, budget overflow, empty or changed grids and required stores.

DEDUCED. A boundary halo can contain a building whose representative lies in an excluded
core. Conversion and facade ownership call owner_of which currently raises. Requested
scope clarification before changing that engine rule. Preferred solution is to pass
the pinned outside cores for ownership only, with no jobs or output for those owners.
Missing active owners must still fail.

DEDUCED. Measure one small real interior chunk with window reads only and scratch
outputs. There is no production sign-off or registered view here. Use a clearly
unapproved local fixture with real crop bytes and real upstream metadata for technical
validation if necessary. No production registration or simulation of human approval.
Compare release, adapter, conversion, attribution and store against the intended path.
Run serial focused regressions and public text check. Sandbox refused .git/info/exclude,
so a self-ignoring .scratch-city4/.gitignore protects scratch. No data-root writes.

## Owner extension before implementation

DEDUCED. Coordinator approved the ownership-only extension after F4. Only registered
coverage supplies outside_city. owner_of first resolves half-open active cores, then
maps unresolved representatives inside explicit outside cores to -1. Conversion
geometry, building records, facade ownership and nearby material triangles compare
only to a nonnegative active index. Void and unknown cores never qualify. A hard
error remains for any other point. No extra job, route, input, store, tile, facade
or stitch name. The region pin covers the outside list in the job digest. Legacy
calls have an empty outside list. Require a red missing-owner test, synthetic
halo-only release and stale active checks, then repeat Fells byte comparison.

LOCAL-MEASURED. The first real technical fixture compiled. Adapter refused missing
materials.json. pipeline_real emits the materials, assets and instances group only
when instances are enabled. The instance scene wrapper requires veg_obs, absent
by CITY-2 design. DEDUCED. A separately authorized opt-in for the product group
would reuse the existing builders, deriving zero instance rows from existing features,
with its dependency digest in release identity and no change to the scene wrapper.
Do not fabricate a vegetation source or patch a finished release.

## Terrain preflight

LOCAL-MEASURED. On disk, c+48-48 meets the boundary, contains OSM water,
and has zero valid DEM samples. DEDUCED. scene_osm.build_ground calls
the base terrain builder before any pier correction. terrain._pull_push
will reject every completely absent DEM. Surface the same hard failure at
the registered build entry point using the pinned active_without_dem names,
before spending time on the rest of the city. Keep these rows in active,
visible in plan and required at stitch. Do not reject mixed windows by
inference. Test a plan with a single affected row and no scheduler calls.

## Coordinator decisions after the harbour and adapter probes

DEDUCED. These supersede the two launch blockers above. Root causes are
a terrain prerequisite applied to open water and a release consumer assuming
an optional group always exists. Neither authorizes ignoring worker failures.

DEDUCED. Partition once at registration, before jobs. Keep disjoint boxes
outside_city. Admit water_only only on polygon containment of the entire
snapped box, exact OSM water coverage and zero building, highway, pier,
coastline or shore evidence. Use the compiler water reader and coastline
votes with clipped polygons. Include raw DEM and finite lidar counts in
the named proof even when either count is positive. Conservative bounds
can veto omission of unsupported tagged OSM evidence. Keep strict void
for total absence. Every other row stays active. Test both raw and masked
DEM validity with the compiler shore rules and reject a named failure
before scheduling. No inferred infill. No owners, stores or jobs for water.
Reopen all four lists under the coverage and registry pin. Pass just the
water names from that plan through format-2 stitch before sealing the
reader index. Require all active stores as before. Test holes, boundary
crossings, mixed evidence, stale or missing data and non-water DEM failure.

DEDUCED. Registration alone adds city_m3v_absence to the registered region
params. It names veg_obs, reason and exact omitted group. Existing region,
scene and release manifest identity bind it. One declaration shared with
the adapter. Permit only baltimore_city generic with instances false and
the four known inputs. Reject contradictory observations, partial groups,
a changed reason, unverified products and feature asset references. Derive
material assignments from released features via the compiler material
rules in memory with empty instance and asset collections. No release
mutation or invented observation. Other regions retain their release
requirements and unchanged writer. Require red tests, release and Fells
regressions and a new real crop through store readback. No signed view
in scratch. Refuse stale registrations and preserve private staging and
atomic publication across interruption or concurrent attempts.

## Reproducible one-chunk diagnostic

DEDUCED. The coordinator needs to smoke one active row without issuing
the full set of jobs. Keep the registered plan and every owner intact.
Use a separate fresh work directory under derived, only the selected
row's precut and crop, and the existing compiler, facade adapter,
conversion, attribution and store APIs. Require registered building
checks, a usable selected row, matching pin, and store readback. Never
write a partial job table or run.json. A failure leaves only disposable
diagnostic files. The full scheduler still refuses any active DEM conflict.

## Owner decision on the two boundary boxes, 2026-12-17

DEDUCED. Supersedes the two remaining post-mask holds only. Keep the
water_only proof unchanged. Its whole-box containment and absence of
infrastructure do not hold for both straddlers. The new no_terrain
class explicitly records lost coverage, including omitted highways and
a pier. No features are requested from those cores, no synthetic ground
and no fallback from a worker error.

DEDUCED. Registration owns the five-way partition. Allow only the two
reviewed names c+56-56 and c+56-48 at their measured snapped extents
with positive city intersection. Require the real whole-element precut,
chunk crop, terrain reader, reindexed shore observations, clipped OSM,
coastline votes, accepted piers and final correction to show zero usable
samples. Preserve raw and corrected counts and OSM evidence by name.
If a cell survives or is restored, retain the job. Missing evidence or
reader errors fail closed. Any other unusable active box still blocks
build by name. No exception for route, adapter, store or scheduler errors.

DEDUCED. Pin rows and proofs in versioned coverage under the existing
region and registry hashes. Reopen all five classes. Only active rows
reach scheduling, stores and stitch. Keep outside ownership separate.
Carry sorted absence names through format 2 before the manifest seal.
Reject duplicate, overlapping, stale or unproven rows. Require negative
fixtures, a real 824-row partition, serial regressions and text checks.
Keep the existing private staging, atomic rename and restart rules.
