# COLOR-2-1 checkpoint
- Done: P1/P2/P8 measured (see handoffs/COLOR-2-prereg.md, tables <data>/build/tmp/color2/p8_before.json); pre-registration hashed before code.
- Pre-registration sha256 of handoffs/COLOR-2-prereg.md: 4f230ec6b693ac7c842aa6a557235d23ef67020e58b6d6dd8102193501332085
- Remaining: code (matlib bounds, facade weights variant, build.py/run.py hooks), tests, build level 21, checks, renders, final.
- Update: code done (matlib.py bounds + clamp_lab + check_bounds, facade.py weights variant, build.py/run.py hooks `brick_tint_bounds` / `--brick-tint-bounds`), tests compiler/tests/test_color2.py 10 OK (fail-first on HEAD: 4 setUpClass errors, `<data>/build/tmp/color2/failfirst_head.txt`).
- Running: `<data>/build/tmp/color2/run_color2.sh on|check|zipcheck` (snapshot tree = HEAD + my 4 files; GROUND-4's kerb_osm.py reverted in the snapshot). Then: off (ident vs out/combo1), det, rot_base/rot_new, p8 after, renders.
