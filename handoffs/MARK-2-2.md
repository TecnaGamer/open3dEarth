# MARK-2 (US markings) checkpoint 2, 2026-12-10

## Pre-registration
DESIGN_MARK2.md sections 1-5 hashed before any build or render:
sha256 55a5f6d83a7bbb708f4ca8740432b64fe1b8311f2324425b84ba04cc90f8c05a
(`<data>/build/tmp/mark2us/prereg_s1-5.txt`, copied 2026-12-10 06:00 UTC).

## Done
- compiler/adapters/beamng/us_markings.py (owner), us_markings_rules.json (rule table, cited), DESIGN_MARK2.md.
- Hooks in build.py / run.py applied by `<data>/build/tmp/mark2us/apply_hooks.py` (idempotent string anchors that do not
  touch PAV-1 / HGT-1 hunks; the same script builds the isolated new_tree = HEAD + MARK-2 only).
- compiler/tests/test_mark2_us.py: 18 OK on the working tree.
- Smoke run on the Fells release (no build): 1.6 s; 52 crosswalks (32 tagged-marked + 20 signal-presence), 32 stop
  lines, 43 centreline records, 10 lane-line records, 8 angled + 25 parallel stall rows, 18,460 triangles.
  Broadway Square way 86092298 (perpendicular, street_side) gets no stalls (kerb-to-kerb 6.9 m < 5.49 + 3.0: no_room).

## Next (exact)
`<data>/build/tmp/mark2us/run_mark2.sh snap failfirst tests build check zipcheck base build2 head ident_rot`, then
eval (M1-M8, M13), renders, one look-fix round, results in DESIGN_MARK2.md section 6, handoffs/MARK-2-final.md.
