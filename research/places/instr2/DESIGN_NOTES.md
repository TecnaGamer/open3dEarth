# INSTR-2: browser-side facade expansion from layout records, smallest entropy stage, privacy gate in the writer

Role: implementer and designer. Nothing committed or published. Labels per AGENTS.md. Owner answers being acted on
(requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md, "after INSTR-1"): replace the baked facades with
instruction files that the reader expands; use the smallest achievable compression; ship stable ids in an ancillary
chunk; public files must pass the zone scan inside the writer.

Inputs (read only): the cv9 release, the WEB-1 open-only adapter flags (`web1/build_open.sh`), the INSTR-1 v0 file,
and the owner's denylist (pinned, loaded through `compiler/web/zone.Zone.load`; only counts are reported).
Machine: node 22.23.5, Python 3.14, load average 2 to 6 (a BeamNG lane runs alongside), so all times are noisy
LOCAL-MEASURED ranges. Outputs: `<data>/instr2/` (file, results, run_dump.sh; `tmp/truth` is a 261 MB cache that can
be deleted).

## 0. Headline
- **The JS port of the generator's facade code reproduces the generator exactly.** All 1,177 Fells buildings match
  (1,677,485 triangles): same vertex and triangle counts, same indices, positions within 1.3e-5 mm, normals within
  9e-16, UVs within 1e-8. Expansion takes 2.08 s in node against 58.5 s for the generator's own Python `_build`
  (median 1.0 ms against 37 ms per building). LOCAL-MEASURED.
- **From the instruction file**: 843 public buildings (334 held back as massing by the zone rule), facade data
  **907,617 B with zstd-19, or 816 KB with brotli-11**. That covers FACD 494 KB, BSHL wall shells 388 KB, FMAT 14 KB
  and IDS 6 KB. The decoded file expands to 1,225,088 triangles. Every building is equivalent to the generator: zero
  element-decision differences, detail geometry within 0.07 mm, and wall area within 5e-4 (the 1 mm shell quantum).
  Node decode + expansion of the whole file takes 1.59 to 1.84 s (per 128 m tile: median 61 to 80 ms, max 146 to
  165 ms).
- **Smallest practical entropy stage: brotli-11 per chunk.** On the whole Fells v1 corpus (217 chunks, 7.46 MB raw)
  the results are: brotli-11 3.127 MB, zstd-19 3.434 MB (+9.8 %), LZMA 3.063 MB (-2.0 %). The custom value-level
  arithmetic coder (O3A, built and measured) came to 4.409 MB (+41 %) and 616 ms decode, so it is rejected. Mesh v2
  (parallelogram prediction) brings brotli to 3.070 MB (-1.8 %). Even a whole-area per-type dictionary could only gain
  6.3 % more.
- **End to end (D)**: the Fells site with facades from records is about **14.1 MB, against 33.2 MB for WEB-1** (L2 drops
  from 22.27 MB to 3.07 MB). The other parts are L0/L1 3.37 MB, materials 6.81 MB, three.js 0.74 MB and reader code
  about 0.08 MB. Per km2 of L2: 8.2 MB, against 59.4 MB. ESTIMATE built from measured parts; no browser measurement.

## 1. Part A: the reader-side facade expander
### 1.1 Invariant and the one authority
Root invariant: **the reader draws exactly what the generator drew, from the same decided record.** The generator
already splits facades into LAYOUT (decisions, probes of ground, lanes and mass) and BUILD (`Facades._build(segs,
layout, supplied=False)`: the mesh made from the record alone). With supplied=False the build runs no probe
(DEDUCED from the code: `_emit`, the element builders and `_wall_pieces` read only the record, the segment and the
atlas tables). So the reader port covers BUILD only. The generator stays the single authority for every placement
decision. A record in a file has already been admitted. The reader never re-decides it.

What BUILD needs besides the record (all now in the file):
1. **The wall segments.** Record `walls[i]` corresponds to segment `i`, because `_layout` writes one wall per segment
   in order (checked on all 1,177: equal counts). The segment frame is the record's plane (n to 1e-7, d to 0.1 mm).
   The segment's released triangles are carried in the new BSHL chunk.
2. **The rest-wall and steep-roof soups** of the building (released triangles). These are in BSHL as well.
3. **The material library's per-building choices** (`matlib.LibOut`: wall palette to library material, slate roof or
   not). They depend on the generator's `info` (family), which is not in the record, so they ship as FMAT. FMAT also
   carries the library's stone repeat and `uv_scale`.
