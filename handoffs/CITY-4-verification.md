# TASK CITY-4 | technical hand-back | 2026-12-17

## Decisions and evidence

LOCAL-MEASURED. Read-only metadata identifies the CITY-2 plan as
8af747912fe73667428991bac406c6f7a005a09bea229cb2b9f6f4c85036ce2f.
The canonical code map matched HEAD before F3. F4 now pins that historical
map and compares all other fields, including library and decoder versions.
The original producer remains unchanged. No CITY-2 rebuild or rehash of
its large rasters here. Production inspection still verifies the inputs.

LOCAL-MEASURED. The ODbL source used by DATA-4 is
downloads/city-stage1/osm/city_osm.json, SHA256
3193673e5b9f1388cfd2616502b23b82b265a5e5b44c2740eacbd89648eeeac8.
Baltimore relation 133345, administrative level 6, has 74 outer members
forming one closed ring. EPSG 6347 area 238.02835 km². Polygon SHA256
99c95b95c80ed60de74c0ef5622025631ad3aab00c631a7ff59d533120311b5b
is manifest.digest of the projected coordinate pairs in line-merge order.
The bounded decoder relies on the pinned compact DATA-3 serialization.
Changing source, layout, CRS or projected geometry requires review.
Density at derived/data2_2026-12-15/density_osm.json has SHA256
2ce76b5a65a5b06319a51f29e30ed0b5cd9ae142d866e12e01f264a1eae254ac.
Both relative paths, hashes, polygon digest and all five row lists and both proof maps
are covered by the coverage digest, registered region and job plan.

LOCAL-MEASURED. Regenerated all 824 DATA-3 rows, snapped with
chunks.snap_edges on the staged OSM, then tested the final work rectangles
for disjointness. 131 entirely outside. Touches and straddlers proceed to coverage classification.
The rule does not trim individual features inside those boxes.
DEDUCED. Adjacent halos need outside ownership. The density grid counts
212 buildings in the nominal c+56-24 halo overlap with dropped c+64-24.
Only active names enter jobs, stores and stitch. Outside owners emit nothing.
Void or missing active owners are still invalid for building representatives.

## Coordinator procedure

DEDUCED. Keep the original data immutable. Run from a clean, dedicated
checkout containing the reviewed changes. Commands below are for the coordinator,
outside the sandbox. No launch or publication approval is implied. Start with
the original terms registry. Ensure a private ignored scratch directory,
one worker thread and at least 100 decimal GB free plus headroom.

```bash
D="$HOME/open3dearth-data"
P="$D/envs/py/bin/python"
R="$D/derived/city2/receipt.json"
V="$D/derived/city3"
W="$D/derived/city4-work-v3"
SITE="$D/derived/city4-site-v3"
set -e -o pipefail
export TMPDIR="$PWD/.scratch-city4/tmp" PROJ_NETWORK=OFF
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 GDAL_NUM_THREADS=1
grep -Fxq '/.scratch-city4/' .git/info/exclude || printf '\n/.scratch-city4/\n' >> .git/info/exclude
mkdir -p "$TMPDIR"
df -h /home
uptime
city4_python() { nice -n 19 taskset -c 14 "$P" -IB "$@"; }
city4_python tools/city_register.py "$R"
```

DEDUCED. A human reviewer must assess the displayed evidence against the
terms fields listed in CITY-3-verification.md, including the XML constraints
and OSM credit. Only on acceptance should that reader create the regular
file reviews/CITY-4-terms.json with four JSON string fields. Use reader
for their identity, date for the ISO calendar date YYYY-MM-DD, decision
equal to ACCEPT, and review_sha256 equal to the exact displayed digest.
The tool records the note. It cannot authenticate who wrote it.
Never generate it from command output. No real sign-off supplied here.

```bash
read -r -p 'Enter the reviewed SHA256 ' REVIEWED
city4_python tools/city_register.py "$R" --reviewed "$REVIEWED"
sha256sum "$V/registry.json" "$V/review.json" "$V/signoff.json" "$V/region.json" "$V/coverage.json"
```

DEDUCED. After comparing hashes, the coordinator must include the generated
registry and its snapshot only in the isolated run commit, retaining all
older snapshots. No commit or shared registry change in this dispatch.
Use the pinned commit for plan, build and resume. The production CLI takes
worker count from the config. Use the single-worker config below. The
4 GB cap on this dispatch is below the full plan's peak, so defer the
actual run to the coordinator with adequate memory. No build while any
launch blocker remains. A resume uses exactly the same arguments.

