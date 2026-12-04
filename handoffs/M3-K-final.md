# M3-K final hand-back (2026-12-04)

Design: compiler/real/DESIGN_M3T3.md, sections "M3-K" and "M3-K results". Checkpoints: handoffs/M3-K-{1,2,3}.md. All
numbers are LOCAL-MEASURED unless labelled. The machine was shared; throttled to 2 threads after k3 started.

## Verdict
- Kerbs pass the EXACT ownership gate on Rotterdam: compiles k1, k2 and k3 are all status OK (kerbs@1 had 7 errors).
- Gate policy, tolerances and compiler/ownership_exact.py are unchanged.
- Kerbs are NOT added to the default TIN configs. The validators are not all not-worse than the default (table below).
  The experimental config compiler/real/regions/rotterdam_slice1_tin_kerbs.json is the kerb build.

## Root cause and fix (re-triangulation route; no ownership change, no fallback)
- Evidence: the smoke5 errors, narrowed to single triangles by build/tmp/m3k/gate_diag.py.
  - 3 errors came from deck_clamp_ref "continuous". The kerbs config now uses "cell".
  - 4 errors were road slivers of 3 near-collinear chain vertices. kerbs@1's per-vertex lowering blends made z non-affine
    inside faces. That broke M3-T2's "every face in one TIN triangle" rule, so the slivers became near-vertical and
    coincided with the kerb face.
- kerbs@2 restores the rule. The carriageway drapes on pure G_C.
  - Rest within 250 mm of a kerb line drapes on G_C + h_g, ONE height per group, with the G_C edges noded there. Every
    face there is affine, so a sliver is exactly as steep as the ground.
  - Then a 750 mm blend to G_R.
  - Groups are components merged when their bands overlap (conservative raster). Each group is all-kerb (>= 51 mm) or
    flush.
  - Decisions run before the decks (moved hook), and the per-cell bounds stay rigorous.
  - Groups within 15 m of a deck outline are flush. C|pand edges are in the band chain, because pand faces released under
    decks become ground later.

## Compiles (Rotterdam, kerbs config)
| build | gate | release | MB | wall s | peak RSS GB | kerb walls | notes |
|---|---|---|---|---|---|---|---|
| base out/m3t3/rotterdam/build (kerbs off) | OK | fd4a2159b4ae... | 79.5 | 346 | 2.4 | 0 | M3-T3 default |
| k1 | OK | 7a02eacfbedf... | 98.5 | 904 | 16.6 (!) | 381 | vector band buffers (memory); no deck rule |
| k2 | OK | 99895c02e6a2... | 90.0 | 339 | 2.78 | 241 | raster bands + deck rule |
| k3 (final) | OK | 94dc9e4353cc723d82b2723941c177b4cb63da0c3d1fa909f98beab052f6955c | 89.96 | 374 | 2.62 | 241 | + C\|pand band chain |

k3:
- Code digest: sha256:bccab567d0a96df90c7fb68d545ed8ddc8aef700a6a3b1bb854b45ded71f8397.
- Products: collision 18.5 MB, features.arrow 26.8 MB, visual.glb 34.4 MB, provenance 8.2 MB, ownership 0.46 MB.
- Builds are in /home/tecnagamer/open3dearth-data/out/m3k/rotterdam/k{1,2,3}.
- Not double-compiled for byte identity (time). The order of every computation is deterministic (sorted keys, raster);
  the coordinator may want a k3 repeat.

## Kerbs (k3 report, scene/report/kerbs)
- Groups:
  - 84 components form 49 groups;
  - 39 groups are observed kerbs, 0 inferred;
  - 10 groups are flush, of which 4 are flush only because of the deck rule.
- Kerb walls:
  - 241 features, 7.88 km;
  - 5.31 km have observed in-range steps at both ends; 2.57 km do not;
  - the height assertion is OBSERVED for all 241 (group median of observed steps).
