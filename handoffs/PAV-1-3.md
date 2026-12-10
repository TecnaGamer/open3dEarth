# PAV-1 checkpoint 3 (code written, producer run; tests/builds pending), 2026-12-10

- New: compiler/adapters/beamng/pavilion.py (producer `measure` + builder `Pavilions`), paving.py (`Paving`
  evidence -> road.py overrides), compiler/tests/test_pav1.py.
- Hooks: build.py, run.py, roof_elements.py (`skip` set) applied by the idempotent script
  `<data>/build/tmp/pav1/pav1_patch.py <tree root>` (works on HEAD and on the working tree). NOTE: a parallel task
  (HGT-1) has uncommitted edits in build.py/run.py in the same working tree; my builds use a snapshot = HEAD + my
  files + this patch, so its changes do not enter my identity comparisons.
- Producer: `<data>/derived/pav1_2026-12-10/fells_pav_obs.json` sha256 46af133b...21ebe. Fells: 990 small
  buildings, 2 accepted (kiosk f-...1190 pyramid 26.35 deg, eave z 6.40, cupola top 9.57, registration 2.27 m,
  overhang -0.21 = footprint is the roof outline; f-...1039 hip on a raised deck, ground z 9.76), 9 refused.
- Design amendments BEFORE any build (to be recorded in DESIGN_PAV1.md section 6, bars unchanged): A1 plan-extent
  ratchet fix; A2 footprint-as-roof-outline -> walls inset by the class prior 0.8 m (INFERRED overhang); A3 base on
  the lidar ground (+-1 m) and eave <= 6 m above it (excluded a 2-storey hip house 0655 and rooftop huts).
- Expected from the producer numbers (not yet measured on a build): V2 apex vs lidar ridge about 0.57 m (bar 0.5).
- Next: run test_pav1 (and fail-first on HEAD), write data files (paving spec + pavilion facts) in
  `<data>/derived/pav1_2026-12-10/`, run script, builds base/noflag/pav1, checks, renders, one fix round, final.
