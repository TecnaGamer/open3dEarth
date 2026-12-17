# CITY-3 design before implementation | designer + implementer | 2026-12-17

## A. One registration boundary

LOCAL-MEASURED (source). CITY-2 design, stage2 and verification, tools/city_mosaic.py
(frame, identity, inventory, declare, verify, build), compiler/terms.py and registry.json,
real/sources.py, crs_evidence, pipeline_real.declared_inputs, attribution._upstream,
web/chunks.py and derived_products.json give the following contract.

| receipt product | file | source | single covering record |
|---|---|---|---|
| dtm | dtm.tif | us.usgs.3dep.dem1m | us.usgs.3dep@3 |
| lidar_surface | lidar_surface.tif | us.usgs.3dep.lpc_surface | us.usgs.3dep@3 |
| shore_obs | shore_obs.json | us.usgs.3dep.shore_obs | us.usgs.3dep-shore@1 |
| osm | osm.json | org.osm.overpass | org.osm@1 by prefix, no product |

DEDUCED. Add exactly three (source_id, sha256, label, product, basis) entries in a
**run-only** registry copy. PLACE-3 used two of those sources and canopy, PIER-1 added
shore separately. No raw tile, XML, canopy, kerb or OSM product entry. A second record
covering the same source breaks terms_for_source. Editing shared records invalidates
old release attribution even with a snapshot (attribution._Pinned checks record content).
scratch_repo reads git archive HEAD before applying overlays, prohibits terms overlays
and adds crop products only if the parent digest is listed. Hence generate a registry
and matching snapshot for the coordinator's dedicated pinned run commit. No changes to
the main registry here. Require committed bytes at city-build, including the matching
registration digest. Hold the checkout immutable through resume.

DEDUCED. Recheck the complete city receipt against region marker, fixed paths,
production frame, producer plan, DATA-4 pinned manifests and inputs, source declarations,
four hashes, sidecars, OSM original metadata, shore binding and counts and actual DEM
block statistics. Refuse both proof windows, including known proof product substitutions.
Consume only completed, immutable input trees. The hashes ensure consistency, not
authenticity against a replacement of the entire trusted checkout and evidence.
No path from untrusted input chooses a file to open before layout validation.

PUBLISHED (as recorded, no network). research/places/data4/NOTES.md §6 cites the
DEM and held LPC XML use/access constraints and ATTR-3's reading of
https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits .
The existing USGS records cite the held LPC metadata. They describe acknowledgement
as appreciated, modification disclosure, no misrepresentation or implied endorsement,
and a disclaimer. org.osm@1 records ODbL-1.0 and contributor credit
(https://www.openstreetmap.org/copyright). The accepted window_crop decision in
compiler/terms/derived_products.json is dated 2026-12-15 and covers unchanged crops
and reindexed cells of listed parents. It cannot qualify a new parent.

DEDUCED. Human facts required are applicability of the existing licence_id,
licence_url, attribution_required, attribution, constraints/disclaimer in note and
caveat, evidence ref/label and the product basis (including OSM selector treatment).
No catalogue permissions, new licence, owner acceptance, dates or public-domain proof
will be generated. Show distinct XML accconst/useconst statements grouped by source,
bind review to their exact inventory and receipt, require explicit matching review
digest before output. The reviewer must confirm compatibility including modification
descriptions and OSM credit. Conflicting facts stop registration. Derivative labels
are DEDUCED. No legal conclusion for unread XMLs or publication authority.

LOCAL-MEASURED (source). DATA-4 fetch_files/fetch_s3 write manifests, not the raw
sidecars required recursively by attribution. DATA-2 merge_osm_tiles and proof-square
lack attribution._urls fields. DEDUCED. Prepare a private derived/city3 view with
identical bytes, preserved input pins and separate provenance (USGS tile URLs from
DATA-4 coverage, OSM source URLs from DATA-2 tile manifest). Use Linux copy-on-write
clones for raw leaves because attribution resolves symlinks. Keep originals immutable.
DiskBudget admits writes. Stage privately and publish a complete directory atomically.
Refuse stale/conflicting output, partial publication, unsupported filesystems, missing
evidence and competing writers. Coordinator runs this later, under isolated Python.
Tests use only synthetic scratch or proof-square. No production run in this task.

## B. One sparse plan

DEDUCED. Omit only a proven empty **snapped work box**, including halo. Check exact
CITY-2 DEM nodata, lidar NaNs, shore cells and compiler OSM geometry (including
water, intersecting coastline, piers). A single observation keeps the job. Neither
receipt kilometre blocks, an empty core alone, nor a terrain exception qualifies.
Mixed or water-masked boxes can still fail the compiler, which must remain visible.
No sea fill. Refuse a wholly empty city. No empty stores, which would need the
scheduler to substitute a job and manufacture matching attribution and daylight.

LOCAL-MEASURED (source). plan_cores partitions half-open 128 m grid cores.
snap_edges grows boxes, owner_of refuses unowned building representatives.
chunks._build_run hashes region and explicit chunks, controls reservation and atomic
JobTable transitions, lazy crop checking and recovery. stream._stitch accepts a sparse
grid [0,0], enforces chunk_names, opens every required store and compares jobs, ranks
and hashes. stream._store_hashes binds plan and stores into manifest.seal. Empty
cells have no node (R2-CITY_PREREQ_NOTE §2.3). reader.js walks roots/children and
fetches indexed keys only. An unknown key remains outside the index. No implicit
empty response to a missing object. Tile and chunk grids differ, a neighbour can
contribute geometry in a tile meeting an omitted box. Never blacklist tile keys.

DEDUCED. Prepare the snapped partition once, pin its active and explicitly absent
rows to the registration. Include the sparse plan in the region hashed by jobs
and hence the format 2 manifest store_plan_sha256. Pass only active jobs, snap off.
Stitch independently passes the required names from the registered plan to prevent
a truncated run and ledger from agreeing with each other. Keep frame-only plan an
estimate. city-build and city-stitch CLI wiring for prepared runs stays outside
city/__init__.py because the active CITY-2 plan pins its exact bytes. No protected
file changes. Keep disk guard, lock, signals, code pinning and scheduling in chunks.
Use default density as the existing city-build command does. See REV-CITY-1,
city/README.md and R2-CITY_PREREQ_NOTE §§3,4,7 for restart and manifest invariants.

DEDUCED acceptance. Fail first on missing implementation. Exercise proof and wrong
receipts, changed constituents, missing review, exact terms resolution and upstream
provenance, atomic interruption, stale evidence, both sides of raster boundaries,
OSM and shore exceptions, mixed boxes, unknown and missing stores, stale restart and
manifest identity. Check public text. No concurrent run, process signalling, external
access or change to the reader, chunk engine, terms policy or data in this dispatch.
