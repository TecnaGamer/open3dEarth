# EDIT-25 final hand-off
Done: research/places/edit25/{DESIGN,SCORES}.md; compiler/ops/export_package.py (build_package, scan_package, write_package, export, FoldedDenylist);
`python -m compiler ops export --region R --out BUILD --package NEWDIR [--data-root] [--denylist]` (cmd_export in compiler/ops/cli.py);
compiler/tests/test_edit25.py (13 tests); source fixes: compiler/real/sources_no.py (`sea_polygon_ways`, `sea_polygon` unchanged API),
compiler/real/scene_no.py (`sea_ways` -> `coastline_ways`); compiler/ops/ui/compile_job.py (private 0700 scratch under the data root, outside
<out>, removed + verified before status); compiler/ops/safeio.py (`mkdir_private`, additive). No knob added (test_rules_coverage unaffected).
Not touched: merge, schema, bind, check_region, sculpt, release_diff, ui/privacy.py, ui/static, terrain, pipeline_real. Nothing committed.
Residuals: (a) stale `.o3e-scope-*` after a hard crash is not swept; (b) DROP_ATTRS is an enumeration (non-OSM-shaped ids in unlisted attributes pass unless denylisted);
(c) findings 4, 6, 7, 8 and the live-session case fold are not fixed in privacy.py; the package makes 3, 8, 5 moot for sharing and 4, 6 moot for the package
(still open if the session is ever a boundary); 7 (Reload) is UI work; (d) manifest.json of ordinary compiles changes at adapter/version/code (source digest) only.
Continuation: dispatch a reviewer (non-Claude family) on export_package.py + test_edit25.py.
