# EDIT-6 checkpoint 2 (review round 2, CHANGES-REQUIRED fix round)

Done: new compiler/ops/exact.py (rational predicates; float only brackets), certify.py rewritten (exact integer grid, K via exact contact,
all FIELDS compared, triangle + segment + vertex primitives, relations, unchanged neighbours reported, touching flag), merge.py (exact overlap
policy incl. piers, exact min area, dup key check for building adds, relations passed to the gate, licence-set normalisation for the EDIT-7
TERMS_LICENCE_MISMATCH finding), tests extended (exact predicates, line/field/relation/cell/tile/grid/transposed fixtures, planted identity, pier,
key collision, licence).
Running: P0 gate re-run offline over 41 builds (scratch p0run2.py -> p0_gate.jsonl, pid p0g.pid, own process); then mutants (mut2.py, 44 mutants).
Remaining: read P0 gate result (min_r per category), run mutants, identity from clean archive, tests, docs (DESIGN_ADDENDUM, SCORES, final handoff),
ops apply repro on the Fells window (EDIT-7 finding) after the heavy lock is free, check_public_text, hand-back.
Exact continuation: scratch under build/tmp/edit6 in the data root (ident.sh prep/compile/rot, mut2.py).
