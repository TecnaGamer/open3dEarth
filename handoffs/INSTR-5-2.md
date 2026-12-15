# INSTR-5 checkpoint 2 (2026-12-15, after "clear")

## Done since checkpoint 1
- GEO2 redesigned after measuring the first prototype (position topology alone: L1 +0.1 %, L2 +0.9 %, no gain; L1 has
  no normals/uv so its positions were already welded). Final GEO2 (compiler/instr/geom2.py, js/geo2_decode.mjs,
  FORMAT_V2.md 3): MRU-32 index codes, position references, breadth-first walk over the position mesh (parallelogram
  across the entry edge, uv from the entry triangle's same-position corner or barycentric over it, normal seam rule),
  streams grouped per tile.
- Per-tile brotli on the 33 INSTR-4 tiles (LOCAL-MEASURED, <data>/instr5/work/meas2.log): GEOM v1 4,051,232 -> GEO2
  3,551,222 B (-12.3 %): L0 63,733 -> 65,674 (+3.0 %), L1 1,286,637 -> 1,161,387 (-9.7 %), L2 2,700,862 -> 2,324,161
  (-13.9 %). Variants measured on the concatenated streams: MRU index -12 % (L1) / -7 % (L2) vs hwm; byte planes and
  interleaving worse than separate varints. Positions are the bulk (L1 747 KB, L2 935 KB of 3.55 MB).
- Synthetic tests (test_instr5 Codec2, JsIdentity2, Merge: 12) pass; test vectors regenerated.
- Real format-2 build started: `sh <data>/instr5/site.sh <data>/instr5/site` (log <data>/instr5/site.log).

## Remaining (exact continuation)
1. Check site.log; fix first-run issues; record served bytes; write research/places/instr5/size_budget.json
   {"o_objects_max_bytes": measured * 1.02}.
2. Run test_instr5 fully, then regressions in the background:
   `bash <data>/instr5/tests.sh test_instr5 test_instr1 test_instr2 test_instr3 test_instr4 test_web1 test_web2_edge
   test_web2_chunks test_web3_jobs test_web3_seed test_web3_zone test_web4 test_web5 test_city1 test_data2_plan test_attr4`
   + pytest test_rules_coverage; flags-off ids (WEB-5 0f8838ac77c1fd03, INSTR-3 bbc79b6e81c2217f) covered by test_instr4
   real build (same all-classes id 1232a65527d6716b) and the web5/instr3 tests.
3. Node per-tile decode+expand ms (tile_worker.decodeTileObject over the o/ objects) and GPU bytes.
4. Browser 5 cameras (instr4 DESIGN_NOTES 6.3) -> research/places/instr5/shots/.
5. DESIGN_NOTES section 6-7, handoffs/INSTR-5-final.md, hand-back.
