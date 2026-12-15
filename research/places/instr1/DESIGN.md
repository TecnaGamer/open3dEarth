# INSTR-1: byte-tight instruction files (part 2 of the three-part plan): design and measurements on Fells Point

Role: designer and exploratory prototyper. Nothing committed, nothing published, nothing downloaded or installed.
Labels per AGENTS.md. Inputs, read only: the cv9 release (`out/cv9/compile/releases/88c56ad7...`), the WEB-1 site
(`web1/site`, build 68b6ef0260d1c82a) and the WEB-1 adapter build's `facade_layouts.json`. Prototype: `compiler/instr/`
(new package; nothing else changed). Tests: `compiler/tests/test_instr1.py` (20 tests). Numbers: `<data>/instr1/measure.json`,
`node_decode.json`. Reproduce: `nice -n 19 <py> -I -B -c "import sys; sys.path.insert(0,'<repo>'); from compiler.instr
import measure; measure.main()"`, then `node compiler/instr/decode.mjs <data>/instr1/fells_v0.o3i <data>/instr1/chunks_l2.bin
<data>/instr1/chunks_l2.json`. Area 0.375 km2 (region bbox 500 x 750 m). Machine load average was 4 to 9 during the timings
(BeamNG lane), so the times are noisy. They are LOCAL-MEASURED ranges, not benchmarks.

## 0. Headline
- **v0 instruction file for the full-detail level (L2) of Fells Point: 3.29 MB, compared with 22.27 MB of baked L2 tiles (6.8x
  smaller).** That is 8.8 MB per km2 against 59.4 MB per km2 (LOCAL-MEASURED). It is not yet a full replacement. The facade
  expander (an adapter code port) and an L0/L1 path from the same data are both still missing (section 7).
- Most of the gain is parametric, not from the codec. Baked facade detail is 72.8 % of L2 triangles. As layout records it is
  661 KB plus 83 KB of building prisms, against 3.93 MB for the same facade geometry stored compactly
  (LOCAL-MEASURED). The codec on its own (integer mm, deltas, varints, zstd) brings all of L2 to 6.46 MB with UVs (3.4x)
  or 4.14 MB without UVs (5.4x).
- The facade records round-trip bit-exactly: the decoded JSON bytes equal the 14.55 MB source file (LOCAL-MEASURED).
  Stored meshes come back within 0.5 mm per coordinate (the stated quantum), and the canonical form round-trips
  bit-exactly.
- Reader cost in node: the whole v0 file is CRC-checked, length- and digest-verified, decompressed and decoded to typed
  arrays (419 k vertices, 478 k triangles, flat normals) in **61 to 71 ms** (LOCAL-MEASURED). Not yet measured: expanding
  the facade records to meshes, in either language.
- Weak spots, stated plainly: a 1 m terrain grid is not L2-faithful at kerb breaklines (p99 142 mm). The road look (29 %
  of v0) and roofs (18 %) are still stored meshes. A trained zstd dictionary gains only 0 to 12 %. Brotli-11 beats zstd-19
  by 8 %.

