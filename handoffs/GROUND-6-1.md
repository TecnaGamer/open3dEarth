# GROUND-6 checkpoint 1 (2026-12-10)
Done: BARS.md pre-registered (research/places/ground6/BARS.md, sha 2c03d155c2ebe5fbe449874af6f0061f0cb25a738e28faf616639b69805163ad). Dump of site-generation context
(`<data>/build/tmp/ground6/dump_ctx.py`, ctx.pkl) from a ground4 compile; diag.py/diag2.py classify misses. Private zone: 40 m around the priority building removed 14 lowered nodes (population 227).
Finding (LOCAL-MEASURED): 87 misses (vs all HEAD sites). 63 of 87 lowered nodes lie > 1.5 m INSIDE the approximate carriageway polygon C (hits: 12 of 140), median depth 5.2 m for the
"site elsewhere on the same crossing way" class. Car (prec 2) beats ramp (3), so a ramp anchored on such a node would be cut away. Cause = outline over-width, not site generation.
Remaining: confirm width rung (lidar vs default) of the nearest car way, write DESIGN.md, decide implement or scope-cut.
