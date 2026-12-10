# GROUND-5 checkpoint 1
Done: design hash f778cfda... unchanged; M4 (HEAD site list, `<data>/build/tmp/ground5/sites.pkl`, m4_analyze.py): 236 sites, 98 single + 69 pair clusters, 0 larger, union R area max 10.4 m2 (cap 12), 0 water/edge drops.
Code: kerb_osm.py `_plan_ramps_merged` (+`_close`, `ramp_merge`, `ramp_cluster_max_m2` defaults, tip snap in `walls` when merge on), scene_osm.py `_kerb_ramp` evidence for clusters. Tests compiler/tests/test_ground5.py 7 OK, fail-first HEAD 2 FAIL 2 ERROR (failfirst.txt).
Region compiler/real/regions/fellspoint_place3_ground5.json; release 6f04c6e2... compiled (script `<data>/build/tmp/ground5/run_ground5.sh compile|pav|roof|build|det|check|zipcheck`).
First compile hit DOUBLE_OWNERSHIP (footway vs kerb return sliver, ends 3 um high); fixed by snapping <1 mm tip heights to 0 in `walls` (merge only).
Next: A3.2 recall, default identity diffs, pav/roof, build, det, check, renders, final.
