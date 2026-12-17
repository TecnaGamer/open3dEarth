# REV-CITY-2: independent review of CITY-2 (city mosaic) and CITY-3 (registration and void/active coverage)

TASK: REV-CITY-2 | role REVIEWER (read-only) | model Fable 5.2 (implementer family: Codex / Sonnet) | 2026-12-17, about 5:00 PM EST
Reviewed at HEAD 3e35fd8. All file:line references are HEAD lines. The reviewed files have no uncommitted changes.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. `<data>` = the data root.

## Verdict: CHANGES-REQUIRED (before city-build; the finished mosaic does not need a rerun)

| Part | Verdict |
|---|---|
| CITY-2 mosaic mechanism and the real `<data>/derived/city2` outputs | ACCEPT-WITH-RESIDUALS |
| CITY-3 registration boundary (tools/city_register.py) | ACCEPT-WITH-RESIDUALS |
| CITY-3 coverage rule and launch readiness of the real city build | CHANGES-REQUIRED |

The coverage rule is safe (it fails closed, it never hides a hole), but it is not viable on the real data:
at least 113 of the 1,400 planned jobs are certain to fail, so the build can never reach run.json or a
stitch (F1). The plan is also fixed to the default density, which the project's own memory model puts over
budget on 34 chunks (F2). Both need a decision and a small change in coverage.py before a two-day run starts.

## Evidence I produced (LOCAL-MEASURED, read-only, nice 19, one core, `python -I -B`)

| Check | Result |
|---|---|
| receipt.json against region.json, plan.json and the four sidecars | region sha256 773da4a5... equals receipt.region; plan sha256 8af74791... equals receipt.plan; all four sidecar hashes equal receipt.sidecars; the four product hashes in region.inputs equal receipt.products; sidecar `bytes` equal the file sizes on disk |
| Counts | sources 5 DEM / 277 lidar; 282 source_declarations; derived_from 5 (dtm), 277 (lidar_surface), 277 (shore_obs); 277 cache units with 277 stamps |
| Raster headers | dtm.tif EPSG:26918, 16500 x 21000, float32, nodata -999999, 1 m, bounds = frame; lidar_surface.tif EPSG:6347, 33000 x 42000, float32, no nodata (NaN), 0.5 m, bounds = frame; both tiled 256, DEFLATE |
| Frame against city | frame [352000, 4339000, 368500, 4360000] m contains the DATA-4 city bounds [352404, 4339808, 368236, 4359451] (PUBLISHED in research/places/data4/COVERAGE.md) |
| Small windows (three, under 2.5 M pixels each) | Fells box: 375,000 of 375,000 DEM pixels valid, 1,106,742 of 1,500,000 surface pixels finite. Chunk c-60-80 box and a box in the south-east gap: 0 valid in both rasters |
| Producer identity today | `city_mosaic.identity()` recomputed from this checkout equals plan.json byte for byte, so `city_register.inspect` can still pass its plan check now |
| Default plan against the receipt | 1,400 chunks, all 512 m cores. 131 work boxes (grown 16 m for snapping) lie wholly inside the receipt's 45 all-void 1 km DEM blocks. 103 of them have OSM buildings in the core (10,524 buildings), 113 in the box (DATA-2 density_osm.json) |
| Default plan against real density | RSS model with the OSM density grid: 34 chunks over the 4.39 GiB budget, 10 over 6 GB, worst 7.66 GB. The registered-plan estimate (rho 0.8 everywhere) reports 0 over and 3.89 GB |
| Lidar footprint | 269 of 1,400 work boxes meet none of the 277 lidar cells; their cores hold 22,356 OSM buildings |
| Filesystem | /home is btrfs (FICLONE supported), 437,730,808 KiB available (about 448 decimal GB), 89 % used |
| Terms registry | each of the three USGS sources has exactly one covering record (us.usgs.3dep@3 twice, us.usgs.3dep-shore@1); both records have `note`, `evidence`, `attribution`, `licence_id` |

Not run: pytest, cargo, the registration tool (it decodes the whole DEM and hashes about 19 GB), the coverage
partition (it parses the 420 MB OSM twice), any compile, any browser. I did not rehash the two large rasters.

## Answers to the four questions

1. **Mosaic invariants (DEDUCED from code, plus the checks above).** Hold. DEM: grid and CRS checked per tile
   (tools/city_mosaic.py:153-160), core-then-halo precedence is order-independent (175-196), all overlaps lie
   inside one 1 km block so the pairwise check (185-188) sees every one, nodata is preserved and never filled.
   Lidar: the 2001 x 2001 reduction with one extra north row and east column (340-346, 409-417) and the
   touching-tile test (439-442) give each boundary return to exactly one pixel. CRS: the DEM keeps its
   EPSG:26918 label and is declared as 6347 through the existing realization exception, with no shift; that
   identification is DEDUCED, not measured (residual R1). Resume: plan binding (513-522), hash-stamped cache
   units (394-406), staged writes (199-215), region written last (573-574), completed set re-verified
   (547-555). Provenance: region, sidecars and plan are bound by the receipt and all agree on disk.
