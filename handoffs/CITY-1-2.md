# CITY-1 checkpoint 2 (about 85 tool calls)
Done (code, uncommitted): compiler/web/store.py (chunk store), compiler/web/stream.py (streaming stitch), scan.py (sha256
per tile, packs-only scan, facade frames), chunks.py (unique names, OSM pre-cut, lazy inputs + verify_crops, WEB-5 gate,
attribution acceptance, facade objects per region tile with frames, subset truth, orphan kill via pidfiles, signals,
watchdog, load/disk admission, renice, version lock, site_local without the 8,192 m guard), city/ (baltimore.json +
plan/estimate/city_build), __main__ (plan, city-build, city-stitch, chunk-build --city-mode/--facade-truth, chunk-stitch
--stream/--packs-only), reader.js (fac.frame group + requirement), facade_dump --continue, compiler/terms/derived_products.json
(rule held: owner question). Tests compiler/tests/test_city1.py (25 pass), test_city1_real.py.
Evidence: A1 streaming stitch of s2x2v2 = WEB-3 stitch byte-identical (build 166cc4929475498e), peak RSS 165 MB vs 1,103 MB;
stores 89 MB vs 347 MB pickles. Finding: LocalFrame extent 8,192 m < city frame (16.5 x 21 km) -> site_local.
Running: <data>/city1/a3.sh (Fells 2x2 city-mode, s2x2v2 flags) and synth_run.sh (RSS on 1x1/2x2/4x4 copies).
Remaining: A3 compare; facade-truth 2x2 + 3x3; SIGKILL/SIGTERM mid-chunk + resume identity; regression suites; docs.