## 1. What the reader needs, per record type, and what a rule can derive (a)
| Layer (baked L2 materials) | Share of L2 triangles | What the reader needs | Derivable by a reader rule from | v0 |
|---|---|---|---|---|
| Facades: walls, windows, frames, sills, lintels, cornices, doors, shopfronts (`lib_*`, `gen_*`) | 72.8 % | wall segments + layout record (floors, elements in wall u/v, trim, material ids) | building shell + `o3e-facade-layout@1` record via the adapter's own emission code (`Facades._build`, about 1.2 to 1.5 k Python lines to port: ESTIMATE) | FACD records + BLDG prisms |
| Building shells (release LoD1) | (walls feed facades) | footprint rings, base, top | extrusion: max deviation 4.17 mm, p99 1.39 mm over all 1,179 buildings (LOCAL-MEASURED; the rest is earth curvature in ENU plus mm rounding) | BLDG |
| Roofs (`roof_*`, `gen_roof_tile`, `facade_generic_roof`) | 3.1 % | roof surfaces + material | flat roofs from BLDG; lidar terrace shapes and roof elements need their records (not measured) | stored mesh |
| Road look: kerb steps, granite edges, sidewalk, setts (`road_*`) | 12.1 % | ribbons and kerb profiles | centreline + width + kerb profile (road.py, 2.2 k lines; not prototyped) | stored mesh |
| Ground surfaces (asphalt, concrete, paving, soil) | 4.9 % | draped polygons | terrain + polygon + material (not prototyped) | stored mesh |
| Terrain (release TIN, 67 k vertices) | inside ground | heights | quantised grid: 1 m = 160 KB, p50 5.9 mm, p99 142 mm at kerb breaks (LOCAL-MEASURED) | not in v0 (stored ground already carries it) |
| Markings (`marking_*`) | 0.9 % | thin polygons | OSM + `us_markings_rules.json` rules (not prototyped) | stored mesh |
| Trees (release instances) | 0.3 % | asset id, anchor, yaw, scale, seed | instance table + shared asset library (assets.glb 52 KB) | stored mesh (instance table measured: 17.7 KB) |
| Furniture (`ofu_*`), pavilions (`pav_*`), water, private-zone base (`base_*`) | 0.5 / 0.1 / 0.7 / 4.6 % | meshes | instances (furniture); prisms (zone base buildings) | stored mesh |
Triangle shares: LOCAL-MEASURED over the 25 L2 tiles (1,762,196 triangles). "Derivable" is DEDUCED from the code paths
unless a deviation is given. **Stored** means positions in integer millimetres from the tile origin, deltas, varints and an
entropy stage (3.2). **Derived** means a few parameters plus a pinned reader rule.

## 2. Measured sizes (b): all LOCAL-MEASURED, bytes; "zstd" = zstd-19 per chunk unless named
| Layer / encoding | raw (uncompressed) | deflate-9 | zstd-19 | other |
|---|---|---|---|---|
| Facade layouts as JSON (`facade_layouts.json`, 1,177 layouts) | 14,554,797 | 1,035,516 | 784,357 | |
| Facade layouts, records codec (3.3), whole file | 2,003,299 | 614,220 | 579,703 | |
| Facade layouts, records codec, per 128 m tile (24 chunks) | 2,042,673 | 700,571 | **661,160** | dict on odd tiles: -2.2 % |
| Facade geometry stored as mesh, geometry only / with UV | 9,962,814 / 18,917,398 | 2,523,020 / 4,358,370 | 2,338,124 / 3,931,035 | brotli-11 2,179,730 (geom) |
| Building prisms (BLDG: rings + base + height), 1,179 buildings, 22,036 ring points | 92,148 | 82,666 | **82,774** | release building mesh stored: 563,765 |
| Terrain grid 0.5 / 1 / 2 m (ground union, mm, plane residuals) | 1,769,172 / 460,271 / 126,024 | 446,123 / 176,618 / 63,124 | 386,818 / 160,482 / 61,914 | terrain TIN stored: 419,163 |
| Trees: instance table (786 rows, 3 assets) | 20,260 | 17,926 | **17,657** | instances.arrow zstd 29,942; tree meshes stored 34,586 |
| Stable ids: 64-bit hash per feature (2,923) / (class, source, key) records | 23,384 / 74,082 | 23,389 / 16,667 | 23,394 / **9,980** | hash derivable from the keys |
| Road look stored, with UV (`MRDL`) | 2,279,514 | | 954,394 | geom only 701,846 |
| Ground / roofs / base / zone-base buildings stored with UV | 742,736 / 786,757 / 274,282 / 240,735 | | 487,536 / 575,739 / 193,442 / 137,720 | |