4. **Tables**: atlas cells, wall repeats, stone cells and constants, exported from the adapter by
   `facade_tables.py` into `js/facade_tables.json` (9,285 B, sha256 2e71aaaa...ede272, style o3e-facade@1). A reader
   should refuse tables whose digest differs from the one its expander was tested with (hook: `tables_sha256`).

### 1.2 Port: `compiler/instr/js/facade_expand.mjs` (57 KB raw, 15.6 KB gzip)
This is a line-by-line port of: `_build` (supplied=False), `_emit` and every element builder (reveals, modelled and
arched frames, archivolt, portal infill, voussoirs, keystone, surround, column, balconette, oriel, balcony, stoop,
shutter, cornice, jack arch, hood, awning, band, console), `_wall_pieces` with `_lift`/`_affine`, Region, Segment,
`_chain_phase`, `Out.quad/box/_emit`, the library renaming and stone planar UV, and the soups
(`face_normals` + `corner_uvs`). Python-semantics helpers are pinned: truthiness of {} and [], dict `get` defaults,
banker's `round`, `numpy.linspace`, tuple sorting, and a 3x3 LU with partial pivoting for `np.linalg.solve`.

### 1.3 Fidelity (LOCAL-MEASURED; `facade_check.mjs`, truth from `facade_dump.py`)
The truth is the generator's own run (adapter build with the WEB-1 flags, from a clean `git archive HEAD` copy).
`facade_dump.py` wraps `Facades._building/_build/generate` and records each building's inputs and its output per
material. The layout records it captured are byte-identical to WEB-1's `facade_layouts.json` (1,177 of 1,177).

| Mode | Buildings | Result |
|---|---|---|
| exact: the generator's float segments | 1,177 | 1,177 identical counts and indices; max dP 1.3e-5 mm, dN 8.9e-16, dUV 1.0e-8; 1,163 equal per-building sha256 at 0.1 mm (14 differ by rounding at the boundary) |
| format: record plane + segments quantised to 1 mm | 1,177 | 0 element-decision differences, 0 detail count differences, detail max 0.073 mm |
| file: decoded from `fells_facades_v1.o3i` | 843 | equivalent: 0 decision diffs, detail max 0.070 mm, wall area max 0.070 m2 (rel <= 5e-4) |
| fail-first: one window moved 2 mm in a record | 1,177 | exactly that building fails (dP 1.998 mm) |
| fail-first: every wall repeat changed by 1 % | 1,177 | all fail (UV) |

Wall pieces are re-triangulated when the shell is quantised: sliver triangles appear or disappear at the clip and
merge tolerances, so vertex order and count differ in 478 of 927 wall materials. That is why the format and file
modes compare decisions, detail geometry exactly, and wall *area*. The tolerance is physical: an outline edge moves by
at most q/2, so |dA| <= 5e-4 of the area at q = 1 mm (DEDUCED). At q = 0.1 mm every building passes the strict 1e-4
area check (max 0.011 m2), but BSHL grows from 388 KB to 504 KB (+30 %). **1 mm was chosen.** The wall surface lies
<= 0.5 mm from the generator's, which is invisible at street distance.

### 1.4 Cost (LOCAL-MEASURED, node 22, best of 3)
| Item | Value |
|---|---|
| Expansion, all 1,177 buildings (exact inputs) | 2.08 s total; median 1.03 ms, p95 4.6 ms, max 27 ms per building |
| The generator's Python `_build` (same buildings) | 58.5 s; median 37 ms (whole `_building` incl. layout: 105 s) |
| Whole file: verify + decompress + decode + expand (843 buildings) | 1.59 to 1.84 s; payload 15 to 19 ms; per tile median 61 to 80 ms, max 146 to 165 ms |
| Reader hook incl. packing into typed arrays per material | 2.5 s per Fells, max 260 ms per tile |
| GPU arrays for the 843 buildings (f32 position, normal, uv; u32 index) | 95.5 MB (1.23 M triangles, 4 vertices per quad, unshared) |
| Node heap at the end of a whole-file expansion | 120 to 164 MB |
**Read for "instant"**: expand tile by tile in a worker, nearest tiles first. 61 to 165 ms per Fells tile is a few
frames per tile. A whole Fells at once is 1.6 to 2.5 s. **GPU memory is the weak spot.** WEB-1's L2 GLBs held all
groups in 67.8 MB with uint16-quantised positions. Quantising the expanded output to 16-bit tile-relative positions
plus octahedral normals would bring facades to about 40 MB (ESTIMATE). Not done.