2. **Registration boundary.** Sound. A proof receipt cannot pass: the path, the frame, the byte-equal
   production plan and the re-derived declarations all bind to the city window (tools/city_register.py:
   102-109, 129-137, 142-146); the hash list (25-34) is an extra. No licence fact is invented: licence id and
   attribution wording are copied from the existing records, URLs from the DATA-4 catalogue, no dates.
   The run-only registry is consistent with `scratch_repo` (HEAD archive, compiler/web/chunks.py:384-403) and
   with the HEAD check in coverage.py:88-91. Residuals F7 to F10. **Coverage rule.** Safe: a chunk is void
   only if its whole snapped box has no DEM, no surface sample, no shore cell and no OSM geometry
   (coverage.py:48-67); a missing active chunk stops the stitch three ways (run.json is only written when all
   jobs are done, chunks.py:1682-1690; row equality with the pin, coverage.py:141-142; names and job table,
   compiler/web/stream.py:356-357, 260-268). The grid check (coverage.py:113-119) ties active + void to
   plan_cores by name and core. No building can be owned by a void core, so `owner_of` cannot trip on one.
3. **Failure cases.** Partial writes and restarts are handled in both tools; a killed registration leaves only
   a private `.city3-*` directory that is never reused. FICLONE works on this filesystem. The 100 GB floor is
   enforced through DiskBudget in both tools; the default-plan disk peak is 86.6 GB (ESTIMATE, model) against
   about 348 GB of room above the floor. Stale plan and stale review both refuse.
4. **What the real build would hit.** F1 to F6 below.

## Findings

