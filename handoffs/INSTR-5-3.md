# INSTR-5 checkpoint 3 (2026-12-15)
- Format-2 build OK first run (d52b2296f95aa85b, before the JS walk speed-up): 0 GLB, 33 objects o/ = 4,706,571 B
  (INSTR-4 f/ + g/ 5,207,833 B: -9.6 %), site 13,294,964 B (INSTR-4 13,784,732). Identity 929,250 tris, 0.5 mm,
  0 normal diffs, uv exact, GPU 3.51 mm max; facade identity 1,177 buildings; obj_check 920 facade + 461 geo meshes.
- All suites passed (<data>/instr5/tests.log): instr5 24, instr4 24 (format-1 id unchanged), instr3 20, instr2 14,
  instr1 20, web1 19, web2_edge 13, web2_chunks 10, web3_jobs 18, web3_seed 12 (1 expected failure), web3_zone 21,
  web4 16, web5 17, city1 25, data2_plan 9, attr4 10, rules_coverage 22 passed.
- Flags-off: INSTR-3 bbc79b6e81c2217f and WEB-5 0f8838ac77c1fd03 rebuilt identical (sites deleted).
- Node per-tile (best of 3; <data>/instr5/bench_fmt{1,2}.json): L1 52.9 -> 94.5 ms with a Map-based walk; JS walk
  rewritten with CSR adjacency -> L1 45.2, L2 99.7 (v1 98.9), L0 3.4 (v1 4.1). Site rebuild + test_instr5 running
  (geo2_decode.mjs changed, so the pinned site files changed).
- Next: update size_budget.json build id, browser 5 cameras (capture sink <scratch>/i5/capture.py port 8799), notes 6-7,
  final hand-off.
