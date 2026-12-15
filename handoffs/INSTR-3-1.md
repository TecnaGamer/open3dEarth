# INSTR-3 checkpoint 1 (2026-12-15)
Done:
- research/places/instr3/DESIGN_NOTES.md sections 1-6 (design before code).
- Truth dump of the WEB-5 level: <data>/instr3/run_dump.sh -> <data>/instr3/truth (265 MB cache), 1,177 buildings; layouts identical to
  web5/build_look/facade_layouts.json; per-material DAE triangle counts equal the emitter output for all 149 facade materials.
- Port still exact on this level (facade_check exact: 1,177/1,177, 1,706,247 tris, max dP 1.3e-5 mm). Tables unchanged (sha256 2e71aaaa...).
- New JS: compiler/instr/js/o3i_read.mjs (browser container reader), facade_quant.mjs, facade_worker.mjs, quant_check.mjs, br.mjs,
  quant_stats.mjs (analysis); facade_check.mjs accepts several --file and .br.
- New Python: compiler/web/facades.py (Plan: truth->objects, drop check, identity + budget checks).
- Objects test run (<data>/instr3/tmp/objs): 24 objects, 1,144,092 B brotli-11 (raw 3.53 MB); identity pass (0 decision diffs, detail
  0.073 mm); quant: 127.8 MB f32 -> 62.7 MB, max dP 1.22 mm, normal 0.37 deg, dUV 4.88e-4 (budget 2 mm / 1 deg / 1/2048).
Remaining: wire build.py (drop facade mats from L2, write objects into stage, index fac + facades block, build id), scan.py (objects),
serve.py (.br Content-Encoding), reader.js (worker path, S.gpu, S.shot), tests test_instr3*.py, real site build, browser measurements,
DESIGN_NOTES section 7, INSTR-3-final.md.
