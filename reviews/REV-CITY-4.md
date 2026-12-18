# REV-CITY-4: independent review of CITY-4 (polygon clip, DATA-3 sizing, coverage classes, precut shore, outside ownership, no-veg opt-in)

TASK: REV-CITY-4 | role REVIEWER (read-only) | model Fable 5.2 (implementer family: Codex / Sonnet) | 2026-12-17, about 7:30 PM EST
Reviewed at HEAD c66c929. File:line references are HEAD lines unless marked "working tree".
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. `<data>` = the data root.

## Verdict: CHANGES-REQUIRED (one small, blocking change; the design is sound)

| Part | Verdict |
|---|---|
| Coverage partition, classes, pins (compiler/web/city/coverage.py) | ACCEPT-WITH-RESIDUALS |
| chunks.py precut shore and outside-core ownership | ACCEPT-WITH-RESIDUALS |
| Registration, F4 producer check, sign-off gate (tools/city_register.py) | ACCEPT-WITH-RESIDUALS |
| No-veg opt-in as committed in c66c929 | CHANGES-REQUIRED (N1: the adapter half is not in the commit) |

The only blocker is N1. Commit c66c929 does not contain the adapter change that the no-veg opt-in needs.
It exists only as an uncommitted edit in the shared working tree. A clean checkout of c66c929 cannot build
a single city chunk. Everything else I checked holds, with the residuals listed below.

## Evidence I produced (LOCAL-MEASURED, read-only, nice 19, one core, `python -I -B`)

| Check | Result |
|---|---|
| `manifest.digest(plan.json["code"])` of `<data>/derived/city2/plan.json` | 32ac779f...1cfb6a, equal to PRODUCER_CODE (tools/city_register.py:37) |
| receipt.plan against sha256 of plan.json | equal (8af74791...) |
| region.json of city2 | name baltimore_city, profile generic, EPSG 6347, params.instances false, input kinds dem / lidar_surface / osm / shore_obs, osm sha256 equal to OSM_SHA |
| sha256 of the staged merged OSM and of the DATA-2 density file | equal to OSM_SHA and DENSITY_SHA (coverage.py:25, 27) |
| Relation 133345 through the same bounded decode as `_boundary` | found once, 12,877 bytes, 74 outer ways and 1 label node, one closed ring, valid, 238.0283 km2 in EPSG 6347, coordinate digest 99c95b95... (as in CITY-4-verification.md) |
| `coverage.planning_inputs` on the real config and region | 824 rows, grid digest 2f1d1bfc... (as recorded), 131 unsnapped boxes disjoint from the polygon, largest modelled RSS of the rest 4.3893 GiB against a 4.3945 GiB budget |
| In-city area of the two no_terrain boxes (TERRAIN_BOXES extents) | c+56-56: 1,020,336 m2 of 1,690,000. c+56-48: 1,020,607 m2 of 1,690,000. Neither is covered by the polygon |
| `git show c66c929:compiler/adapters/beamng/release.py` | 0 occurrences of `city_m3v_absence`; `git diff HEAD` on that file shows 42 added lines that implement it |
| `<data>/derived/city3`, reviews/CITY-4-terms.json | neither exists (no registration, no sign-off yet) |

## Answers to the questions

1. **F1 to F10 of REV-CITY-2.**
   - F1 closed (DEDUCED from code, counts not re-measured): polygon clip (coverage.py:92-94, 239-241), water_only
     (253-265), no_terrain (166-215, 269-276), preflight list `active_without_dem` (278-280) refused by name at
     build (397-399).
   - F2 closed: density path and hash pinned before and after the read (81-85), grid regenerated on reopen (337),
     `n_box` compared (359-360), budget enforced (67-71, 351). LOCAL-MEASURED above.
   - F3 closed: both path readers get the pre-cut document (compiler/web/chunks.py:265-276, 350).
   - F4 closed: tools/city_register.py:111-117. See answer 6.
   - F5 closed by the owner decision and the clip.
   - F6 partly closed: three harbour neighbours probed by the implementer, names of omitted boxes in the sealed
     index (compiler/web/manifest.py:77-80). No reader shows them. Residual N8.
   - F7 closed as far as a file check can close it. See answer 5 and N3.
   - F8 closed: tools/city_register.py:258-262 (label, review digest, basis).
   - F9 closed: coverage.py:305-306.
   - F10 open by design: tools/city_smoke.py exists, but it has only run on an unreviewed scratch fixture. It
     will fail on c66c929 (N1).
