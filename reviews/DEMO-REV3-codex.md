# DEMO-REV3: Codex (gpt-6.2-sol) read-only review of 57ab60b (2026-12-08)

Static review of `57ab60b` under `compiler/`. All findings are **DEDUCED**. No builds were run.

| Prior finding | Status | Review |
|---|---|---|
| 1. Private source propagation | **Partial** | Explicit `city:…` IDs are filtered. Other source references and contradictory licence metadata can still pass. |
| 2. Discrete lane distance | **Partial** | The straight-lane repro is fixed. Resampling can cut across a bend in the delivered lane. |
| 3. Band-storey balcony intersects oriel | **Closed** | Band placement accounts for admitted oriels, and balcony admission checks the railing extent. |
| 4. Canted oriel folds over | **Closed** | Generation caps the depth, and schema validation rejects the 2 m wide, 1.2 m deep repro. |
| 5. Non-string fact `source` crashes credits | **Closed** | Validation rejects the value before credit collection. |
| 6. Post-check rounding reduces headroom | **Closed** | Admission checks geometry emitted from the rounded record. |

**Additional defects, most severe first**

1. **High · Private provenance still reaches open-only output.** A source record `{"licence_class":"OPEN","licence":"PRIVATE"}` is copied into the report and permits an OPEN fact with `ids:["city:42"]` to pass. Separately, with `sources.city` explicitly PRIVATE, an OPEN fact with `source:"city"` and no `ids` passes because classification only resolves ID prefixes. [facade.py:276](../compiler/adapters/beamng/facade.py:276) · [facade.py:337](../compiler/adapters/beamng/facade.py:337)
2. **High · Supplied layouts can bypass placement by naming a band `plinth`.** On flat ground at z=0, a matching wall with a band at `u:[1,2]`, `v:[1,2]`, `depth:1`, `role:"plinth"` and `material:"solid_slab"` emits the band without headroom, occupancy or lane checks. The exemption has no geometric constraint. [facade.py:700](../compiler/adapters/beamng/facade.py:700) · [facade.py:2290](../compiler/adapters/beamng/facade.py:2290)
3. **Medium · Resampling misses obstructions at bends.** For lane `[(0,0,0),(.125,0,0),(.125,.375,0)]` with `s=[0,.125,.5]`, the triangle `[(.89,-.76,1),(.90,-.76,1),(.89,-.76,1.1)]` is about 1.08 m from the delivered lane and at least 1.16 m from the resampled chords. The 1.1 m check misses it. [check.py:301](../compiler/adapters/beamng/check.py:301)
4. **Medium · Hostile JSON escapes schema validation as `TypeError`.** A fact with `"licence_class":[]` or a layout with `"wall_material":{}` reaches dictionary membership with an unhashable value. Both should produce the loader’s validation error. [facade.py:358](../compiler/adapters/beamng/facade.py:358) · [facade.py:734](../compiler/adapters/beamng/facade.py:734)
5. **Low · Height clipping depends on vertex order near the boundary.** For a flat lane along x, use triangle `[(1,1.0,.25-4e-13),(1.01,1.0,.25-4e-13),(1,1.4,.25+4e-13)]`. Its in-height portion starts at y=1.2, but the edge starting at the high vertex is treated as wholly in-band and reports a hit at y=1.0. [check.py:396](../compiler/adapters/beamng/check.py:396)

VERDICT: CHANGES-REQUIRED

## Coordinator disposition (third round, so root cause first)
Root cause: validation accepted more than our producers write, and each round closed one more spelling.
Rule now (DESIGN.md 20): a fact is OPEN only with a cited, declared, open source; a source record that contradicts
itself is not open; the placement-exempt plinth is only a trim; any wrong type is a validation error; the lane
envelope keeps every delivered vertex. Findings 1-4 fixed. Finding 5 accepted as a residual (sub-picometre edge,
reports a hit rather than missing one). These fixes have not been re-reviewed.
Note: supplied layouts are reachable only from the Python API, no CLI flag reads them.
