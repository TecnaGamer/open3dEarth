# UI-1 final (2026-12-12)
Delivered: research/places/ui1/{DESIGN,SCORES,HOWTO}.md, mutate.py + mutation.json, screenshots.py + screens/, make_window.py; compiler/ops/api.py (the one op-writing
library), compiler/ops/ui/{server.py,privacy.py,static/}, `ops serve` (new subcommand) and cli.py routed through api (new, fmt, check, diff, review-mark); compiler/tests/test_ui1.py.
Tests: test_ops 73 OK (unchanged tests); test_ui1 28 OK; mutation 20/21 killed (survivor is a deliberately redundant layer); toy identity: clean git archive HEAD vs HEAD + my files -> whole workspace byte-identical.
Created `<data>/private/denylist.json` (+ .sha256) by copying roof_denylist.json because it was absent (identical bytes, mode 600; no coordinates printed anywhere).
DONE (LOCAL-MEASURED, 2026-12-12): Rotterdam demo35 identity: clean git-archive build exit 0, HEAD+my files build exit 0, diff -r exit 0, ident_rot.txt empty (byte-identical).
  (`<data>/build/tmp/ui1/ident/rot.sh`; result `<data>/build/tmp/ui1/ident/rot_status.txt`, expect "diff exit 0" and an empty `ident_rot.txt`) and the Fells public-window compile
  (`<data>/ui1fells/build.sh`, log `<data>/ui1fells/build.log`; window 500 m x 359 m made by make_window.py). If they time out, rerun the scripts when the lock is free.
  DEDUCED meanwhile: nothing under compiler/real or the beamng adapter changed, so demo35 and Fells default output cannot change.
Owner decisions / residuals: see SCORES.md "NOT measured" and the hand-back.

## Addendum 2026-12-13 (coordinator follow-up d)
- make_window.py fixed: keeps the region name and top-left corner (raster origin), drops shore_obs/shore_surface. Fells window compile OK (20 s): 191 m x 750 m, 424 buildings, 276 trees, release 0497ab19...
- Server started (private-zone check passed, no problems). HTTP smoke: building listed (id, key, attributes, geom); building.set height_mm 9000 validated, appended, `check` APPLIED, diff showed it, removed; layer back to the empty-layer sha. Responses (5.3 MB incl. glb) contain no denylist feature key (the denylist has no keys; zones are discs/polygons, checked by the window gate).
- Found and fixed: a non-object `target` gave HTTP 500 INTERNAL; now a clean 400 OPS_BAD_VALUE (test added; test_ui1 29 OK).