2. **Can a class hide a buildable or failing chunk?** I found no way (DEDUCED).
   - outside_city is re-derived on every reopen for every row (coverage.py:358).
   - water_only needs the polygon and the water union to cover the whole snapped box, no coastline, no pier
     polygon, no shore cell and no highway / building / pier element by conservative bounds (253-258).
   - void needs zero DEM, zero lidar, no water polygon and the same absence tests (266-268).
   - no_terrain is limited to two names at two exact extents (19-22, 173, 347) and is measured with the real
     chunk readers. A surviving or restored cell keeps the job (273-277).
   - No class is assigned after a worker error. A failed job leaves the run incomplete and stitch refuses.
   - Partition: unique names over all five lists (335-336), name / core / n_box equality with the regenerated
     grid (359-360). Only `active` reaches the job table (400-405), run.json, `stitch_names` (383) and the
     stitch (compiler/web/__main__.py:187-193; compiler/web/stream.py:356-360).
   - Limit: the water_only, void and no_terrain proofs are computed once at registration and afterwards trusted
     through the hash chain registry in HEAD -> region.json -> coverage.json. They are not recomputed on
     reopen (N5).
3. **chunks.py.**
   - Legacy callers pass no document, so `cut` is None and both functions take the old parent path with the
     old call order (chunks.py:266, 299-302, 350). Byte-identical by construction (DEDUCED). The Fells byte
     comparison is the implementer's; I did not rerun it.
   - `owner_of` (187-199): active cores are resolved first, so nothing is owned twice. -1 is returned only
     inside an explicit outside core. Every use compares the result with `k >= 0` (498-501, 534, 583, 1307),
     so -1 never indexes a list. An unknown, void, water_only or no_terrain core still raises.
   - A halo building whose representative point lies in an outside core is built by nobody. It is at least one
     halo width outside the city line. Documented in CITY-4-design.md:44-48, 60-68 and
     CITY-4-verification.md:30-33. Acceptable under the "city polygon only" decision. The number of such
     buildings is not recorded anywhere in the output (N9).
4. **No-veg opt-in.** The declaration is one shared constant (compiler/city_release.py:4-11). It is added only
   by registration (tools/city_register.py:263-264), is inside region.json and so inside the region pin and the
   release config, and is re-checked on every reopen (coverage.py:288-293, 322). The adapter guard (working
   tree compiler/adapters/beamng/release.py:70-90) requires a verified release, region baltimore_city, profile
   generic, `instances` false, the exact declaration, exactly the four inputs and exactly the base product set.
   A veg_obs input, a partial group, a changed reason, another region or a release with no manifest are
   refused or take the old path. That is correct, but it is not committed (N1).
5. **Sign-off gate.** Registration cannot proceed without reviews/CITY-4-terms.json (tools/city_register.py:
   200-214, 221, 288). The tool cannot tell who wrote the file. Any process with write access, including the
   implementer or the coordinator, can create it (N3).
6. **F4 against a tampered plan.** Sound (DEDUCED plus the digest check above). The recorded code map must
   hash to a constant in the source (112). Every other plan field is rebuilt live and the file must be
   byte-equal (115-117). The receipt must name that plan and is itself rebuilt byte for byte (150-154). A
   plan with a changed code map fails at 112; a changed non-code field fails at 116.
7. **Real data.** See the evidence table. All pinned constants match the files on disk.

## Findings

### N1 (HIGH, LOCAL-MEASURED). The adapter half of the no-veg opt-in is not in commit c66c929
- compiler/adapters/beamng/release.py at c66c929 has no `city_m3v_absence` handling; line 75 there still
  requires materials.json, instances.arrow and assets.glb. The guard exists only as an uncommitted edit.
- Failure scenario 1 (DEDUCED): the coordinator follows CITY-4-verification.md:37-38 and uses a clean checkout
  of the reviewed commit. Every chunk compiles, then the adapter step stops with "missing released product
  materials.json". After two attempts each, all 688 jobs are failed.
- Failure scenario 2 (DEDUCED): tools/city_smoke.py:97 builds its scratch repo from `git archive HEAD` with no
  overlay, so the documented smoke command fails the same way even from the present dirty tree.
- Failure scenario 3 (DEDUCED): `test_city_release[declared]` (compiler/tests/test_city3.py:595-638) fails on a
  clean checkout. The 251 / 83 / 38 and 147 pass counts were taken on the dirty tree.
- Needed: commit that file as part of CITY-4 (the diff contains only the city guard, 42 added and 6 removed
  lines), then rerun test_city3 and the release suites from a clean checkout of the new commit. I reviewed
  the uncommitted text (answer 4) and found no defect in it.

### N2 (MEDIUM, DEDUCED). A registered city build accepts uncommitted code through the dirty overlay
- coverage.py:411 passes `overlay=chunks.dirty_overlay()`. chunks.py:378-382 collects every tracked file under
  compiler/adapters/, compiler/web/ and compiler/instr/ that differs from HEAD and copies it over the archive.
  The HEAD check at coverage.py:311-314 covers only the terms registry.
- Failure scenario: exactly today's tree. city-build would run all jobs with the unreviewed, uncommitted
  release.py, while the smoke tool on the same tree runs HEAD code and fails. The run is then "pinned" to a
  commit that cannot reproduce it. The overlay hashes are in the job plan, so it is recorded, not refused.