```bash
cmp "$V/registry.json" compiler/terms/registry.json
git show HEAD:compiler/terms/registry.json | cmp - "$V/registry.json"
H=$(sha256sum "$V/registry.json" | cut -d' ' -f1)
cmp "$V/snapshots/$H.json" "compiler/terms/snapshots/$H.json"
CFG="$TMPDIR/city4-serial.json"
city4_python -c 'import json,sys; c=json.load(open("compiler/web/city/baltimore.json")); json.dump(dict(c,workers=1,threads_per_job=1),open(sys.argv[1],"w"))' "$CFG"
city4_web() { city4_python -c 'import sys; sys.path.insert(0,"."); from compiler.web.__main__ import main; sys.exit(main(sys.argv[1:]))' "$@"; }
args=(--config "$CFG" --data-root "$D" --region "$V/region.json")
city4_web plan "${args[@]}" --table > "$TMPDIR/city4-plan.json"
city4_python - "$TMPDIR/city4-plan.json" <<'PYPLAN'
import json, sys
from pathlib import Path
p = json.loads(Path(sys.argv[1]).read_bytes())
keys = ("outside_city", "void", "water_only", "no_terrain", "table")
rows = [r["name"] for k in keys for r in p[k]]
counts = [len(p[k]) for k in keys]
print(dict(zip(keys, counts)), p["active_without_dem"])
assert counts == [131, 0, 3, 2, 688] and len(set(rows)) == len(rows) == 824
assert not p["active_without_dem"]
assert sorted(r["name"] for r in p["no_terrain"]) == ["c+56-48", "c+56-56"]
for name in ("c+56-48", "c+56-56"):
    proof = p["no_terrain_proof"][name]
    assert proof["usable_cells"] == 0
    print(name, proof["dem_cells"], proof["usable_cells"], proof["osm"])
PYPLAN
```

DEDUCED. The reviewed registration command runs snap_edges once, then
partitions those exact boxes. Plan reopens the pinned result. The check
above is for this measured dataset only. Stop and investigate any change.
A diagnostic can run independently for one usable active row. Use a fresh
directory directly under derived. It
checks the run registry, all parent hashes, the selected row and owners,
the crop and the store. It writes neither jobs.json nor run.json.

```bash
city4_python tools/city_smoke.py "${args[@]}" --chunk c+26+2 --work "$D/derived/city4-smoke-v3"
```

DEDUCED. Hold the full build until active_without_dem is empty, the human
review and pinned registration are complete, and the other launch gates
are satisfied. The earlier four-class view cannot resume. Use fresh
version-3 work under the data root. On a disk-floor stop restore free
space and repeat the interrupted command with unchanged inputs. The city
engine sets its own two-thread child environment while the config limits scheduler
concurrency to one job. CPU affinity is inherited. Only after the complete
build succeeds may the coordinator stitch.

```bash
city4_web city-build "${args[@]}" --work "$W" --python "$P"
city4_web city-stitch "${args[@]}" --work "$W" --out "$SITE" \
    --three "$D/cache/three-0.147.0" --denylist "$D/private/denylist.json"
city4_python - "$SITE/tiles/baltimore" "$TMPDIR/city4-plan.json" <<'PYINDEX'
import json, sys
from pathlib import Path
area = Path(sys.argv[1])
plan = json.loads(Path(sys.argv[2]).read_bytes())
latest = json.loads((area / "latest.json").read_bytes())
index = json.loads((area / latest["build"] / "index.json").read_bytes())
for key in ("water_only", "no_terrain"):
    assert index["manifest"][key] == sorted(c["name"] for c in plan[key])
    print(key, index["manifest"][key])
PYINDEX
```

## Registered plan and harbour

LOCAL-MEASURED. Full real partition of 824 snapped work boxes, using
the merged stage-1 OSM, CITY-2 products and saved snapped rows checked
against the regenerated DATA-3 names, cores and density counts. Both
approved boxes were freshly cropped and read in full. Parent raster
reads used windows. Peak 3,598,476 KiB. The counts are 131 outside_city,
0 void, 3 water_only, 2 no_terrain and 688 active. No active_without_dem
entries. Of the 688 active, 101 straddle
the city boundary. ESTIMATE costs from
city.estimate and unrounded city.est_rss_gb. Per-size times round independently.
The model counts 128 m density cells in core plus configured halo. Actual snapped
rectangles and actual process peaks can differ from that model.

