# GROUND-6 final (2026-12-10): why kerb-ramp recall is capped; opt-in E1 `ramp_end_reach_mm`

Design agent (Claude Sonnet 5.5). CPU only (flock/nice), nothing committed, no level built. Design: research/places/ground6/DESIGN.md; bars (pre-registered,
sha256 2c03d155c2ebe5fbe449874af6f0061f0cb25a738e28faf616639b69805163ad): research/places/ground6/BARS.md. Checkpoint GROUND-6-1.md. Scripts in `<data>/build/tmp/ground6/`.
Private zone applied first (14 of 241 lowered nodes removed; population 227; no location recorded).

## Diagnosis of the 87 misses (LOCAL-MEASURED; 92 before the private zone)
- 56 (64 %): `highway=crossing` + `kerb=lowered` nodes lying ON a car-way centreline (71 such in the population). They tag the crossing, not a kerb position; the ramp is 3-6 m away at the real kerb. Not a site-generation defect.
- 21: `barrier=kerb` node at the END of a crossing way, end inside the approximate carriageway outline C: the way never crosses the outline at that end, so no site (17 reachable by a 3 m extension).
- 10: `barrier=kerb` ends outside C where the way does not reach/glances the outline; 1 isolated kerb node. "Wrong corner" and "water/edge/overlap filter" were not found as classes (0 water/edge drops).
- Structural (DEDUCED): carriageway prec 2 beats ramp prec 3, so nothing anchors on a node inside C; max B1 over all lowered nodes is (227-41)/227 = 0.82 < 0.90 even if every kerb node were recalled. B1 as written is unreachable by site generation.

## Rule E1 (opt-in `ramp_end_reach_mm`, default 0; default code path unchanged)
Crossing-way end inside C with no outline crossing within 2 m: extend along the last segment up to the reach, first outline crossing = site. Tests `compiler/tests/test_ground6.py` 6 OK; fail-first on HEAD code: 2 FAIL (4 are controls); test_ground4+kerb1+ground5+ground6 38 OK.
## Bars (offline, reach 3 m)
| bar | result | verdict |
|---|---|---|
| B1 recall of lowered nodes >= 0.90 | 140/227 = 0.617 -> 157/227 = 0.692 (post-hoc kerb-position subset of 156: 0.801 -> 0.904, NOT a bar) | MISSED |
| B2a new sites within 3 m of OSM kerb/crossing node or crossing way | 19/19 (by construction) | MET |
| B2b new sites geometrically plausible (outline, not building/water/car beyond, walk face within 1.5 m) | 16/19 = 0.842 vs 0.85 | MISSED |
| B3 <= 1.6x sites; new per newly recalled | 255 <= 377; 19 new / 16 newly recalled | MET |
| B4 overlap drops/cap/determinism, B5 default identity (diff -rq), B6 level | NOT RUN (gated on B1/B2b); default OFF identity DEDUCED from unchanged path + site list 236 identical | NOT RUN |
## Recommendation
Do not build level 23. Decide whether to redefine the recall metric (kerb-position nodes; centreline crossing nodes scored as "ramp on the crossing way within half the carriageway width + 2.5 m": 54 of 56 already are within 6 m). Then E1 is a candidate (0.904 on that subset, 3 implausible-placement sites to inspect). No bar was changed; no second repair round.
Files (uncommitted): compiler/real/kerb_osm.py (E1, param default 0), compiler/tests/test_ground6.py, research/places/ground6/{BARS,DESIGN}.md, handoffs/GROUND-6-{1,final}.md.