### 1.5 Wiring hook (not applied: compiler/web is being edited by WEB-3)
`js/reader_hook.mjs` `facadeMeshes(FACD, BSHL, FMAT, tables, origin)` returns per material Float32 position, normal
and uv (library `uv_scale` applied, as `LibOut.arrays`) plus a Uint32 index, in the reader's three.js frame, relative
to the origin. It is meant for a module worker. The proposed reader.js call site and the build-side duties are in
`handoffs/INSTR-2-reader-hook.patch`. On the build side: drop the adapter facade triangles of buildings with public
records from L2, and write the per-cell facade fragment with `facade_file.write_file`. The clean source of the shells
is an opt-in adapter export next to `facade_layouts.json`. Today `facade_dump.py` captures them by wrapping.

## 2. Part B: the smallest entropy stage
Corpus: every chunk of the INSTR-1 v0 file except FACD/BLDG (stored meshes with UV, META, ATTR), plus the INSTR-2
facade chunks (FACD, BSHL, FMAT, IDS). That makes 217 chunks, 7,458,125 B raw. Each chunk is compressed on its own,
because a reader fetches chunks by range. All numbers LOCAL-MEASURED (`o3a_bench.mjs`, `results/codec_bench_*.json`).

| Stage | Bytes (Fells) | vs brotli-11 | Decode, whole corpus |
|---|---|---|---|
| deflate-9 (raw) | 3,605,677 | +15.3 % | 17 to 19 ms native |
| zstd-19 / zstd-22 (window 2^24) | 3,434,412 / 3,433,644 | +9.8 % | 11 to 14 ms native; **fzstd JS 53 ms** |
| **brotli-11 (window 2^24)** | **3,126,776** | 0 | 37 to 40 ms native; **brotli.js 336 ms** |
| LZMA (raw LZMA1, preset 9e, lc1 lp0 pb0; Python) | 3,063,277 | -2.0 % | not measured in JS (no decoder) |
| O3A custom value-level arithmetic coder (`js/o3a.mjs`) | 4,408,612 | +41 % | 616 ms (JS) |
| mesh v2 (parallelogram prediction) + brotli-11 | 3,069,751 | -1.8 % | 37 ms native |
| mesh v2 + zstd-19 | 3,375,484 | +8.0 % | 12 ms native |
| Bound: one brotli-11 stream per chunk type for the whole area | 2,875,796 | -8.0 % | (dictionary or cross-chunk bound) |

Findings:
1. **O3A** codes each varint as its bit length (a 6-bit tree with previous-value and same-index-sibling contexts),
   then adaptive top and sign bits, with direct middle bits. It is exact (tested, and it refuses a flipped byte) but
   loses badly. The procedural meshes and records repeat long delta patterns (kerb profiles, repeated window
   records) that LZ matches capture, and an order-1 value model does not. A context-mixing coder with a match model
   would need several models mixed per bit. In JS that is about 1 to 3 MB/s (ESTIMATE), which is seconds per Fells
   and far over the 300 ms target. **Not pursued.** Decoder-size arithmetic is moot: it is 1.28 MB *larger* per Fells.
2. **LZMA** is the only generic stage that beats brotli, by 2.0 %: about 63 KB per Fells, 168 KB per km2, 10 to 21 MB
   per city (63 to 126 Fells-equivalent km2, web1 PLAN). Its JS decoder (about 10 KB gzip, ESTIMATE, none downloaded)
   would pay off per session, but it adds code and an unmeasured decode speed. **Deferred.**
3. **Mesh v2** (`mesh2.py`, exact round trip on all 217 chunks; Python decoder only so far) gives -1.8 % under brotli
   and -1.7 % under zstd. The gain is small because LZ already captures most of the repetition.
4. **Cross-chunk redundancy** is worth at most 8.0 % in total (the bound row): 6.3 % beyond mesh v2's per-chunk
   brotli. A per-type trained dictionary could take part of it. In a browser that means either a JS brotli/zstd
   decoder with dictionary support (not checked) or HTTP Compression Dictionary Transport (HYPOTHESIS: browser and
   Cloudflare support not verified). **Next experiment.**
