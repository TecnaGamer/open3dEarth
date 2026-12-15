# INSTR-3 design notes: facades from instruction files in the browser reader (one brotli object per tile, quantised meshes)

Labels per AGENTS.md. Sections 1-6 were written BEFORE the code (invariant-first); section 7 holds the measured results.
Owner decisions (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, "after INSTR-1" and "after INSTR-2"): REPLACE the
baked facades in the demo with instruction files that the reader expands; deliver ONE OBJECT PER TILE CHUNK compressed with
brotli-11 and served with native `Content-Encoding: br`; QUANTISE the expanded meshes (GPU about 95 MB -> about 40 MB per
Fells, ESTIMATE from INSTR-2); stable ids ride in an ancillary chunk. Privacy: no zone (WEB-4); the denylist/address TEXT rule
is the gate; photo-derived facts are included with credits (WEB-5).

## 1. Root invariants
1. **Same look.** For every L2 tile the reader draws exactly the adapter look of the level: the non-facade adapter
   triangles from the tile GLB, plus the facade triangles expanded by the JS port from the records in the tile's facade
   object. No facade triangle is drawn twice (tile and object) or lost (neither).
2. **One authority per triangle.** A facade material (a material the facade emitter writes) is drawn ONLY from facade
   objects; the build drops every triangle of those materials from the L2 tiles. This holds only if the facade emitter is
   the sole writer of those materials in the level: checked by the build (per material, the level's DAE triangles equal the
   emitter's own output from the truth dump: count and area), fail closed.
3. **The records belong to this level.** The truth dump (the generator's own per-building inputs) is accepted only if its
   layout records are identical to the level's `facade_layouts.json` and its per-material output equals the level's DAE
   facade triangles (invariant 2). A dump from another run or flag set fails.
4. **Fail closed in the reader.** A facade object is drawn only if: (brotli decoded by the HTTP layer, or by
   `DecompressionStream('brotli')` when the host did not set the encoding), the O3I container validates (header CRC,
   stored CRC, raw sha256 per chunk, root digest), the root digest equals the one in `index.json`, only known critical
   chunks are present, and the expander tables match the pinned sha256. Otherwise the tile fails visibly (status line),
   it is never drawn without its facades.
5. **Quantisation within a stated budget** (section 4), checked by the build on every tile (fail closed) and by a
   fail-first test.
6. **Privacy/text gate.** Every object passes the denylist TEXT rule on every raw chunk payload and every decoded record
   (facade_file.text_gate) before it is written and again in `scan_site`; the public-text patterns run on the decoded
   records. The zone rule stays optional (off by default).
7. **Flags-off identity.** Without the new opt-in build option the site bytes and build id are unchanged (tested against
   the WEB-5 code path); the adapter, compiler/real, verify, the rules registry and export_package are not touched.

## 2. Owners, readers, writers
| Item | Writer | Readers |
|---|---|---|
| truth dump (shells, layouts, per-building output) | compiler/instr/facade_dump.py (wraps the adapter; nothing in the adapter changes) | compiler/web/build.py (facade step), facade_check.mjs |
| facade object `tiles/<area>/<build>/f/2_<x>_<y>.o3i.br` | compiler/web/build.py via compiler/instr/facade_file (chunks) + container.write (raw codec) + node brotli-11 | reader worker, scan_site, facade_check.mjs (identity), quant_check.mjs (budget) |
| index node `fac` {file, root, bytes, raw} + index `facades` {style, tables, tables_sha256, worker, quant} | build.py | reader.js, scan_site |
| expander tables `instr/facade_tables.json` | copied from compiler/instr/js (INSTR-2 export) | worker (sha256 pinned in the index) |
| L2 tile GLB | build.py (facade materials dropped) | reader.js, scan_site |
| `Content-Encoding: br` on `*.br` | compiler/web/serve.py (local); R2/Pages object metadata (owner, section 6) | browser HTTP layer |

## 3. Mechanism (ONE per concern)
- **Tile ownership**: a building's records go to the 128 m L2 cell holding its released footprint's representative point
  (facade_file.tile_of, the WEB-2 rule). The L2 node's bbox grows to include its facade geometry (LOD and culling).
  A building whose cell has no L2 node: build refuses.
- **Object**: O3I v0.1, chunks FACD, BSHL, FMAT (CRITICAL, codec 0) and IDS (ancillary, codec 0: the (class, source, key)
  stable ids, INSTR-1 section 3.6), the whole file brotli-11 (window 2^24) as ONE HTTP object. Codec 0 inside because the
  HTTP layer already decodes brotli; compressing chunks twice gains nothing (to be measured: whole-object brotli vs
  per-chunk brotli).
- **Delivery**: no packs and no ranges for facade objects (a range of an encoded object is ill-defined). The reader fetches
  the object on the main thread (byte accounting), checks the magic, and if the bytes are still brotli (host dropped the
  encoding) decodes with `DecompressionStream('brotli')` when the browser has it, else fails with a clear message.
  brotli.js is NOT shipped (native decoding covers the path; section 6).
- **Expansion**: module worker `instr/facade_worker.mjs`: container check (CRC + sha256 via crypto.subtle) -> INSTR-2
  `facadeMeshes` (reader_hook.mjs) -> quantiser (`facade_quant.mjs`) -> transferable arrays. Main thread builds the
  BufferGeometry and adds the meshes to the tile object before the tile becomes ready (no facade-less pop-in).
- **Identity check in the build** (fail closed): every written object is decompressed and checked by facade_check.mjs
  against the truth dump (INSTR-2 "file" mode: 0 decision differences, detail geometry <= 1e-3 m, wall area within
  5e-4) for EVERY building of the level, and every truth building must be in exactly one object.

## 4. Quantisation (design; numbers measured in section 7)
Per tile and material mesh (positions relative to the tile origin, three.js frame):
- positions: Uint16 x4 (padded, the baked tiles' own layout: gltf.write_tile), one uniform step per mesh = max extent /
  65535, mesh.position = tile origin + mesh min, mesh.scale = step. Uniform scale keeps normals correct under the normal
  matrix. Error <= step/2.
- normals: Int8 x4 normalised (as the baked tiles).
- uv: Float16 (HALF_FLOAT, WebGL2) after shifting every connected component (vertices joined by triangles) by the integer
  part of its minimum u and v (invisible with repeat wrapping); a mesh whose UV error would exceed the budget keeps Float32
  for its UVs. WebGL1: Float32.
- index: Uint16 when the mesh has <= 65535 vertices, else Uint32.
- instancing of repeated elements: not done here; the expander emits small per-element components (quads, boxes), and a
  three.js instance costs a 64-byte matrix, which is close to the 80 bytes of a quantised quad (DEDUCED; measured
  component sizes in section 7).
**Error budget** (set from the baked tiles' own quantisation, before measuring): max |dP| <= 2.0 mm (the baked tile step
for a 262 m extent); normal angle <= 1.0 degree; |dUV| <= 1/2048 of a texture repeat (half a texel of the 1024 px colour
map); identical indices and triangle count. The build refuses a site with any mesh over budget (quant_check.mjs); the
fail-first test forces a coarser quantum and must see the refusal.

## 5. Failure cases
| Case | Handling |
|---|---|
| truth dump from another run / flags | layout records differ from facade_layouts.json, or per-material output != DAE facade triangles: build refuses |
| a non-facade emitter writes a facade material | per-material DAE count/area != truth: build refuses (no silent drop) |
| object tampered / truncated / wrong build | container CRC + sha256 + root digest vs index: reader and scan_site refuse |
| host serves the object without `Content-Encoding: br` | reader detects no magic -> DecompressionStream('brotli') if present, else clear failure |
| host re-encodes (gzip) or strips encoding | decoded by the HTTP layer either way; the root digest proves the bytes |
| unknown critical chunk / unknown chunk type | reader refuses unknown critical; scan_site refuses any type outside {FACD, BSHL, FMAT, IDS} |
| expander tables changed | sha256 in the index vs the file: worker refuses |
| denylisted text in a record | text_gate at write, again in scan_site |
| orphan or missing object | scan_site: every `f/` file is referenced exactly once, every referenced file exists |
| missing logo/credits | unchanged WEB-5 gates (load_logos, credits page), re-tested |
| worker or expansion exception | tile state failed, error in the status line; parent tile stays shown |
| partial write / crash | the site is staged and renamed (build.py), objects are part of the stage |
| eviction | facade geometries disposed with the tile; GPU estimate decremented |

## 6. Hosting notes for the owner (Cloudflare R2 + Pages): checks at hosting setup
Local behaviour is LOCAL-MEASURED (section 7.4); everything about Cloudflare below is HYPOTHESIS until the owner checks it.
1. Each `tiles/<area>/<build>/f/2_<x>_<y>.o3i.br` object must be stored with the metadata `Content-Encoding: br` and
   `Content-Type: application/octet-stream` (R2 object HTTP metadata at upload). The bytes are already brotli-11; nothing
   may compress them again.
2. Check in a browser after upload: the response header shows `content-encoding: br`; the resource timing of the object has
   encodedBodySize < decodedBodySize; the map draws facades (`O3E_STATS.fac.tiles > 0`, `O3E_STATS.errors` empty).
3. No Cloudflare rule may strip or rewrite `Content-Encoding` on these objects. If Cloudflare decodes for a client that does
   not accept br, that is still correct (the reader checks the root digest of what it gets).
4. Pages: whether Pages serves a stored brotli file WITH `Content-Encoding: br` is unverified; the default plan keeps the
   tiles (and these objects) on R2 behind the custom domain and only the reader shell on Pages.
5. `.mjs` files (instr/) must be served as JavaScript (`text/javascript`): the reader starts them as module workers.
6. No byte ranges on the `.br` objects (the reader fetches each whole); the GLB packs keep their range path.
7. If a host drops the encoding, Chrome 157 cannot decode brotli itself (`DecompressionStream('brotli')` is unsupported,
   LOCAL-MEASURED): the L2 tiles then fail closed with "host dropped Content-Encoding: br". Remedies, in order: fix the
   metadata; serve the objects uncompressed (3.53 MB instead of 1.14 MB for Fells); ship brotli.js (not recommended).
8. Objects are immutable per build id path, so they can be cached for a long time.
brotli.js is NOT shipped (native decoding covers the path). Its npm package (brotli 2.2.0, downloaded by INSTR-2) declares
"MIT" in package.json (repository devongovett/brotli.js) but has no LICENSE file; the licence text was not fetched because
nothing of it is distributed.

## 7. Results (LOCAL-MEASURED unless labelled)
Machine: load average 2 to 5 (a BeamNG lane alongside), node 22.23.5, Chrome 157 (Linux, window 2226 x 1125 CSS px, DPR
1.15, WebGL2). Times are noisy ranges, not benchmarks.

### 7.1 Inputs and identity
- Truth dump of the WEB-5 level (<data>/instr3/run_dump.sh, the web5/build_look.sh flags): 1,177 buildings, 111.5 s of
  facade generation; its layout records equal the level's facade_layouts.json for all 1,177.
- The facade emitter is the sole writer of its 149 materials: the level's DAE tiles hold exactly the emitter's triangle
  count for every one of them (1,706,247 in all); area agrees to <= 2e-5 relative (float32 DAE positions). The build's
  tolerance is 1e-4 relative + 1e-3 m2 (DEDUCED from that bound; count equality is exact).
- Port still exact on this level (facade_check exact): 1,177/1,177 buildings identical, max dP 1.3e-5 mm. Expander tables
  unchanged (sha256 of the canonical JSON 2e71aaaa...ede272).
- Published objects against the generator (facade_check file mode on the 24 `.br` objects, run by the build): 1,177
  buildings equivalent, 0 decision differences, detail geometry max 0.073 mm, wall area max 0.070 m2 (within 5e-4
  relative); 658 of 1,306 wall materials re-triangulated by the 1 mm shell quantum, so the reader draws 1,638,235
  triangles where the generator drew 1,706,247 (-4.0 %, sliver triangles: INSTR-2 1.3).

### 7.2 Objects (one per L2 tile)
| Item | Value |
|---|---|
| objects | 24 (25 L2 tiles; one tile holds no building) |
| bytes, brotli-11 whole object | 1,144,092 (raw O3I 3,534,237) |
| per chunk brotli-11 + table instead | 1,149,696 (+0.5 %): whole-object brotli kept |
| by type (per-chunk brotli) | FACD 626,462, BSHL 495,222, FMAT 14,600, IDS 5,732 |
| native brotli decode, all 24 (node) | 16.8 ms |
| buildings | all 1,177 (no zone since WEB-4) |

### 7.3 Quantisation (quant_check.mjs over the 24 objects; budget from section 4 set before measuring)
| Item | Float32 (INSTR-2 hook) | Quantised |
|---|---|---|
| GPU bytes, all Fells facades | 127,813,028 | **62,657,926 (0.49x)** |
| vertices | 3,379,819 | 3,096,388 (exact weld) |
| draw meshes | 920 | 1,790 (874 meshes split into a Float16-uv and a Float32-uv part; 499,458 vertices keep Float32 uvs) |
| max position error | 0 | 1.221 mm (budget 2.0) |
| max normal error | 0 | 0.369 deg (budget 1.0) |
| max uv error | 0 | 4.883e-4 repeats (budget 1/2048 = 4.883e-4: the half-float spacing in [1, 2)) |
| index | Uint32 | Uint16 except 6 meshes (> 65,535 vertices) |
**The ~40 MB target is not met**: 62.7 MB for all 1,177 buildings. INSTR-2's 95 MB / 40 MB (ESTIMATE) covered 843 buildings;
scaled to those, about 45 MB (ESTIMATE). Against the BAKED facades the gain is small: the WEB-5 L2 GLBs held the facades
in about 74.8 MB (88.1 MB of L2 GLB minus 13.35 MB of non-facade L2), already uint16/int8 and welded; the quantised
expansion is 62.7 MB (-16 %). Whole-Fells L2 on the GPU: 88.1 MB baked -> 76.0 MB (13.35 + 62.66), against 141.2 MB with
the unquantised hook. Not done (each measured or deduced, none applied): Uint16 x3 positions (-6.2 MB, but ANGLE converts
3-component 16-bit formats on D3D11 and some Vulkan GPUs, DEDUCED); octahedral normals with a shader patch (about -6 MB);
dropping normals for flat shading is NOT possible: three r147 uses the normal attribute for the shadow normal bias
(DEDUCED from the shader chunks), so walls would receive shadows differently; instancing repeated elements (unmeasured).
Per tile (node): expansion median 81 ms (max 234), quantisation median 98 ms (max 164).

### 7.4 Browser (own serve.py; cold = first load on a fresh port)
| View | Bytes (net) | First frame | View complete | Facade GPU (S.gpu) | All-mesh GPU | Draw calls |
|---|---|---|---|---|---|---|
| Overview, baked (WEB-5 tiles) | 3.34 MB | 47 ms | 103 ms | 0 | 6.71 MB | 37 |
| Overview, INSTR-3 | 3.33 MB | 49 ms | 110-116 ms | 0 (L0/L1 only) | 6.71 MB | 37 |
| Pendry front, baked | 11.35 MB | 54 ms | 237 ms | (in tiles) | 16.18 MB | 90 |
| Pendry front, INSTR-3 quantised | 9.03 MB | 51-72 ms | 681-867 ms | 8.67 MB | 14.57 MB | 99 |
| Pendry front, INSTR-3 Float32 (?fq=0) | - | 44-55 ms | 385-597 ms | 18.03 MB | 23.92 MB | 84 |
| Street 1, baked | 12.92 MB | 51 ms | 261 ms | (in tiles) | 33.59 MB | 280 |
| Street 1, INSTR-3 quantised | 6.93 MB | 43-52 ms | 781-949 ms | 21.46 MB | 30.13 MB | 434 |
- Content-Encoding: the objects arrive brotli-encoded and the browser decodes them (encodedBodySize 33,923 ->
  decodedBodySize 105,740 for one object); no fallback used. With `serve.py --no-br`: the L2 tiles fail closed with the
  message above, the L1 parents stay drawn (Chrome 157 has no brotli DecompressionStream).
- Worker per tile (4 workers): container check 0.3-3.0 ms, expansion 44-323 ms, quantisation 33-195 ms; the expansion
  dominates view-complete (0.7-0.95 s against 0.24-0.26 s baked). The four workers share the cores with the page; one
  worker was 0.73 s for the Pendry view, four 0.58-0.87 s.
- fps (?bench=10, Street 1): 143.7 INSTR-3, 136.6 baked: both at the 144 Hz display cap.
- Same-camera screenshots (research/places/instr3/shots/): pixels differing by more than 24 (of 255) in any channel,
  view area without the bars:
  | Pair | > 24 | mean abs | PSNR |
  |---|---|---|---|
  | Overview baked vs INSTR-3 (05, 06) | 0 | 0.0 | identical |
  | Pendry baked vs INSTR-3 quantised (01, 02; mask 04) | 0.28 % | 0.36 | 42.3 dB |
  | Pendry INSTR-3 Float32 vs quantised (03, 02) | 0.22 % | 0.25 | 43.5 dB |
  | Pendry baked vs INSTR-3 Float32 (01, 03) | 0.21 % | 0.25 | 43.9 dB |
  | Street 1 baked vs INSTR-3 quantised (07, 08; mask 09) | 0.21 % | 0.67 | 41.9 dB |
  The differing pixels are single-pixel edges of window frames, the arch and wall outlines (masks 04, 09): the 1 mm
  shell re-triangulation and anti-aliasing, already present without quantisation (Float32 row). No element is missing
  or moved; the Pendry shows the portal arch and the 6 columns in 02 as in 01.
- First fix found by the shots: the L0/L1 massing colour (LookMean) is the median of the kept L2 look; with facades
  dropped it turned grey (overview 8 % of pixels changed). The dropped facade triangles now still feed LookMean, and the
  materials.json is byte-identical to WEB-5.

### 7.5 Site size (served: one copy of the tiles; <data>/instr3/site_sizes.json)
| Part | WEB-5 site | INSTR-3 site |
|---|---|---|
| L0 + L1 | 3,405,201 | 3,405,201 (identical files) |
| L2 tiles (GLB + zlib) | 28,486,709 | 7,522,000 (non-facade) |
| facade objects | - | 1,144,092 |
| materials (WebP) | 7,517,512 | 7,517,512 |
| three.js + reader + credits + index | 924,373 | 1,033,964 (incl. instr/ 99,771) |
| **total** | **40,333,795** | **20,622,769 (-49 %)** |
| on disk (tiles twice: files + packs) | 72.2 MB | 31.6 MB |
Against the INSTR-2 estimate (33.2 MB -> about 14.1 MB, from WEB-1): the baseline grew (WEB-5 40.3 MB: Mapillary facts,
plaza paving, more texture), the non-facade L2 is still GLB + zlib (7.5 MB; the estimate assumed mesh v2 + brotli for all
L2, 3.07 MB with facades), and all 1,177 buildings carry records (843 in the estimate).

### 7.6 Flags-off identity and tests
- The same build without `--facade-truth` gives the WEB-5 build id 0f8838ac77c1fd03; every file equals the WEB-5 site
  except reader.js (diff -rq). The facade path in reader.js runs only for an index with `facades` and `requires`.
- compiler/tests/test_instr3.py and the regression suites: see handoffs/INSTR-3-final.md.

### 7.7 Residuals
- GPU memory 62.7 MB, not about 40 MB (7.3). View complete is 3-4x slower than baked at street level (expansion in
  workers); first frame is unchanged.
- The truth dump (compiler/instr/facade_dump.py, a measurement harness that wraps the adapter) is the build input for
  the shells: production needs an opt-in adapter export. The build pins it to the level (layout identity + per-material
  triangle equality), so a stale dump cannot ship.
- The reader skips the ancillary IDS chunk and so does not verify its payload digest; the scanner verifies it.
- 4 % fewer triangles than the generator (1 mm shell quantum slivers); visual check above.
- Cloudflare behaviour (section 6) unverified; a host without `Content-Encoding: br` breaks L2 in Chrome 157.
- Chunked city pipeline (chunks.stitch) does not pass facades yet (assemble accepts them; the city truth dump per chunk
  is not wired).