| Core m | Active | Max GiB | Core hours |
|---:|---:|---:|---:|
| 1024 | 116 | 4.3453 | 6.9 |
| 768 | 132 | 4.3893 | 11.9 |
| 512 | 120 | 4.2341 | 8.8 |
| 384 | 208 | 4.0765 | 15.1 |
| 256 | 112 | 4.0093 | 9.7 |
| All | 688 | 4.3893 | 52.3 |

DEDUCED. Zero over 4500 MiB (4.39453125 GiB), also below the 4.5 GiB owner ceiling.
Reopen checks the full grid, names, core coordinates, outside class, source hashes,
margin and n_box. The unaltered registration and scheduler pins cover the exact
snapped boxes. The hold and restart rules in compiler/web/city/README.md apply.

LOCAL-MEASURED. Separate real per-chunk checks used the whole-element
precut, sources_no coastline votes, OSM water union, shore reindex and
corrected_dtm. The table describes terrain inputs. Only c+26+2 ran
through the complete adapter. Areas are m² rounded to the nearest integer.

| Box | Coast ways | Sea | Total water | Valid DEM before / after | Buildings / highways |
|---|---:|---:|---:|---:|---:|
| c+48-48 | 0 | 0 | 1690000 | 0 / 0 | 0 / 0 |
| c+40-40 | 0 | 0 | 1690000 | 17042 / 0 | 0 / 0 |
| c+48-56 | 0 | 0 | 1690000 | 6773 / 0 | 0 / 0 |
| c+56-48 | 0 | 0 | 1690000 | 4184 / 0 | 0 / 0 |
| c+56-56 | 2 | 1687345 | 1687345 | 356 / 0 | 0 / 7 |
| c+40-48 | 1 | 1541083 | 1541083 | 325016 / 147794 | 60 / 16 |
| c+48-40 | 2 | 1577694 | 1577694 | 223710 / 111831 | 2 / 10 |
| c+40-32 | 2 | 1635448 | 1635448 | 190075 / 53637 | 1 / 5 |

LOCAL-MEASURED. The first three are wholly inside. OSM water relation
6403751 covers each entire box with zero uncovered area, even without
coastline votes. No building, highway, pier or shore evidence. Finite
lidar counts in table order are 0, 817 and 15,566. Thus all three
qualify for water_only. The coverage writer records each snapped row
and its measured proof by name. The sealed format-2 reader index lists
those names under manifest.water_only. No geometry is emitted for them.
Void still requires no raw terrain, no lidar and no other evidence.

LOCAL-MEASURED. The next two straddle. c+56-48 has 10,214 lidar
samples and 669,393 m² outside the city. c+56-56 has no finite lidar,
669,664 m² outside, one pier, seven highways and a gap in the water.
LOCAL-MEASURED. Intersecting each final rectangle with the projected
city polygon gives 1,020,607 m² in c+56-48 and 1,020,336 m² in
c+56-56. The compiler water union leaves 0 m² uncovered in each
intersection. No compiler highway, pier, building or coastline touches
either in-city portion. The mixed evidence in c+56-56 is outside.

LOCAL-MEASURED. Fresh whole-element precuts, verified window crops,
actual OSM, DEM and reindexed shore readers plus shore correction
confirmed c+56-56 went from 356 finite DEM cells to zero and c+56-48
from 4,184 to zero. Neither has an accepted pier observation. The
former retains seven highway IDs, two coastline IDs and one pier ID
in the evidence. Both name water relation 6403751.

DEDUCED. Per the owner decision, only those two measured extents
qualify for no_terrain. Their highways and pier are omitted this pass.
No synthetic ground. The registered coverage@3 no_terrain_proof map
pins the box, city intersection, crop hashes, OSM IDs, votes, accepted
piers, correction statistics and counts. Only the names reach the sealed
reader manifest under no_terrain. Water-only stays a distinct class.
Every other active conflict still refuses by name. The final three
retain both sea and usable terrain. No evidence of a bare-ground strip
for these probes. No guarantee of route or complete geometry there.

## Technical smoke and tests

LOCAL-MEASURED. c+26+2, 256 m core, snapped EPSG 6347 work box
[363452, 4349560, 363972, 4350082], entirely inside the polygon.
There is no authorized signed CITY-3 view here. The scratch fixture used
the four real product paths through private links, staged source OSM,
the actual source declarations and 282 leaf sidecars built from existing
metadata. No raw leaf payload copies. The crop registry is a disposable
LOCAL-PROOF fixture listing only the three new window products, without
approval claims or a production region pin. The fixture used --data-root
explicitly and the real city3 region key with fixture data. No production
sign-off, HEAD registry, jobs or full registered build exercised.
The synthetic suite separately exercises registration and refusal paths.