5. **Delivery**: brotli is free (0 decoder bytes, native) only when each chunk is its own HTTP object with
   `Content-Encoding: br`. It is a HYPOTHESIS that R2/Pages serves a stored br encoding untouched; verify first.
   Range reads into packs need a JS decoder. brotli.js is 892 KB raw / 171 KB gzip because of the 120 KB static
   dictionary, and decodes Fells in 336 ms. fzstd is 8.4 KB / 3.9 KB gzip and decodes in 53 ms, but zstd is 10 %
   larger. Decoder-size arithmetic for a pack reader: brotli saves 0.31 MB per Fells (0.82 MB/km2) over zstd. A
   first view that touches more than about 0.2 km2 of L2 already repays the 171 KB decoder (DEDUCED).
   **Recommendation: brotli-11 per chunk.** Serve it native-encoded per object if the host keeps the encoding
   (verify), else ship brotli.js and decode in a worker. Keep the codec id in the chunk table, so zstd/fzstd remains a
   switch.

Baltimore per tile (ESTIMATE, scaled from Fells): an L2 tile averages 123 KB brotli at Fells (3.07 MB / 25 tiles),
so 37 to 74 KB at city detail (0.3 to 0.6 of Fells, web1 PLAN). Decode per tile: native brotli about 1.5 ms,
brotli.js about 13 ms, fzstd about 2 ms. Facade expansion is 61 to 165 ms per Fells-density tile and dominates.

## 3. Part C: the zone gate in the writer (`compiler/instr/facade_file.py`)
THE rule is the WEB-1 rule (`compiler/web/zone.py`, `build.cut_region`): a building whose released footprint, grown
by FOOTPRINT_PAD_M = 3 m, meets Z is public massing only. It may then have no FACD, BSHL, FMAT or IDS record.
Mechanism (one owner: `facade_file`; Z and the footprints come from the same `Zone` and release the site build uses):
1. `select_public` holds such buildings back (and any building without a released footprint: fail closed).
2. The **write gate** `zone_gate` refuses any record of a held-back building before a byte is written
   (`ZoneRefusal`; messages carry no coordinates).
3. The **read-time check** `scan_file` decodes the written file with the reader's own JS code
   (`js/expand_file.mjs`), expands every building and refuses on two conditions: any expanded triangle meets Z
   (`Zone.tri_hits`: closed triangles, slivers included), or any record's building is private. `write_file` writes
   to `<name>.staging`, runs the check and only then renames atomically. On refusal the staging file is deleted.