**Totals.** Fells is 0.375 km2; per km2 = value / 0.375.
| Product | Bytes | Per km2 | Uncompressed | Note |
|---|---|---|---|---|
| Release, all files (generator output) | 45,100,744 | 120.3 MB | same | zstd-19 per file 12,127,989 = 32.3 MB/km2 |
| WEB-1 site: tiles L0+L1+L2 (zlib-9) + WebP materials | 25,641,770 + 6,811,056 | 86.5 MB | L2 GLB raw 67,797,896 | tiles also stored twice (packs + files) on disk |
| WEB-1 L2 tiles only | 22,272,083 | 59.4 MB | 67,797,896 (180.8 MB/km2) | the baseline v0 is compared with |
| Codec only: all L2 groups stored with UV / without UV | 6,460,179 / 4,141,729 | 17.2 / 11.0 MB | 23,758,727 / 13,372,153 (63.4 / 35.7 MB/km2) | same look as L2 except normals recomputed |
| **v0 file** (`fells_v0.o3i`, 173 chunks) | **3,288,770** | **8.8 MB** | 6,996,672 (18.7 MB/km2) | facades as records, the rest stored with UV |
v0 by chunk type (stored bytes): MRDL road look 954,394 (29.0 %), FACD 661,160 (20.1 %), MROF roofs 575,739 (17.5 %),
MGRD ground 487,536 (14.8 %), MBAS 193,442, MBSB 137,720, BLDG 82,774, MMRK 65,216, MTRE 50,359, MFUR 31,850,
MPAV 17,653, MWAT 15,235, ATTR 3,648, META 286. Materials (WebP, 6.8 MB per site) are shared across areas and outside both totals.

**Entropy stage** (LOCAL-MEASURED, node 22, per chunk, the 112 L2 geometry chunks, 13,372,153 raw bytes): brotli-11
3,809,252; brotli-9 4,171,534; zstd-19 4,141,157; deflate-9 4,411,957. Decode speed (raw MB/s, load 6 to 9): zstd
208 to 631, deflate 437 to 471, brotli-11 201 to 230. **Trained zstd dictionary** (16 KB, trained on even chunks, tested
on odd ones): markings -11.6 %, road -7.4 %, ground -2.5 %, roofs -0.6 %, facade geometry 0.0 %, facade records -2.2 %.
Chunks are 10 to 400 KB, so the dictionary helps little. Not worth a dictionary-distribution mechanism in v0.

## 3. Encodings chosen (all integers; floats appear only inside the reader)
1. **Terrain grid** (`grid.py`). Integer mm heights on a step grid per tile. The residual is the 2-D finite difference
   (left + up - up-left predictor), which the reader inverts with two cumulative sums (vectorisable in JS and numpy). A
   run-length mask covers nodata, and nodata cells carry residual 0. Alternatives compared: the stored TIN (419 KB) and
   grids at 0.5 / 1 / 2 m (table). At 1 m the grid is 2.6x smaller than the TIN. It cannot carry kerb breaklines (p99
   142 mm, max 270 mm, and 42 % of TIN vertices lie next to holes). Use: L0/L1 terrain and the base for draped roads.
   Not used for L2 kerb geometry.
2. **Stored mesh** (`mesh.py`). Positions are mm from the tile's SW corner, welded and in first-use order. Indices use
   high-water-mark codes (a new vertex is 0). Each axis is delta-zigzag-varint in its own stream, with UV optional at
   1/1024 of a texture metre. Normals are not stored: the reader computes flat normals, and the adapter meshes are
   per-face. Compared with GLB + KHR_mesh_quantization + zlib (WEB-1): 3.4x smaller with UV. meshoptimizer and Draco
   were not measured because they cannot be installed here. EXT-05 quotes meshopt at about 1 to 1.2 bytes per
   triangle for indices (PUBLISHED via EXT-05, not re-verified).
3. **Records** (`records.py`). A lossless columnar codec for JSON-shaped records. A token stream holds the structure.
   Dict shapes and strings are interned. There is one integer column per path, delta-zigzag coded, with floats stored as
   n / 10^d (IEEE division is correctly rounded, so Python and JS get the same double). Dicts repeated at a path become
   back-references. A raw float64 escape exists and was used 0 times on Fells. The result is 7.3x smaller than JSON raw
   and 1.35x smaller than JSON at zstd-19.
