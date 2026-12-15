# INSTR-2 final hand-off (2026-12-14): facades expanded in the reader, smallest codec, privacy gate in the writer

Design and every number: research/places/instr2/DESIGN_NOTES.md (labels per AGENTS.md). Nothing committed or
published. Nothing changed in compiler/web, compiler/adapters or existing compiler/instr modules (additive only).

## Done (code)
- compiler/instr/js/facade_expand.mjs: a port of the generator's facade emission (style o3e-facade@1).
  compiler/instr/js/o3i_facade.mjs: records, BSHL and tile expansion. js/reader_hook.mjs: three-ready arrays.
  js/expand_file.mjs (node): the read-time check. js/facade_check.mjs: fidelity. js/o3a.mjs + o3a_bench.mjs:
  codec study. js/facade_tables.json: pinned tables.
- compiler/instr/facade_dump.py: truth harness. facade_tables.py: table export. shell.py: BSHL. mesh2.py:
  parallelogram mesh codec. facade_file.py: writer with zone gate, read-time scan and atomic rename. measure2.py:
  Fells driver.
- compiler/tests/test_instr2.py: 14 tests, OK (fail-first: zone-private record refused at write; refused by the
  read check with the gate bypassed; a geometry-only zone hit is caught; a corrupted file is refused; 2 mm record and
  1 % table injections are detected). test_instr1: 20 tests still OK.
- handoffs/INSTR-2-reader-hook.patch: proposed reader.js call site and build duties (NOT applied; WEB-3 owns those
  files right now).

## Evidence (LOCAL-MEASURED)
- Port against the generator: 1,177/1,177 buildings identical (1.68 M triangles, max 1.3e-5 mm). Node 2.08 s against
  Python 58.5 s.
- From the file: 843/843 equivalent (0 decision diffs, detail 0.07 mm, wall area within 5e-4). Decode + expand
  1.59-1.84 s per Fells; per tile median 61-80 ms, max 146-165 ms.
- Facade data 907,617 B with zstd-19 (816 KB with brotli). Zone: 334 held back, 0 hits on 1,225,088 expanded
  triangles.
- Codec on the 7.46 MB Fells corpus: brotli-11 3.127 MB (native 37 ms, brotli.js 336 ms), zstd-19 3.434 MB (fzstd
  53 ms), LZMA 3.063 MB, O3A 4.409 MB / 616 ms (rejected), mesh v2 + brotli 3.070 MB, per-type bound 2.876 MB.
- D: Fells site about 14.1 MB against 33.2 MB (WEB-1); L2 8.2 MB/km2 against 59.4 MB/km2.

## Downloads
fzstd 0.1.1 (MIT, 20 KB tgz) and brotli 2.2.0 (MIT per metadata, no LICENSE file in the tarball, 581 KB tgz), both
from registry.npmjs.org with sha512 checked. They are in <data>/downloads/instr2/<name>/ and were run only under the
node permission model with read-only allow-lists. Total 2.9 MB.

## Assumptions
- The 1 mm shell quantum is visually equivalent (wall surface within 0.5 mm).
- Fells stored groups are WEB-1's hard-patch tiles.
- City detail is 0.3-0.6 of Fells (web1 PLAN).
- R2/Pages keeps a stored br encoding (HYPOTHESIS, unverified).

## Open questions (owner)
1. Delivery: (a) one HTTP object per tile chunk with native brotli; the host behaviour must be verified (default).
   (b) Range-read packs plus brotli.js (171 KB gzip once). (c) zstd + fzstd (+10 % bytes).
2. GPU memory: quantise the expanded facades (about 40 MB instead of 95 MB per Fells, ESTIMATE) before the demo?
   (default yes)
3. Next size lever: parametric roads, roofs and ground (58 % of L2 bytes) rather than further entropy work? (default
   yes)

## Residuals
- FINDING for WEB-3: in the working-tree facade.py, `self._frame` shadows the method `Facades._frame`, and the adapter
  build crashes in `_emit`.
- The adapter does not export shells (production needs an opt-in export).
- The WEB-2 blend band and fade variants are not in FMAT or the gate.
- No per-building digest ties BSHL to FACD.
- mesh v2 has no JS decoder yet.
- Nothing was measured in a browser.
- <data>/instr2/tmp/truth (261 MB) is a deletable cache; run_dump.sh rebuilds it in about 4 min from a HEAD copy.

## Exact continuation
Wire the hook after WEB-3 lands:
1. Adapter opt-in shell export, then facade_file.write_file per L2 cell in build.py, dropping the facade triangles
   from the GLB.
2. Quantise the hook output.
3. Measure in a browser.
4. Add a JS decoder for mesh v2.
5. Run the dictionary-transport experiment.
