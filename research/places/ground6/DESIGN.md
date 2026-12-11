# GROUND-6: why 92 lowered-kerb nodes have no ramp, and one opt-in site rule

Labels as AGENTS.md. Bars: research/places/ground6/BARS.md, written before any rule was scored,
sha256 2c03d155c2ebe5fbe449874af6f0061f0cb25a738e28faf616639b69805163ad. Data: Fells place3 region, HEAD site list from a ground4 compile
(`<data>/build/tmp/ground6/{dump_ctx,diag,diag3,score}.py`). The owner's private zone (40 m around the priority building) is applied first: it
removes 14 of 241 lowered nodes, population 227 (location not recorded here).

## 1. Diagnosis (LOCAL-MEASURED)
Of 227 lowered nodes, 140 have a HEAD site ramp within 1.5 m, 87 do not (with ramp_merge the set of sites is the same, recall counts all sites).
| class (node tags) | n | finding |
|---|---|---|
| M1 `highway=crossing` + `kerb=lowered` node lying ON a car-way centreline (56 of the misses, 71 of the population) | 56 | not a kerb position: OSM tags the crossing itself in the middle of the road; the kerbs are at the ends of the crossing way. Ramp is 3-6 m away (43 are 3-6 m, 11 are 1.5-3 m, 2 are 6-9 m) |
| M2 `barrier=kerb` node = END of a `footway=crossing` way, end inside the approximate carriageway outline C (depth 0-7 m; 21 inside C) with no outline crossing at that end | 21 | the way never leaves C at that end, so HEAD makes no site (17 of these: a 3 m extension along the last segment reaches the outline) |
| M3 `barrier=kerb` end node outside C, way crosses C boundary 0 times, or glancing | 10 | way too short/not reaching the outline or another outline geometry; no rule proposed |
No misses without a crossing feature within 10 m except 1 (a kerb node 3 m from an outline, 86 m from any crossing). "Wrong corner" was not found as a class: sites that exist within 6 m of a miss all belong to the centreline-node class M1.
Structural consequence (DEDUCED): carriageway (prec 2) beats ramp (prec 3), so a ramp cannot be anchored on a node inside C, and a node on the road centreline can never be within 1.5 m of a ramp placed at the kerb on any road wider than 3 m. Maximum B1 over all lowered nodes, even with every kerb node recalled, is (227 - 41)/227 = 0.82 < 0.90 (41 = centreline crossing nodes with no ramp within 1.5 m, measured). B1 as written cannot be met by any site-generation rule.

## 2. Rule E1 (one, opt-in `ramp_end_reach_mm`, default 0 = OFF, code path unchanged)
Invariant: every end of a `footway=crossing` way that stops at a kerb must produce one site on the outline crossing. Mechanism (`kerb_osm._end_extensions`): if an end node
lies inside C and no outline crossing of that way lies within 2 m of it, extend the way along its last segment by at most `ramp_end_reach_mm` and use the first
outline crossing as site X (axis along the extended line, same pin/pout test, same tag/evidence code as every other site). Replaces nothing; adds sites only.
Failure cases: reach too short (no site, tested), end already served (no duplicate, tested), end outside C (untouched, tested), start vs end symmetric (tested), input order
(sites are key-sorted by the caller, as HEAD). Not addressed: M1 (a metric issue, not a generation one), M3.

## 3. Results (offline, same data; LOCAL-MEASURED, reach 3 m)
Sites 236 -> 255 (19 new, 0 removed, the 236 are identical). Recall of lowered nodes: B1 as written 140/227 = 0.617 -> 157/227 = 0.692 (MISSED).
Kerb-position nodes (post-hoc subset, NOT a pre-registered bar: all 156 `barrier=kerb` nodes, M1 excluded) 125/156 = 0.801 -> 141/156 = 0.904.
B2a 19/19 (by construction, see BARS.md); B2b 16/19 = 0.842 (MISSED, bar 0.85); B3 255 <= 377 met, 19 new sites for 16 newly recalled nodes (met).
B4 (0 overlap drops needs ramp_merge; not compiled), B5/B6: not run. No level o3e_fellspoint_23 built: B1 and B2b missed. No second repair round.