4. **Building prisms**: rings in mm (deltas), base, height. 4 bytes per ring point raw and 70 bytes per building with zstd.
5. **Instances**: asset palette index, anchor in mm (sorted, deltas), yaw in mdeg, scale in ppm, height, crown, seed
   (4 raw bytes). 22.5 bytes per tree with zstd. The seeds are 18 % of that and could be derived from the stable id
   (DEDUCED).
6. **Stable ids**: ship (class, source, key) records, 3.4 bytes per feature, rather than 8-byte hashes. The reader derives
   the 64-bit hash.

## 4. Format structure (d): `container.py`, `decode.mjs`
- **Header**, 64 bytes, little-endian. Magic `89 'O3I' 0D 0A 1A 0A` (PNG-style, catches text-mode mangling). u16 major
  (a reader refuses any major it does not know). u16 minor. u32 flags (0 in v0). u32 chunk count. CRC32 over the header
  and chunk table. u64 file length (catches truncation without reading the end). 32-byte root digest: sha256 over the
  table entries with codec, offset and stored length zeroed, i.e. over (type, flags, level, x, y, raw length,
  raw digest). That is the content identity, and it is independent of the entropy coder and its version.
- **Chunk table**: 64 bytes per chunk, strictly sorted by (level, y, x, type), no duplicates. Each entry holds: type
  (FourCC); flags bit 0 CRITICAL (a reader that does not know the type refuses, otherwise it skips the chunk); codec
  (0 raw, 1 deflate-raw, 2 zstd, 3 brotli); dictionary id; level; x, y (i32 tile index); CRC32 of the stored bytes;
  offset (8-aligned, zero padding checked); stored length; raw length; sha256[:16] of the raw payload. A reader can
  fetch the header and table (64 + 64n bytes; 11 KB for 173 chunks) with one HTTP range, then each chunk by range,
  like the WEB-1 packs.
- **Addressing**: `level` + (x, y) on the global 128 m grid of the area frame (L2 = 128 m; L1 = 512 m and L0 = 2,048 m
  use the same quadtree as WEB-1). One file per 1 km block is the city packing (about 240 files, PLAN 2.1).
  Alternative considered: PMTiles v3 directories (CC0 spec per EXT-05). They are a good fit for 2-D tile addressing but
  carry no per-chunk raw digest, critical bit or codec-independent root. Adopting PMTiles later is a container swap and
  leaves the layer codecs unchanged (DEDUCED).
- **Payload**: a stream set (uvarint count, (tag, count, byte length) per stream, then the bytes). The decoder checks
  tags, counts and exact lengths, and refuses trailing bytes. Every varint is canonical and < 2^53 (exact in a JS
  Number).
- **Hooks**. `META`: canonical JSON with the frame, units, release name and pins of input digests (generator recipe
  versions go here). `ATTR`: the `attribution.build(distributable=True)` credits document (3.6 KB in v0, CRITICAL, so a
  reader cannot show the world without the credits). Denylist: the writer must scan the *decoded* chunks with the WEB-1
  zone rule before writing (not wired in the prototype; v0 reuses WEB-1 tiles that already passed `scan_site`). `IDS`
  (ancillary): stable ids for an editor. Edits are merged by the generator (requirement 16(d)), so the reader never
  needs them.
- **Forward compatibility**: same major means same layout. New optional data goes in new ancillary types, which old
  readers skip (tested). A new mandatory meaning needs a new CRITICAL type or a new major.

