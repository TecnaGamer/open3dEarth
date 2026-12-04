# REF-2 checkpoint 2 | 2026-12-03 ~22:35 | nothing committed

## Done since checkpoint 1
- Gate-driven fixes (Bergen 3 sites, window gate OK): vertex clearance per slab cell; canonical corner points AND
  canonical heights for shared new vertices; boundary insertion of conformed corners into the refline top; declared
  2.5 mm joint gap on diverging edges next to contact/slab transitions (gate projection tilt up to 2^-12 rad turns
  shared plan edges with different end heights into sliver overlaps); per-site exact window gate (reject, declared).
- Rotterdam: single full-width Erasmusbrug site (deck outline ray-cast, approaches capped at the deck-end width,
  fold-risk truncation 0.85/|kappa|). Result: REJECTED by the window gate: M2-c banded building parts under the S
  ramp (pand G0599.16fd017228dc..., G0599.16fd01722b03...) produce steep DOUBLE_OWNERSHIP between parts after
  lowering below the refline underside, plus one steep level-0 sliver. Needs the R2-05 building redesign.
- Hook edit (minimal) in compiler/real/pipeline_real.py: import scene_refline; step_effects adds refline steps,
  scene key + manifest config carry refline_code_digest, run_scene wraps the builder, ONLY when
  params.refline_decks. Diff: /home/tecnagamer/open3dearth-data/build/tmp/ref2/pipeline_hook.diff.
- compiler/tests/test_ref2.py (8 tests) + test_ref1 OK.
- First Bergen compile: status OK (gate OK), 67 s; restarted because a refline file changed mid-run.

## Running
build/tmp/ref2/run_all.sh: out/ref2/{bergen,rotterdam}/{build,build2} + validate -> out/ref2/reports/.

## Remaining
Double-compile identity, validation tables vs M2-c (append "After REF-2"), renders (out/ref2, 4 to
docs/screens/ref2), BNE_REUSE append, full suite, final handoff with the scene.py/scene_no.py hook status
(EDGE-1 not final at 22:30: scene*.py NOT edited).
