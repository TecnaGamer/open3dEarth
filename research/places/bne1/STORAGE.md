# BNE-1: storage and cost of the whole Earth in instruction files

Read-only study, 2026-12-27. It is a design study: no world was built, bought or uploaded, and nothing here is a promise.
Paths are relative to this repository (o3e) or to the BeamNG.Earth checkout (BNE).
Short names: instrN = `research/places/instrN/DESIGN_NOTES.md` (instr1 = `DESIGN.md`), reader2 = `research/places/reader2/REVIEW.md`.
Labels per AGENTS.md. LOCAL-MEASURED (repo) = a repo document measured it. LOCAL-MEASURED (study) = run for this study.
ESTIMATE (memory) = a world figure recalled, not looked up. TB = 10^12 bytes.
Reproduce the tables of sections 0 and 2: `python3 research/places/bne1/storage_model.py` (standard library only).
The tests of section 3 used short scripts that read BNE's test fixtures. They were run twice with the same result, and are not kept here.

## 0. Answer
| Whole Earth | Low | Mid | High | What it is |
|---|---|---|---|---|
| A. Today's format everywhere | 158 TB | **430 TB** | 550 TB | stored triangles, 1 mm, one 128 m object per tile |
| B. The rules already planned (instr1 7, reader2 R2/R4) | 19 TB | **32 TB** | 72 TB | facade records kept; roofs, roads, kerbs as records; 1-2 m height grid at 1 mm |
| C. Recipes + corrections | 0.4 TB | **1.3 TB** | 17 TB | nothing stored that a rule can derive; heights only as fine as the source |
All three are ESTIMATES (`storage_model.py`); no vegetation instances, textures or photos. Keeping a full Fells-type facade record
for every building on Earth adds about 2.7 TB to C, so about **4 TB**.
- Reachable on one or a few ordinary drives: yes, but only with C. The planned rules alone do not get there, because
  **terrain is 96 % of A and 79 % of B**. Buildings, the current work, are about 5 TB of A.
- Storage is not the hardest limit. Source data and compile time are (section 5).
- C is a design target. Nobody has built it. Its building and road rows assume rules that are not ported yet.

## 1. What the format costs today
Fells Point: 4,706,571 B served for 33 objects (instr5:100; repeated in `handoffs/C-1a-1.md:54`), area 500 x 750 m = 0.375 km2
(instr1:9). = **12.55 MB per km2** (DEDUCED). Materials are extra: 7.52 MB, shared, not per place (instr4:140).
Arithmetic check: the ten L2 classes sum to 2,709,152 and all format-1 parts to 5,207,833, both as documented (instr4:181-195).
Format-2 parts sum to 4,708,636 against 4,706,571 served; the difference is the merge into one object.
Class split below: classes were only measured in format 1, so each level is scaled to its format-2 total (DEDUCED).

| Class | KB | MB/km2 | Share | Form |
|---|---|---|---|---|
| Facades (layout, wall shells, material choice) | 1,144 | 3.05 | 24.3 % | parametric |
| L2 road surfaces | 831 | 2.22 | 17.7 % | triangles |
| L2 kerbs | 733 | 1.95 | 15.6 % | triangles |
| L2 roofs | 467 | 1.24 | 9.9 % | triangles |
| L2 markings | 109 | 0.29 | 2.3 % | triangles |
| L2 waterfront, water, trees, soil, furniture, pavilions | 193 | 0.52 | 4.1 % | triangles |
| L1 (all) | 1,162 | 3.10 | 24.7 % | triangles |
| L0 | 70 | 0.19 | 1.5 % | 2.4 KB grid, rest triangles |

- **Parametric share: 24.4 % of bytes** (22.0 % in format 1). Stored triangles: 75.6 % (instr5:128, checked).
  By triangle count 63.8 % is parametric (instr4:197).
- Per building (DEDUCED): facade 972 B + roof 396 + L1 382 + L0 57 = **about 1.8 KB**. The same walls are stored three times
  (BSHL shells, L1, L0). BSHL alone is 495 KB of the 1,144 KB (instr3:142).
- Stored triangle: 2.85 B at L1, 4.60 B at L2 (DEDUCED). uv + normals are about 25 % of GEO2, index codes 24 %, positions 52 %
  (from instr5:103); uv and normals are rule outputs.