Fells (real denylist): 843 public buildings, 334 held back (WEB-1 drew 326 as zone base; the 3 m pad adds 8 row
neighbours). The scan found 0 hits over 1,225,088 expanded triangles, in 3.0 s for write and scan.
Fail-first tests (`compiler/tests/test_instr2.py`, 14 tests, OK; INSTR-1's 20 tests still OK):
- a zone inside one building: refused at write, nothing written, no staging file left. The held-back set equals an
  independent shapely check, and row-house neighbours are held back too. The public subset writes.
- the same with the write gate bypassed (`force_unsafe_for_test`): refused by the read check, and no file is left.
  A file written raw (past every writer) is refused by `scan_file`.
- a 5 cm zone that meets no footprint but does meet one expanded facade triangle: refused by the geometric scan alone.
- a corrupted file: refused (container CRC/digest).
Not covered: the WEB-2 blend band (buildings drawn as massing with probability p(d)) is a site-look choice made in
`compiler/web/build.EdgePlan`. The writer must receive EdgePlan's massing set as extra held-back buildings, and the
fade variants (`~e<k>`) need a per-building fade level in FMAT. Neither is wired. Inside-zone "plausible generic
detail" (owner decision after WEB-2) is the WEB-3 rule. When it lands, it changes what may be drawn inside Z, but it
must keep this gate: no observed or private fact in any record for a zone building.

## 4. Part D: end-to-end size of the Fells demo site (ESTIMATE from measured parts)
| Part | WEB-1 site | With facades from records |
|---|---|---|
| L2 | 22,272,083 (GLB + zlib) | 3,069,751 (stored groups mesh v2 + FACD/BSHL/FMAT/IDS + ATTR/META, brotli-11) |
| L0 + L1 | 3,369,687 | 3,369,687 (unchanged; the same codec would shrink them, not measured) |
| Materials (WebP) | 6,811,056 | 6,811,056 |
| three.js + reader + credits | about 0.79 MB | about 0.79 MB + facade reader 25 KB gzip (+171 KB gzip brotli.js if not native) |
| **Total** | **about 33.2 MB** | **about 14.1 MB (14.2 MB with brotli.js)** |
L2 per km2: 8.2 MB against 59.4 MB. City L2 (63 to 126 Fells-equivalent km2): 0.52 to 1.03 GB against 3.7 to 7.5 GB.
Caveats:
- The stored groups are WEB-1's (hard zone patch). The 8 extra held-back neighbours need massing geometry, a few KB.
- Not measured in a browser: first view and frame times.
- Roads (839 KB), roofs (495 KB) and ground (439 KB) are still stored meshes: 58 % of the L2 bytes. They are the next
  size lever (parametric layers), far larger than any entropy stage.

## 5. Downloads (owner-authorised tools; each in its own directory under `<data>/downloads/instr2/`)
| Name | Source | Licence | Size | Check | Use |
|---|---|---|---|---|---|
| fzstd 0.1.1 | https://registry.npmjs.org/fzstd/-/fzstd-0.1.1.tgz | MIT (LICENSE in package) | 20,277 B tgz (65 KB unpacked) | sha512 registry integrity OK | zstd JS decode speed/size; run only under `node --experimental-permission` with read-only allow-lists |
| brotli (foliojs) 2.2.0 | https://registry.npmjs.org/brotli/-/brotli-2.2.0.tgz | MIT (package metadata; no LICENSE file in the tarball) | 581,039 B tgz (2.2 MB unpacked) | sha512 registry integrity OK | brotli JS decoder speed/size, same sandbox |
| npm metadata (2 JSON) | registry.npmjs.org/<pkg>/latest | n/a | 4.3 KB | | sizes before download |
Total 2.9 MB. Nothing was installed, and nothing is vendored into the repository. If brotli.js is adopted, the
missing LICENSE file must be resolved first (MIT per its metadata; take the licence text from the upstream repository).

## 6. Failure cases (handling)
| Case | Handling |
|---|---|
| Record walls and shell segments differ in number | refused by both shell decoders |
| Record and shell from different builds (feature order) | FACD, BSHL and FMAT must come together per tile; counts are cross-checked; a mixed pair would decode wrong geometry. **Residual**: no per-building digest ties BSHL to FACD. Proposed: put sha256[:8] of each record in BSHL |
| Tables drift (adapter style changes) | tables sha256 and style_version are pinned; the fidelity check fails on any table change (fail-first test) |
| WEB-3 edits the adapter | the expander ports HEAD (style o3e-facade@1). Any change to emission code needs a re-export of the tables, a re-port and a rerun of `facade_check.mjs` against a new truth dump |
| Private building leaks | write gate + read-time scan of the decoded file + atomic rename (tested) |
| Corrupt or truncated file | container CRC/digests (INSTR-1) before any expansion |
| JS numbers | all varints < 2^53; records integers stay below 2^52 (enforced by the codec) |

## 7. Residuals
- **FINDING for WEB-3**: in the working-tree `compiler/adapters/beamng/facade.py`, `Facades.__init__` sets
  `self._frame = None` (or `rel.frame`), which shadows the method `Facades._frame`. The adapter build crashes in
  `_emit` with "'NoneType' object is not callable" on the first modelled window. For that reason the truth was
  produced from a clean HEAD copy.
- The adapter does not export shells; production needs an opt-in export (`facade_dump.py` is a measurement harness).
- GPU memory of the expanded facades (95.5 MB per Fells): quantise and drop normals (section 1.4).
- WEB-2 blend band and fade variants are not carried by FMAT (section 3).
- mesh v2 has no JS decoder yet (the gain is 1.8 %). LZMA and the dictionary transport are unmeasured in a browser.
- No browser measurement of anything in this task.

## WEB-4 update (2026-12-14)
The zone-gated writer is OFF by default since WEB-4 (owner: the house is a normal building; only the street address stays out of
public text): `write_file(..., zone=None)` writes every building and runs the denylist TEXT gate (`deny=`, FoldedDenylist on every
chunk payload and decoded record) instead; passing a Zone restores the gate below. measure2.main() defaults to no zone.
See research/places/web4/DESIGN_NOTES.md.
