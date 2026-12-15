# INSTR-3 checkpoint 2 (2026-12-15)
Done since checkpoint 1:
- build.py (opt-in facade_truth / CLI --facade-truth), facades.py, scan.py (scan_facades, .mjs text scan), serve.py (.br ->
  Content-Encoding br, --no-br), reader.js (worker pool of up to 4, requires check, S.gpu, S.shot, ?fq=0, status keeps errors).
- LookMean fix: dropped facade triangles still feed the L0/L1 massing colour (materials.json now identical to WEB-5).
- Site <data>/instr3/site build bbc79b6e81c2217f (site.sh): 24 objects 1,144,092 B; served 20.62 MB vs WEB-5 40.33 MB.
- Flags-off build = WEB-5 build id 0f8838ac77c1fd03, only reader.js differs (<data>/instr3/tmp/site_flagsoff).
- Browser (Chrome 157, 2226x1125 CSS px, DPR 1.15): shots in research/places/instr3/shots (01-09); raw PNG in <data>/instr3/shots_raw.
  Pendry: net 9.03 vs 11.35 MB, vc 681-867 vs 237 ms, facade GPU 8.67 MB (f32 18.0 MB); Street 1: 6.93 vs 12.92 MB, GPU 30.1 vs 33.6 MB;
  overview pixel-identical; Pendry baked vs quantised: 0.28 % px > 24 (edges), PSNR 42.3 dB; f32 vs quantised 0.22 %.
  Host without Content-Encoding: Chrome 157 has no DecompressionStream('brotli') -> tiles fail closed with a clear message.
- compiler/tests/test_instr3.py: Quantiser, Serve, ScanObjects, BuildChecks pass (18); RealSite + regressions running (tests.sh).
Own PIDs: serve 8762 (baked) <data>/instr3/http_baked.pid, serve 8767 instr3 http_instr3.pid, capture sink 8763 capture.pid.
Remaining: test results, final site rebuild (reader.js copy), DESIGN_NOTES section 6/7, INSTR-3-final.md, kill own pids, close tab,
delete <data>/instr3/tmp intermediates (adapter_out already deleted; truth kept as cache for tests).
