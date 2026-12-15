# INSTR-1 final hand-off (2026-12-14): byte-tight instruction format, designed and measured on Fells Point

Design and all numbers: research/places/instr1/DESIGN.md (labels per AGENTS.md). Prototype: compiler/instr/
(codec, container, mesh, grid, records, measure, decode.mjs). Tests: compiler/tests/test_instr1.py (20 tests, OK).
Outputs: <data>/instr1/ (measure.json, node_decode.json, fells_v0.o3i, chunks_l2.bin/.json; 16 MB).
Nothing committed; no existing module changed.

## Evidence (LOCAL-MEASURED)
- v0 L2 instruction file: 3,288,770 B vs WEB-1 L2 tiles 22,272,083 B (6.8x); 8.8 vs 59.4 MB/km2. Codec alone (all L2
  stored, UV kept): 6,460,179 B (3.4x). Facade records 661 KB + building prisms 83 KB replace 72.8 % of L2 triangles.
- Round trips: facade layout JSON bytes identical after decode; meshes bit-exact in canonical form, max dev 0.50 mm;
  prisms vs release max 4.17 mm; grid exact; cross-process rebuild same sha256 (d4c005ad...4e094ccd).
- Node reader: whole v0 verified + decompressed + decoded in 61-71 ms (load 4-9). Python mesh decode 136-187 ms; Python
  records decode 0.77-0.80 s.
- Entropy (node, L2 chunks): brotli-11 -8 % vs zstd-19, deflate-9 +6.5 %; trained dict 0-12 %.
- Found and fixed in the prototype: a deflate tail-bit flip decoded to identical raw bytes and escaped the raw digest;
  the stored-bytes CRC32 per chunk now catches it (test flips every byte).

## Assumptions
Area 0.375 km2 (region bbox). Building prisms measured against the release, not the adapter's lidar-corrected shells.
The FACD records include zone buildings (WEB-1 layout file), so fells_v0.o3i is NOT publishable.

## Open questions (owner, AskUserQuestion-ready in DESIGN.md section 8)
Replace or complement the demo tiles (default: complement); which entropy stage (default: deflate-raw); stable ids in
public files (default: (class, source, key) records as an ancillary chunk).

## Not done / residuals
Facade expansion cost UNMEASURED in both languages (no JS port of Facades._build). Road ribbons, ground polygons, roofs
and markings are not parametrised (55 % of v0 bytes). The 1 m terrain grid has p99 142 mm at kerb breaks. No browser
measurement, no meshopt/Draco comparison (install not authorised). measure.py hard-codes the cv9 and web1 paths.
The denylist/zone scan is not wired into the writer.

## Exact continuation
Cheapest next experiment: time Facades.generate(layouts=records) with the WEB-1 flags over the 1,177 records and compare
per-building triangle hashes with the WEB-1 build (DESIGN.md section 7). Then port the emission to JS with Python test vectors.