LOCAL-MEASURED. CPU 14, nice 19, serial stages and one math thread.
Real DATA-3 snap peak 3,392,100 KiB. Ten shared OSM precuts peak
3,380,020 KiB. The initial release without the opt-in refused missing
materials.json. After the coordinator decision, registration adds the
exact observation, reason and omitted filenames to config.params via
the region parameters. Both region and release digests cover them.
No changes to the scene producer. The adapter checks release integrity
and derives the material table in memory from features.arrow. No
vegetation source, instances, assets or replacement files were invented.

LOCAL-MEASURED. First successful compile through store readback took
124.75 s with peak single process RSS 1,511,084 KiB, excluding the prior
9.95 s crop and shared OSM precut. The adapter produced 923 visual
feature primitives, zero instances, 683,079 visual triangles and 237,282
collision triangles. Route and reference checks passed. Attribution
traversed 282 distinct upstream hashes. The initial smoke used the
provisional owner set before discovery of the third water box.

LOCAL-MEASURED. Earlier repeat before the owner decision with 690 active and 131 outside owners.
The fixture region bound coverage-final.json by its digest. Reused the
shared precut, verified fresh raster crops, checked crop product hashes
against the fixture registry, then called tools.city_smoke.run_one.
Crop through readback took 129.37 s wall, 1,510,972 KiB maximum individual
process RSS including children, excluding the shared precut and citywide
planning. Crop 9.61 s, compile 27.5 s, adapter 73.5 s. The output retained
89,913 triangles, 43 buildings and two facade objects. All 18 sections
decoded, the meta name and whole-store hash matched. Release digest
14df5ceda23a71c5d1fb9b28afb30560c2daf714e18ae43361f13fa5798a16bc.
Store 4,536,430 bytes, SHA256
7254f2488a18fc127daffec0c1ec7044800a6808a367928bd521f3d5f93f3d1d.
No production registration, CLI launch or human approval is implied.

LOCAL-MEASURED. Independent of the crop comparison, built the synthetic
FELLS-1 OSM release twice with the same route, using HEAD release.py and
then the new release.py. All 22 files in the two build directories were
byte-identical. This also checks the legacy path without a manifest.

LOCAL-MEASURED. Both crop interfaces were compared with the pinned HEAD
implementation on the held CITY-2 square cropped to Fells after F3 and again
after the ownership change. DEM, surface, shore, OSM and both JSON product
sidecars match byte-for-byte. The raster sidecars differ solely by their
required code digest. New tests cover dual-tag pier input before building
removal, no parent OSM access, outside halo geometry and facade suppression,
absent owner errors, invalid boundaries, changed sources, refusal of ops and
unsigned, undated, stale or adverse sign-off. The pre-existing disk CLI
test used a nonexistent region and never reached its mocked disk refusal
through registered dispatch. It now passes a readable legacy region fixture.

LOCAL-MEASURED. Reconstructing plan.json using the historical code map
after the engine edits matches the original bytes. Only compiler.web.chunks
differed in the live map.

## Reproducibility and residuals

LOCAL-MEASURED. The final combined CITY-1/2/3, DATA-2, disk,
WEB-1/2 edge/3 jobs/3 zone/4/5 run passed 244 in 49.05 s.
Release integrity, M3-V, DEMO-2 and FELLS-1 passed 79 in 17.18 s
with the historical comparison skipped because HEAD already has
FELLS-1. The explicit 22-file comparison above used the changed reader.
The new water tests initially exposed six fixture errors passing None
for the config path. Using the actual config reached the named refusal.
The suite includes both the raw and post-shore loss cases, a gap,
a polygon hole, a restored measured cell, stale registration and release
pins, tagged line piers, missing products and contradictory observation
declarations. No production test has had its acceptance criteria relaxed.

LOCAL-MEASURED. The WEB-2 chunk suite passed 10 tests in 127.19 s.
WEB-3 passed 11 with the pre-existing facade parity expected failure
in 125.42 s. All 38 reader stream and chunk tests passed in 68.80 s,
with the test process group peaking at 820,330,496 sampled bytes.
The Node tests need address reservation headroom, so RSS monitoring
replaced the virtual address cap only for the reader run.