Other regions (release products, no facades, `docs/STORAGE_BASELINE.md`): Rotterdam 1 km2: geometry columns 26.3 MB raw, 10.6 MB zstd (`:20`);
flat water alone is 20 % of that because it is a dense mesh (`:50`). Bergen 1 km2: 15.9 MB raw, 6.4 MB zstd; terrain 391,569 triangles =
48 % (`:58`). At today's bytes per triangle Bergen's terrain costs **2.9 MB/km2** at L1 + L2 (DEDUCED). That number drives case A.
Baltimore City (no instruction files exist yet): 297,934 buildings / 3,150 per km2 = 95 Fells-equivalents, about **1.2 GB** (ESTIMATE).

World-size anchors in BNE's `docs/HOSTING.md` ("Datasets on the CDN", "Costs"): BNWT, all vector map inputs of the world, lossless: about
200 GB (estimate). CIP, same plus road facts: 250-330 GB (estimate). Mapterhorn heights z0-12: 330 GiB; all archives of one mirror: 8.9 TiB.
Sentinel-2 z13 for all land: 83 GB. So a full vector "recipe input" for Earth is a few hundred GB, which
supports C's 0.34 TB for buildings, roads, ids and land cover.

## 2. The model
`python3 storage_model.py`. Inputs:
- LOCAL-MEASURED (study) from maps in the BNE checkout: land 151.7 M km2, hot/cold desert 27.1, ice 14.2, sea 358.4.
- LOCAL-MEASURED (study): **land in z12 tiles that may hold a national or regional bare-earth model: 18.4 M km2, 12 % of land** (BNE `server/data/class12.bin`). Upper
  bound: a tile counts if any part is covered, and some sources are 5-20 m. It leaves out a few mixed or surface-model sources, and data not yet in Mapterhorn 0.0.13. The remaining land is treated as GLO-30 (30 m) only.
- Repo: built-up 3 M km2 (`docs/ROADMAP_PHASES.md:13`, itself an assumption).
- ESTIMATE (memory): farmland 48, forest 40.6 M km2, about 2.7 billion buildings, about 47 M km of ways. The split of built-up land: ESTIMATE.

Mid case per land class:
| Class | M km2 | A TB (KB/km2) | B TB (KB/km2) | C TB (KB/km2) |
|---|---|---|---|---|
| Dense urban | 0.15 | 1.6 (10,900) | 0.46 (3,070) | 0.038 (251) |
| Suburban | 0.65 | 2.9 (4,440) | 0.87 (1,340) | 0.072 (110) |
| Rural built | 2.2 | 9.6 (4,360) | 2.2 (990) | 0.17 (76) |
| Farmland | 48 | 143 (2,990) | 9.2 (191) | 0.37 (7.7) |
| Forest | 40.6 | 121 (2,980) | 7.6 (187) | 0.30 (7.3) |
| Desert | 27.1 | 81 (2,980) | 5.1 (187) | 0.20 (7.3) |
| Other open land | 18.8 | 56 (2,980) | 3.5 (188) | 0.14 (7.3) |
| Ice | 14.2 | 13 (935) | 2.7 (187) | 0.018 (1.3) |
| Ocean | 358 | 0.07 | 0.07 | 0.022 |
Roads in empty land are inside those rows: about 26 M km, today 0.4 TB at 15 KB/km, as recipes 16 GB at 600 B/km (ESTIMATE).

By layer, mid (TB): A = terrain 412, tile overhead 9.0, buildings 4.9, streets 2.7. B = terrain 25, overhead 3.4, buildings 3.1, streets 0.05.
C = terrain 0.98, building recipes 0.11, building corrections 0.11, land cover and vegetation fields 0.07, roads 0.03, ids 0.03.
C high (17 TB) means 1 cm heights on 2 m posts for ALL ice-free land, and full facade records for half of all buildings.
At 10 cm quantum on 2 m posts for all ice-free land, terrain is 5.7 TB: the realistic upper size if lidar one day covers everything.
Cost of storage (ESTIMATE; list prices as quoted in BNE `docs/HOSTING.md` "Costs", not checked again: $0.015 per GB-month, $4.50 per million
writes, no charge for downloads):

