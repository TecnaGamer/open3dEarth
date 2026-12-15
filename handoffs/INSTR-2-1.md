# INSTR-2 checkpoint 1 (2026-12-14)

## Done
- Truth harness `compiler/instr/facade_dump.py`: wraps Facades._building/_build/generate in the adapter build (WEB-1
  open-only flags) and dumps per-building inputs (segments with released triangles, rest soups, layout, library names)
  and outputs (per material P/N/UV/T). Run from a clean `git archive HEAD` copy (`<data>/instr2/tmp/head_src`) because
  WEB-3 is editing compiler/adapters/beamng/facade.py in the working tree (FINDING for WEB-3: the working-tree
  `self._frame = None` in Facades.__init__ shadows the method `Facades._frame`; the adapter build crashes in `_emit`
  with "NoneType is not callable" on the first modelled window). Truth: `<data>/instr2/tmp/truth` (266 MB, temp).
- Tables exporter `compiler/instr/facade_tables.py` -> `compiler/instr/js/facade_tables.json` (9,285 B, sha256 2e71aaaa...).
- JS expander `compiler/instr/js/facade_expand.mjs` (port of _build supplied=False + all element builders + wall
  pieces + LibOut renaming + rest soups). Checker `compiler/instr/js/facade_check.mjs`.

## Evidence (LOCAL-MEASURED, node 22.23.5, load 2-4)
- exact mode (generator's float inputs): 1,177/1,177 buildings identical counts and indices, max dP 1.3e-5 mm,
  1,677,485 triangles; node expansion 2.08 s total best of 3 (median 1.0 ms, p95 4.6 ms, max 27 ms); Python _build
  58.5 s total (median 37 ms).
- format mode (record plane + quantised shells): 0 element-decision differences, detail geometry max 0.073 mm; wall
  pieces re-triangulate at sliver level; q = 0.1 mm passes the area check (max 0.011 m2), q = 1 mm has 15 buildings
  with wall area diff up to 0.11 m2 (quantisation x perimeter).

## Remaining
BSHL shell codec (py + js) and size at q = 1 / 0.1 mm; JS records decoder; FMAT; zone scan in writer (C) + tests;
codec comparison (B) incl. custom range coder; end-to-end size (D); DESIGN_NOTES, tests, final handoff; delete tmp.

# Checkpoint 2
- Shell codec `compiler/instr/shell.py` (BSHL, u/z palettes) + JS `compiler/instr/js/o3i_facade.mjs` (records + shell
  decoders, expandTile); writer `compiler/instr/facade_file.py` (select_public / zone_gate / build_chunks / scan_file via
  node `js/expand_file.mjs` / write_file staging+scan+rename); driver `compiler/instr/measure2.py`.
- Fells file `<data>/instr2/fells_facades_v1.o3i` (LOCAL artefact, zone-gated): 843 public buildings (334 held back as
  massing), 907,617 B: FACD 493,760 + BSHL 387,569 + FMAT 13,958 + IDS 6,047 (zstd-19). Read-time scan: 1,225,088
  expanded triangles, 0 zone hits, write+scan 3.0 s.
- File-based fidelity: 843/843 equivalent (0 decision diffs, detail max 0.070 mm, wall area |dA| <= 0.070 m2 within
  5e-4 rel); node decode+expand of the file 1.76 s (expand 1.74 s). Injections (2 mm record move, 1 % table) detected.
Remaining: codec comparison (B), tests (test_instr2*), D estimate, docs, cleanup of <data>/instr2/tmp.