### F1 (HIGH). At least 113 active chunks cannot compile, so the city build can never complete
- LOCAL-MEASURED: 131 default-plan boxes are wholly DEM-void (lower bound, from the receipt's 1 km blocks);
  113 of them contain OSM buildings, and more contain roads only. Checked on the rasters for c-60-80
  (box [352261, 4339263, 353039, 4340041] m): 0 valid DEM pixels, 0 surface samples, 15 buildings in the core.
  The void zone is the south strip of the frame (roughly 352-363 km E, 4339-4342 km N) plus the south-east
  water; the DEM tiles themselves are nodata there, so this is far more than the "23 boxes" in
  handoffs/CITY-2-stage2.md:108.
- DEDUCED: coverage.py:62-67 keeps every such box active because OSM geometry meets it. The compile then
  stops with "DTM has no valid cells" (compiler/real/terrain.py:138-139). After two attempts the job is failed,
  the other jobs run on, and the run ends "incomplete" (chunks.py:1682-1683) with no run.json.
- Failure scenario: the coordinator launches city-build; about 48 wall hours later (ESTIMATE, model) roughly
  1,270 stores exist, at least 113 jobs are failed for good, and city-stitch refuses. The rule forbids
  dropping a job after an error, so there is no way forward inside the current design.
- Needed: one more explicit, reviewed class in the coverage plan, decided by the owner, for example
  "no elevation: OSM present, DEM wholly void" listed by name in coverage.json and pinned like the void list,
  or a plan clipped to the city polygon (see F5), or DEM for the rest of the frame. Still no sea or land fill.
  The same class is needed for boxes with stray lidar returns over DEM-void water (count not measured).

### F2 (MEDIUM). The registered plan is fixed to the default density; the DATA-3 memory-safe sizing is not used
- coverage.py:113 and tools/city_register.py:207 call `plan_cores(cfg, region)` with no density, and
  compiler/web/__main__.py:150-151 refuses `--density` with `--region`.
- LOCAL-MEASURED with the project's own model: 34 chunks over budget, worst 7.66 GB, against a scheduler that
  reserves 4,500 MiB per job and runs 4 workers. The DATA-3 plan (824 chunks, 0 over, 58.8 core hours,
  research/places/data2/NOTES.md:54) is replaced by 1,400 chunks and 164.6 core hours (ESTIMATE).
- Failure scenario: four dense rowhouse chunks run together at 6 to 7.6 GB each on the shared PC; jobs are
  released for low memory again and again or the machine swaps; the estimate shown by `plan --region` says
  3.89 GB and hides it.
- Needed: bind the density file (path and sha256) into the registered plan, or accept the default plan in
  writing with a lower worker count for the 34 named chunks.

### F3 (MEDIUM). Every chunk parses the whole 420 MB city OSM file, twice
- chunks.py:342-343 calls `osm_piers` on the parent OSM path (chunk_osm runs after it), and
  compiler/real/shore_surface.py:47 loads the entire document. With `lazy`, chunk_region runs once in the
  serial pre-pass (chunks.py:1500) and again inside each job (1555), in scheduler threads.
- Failure scenario (ESTIMATE, not timed): about 2,800 full parses, hours of single-thread work before the
  first job starts, and up to four concurrent multi-GB transients inside the scheduler process that the
  memory model does not count. Already named as a downstream issue in CITY-2-stage2.md:114; still open.
- Needed: give chunk_shore_obs the pre-cut chunk document. Mind F4 when doing it.

### F4 (MEDIUM). Registration only works while nine source files are byte-identical to the production run
- tools/city_mosaic.py:504-510 puts the hashes of chunks.py, city/__init__.py, diskbudget.py and six
  compiler/real modules into the plan; tools/city_register.py:107-109 rebuilds that plan from the working
  tree and requires byte equality.
- Failure scenario: someone fixes F3 in chunks.py first; `inspect` then answers "wrong or stale production
  plan" and the only ways out are reverting the fix or rerunning the 80-minute mosaic.
- Needed: prepare the registered view first, from a checkout where these files are unchanged (true today),
  then change the chunk engine. Better: compare against the code hashes recorded in plan.json for the
  producer, and stop requiring the consumer modules to be frozen.

### F5 (MEDIUM, owner decision). The frame is a rectangle; the inputs cover only the city polygon
- LOCAL-MEASURED: 269 of 1,400 boxes meet no lidar cell; 22,356 OSM buildings sit in their cores. Where the
  DEM is valid there they compile with default heights; where it is void they are F1.
- Failure scenario: the published map shows a ring of county suburbs with uniform 9 m boxes next to measured
  city blocks, with no marker that one side is measured and the other is not.
- Needed: decide "city polygon only" or "whole frame". A polygon clip in the coverage plan would also remove
  most of F1 and part of F2. Not decided in DECISIONS.md as far as I could find (insufficient evidence).

### F6 (MEDIUM, DEDUCED, count not measured). Open water is decided per chunk box
- compiler/real/sources_no.py:340-351 returns no sea when no coastline segment lies inside the box. A
  mid-harbour box with valid hydro-flattened DEM and no coastline is therefore built as land at water level;
  a mid-harbour box with void DEM is a void chunk. Its neighbours stop at their core edge.
- Failure scenario: the outer harbour shows sea near the quays, then a strip of bare ground, then nothing.
  Not silent in coverage.json, but nothing in the site tells a viewer why. Needs a look at the first harbour
  chunks before the long run, and an owner-visible note on void water.

### F7 (LOW to MEDIUM). The review-digest gate proves which evidence was shown, not that anyone read it
- tools/city_register.py:277-281 prints the digest; 192-195 accept it back. An automated caller can pipe
  step 1 into step 2. The registry then states "PUBLISHED ... see CITY-3 review.json" (167-168) and
  "DEDUCED from the reviewed DATA-4 XML constraints" (173-174) with no reviewer or date recorded.
- Failure scenario: the coordinator agent runs both commands back to back; the run registry claims a terms
  review that no person made (AGENTS.md rule 2).
- Needed: a signed-off note in reviews/ naming the digest and the reader, written before step 2.

### F8 (LOW). Raw-tile sidecars carry a licence id and attribution with no label or basis
- tools/city_register.py:229-231. The values are copied from the record, which is right, but the sidecar does
  not say DEDUCED or name the review digest. Add both. The URL note is honest as written.

### F9 (LOW). The ops-input refusal is not repeated on the registered path
- compiler/web/city/__init__.py:335-336 against coverage.py:148-167. Safe today because registration pins the
  inputs to exactly the four CITY-2 files (tools/city_register.py:112-113, 135-137). Repeat the check anyway.

### F10 (LOW). No real compile has run against the registered view
- compiler/tests/test_city3.py:247 replaces build_run and 344 replaces git. The `city3` region key, the
  282-leaf upstream walk in attribution and the view paths meet compile-region for the first time on the
  first production chunk. Run one Fells-area chunk from the registered view as a smoke test first.

### F11 (LOW). Mosaic receipt omits two measured quantities
- tools/city_mosaic.py:163-166 tolerates validity disagreements in overlaps and 190-195 fills from halos,
  but the receipt records neither count. Not a correctness defect; they are evidence worth keeping.

## Residuals accepted as documented
- R1. The 26918 to 6347 identification for the DEM is DEDUCED (same project, Fells median difference of
  -1 mm in height); no horizontal check exists. Stated in CITY-2-design.md:43-46.
- R2. The strict square-to-Fells shore crop differs on three piers that cross the cut (277 deck rows). The
  cause is shown in CITY-2-verification.md:42-50; one fit per region is the right rule.
- R3. Sea level 70 mm is the Fells tide proxy applied to the whole city (CITY-2-design.md:14-15).
- R4. No power-loss test; the staged view's inner directories are not fsynced before the rename (HYPOTHESIS:
  harmless short of power loss in the same second).
- R5. The scratch registry with all crop products is deleted at the end of the build (chunks.py:1675), so
  the exact registry the chunk releases pinned exists only in the stores' attribution records.
