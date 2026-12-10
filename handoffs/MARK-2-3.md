# MARK-2 (US markings) checkpoint 3, 2026-12-10

## Done since checkpoint 2
- `<data>/build/tmp/mark2us/run_mark2.sh` (snap, failfirst, tests, build, build2, base, head, check, zipcheck,
  ident_rot); new_tree = HEAD + MARK-2 files + apply_hooks.py (no PAV-1/HGT-1 WIP).
- Fail-first on HEAD: test_mark2_us import error (1 error, `failfirst_head.txt`); new_tree tests exit 0.
- eval_mark2.py (M1-M8, M13), render_mk.py (TEX-1 renderer + pitch), views.json (Aliceanna and one large
  dual-carriageway intersection, Broadway Square west/east/south carriageways).
- Running (background): build (fells16, flagged), check, zipcheck, base (fells16_base). Output `<data>/out/mark2/`.

## Next
After `base exit` in `<data>/build/tmp/mark2us/run1.out`: eval_mark2.py, renders of fells16 and fells16_base, then
build2 + head + ident_rot, one look-fix round, results section 6, final handoff.