- Group height h_g (mm): p05 53, p25 82, p50 108, p75 128, p95 184.
- Observed steps at kerb vertices (mm): p50 100, p95 187.
- Model minus observed (mm): p05 -70, p50 0, p95 +51. This is the declared cost of one height per group.
- Losses:
  - 29,026 vertices with an observed kerb vote end up in flush groups (group majority, deck rule and band merging): k1
    built 16.05 km of kerb walls, k3 7.88 km;
  - 10 kerb edges are blocked by facades;
  - 6,200 observed vertices are out of range (> 0.25 m or < -0.04 m).

## Validators (current validator; base re-validated: out/m3k/reports/rotterdam_base.json)
| check | base | k3 |
|---|---|---|
| nonmanifold_edges | 5 | 7 (building 1225, building module, +1 on 1222) |
| ground_under_elevated m2 | 29.56 | 53.71 (worse; NW bridge ring at local -63,405) |
| walkable max step m | 0.027 PASS | 0.062 PASS |
| kerb_steps max m | 0.0002 PASS | 0.192 PASS |
| bridge_end joints over step | 16 | 15 (better) |
| centreline lines failing | 54 | 65 (worse: grade breaks 0.06-0.13 where 2 m line samples cross kerbs/bands; no crossing data) |
| elevated_edge unclosed m | 1408 | 659 (better) |
| overhang unclosed m | 76.1 | 73.6 (better) |
| step_edge unclosed m | 17.2 | 19.8 (worse: facade-blocked kerb edges) |
| void m | 0.001 | 0.0074 (worse, 2 footway findings) |
| landing_steps failing ends | 0 | 1 (67 mm, NW bridge) |
| drivable_slope m2 | 662 | 192 (better) |
| others | equal | equal |

- Full tables: out/m3k/reports/*.json.
- Regenerate: python build/tmp/m3t3/tab2.py "base,k2,k3" rotterdam_base.json rotterdam_k2.json rotterdam_k3.json.

## Next steps (not done)
1. Deck / NW bridge: test a larger kerb_deck_clear, or no band within the at-grade zones.
2. Centrelines: sample NWB lines at kerb crossings, or decide dropped kerbs at NWB crossings (needs a rule).
3. Facade-blocked kerbs: a kerb face that a building wall would coincide with; needs a policy.
4. Group majority loses observed kerbs: split groups at pand-only connections.

## Tests
- compiler/tests/test_m3k.py has 14 tests:
  - fail-first: the kerbs@1 field reproduces the smoke5 road|kerb DOUBLE_OWNERSHIP;
  - kerbs@2 passes on the same triangulation;
  - 2 deliberately invalid fixtures are rejected (a 30 mm kerb, a taper);
  - band rules, flush bit-identity, affinity, prefilter equivalence, raster conservativeness, group pairs, real-TIN
    bounds and noding.
- m3k+m3t*: 57 tests OK.
- Full suite: 534 tests OK (6 skipped, 17 expected failures), 1078 s.

## Renders
docs/screens/m3k/m3k_kerb_closeup_{shaded,collision}.png, from k3 at local (-147, 63) looking NW over the parking bays.
In the collision view, kerb, footway and bridge_abutment have no colour in the render tool and all show as magenta.

## Files for the coordinator to commit
- Edited:
  - compiler/real/kerbs.py (kerbs@2)
  - compiler/real/terrain_adaptive.py (KerbTinField.r_fn and band noding in lines(), +10 lines)
  - compiler/real/scene.py (1 line moved: kerbs.setup from compose to the end of build_ground)
  - compiler/real/regions/rotterdam_slice1_tin_kerbs.json
  - compiler/real/DESIGN_M3T3.md (appended)
- New:
  - compiler/tests/test_m3k.py
  - docs/screens/m3k/m3k_kerb_closeup_shaded.png
  - docs/screens/m3k/m3k_kerb_closeup_collision.png
  - handoffs/M3-K-{1,2,3,final}.md
- Not touched: the default configs, ownership_exact.py, buildings_detail.py, markings/, bridges. research/BNE_REUSE.md is
  not touched either (no BNE idea reused).
- Scratch (do not commit): build/tmp/m3k/*.
