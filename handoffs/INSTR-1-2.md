# INSTR-1 checkpoint 2 (2026-12-14)

Done: compiler/instr/{codec,container,mesh,grid,records,measure}.py + decode.mjs; compiler/tests/test_instr1.py (20 tests OK,
incl. every-single-byte corruption, all truncations, unknown major/flags/critical chunk, higher minor skip, node reader).
Measured (LOCAL-MEASURED, <data>/instr1/measure.json, node_decode.json): v0 file 3,288,770 B (web L2 22,272,083 B);
facade records 661 KB per tile zstd-19 (JSON 14.55 MB, bytes-exact round trip); building prisms 83 KB, max dev 4.2 mm;
terrain grid 1 m 160 KB but p99 142 mm at kerb breaks; codec-only all L2 groups with UV 6.33 MB zstd-19; brotli-11 -8 %
vs zstd-19, deflate +6.5 %. Node: verify + inflate + mesh decode of v0 in 61-71 ms (load 6-9).
Finding fixed: deflate tail-bit flips decoded to identical raw bytes and escaped the raw digest -> added per-chunk CRC32 of
stored bytes (entry bytes 20..24).
Remaining: cross-process determinism check (rerun dir), DESIGN.md, final handoff.