| Case, mid | Size | Per month | First upload (writes only) |
|---|---|---|---|
| A. Today's format | 430 TB | about $6,400 | about $42,000 (9.3 billion objects) |
| B. Planned rules | 32 TB | about $470 | the same, unless objects are packed |
| C. Recipes + corrections | 1.3 TB | about $20 | about $23 (5.2 million objects of 256 KB) |
| C with a full facade record for every building | 4 TB | about $60 | about $70 |

Not in these numbers: read requests, backups, a second copy, textures, computers and power for compiling, source downloads. C also fits on one ordinary drive.

Weakest inputs: Bergen (1 km2, steep) stands for all natural land in A (low case uses a third); C's corrections (10 % of buildings x
400 B) and road figure (600 B/km) are design targets; vegetation 500 B/km2 is a guess.

## 3. Compression tests (real data, cheap)
Real windows and roads kept as BNE test fixtures (Mapterhorn heights; Overture/OSM roads, ODbL). LOCAL-MEASURED (study).

**Heights** (27 windows of 0.26 km2 at 2 m; mean bits per post). "Today" = `compiler/instr/grid.py` + brotli-11. "Pyramid" =
coarse-to-fine residuals with an adaptive arithmetic coder (computed code length, not a written coder).
| Height quantum | Today | Pyramid | KB/km2, pyramid |
|---|---|---|---|
| 1 cm | 3.35 | 3.58 | 112 |
| 5 cm | 1.94 | 1.80 | 56 |
| 10 cm | 1.57 | 1.34 | 42 |
| 25 cm | 1.08 | 0.89 | 28 |
| 1 m | 0.54 | 0.44 | 14 |
- **The quantum matters far more than the coder.** 1 cm to 10 cm saves 53-63 %. The better coder saves 15 % at 10 cm and nothing at 1 cm.
  The current 1 mm quantum mostly stores sensor noise (Fells 2 m grid: 61,914 B = 165 KB/km2, instr1:54).
- A pyramid gives every coarser level for free, so L0/L1 terrain needs no own copy.
- Post spacing against the 2 m grid, median place, 95th-percentile error: 4 m 0.08 m, 8 m 0.31 m, 16 m 0.78 m, 32 m 1.42 m. So 2-4 m
  posts matter near roads. A regular grid misses kerbs (p99 142 mm at 1 m, instr1:54): breaklines must be recipes.