## 5. Reader cost model (c) (LOCAL-MEASURED unless marked)
| Stage | Node 22 (`decode.mjs`) | Python 3.14 + numpy |
|---|---|---|
| Header, table, CRC, root digest | 0.26 to 0.30 ms | in 12 to 14 ms total with decompression |
| Decompress (zstd) + sha256 of every chunk, 3.29 MB to 7.0 MB | about 15 to 25 ms (total minus mesh) | 12 to 14 ms |
| Mesh decode to typed arrays + flat normals (4.84 MB raw, 419 k vertices, 478 k triangles) | 45 to 48 ms (100 to 107 MB/s raw) | 136 to 187 ms (vectorised) |
| Facade records decode (2.04 MB raw) | not ported | 0.77 to 0.80 s (pure Python walk; would need a JS port) |
| Facade expansion to meshes (records to geometry) | **UNMEASURED** | **UNMEASURED** (the adapter's `Facades._build`) |
| Whole v0 file, best of 5 | **61 to 71 ms** (46 to 54 MB/s stored) | |
Memory (DEDUCED from counts): decoded indexed arrays come to about 12 MB (f32 positions 5.0 MB, u32 indices 5.7 MB,
normals per face 1.4 MB). Flat shading by de-indexing would cost about 23 MB. A flat-shading shader using derivatives
keeps it indexed. Encoding cost: 4.2 s of Python for all L2 meshes, and 2.3 to 2.5 s for the facade records.
**Determinism**: two writes in one process give identical bytes. A rebuild in a second process gave the same sha256
(`d4c005ad...4e094ccd` for `fells_v0.o3i`, and the same for `chunks_l2.bin`) and identical size numbers (LOCAL-MEASURED). The root digest is independent of the codec (tested), so a different zstd version changes the
file bytes but not the identity.
**Fidelity of stored layers against the generator mesh** (the L2 tile meshes, which are themselves uint16-quantised):
1. Maximum vertex deviation is 0.50 mm in every group (the 1 mm quantum).
2. Surface area is kept within 10 ppm in every group except furniture (142 ppm; small parts). Facade: 569,028.04 m2
   becomes 569,025.10 m2 (5.2 ppm).
3. Triangles that collapse when vertices are welded at 1 mm number 17,093 of 1,762,196 (0.97 %; sub-mm slivers, area
   included in check 2).
4. Face normals more than 1 degree off the source: facade 0.98 %, roofs 1.1 %, road 0.28 %, furniture 2.2 %,
   pavilion 2.5 %, markings, water and trees 0 %. These are tiny slivers. A 0.25 mm quantum for the small-detail groups
   would cost about 2 bits per coordinate (ESTIMATE).
Facade records: decoded == source, bit-exact, so the same expander gives the same mesh (DEDUCED). Building prisms
against the release: max 4.17 mm (above).

## 6. Invariants and failure cases (e)
Root invariants:
1. **Content identity = root digest** over (type, level, x, y, raw length, raw sha256). Same inputs and recipe give the
   same root. File bytes are also identical with a pinned codec version.
2. **Fail closed**: a reader either gets exactly the bytes the generator wrote or raises `InstrError`. Nothing is
   partially applied.
3. **Integers only in the stream**: positions, heights and parameters are integers. Records floats are carried as exact
   decimals. The raw float64 escape is counted and was 0 on Fells. Cross-platform float issues therefore appear only in
   the reader's own expansion, which needs pinned rules with test vectors (section 7).
4. **One owner per chunk**: (type, level, x, y) is unique. Triangles and buildings belong to tiles by the WEB-1/WEB-2
   ownership rule (centroid and representative point).
5. **Privacy**: no chunk carries a non-base record for a building whose footprint meets Z. The scan runs on decoded
   chunks before the file is renamed into place.

| Failure | Handling (and test) |
|---|---|
| Partial write or crash | write to staging, then atomic rename (DEDUCED from WEB-1 practice; the prototype writes in place under instr1/) |
| Truncation, any length | file length + CRC + table bounds (tested at every length 0 to 79 and the last 40) |
| Any single-bit corruption | table CRC, stored-bytes CRC, raw digest, root digest (tested on every byte of a test file). Finding: before the stored CRC, a flip in deflate tail bits decoded to the same raw bytes and passed |
| Unknown major / flags / critical type | refused (tested). A higher minor with an unknown ancillary type is skipped (tested) |
| Stale or mixed versions | root digest + `META` pins. Paths are immutable per build id (WEB-1 `latest.json` rule) |
| Missing chunk | the table is authoritative. A tile with no chunk of a type has none (no implicit default). A missing dictionary is refused |
| Reused ids | stable ids come from (class, source, key), never from sequential release ids (WEB-2 B3.3). A generator change of key is a new id |
| Range server answers 200 | fall back to a whole-file fetch (WEB-1 reader rule) |
| JS Number limits | varint < 2^53 enforced on both sides (tested) |

## 7. Recommended path (f)
**v0 for the Baltimore demo: complement, not replace.** The demo timeline (M3 on 12-26, PLAN 7) has no room for porting
the facade emission (about 1.2 to 1.5 k Python lines plus matlib material assignment, ESTIMATE 4 to 8 working days with
fidelity tests). The baked tiles stay the demo path. Within the demo: (1) adopt the stored-mesh codec for L2 tiles as a
drop-in for GLB+zlib. Same geometry, 3.4x smaller with UVs, decoded by a small JS function with no third-party decoder.
That moves the city estimate of 2.5 to 8.4 GB for L2 (PLAN 2) to about 0.7 to 2.4 GB (ESTIMATE, scaling by the measured
3.4x; city detail 0.3 to 0.6 of Fells as assumed in PLAN). (2) Use deflate-raw per chunk: the browser decodes it
natively with `DecompressionStream`, and it is 6.5 % bigger than zstd-19. Brotli-11 would be 8 % smaller than zstd, but
browser-native brotli in DecompressionStream is HYPOTHESIS (recalled, verify). (3) Ship the records (FACD, BLDG) beside the
tiles as ancillary chunks, so the next reader can switch facades over tile by tile.
**v1 (after the demo):** a JS facade expander with pinned test vectors (Python records in, mesh hash out, compared
against the Python expander). Then road ribbons from centreline + profile (MRDL, 29 % of v0) and draped ground polygons
(MGRD, 15 %), and L0/L1 generated from BLDG + a 2 m grid instead of stored. Expected L2 size if roads and ground become
parameters at a facade-like ratio: about 1.5 to 2 MB per Fells, about 4 to 5 MB per km2 (ESTIMATE).
**Deferred**: textures (WebP library, shared), meshopt/Draco comparison (needs an install approval), zstd dictionaries,
editing overrides (generator side), and the privacy scan wiring in the writer.
**Cheapest next experiment (about half a day)**: time the adapter's own `Facades.generate(layouts=...)` over the 1,177
Fells records with the WEB-1 build flags. That gives the Python expansion cost per building, and it checks that the
supplied-layout path reproduces the WEB-1 facade triangles (hash per building). If expansion runs in tens of
milliseconds per building in Python, a JS port is credible for "instant". If it needs ground or lane probes, those
probes must be precomputed into the records first.

## 8. Owner questions (AskUserQuestion-ready; default first)
1. **For the demo, should instruction files replace or complement the baked tiles?** (a) Complement: switch the tile
   geometry to the new codec (3.4x smaller) and ship the records beside it; replace after the demo (default).
   (b) Replace facades in the demo now and accept the risk to the schedule. (c) Keep WEB-1 tiles unchanged.
2. **Which entropy stage?** (a) deflate-raw (browser-native, +6.5 % size; default). (b) Brotli-11 (-8 %, needs a native
   browser path or a JS decoder; verify first). (c) zstd (needs a JS/wasm decoder download, which needs approval).
3. **Stable ids in public files?** (a) Ship (class, source, key) records as an ancillary chunk, 3.4 bytes per feature,
   for future editing (default). (b) Leave ids out of public files until the editing licence is settled (requirement
   16(c)).

## 9. Residuals and limits
- Building prisms were measured against the release. The adapter's shells (lidar building shapes, height facts) differ,
  and the BLDG records for facades must come from those shells. Size should be similar (DEDUCED); this is not measured.
- The 1,177 layout records include buildings that WEB-1 draws as zone massing, so FACD is slightly overstated. It must be
  filtered by the zone rule before publication. `<data>/instr1/fells_v0.o3i` is therefore a local measurement
  artefact and must NOT be published.
- Node timings were taken under a load average of 4 to 9. Brotli was measured in node only (Python has no brotli here).
  Nothing was measured in a browser.
- UV parity for stored groups is kept by storing UVs (+56 % on geometry). A reader UV rule (world-planar) would remove
  that, but its fidelity is not measured.
