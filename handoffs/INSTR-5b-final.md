# INSTR-5b final hand-off (2026-12-15), verifier, nothing committed
Detail: research/places/instr5/VERIFY.txt. Shots: research/places/instr5/shots/01-10. Raw: <data>/instr5/shots_raw/,
<data>/instr5/browser_verify.json. Capture sink + diff scripts lived in the session scratchpad (not kept; method in VERIFY).

Done: format-2 site loaded in Chrome 157 (same window/DPR as INSTR-4) at the 5 INSTR-4 cameras, 1 cold load each on a
fresh serve.py port (br), canvas captured via O3E_STATS.shot, diffed against INSTR-4 all_objects raw PNGs.
Result: PASS. > 24 px: 0 / 0 / 0 / 0 / 0.0002 % (Pendry, overview, Street 1, terrain, road); Pendry and Street 1
bit-identical; 0 console errors; GPU bytes, triangles, draw calls equal INSTR-4; object requests 14/8/18/8/20 -> 9/8/12/8/14.
Wire bytes (cold, back to back) -1.2 to -2.5 %; S.netBytes shows +0.5 to +13.8 % because it counts each worker's module
imports once per worker (cache hits): measurement bug, not a regression.

Findings for the coordinator:
1. DESIGN_NOTES 6.4 continuation hashes are the reader's rewritten (rounded, eye-lifted) URLs; using them shifts L2 views
   (4.5-11.6 % px > 24). Correct inputs listed in VERIFY.txt (WEB-4 Pendry camera, index.json start views).
2. S.netBytes should sum only entries with transferSize > 0 (or dedupe by URL).
3. tile_worker.mjs imports facade decoders on L0/L1-only views (+5 requests, ~97 KB DEDUCED); lazy import would fix it.
Open: view-complete differences are within single-load noise; no benchmark run. Residual 550-580 px (<= 9 levels mostly)
on 3 views: HYPOTHESIS GPU noise, not investigated.
Processes: all own serve.py/sink pids stopped (<data>/instr5/verify_http*.pids); own tabs closed.