**Roads** (5 European and US places, 23 km). Plain road + two kerbs, stored with the repo's GEO2 codec: 11-16 KB per km
(3.7-5.0 B per triangle, close to Fells' 4.6). The centreline and width that generate it: 250-390 B per km. **39 to 46 times smaller.**
No junctions, ramps or kerb corrections are in this test, so the real ratio will be lower.
Real map roads, 101 cells of 2-4 km2, 4,749 km: geometry 169 B/km at 10 cm, attributes 35 B/km, and **16-byte source ids
197 B/km: as large as everything else**. Ids do not compress; use short local ids.

**Footprints** (1,971 real US small-town buildings, about 6 points each): 11.6 B per building at 10 cm, 15.6 at 1 cm, 19.4 at 1 mm.
Cut into 128 m objects: 14.4 B, so small tiles cost 24 % more even before headers. Fells footprints are more complex: 70 B (instr1:53).

**Tile overhead**: an o3i object with six near-empty chunks is 489 B, 325 B after brotli (digests do not compress). The index adds 642 B per
node (reader2 3.2 item 14). Land has 9.3 billion 128 m tiles: **about 9 TB of pure overhead** for tiles that are mostly empty.

**Cross-tile entropy coding**: one stream per class over all of Fells gains at most 8.0 %, trained dictionaries 0-12 %, LZMA 2 %; a custom
value coder was 41 % worse (instr2:115-128, instr1:74). No facade data is here, so style libraries were not tested on facades.

## 4. Ranked format changes
Savings are from the mid case and are ESTIMATES.
1. **Terrain as one height pyramid with corrections.** Residual levels from global to 2 m; quantum and finest level set per tile from the
   source's accuracy (field in the header); stop where the source stops. 412 TB to about 1 TB. Kerbs, walls and cuttings come from road recipes.
2. **Do not store what is not there.** No L2 object for empty land; variable tile size; ocean, ice and flat water as a class code plus a
   level, never a mesh. 9 TB of overhead becomes a few GB.
3. **Roads and kerbs as centreline + profile + junction corrections.** At Fells this is the largest class (36 % of bytes with markings
   and soil at L2; about 45 % with their L1 share). Worldwide 2.7 TB to about 0.03-0.1 TB.
4. **One building shell; derive L0, L1, the facade shells and roof edges from it.** Today it is stored 3 times. About 1.8 KB to about 0.7 KB.
5. **Seed + rule version instead of a full layout for buildings nobody observed.** The generator already draws from a hash of the feature
   id (`compiler/adapters/beamng/facade.py:652`). Store only observed differences. 972 B to about 40 B for most buildings; up to 2.5 TB.
   Price: the layout step (now Python only, and it probes ground and lanes, instr2:37) must run in the reader, and every rule version
   must stay available for ever. It also conflicts with instr2's rule that the record is the authority and the reader never re-decides.
   **This needs an owner or architect decision.** Until then, keep records; they cost at most 2.7 TB.
6. **uv and normals as rule outputs** in whatever stays as triangles: about 25 % of GEO2.
7. **Vegetation as density fields + seed**, individual records only for observed trees. 3 trillion trees (ESTIMATE, memory) x 22.5 B (instr1:55) = 68 TB.
8. Coarser packing (64-256 KB per object) with short ids: about 20 % on small records.
9. Shared style and material libraries by digest. Small in bytes, needed for one look everywhere.
10. Better entropy coder: 2-15 %. Last.

## 5. What limits quality other than storage
- **Source data.** In Mapterhorn 0.0.13, open bare-earth detail covers at most about 12 % of land. Elsewhere the best is 30 m, and it is a surface model (trees and roofs
  in it). No storage format adds real detail there; the rest is plausible invention and must be labelled so (`docs/DATA_AVAILABILITY.md`).
  Copernicus GLO-30 has bridge decks at only 6-21 % of their height (BNE `docs/research/2026-10-28-3d-road-data.md`).
- **Facades.** No open global street-level or oblique source; Fells used photo facts read by eye (`research/places/SCALING.md` 2). Mapillary-type
  photos are BY-SA: facts only. Real facades worldwide are not reachable with today's sources.
- **Licences.** OSM and Overture buildings and roads are ODbL. Instruction files that carry footprints and centrelines look like a derivative
  database (DEDUCED in `docs/LICENSING_DECISION_SUMMARY.md` 1), so the public files probably have to be offered under ODbL. Recipes make this
  clearer than meshes do. Better global heights such as GlobalBuildingAtlas LoD1 are non-commercial (`research/places/LICENCES_BALTIMORE.md:182`).
  Not legal advice; undecided.
- **Compile time.** Fells 18.3 core-minutes per km2 (LOCAL-MEASURED (repo), `research/places/speed1/REPORT.md:52`). Baltimore plan 52.3 core-hours for 238 km2 =
  13.2 per km2 (ESTIMATE from the repo's planner, `handoffs/CITY-4-verification.md:165-172`). Times 3 M km2 built-up = **75-104 core-years**.
  Its sparse 1,024 m chunks cost about 3.4 core-minutes per km2; over the other 134 M km2 that is **about 870 core-years**, or 80 for the
  20 s fixed cost per chunk alone. One PC with 4 workers delivers 4 core-years per year. Empty land needs its own fast path, not the city pipeline.
- **Input volume.** Baltimore lidar is 56 MB per km2 (15.56 GB in 277 one-km tiles, `research/places/data4/COVERAGE.md`). Over 18.4 M km2: about 1 PB
  to download and process. Ready-made terrain models are far smaller (8.9 TiB).
- **Country rules.** Only NL, NO and US height profiles exist, and most looks are per country (SCALING.md 1-2).

## 6. What the format must guarantee now
Today, LOCAL-MEASURED (study) by reading the code:
- Tile x, y = floor(local metres / size) in the AREA's own flat frame (`compiler/web/build.py:389-390`), origin = area centre. The object
  carries level, x, y only (`compiler/instr/container.py:13-17`); frame and CRS live in the site index (`compiler/web/manifest.py:70-76`).
  Two cities both have a tile `2_0_0`, and an object alone does not say where on Earth it is.
- The frame is flat: 10 km from the origin the ground is 7.9 m lower and "up" is off by 1.6 mrad (LOCAL-MEASURED, study). The compiler refuses frames
  beyond 8,192 m (`compiler/coordinates.py:240`).
- US places use NAD83(2011) epoch 2010 (`compiler/real/geodesy.py:125-144`), Europe ETRS89. At Baltimore NAD83(2011) and ITRF2014 differ by about 1.2 m
  horizontally and 1.3 m vertically in 2024, drifting 1.7 cm per year (LOCAL-MEASURED, study, with PROJ; the tectonic part grows).
- The whole site has one index, 642 B per node, so changing one tile rewrites all of it.
- 73.1 % of facade layouts were identical when Fells was cut into chunks differently (`research/places/web3/DESIGN_NOTES.md`, A5 not met). Cause unknown;
  suspected frame-dependent tests. A seed recipe is only safe when this is 100 %.

Requirements:
1. **Global tile key inside every object**: grid id, level, x, y in a critical chunk. Recommendation (not decided): Web Mercator quadtree plus two polar grids.
   At Baltimore z18 / z16 / z14 are 118 / 473 / 1,893 m, almost today's 128 / 512 / 2,048 m, and BNE already uses z14 cells. Tiles shrink with
   latitude (76 m at 60 degrees for z18), so levels must mean ground size, chosen per tile. Alternative: a cube-sphere grid has more even tiles but matches
   none of the sources. The i32 key fields are large enough either way.
2. **Own frame per tile**: local east-north-up at the tile centre on the ellipsoid, derived from the key by an integer-exact rule. Then no area origin, no
   curvature error, no facade frame matrix. Shared edges need one rule for both sides: store edge values on global integer positions.
3. **One datum**: ITRF-based ellipsoidal positions with a stated epoch, plus a plate id, so a tile is fixed to its plate and moves by one transform.
   State the geoid model used for heights.
4. **Recipes that do not depend on tiling**: rules may use only global integers, stable ids and named neighbour inputs. Test: cut Fells in two ways,
   require identical expansion.
5. **Rule version and library digests per object**, not per site, so tiles compiled in different years can sit side by side.
6. **Additive layers with an order**: base (global, coarse), regional terrain, map recipe, observed corrections, owner edits. Each layer has its own object,
   source, date and licence. This also keeps ODbL layers separable. A correction names the digest of the base it corrects, else it is refused.
7. **Digest tree for the index**: each parent lists its children's digests (reader2 4.3 D1). One tile update touches about one object per level, not one
   planet-size index. The digest-named object store and additive publish already exist (`compiler/web/object_store.py`) and fit this.
8. **Tile size by content**: target 64-256 KB. C mid is then about 5 million objects instead of 9.3 billion. Group them into larger archives with a
   directory for shipping; keep one digest per object. The owner's "one object per tile" can stay as the logical rule; packing is transport.
9. **Quantum, post spacing and evidence class in the header** per layer (measured, derived, invented).
10. **"Nothing here" is explicit and cheap**: bits in the parent for empty, ocean, not compiled yet. These are three different states.
Must be settled before BNE reads the files widely: 1, 2, 3, 5. They change every object. The others can be added as new chunk types.

For the Fells-first BNE step this means: write the reader against "position = tile frame + integer millimetres", with today's area frame as one
frame provider, so the global key can replace it without touching the expansion code (DEDUCED).

## 7. NOT VERIFIED
- Case C has not been built. No facade, roof or junction recipe was sized on real data; the Fells files are not on this machine.
- Areas of farmland and forest, building count, way length, tree count: ESTIMATE (memory).
- Format-2 class split (scaled from format 1). Whether Bergen or the 27 windows (mostly Europe and US road sites) represent natural land.
- The adaptive coder's sizes above are computed code lengths. Since then the format was written and measured, and it is smaller than
  assumed here: `../terrain2/FORMAT.md`. The totals in this file are not updated.
- The 12 % coverage is per z12 tile and by source list, not by true footprint or lidar quality.
- Compile rates were not re-run. Baltimore is a plan, not a finished build. Acquisition time is unmeasured.
- Licence statements repeat repo notes. PROJ result uses the published transform, not checked against a survey mark.
- Client cost of deriving layouts from seeds (Python layout is about 40 ms per building, DEDUCED from instr2:87; no Rust port exists).