DEDUCED. Test commands below use the shell setup above and a writable isolated
source copy for the four site suites. The temporary output directory must be
outside that copy. Keep the real tests serial and monitor resident memory.
The human review and production registration remain outstanding. No review file, git commit, data-root write
or external action. Git metadata was read-only, so scratch is excluded with
a verified self-ignoring .scratch-city4/.gitignore.

```bash
city4_test() { city4_python -c 'import sys,pytest; sys.path.insert(0,"."); sys.exit(pytest.main(["-p","no:cacheprovider","-q",*sys.argv[1:]]))' "$@"; }
export O3E_TEST_TMP="$TMPDIR"
city4_test compiler/tests/test_{m0_fix,m3v,m3v2,demo2,fells1}.py
city4_test compiler/tests/test_{city1,city2,city2_verify,city3,data2_plan,diskbudget}.py
city4_test compiler/tests/test_{web1,web2_edge,web3_jobs,web3_zone,web4,web5}.py
export MALLOC_ARENA_MAX=1 MALLOC_MMAP_THRESHOLD_=131072
city4_test compiler/tests/test_web2_chunks.py
city4_test compiler/tests/test_web3_seed.py
unset MALLOC_ARENA_MAX MALLOC_MMAP_THRESHOLD_
export NODE_OPTIONS="--disable-wasm-trap-handler --max-old-space-size=1400"
city4_test compiler/tests/test_reader1_stream.py compiler/tests/test_reader2_chunks.py
unset NODE_OPTIONS
city4_test compiler/tests/test_{web_manifest,city_format2,stitch_publish,object_store}.py
```

LOCAL-MEASURED. All 83 format-2 site, manifest, publication and
object-store tests passed in 86.13 s from the scratch source copy,
including the output safety guards. Before the new owner decision, 465 passed,
one historical skip and one expected failure. Public text on the task
files and git diff --check on compiler and tools passed.

DEDUCED. Hold the full-city launch. No change to the whole-box test
is assumed from the interior-only measurements. A change in policy
would require fresh coverage, reviewed registration and a new plan pin.

LOCAL-MEASURED. Shared HEAD advanced externally from 3e35fd8 to
70641f8 during verification. The difference contains only two CITY-5
design documents. No compiler or tools differences between those commits.

## Verification after the no_terrain decision

LOCAL-MEASURED. Initial isolated regression run had seven failures for
the absent class and stitch argument. Existing propagation of an adapter
error passed. The synthetic crop fixture then needed the input SHA256
fields that production supplies. All eight focused cases passed. The
tests include retained land, a restored band cell, an unauthorized
zero-terrain name, an outside box, a shore reader error, an adapter
error and a format-2 writer with distinct omission lists. The writer
refuses active, duplicate and water-only names in no_terrain.

LOCAL-MEASURED. Repeated serial suites on the updated files. City,
DATA-2, disk and WEB-1/2 edge/3 jobs/3 zone/4/5 passed 251 in 45.38 s.
Manifest, format 2, publication and object store passed 83 in 70.35 s
in the isolated source tree. Reader stream and chunks passed 38 in
75.68 s, sampled peak 783,880,192 bytes. Total 372 passed this round.
The earlier release and large WEB-2/3 results above are separate.
The coordinator plan check passed on the measured five-way partition
rendered with the CLI table field. This is an offline check of the
inputs and predicate. The human-approved production CLI was not run.

LOCAL-MEASURED. Repeated the unsigned c+26+2 smoke with the new coverage
digest, all 688 active rows and 131 outside owners. Fresh crop through
store readback took 164.25 s including 9.44 s crop, 32.9 s compile and
100.4 s adapter. Maximum single-process RSS 1,511,184 KiB. Read back
18 sections, 43 buildings, two facade objects and 89,913 triangles.
The release and 4,536,430-byte store hashes match the earlier 690-owner
fixture above. This establishes parity for that one fixture only.

LOCAL-MEASURED. Checked overlap separately because neighbouring work
boxes include halos. Of the seven clipped highway ways in c+56-56,
six and the pier intersect the active c+56-64 work box. The compiler's
OsmSceneBuilder.classify returned no road for every one of the seven
ways, six highway_type(destroyed) and one structure(bridge=yes).
The parent shore observation rejects pier way/1266517366 with reason
too_few_deck_cells. This way is also coastline. DEDUCED. Preserve its
coastline votes without a deck. No global source edit or neighbouring
road suppression is needed. No full adjacent job or city stitch was run.