- Needed: on the registered path, refuse a non-empty overlay (or require the coordinator's clean checkout and
  assert `git status` is clean for those prefixes before launch).

### N3 (MEDIUM, DEDUCED). The sign-off is a file check; self-signing is technically possible
- tools/city_register.py:200-214 checks four string fields and the digest. It does not require the file to be
  committed, does not compare `reader` with anything, and accepts any valid calendar date, past or future.
  CITY-4-verification.md:67 says so openly.
- The signed digest covers the terms evidence only (155). The coverage partition is computed after the
  signature (233-235) and is never shown before the view becomes immutable.
- Failure scenario: an agent writes the file with a person's name and runs step 2. The run registry then
  cites a review nobody made (AGENTS.md rule 2). Nothing in the tool can detect it.
- Needed (procedure, not code): the owner writes and commits the file personally; the coordinator records in
  the hand-back who did. Optionally require the sign-off to be present in HEAD, as the registry already is.

### N4 (LOW to MEDIUM, LOCAL-MEASURED). The in-city area of the two no_terrain boxes is 1.02 km2 each, not 0.67 km2
- The owner question recorded for this decision says "each about 0.67 km2 inside the city line". My
  intersection of the TERRAIN_BOXES extents with the pinned polygon gives 1,020,336 m2 and 1,020,607 m2
  inside; about 0.67 km2 of each box is outside. CITY-4-verification.md:204-209 has the same numbers the
  right way round, so the two figures were swapped in the question.
- Impact: the decision probably stands, because the implementer measured the whole in-city part of both boxes
  as OSM water with no highway, pier, building or coastline (verification 207-211; not re-measured by me).
  The owner should still be given the corrected figure.

### N5 (LOW, DEDUCED). Proof contents are pinned, not re-checked, on reopen
- coverage.py:340-350 checks no_terrain names, extents, city intersection, `usable_cells == 0` and the key set.
  It does not require `proof["osm"]["building"]` to be empty. 357 checks only that water_proof has the right
  names. void rows have no proof. All of it rests on the coverage.json hash in region.json.
- Failure scenario: only through a deliberately rewritten view plus a re-registered registry in HEAD, which is
  equivalent to changing the tool. If a no_terrain core ever did hold a building, the neighbour job would
  raise "a point is in no core" late in the run instead of at reopen.
- Suggested: assert on reopen that every water_proof row has inside_city true, uncovered 0 and zero evidence
  counts, and that no_terrain building lists are empty.

### N6 (LOW, DEDUCED). Registration publishes an immutable view even when `active_without_dem` is not empty
- tools/city_register.py:235-237, 292, 300. The list is only reported. The view then exists, cannot be
  replaced (223-224) and can never build (coverage.py:397-399).
- Suggested: refuse before the rename, or document that the coordinator must remove the view by hand.

### N7 (LOW, HYPOTHESIS). The polygon digest depends on the projection library's floating-point output
- coverage.py:60-61, 88, 356. Another PROJ build can change the last bits, and reopen then refuses with
  "city configuration or chunk grid changed". Fails closed. It matters only if the plan is ever reopened on a
  second machine (the deferred sharding work).

### N8 (LOW, DEDUCED). Omitted boxes are named in the index but invisible to a viewer
- compiler/web/manifest.py:77-80 writes `water_only` and `no_terrain`. No web reader file references either
  key. void and outside_city names are not in the index at all. REV-CITY-2 F6 asked for an owner-visible
  note; that part is still open. No stitched harbour view has been looked at.

### N9 (LOW, DEDUCED). Buildings dropped at the city edge are not counted in any output
- chunks.py:498-505. A building with an outside owner is skipped silently. Recording the count per chunk in
  the store meta would make the loss measurable (the density grid suggests 212 in one halo overlap).

## Residuals accepted
- water_only does not compute a usable-cell count; zero is DEDUCED from full water cover plus no shore cells.
  DEM and lidar counts are in the proof (coverage.py:262-264).
- The `_usable` preflight (141-163) uses parent-level geometry, not the chunk readers. A box that passes it
  can still fail in its job; that is a late, fail-closed stop, not a hidden hole.
- The default config has 4 workers at up to 4.39 GiB modelled each. The documented procedure uses 1 worker.
- R1 to R5 of REV-CITY-2 are unchanged.

## Not verified
- No pytest, cargo, compile, registration, stitch or browser run. Test counts are the implementer's and the
  coordinator's, taken on the dirty tree.
- Not re-measured: the snapped boxes, the full 824-row partition (131 / 0 / 3 / 2 / 688), the empty
  `active_without_dem`, the water and usable-cell figures for any box, the Fells byte comparisons, the
  one-chunk smoke, the 22-file adapter comparison.
- Not hashed: the two large rasters. Not read: any credential, the denylist, anything under `<data>/private`.
- Not checked: whether the web reader tolerates the two new manifest keys (reader tests are reported green),
  and the internals of `shore_surface.corrected_dtm`, `osm_piers` and `sea_polygon_ways`.
