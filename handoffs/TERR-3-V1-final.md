# TERR-3-V1 final (Opus 5.5, 2026-12-07). Not committed.

## Verdict
Acceptance MET for the narrow slice; the coverage is small and the gain is local.
- Real Bergen opt-in compile (bergen_slice1_terr3v1.json) passes the exact ownership gate.
- No validator subcheck is worse than out/reg4 (LOCAL-MEASURED), by status, by n_findings, or by any failing measure.
- Treated: 109.6 m in 3 stretches on FV585 (Kalfarveien x2, Kalvedalsveien), about 0.6 % of the 19.4 km of car-road
  parts. The widening step (join_continuations) is NOT green and is off.

## What was built (one mechanism; design compiler/real/DESIGN_TERR3_V1.md)
- **Height function.** compiler/real/corridor_v1.py replaces the ONE level-0 height function ground_z inside corridor
  zones.
  - Platform: Z = G + w(s)(a + b t - G).
  - Side ring: Z = G + (1-u) w (P_edge - G_edge).
  - Elsewhere Z = ground_z.
  - a, b are a per-station least-squares plane of the delivered DTM ground on |t| <= 0.8 hw over +-1 m: the measured
    centre elevation and crossfall. There is no smoothing beyond that window, no clamp and no draping of the platform.
  - Because Z is pointwise and continuous, road, footway and terrain share every vertex height by construction.
  - The zone outline is added as extra arrangement lines, so the ring is explicit triangles from the platform edge to the
    delivered ground.
  - No new owner, no proof machinery: the existing gate and validators judge the mesh.
- **Eligibility.** NVDB 838/583 Kjorebanebredde observed totals, through the reused corridor/width.resolve_width, must
  cover the whole segment with one value (+-0.5 m).
  - The core is trimmed away from other car roads, buildings, water and structures (structure margin includes the
    refline ext of 60 m), and away from bends with radius < 2 (hw + rw).
  - Ring width = |earthwork height| / 0.667 (PRIOR 1:1.5), 1-4 m. Above that the stretch is rejected as
    needs_retaining_wall.
  - The observed width is applied ONLY on the full-weight platform of treated segments. Every other road keeps its legacy
    footprint byte-for-byte.
- **Hooks (all behind params.corridor_v1).**
  - scene_no.py (+36 lines): ground_z and shore_lift_mm overrides, compose plan + extra lines, Cand "parts", and
    _road z_rule `corridor_v1_platform+dtm_field`, width_rule `<src>(<w>mm)@platform+<legacy>`, provenance with the width
    input and steps.
  - pipeline_real.py (+6 lines): step effects only when opt-in; code digest now covers corridor/width.py and kernel.py.
- **Inputs.** Byte copies of raw/nvdb_width_2026-12-06/vegobjekter_{838,583}.json, with sidecars (sha256 verified against
  the acquisition provenance.json), are in open3dearth-data/raw/nvdb-width/bergen_slice1/.
- **Tests.** compiler/tests/test_terr3v1.py: 17 tests, OK.
- **Eval tool.** tools/eval/terr3v1_compare.py.

## Evidence (LOCAL-MEASURED; out/terr3v1/, frozen = git archive HEAD a8d678c + my files; QUAL-1/RUST edits not included)
- **Default output unchanged.**
  - The int3 compile on the frozen tree (ber_base) has every product file byte-identical to reg4. The manifest differs
    only in adapter.version.code (the code digest).
  - The ber_base validate report has zero subcheck deltas against reg4.
- **Fail-first, in order.**
  1. ImportError: the tests were written before the module.
  2. The first ring law (1-u) Z_edge + u G broke continuity at the end caps: a 5.7 cm jump, caught by
     test_continuous_across_every_zone_boundary.
  3. Real compile 1: CanonicalError (float in report.corridor_v1). Fixed with integer units and a regression test.
  4. Run 2 (ber_v1_bleed) applied the observed width to all 76 width-eligible segments:
     - 11 roads and 16 footways lost;
     - drivable area +11 000 m2;
     - bridge_end_steps 15->18, road_headroom 25->30, drivable_slope features 208->232.
     Fixed: width only on treated segments, plus a junction_recheck.
  5. Run 3 (ber_v1_run3) had drivable_slope area_over_limit +6.3 m2, all inside the 3 treated features: the widened strip
     at d = 3.4-3.8 m inside the 5 m tapers and on the draped ends. road_vs_source segments_below_cover_min was 117->118.
     Fixed: observed width only on the full-weight platform.
- **Run 4 (ber_v1, release e30ae8ff..) vs base.**
  - Statuses and n_findings are identical in every subcheck.
  - drivable_slope area_over_limit 23947.58 -> 23946.23 m2; p99 grade 1.6389 -> 1.6386; drivable area +68 m2.
  - largest_component_area_share 0.83403 -> 0.83412.
  - road_vs_source and ground_holes are unchanged.
  - Markings 1750 -> 1744: re-pieced on the 3 treated roads only. Marking failures are unchanged.
- **Treated platform** (drivable triangles inside |t| <= hw; tan; base -> v1):

  | measure | base | v1 |
  |---|---|---|
  | crossfall p50 | 0.0153 | 0.0061 |
  | crossfall p95 | 0.0426 | 0.0227 |
  | crossfall max | 0.590 | 0.277 |
  | grade p50 | 0.058 | 0.055 |
  | grade p95 | 0.096 | 0.081 |
  | grade max | 0.634 | 0.284 |
  | area > 0.15 | 1.38 m2 | 0.14 m2 |
  | longitudinal p50 | 0.054 | 0.053 (measured profile kept) |
  | longitudinal p95 | 0.096 | 0.081 |

- **Side ring** (all up-facing classes):
  - area > 1.0: 9.9 -> 13.9 m2; p95 0.92 -> 1.11. The edge displacement is added onto existing banks; this area is
    terrain/footway, not drivable.
  - Per-stretch data: earthwork h_max 0.07-0.34 m, ring 1.0 m everywhere, fit rmse p95 18-33 mm.
  - NVDB centreline Z minus platform: p5..p95 -84..+82 mm (diagnostic only).
  - Data: out/terr3v1/eval/terr3v1_compare.json.
- **Coverage (metres of car-road parts).**
  - Treated: 109.6 m.
  - Rejected:
    - no_observed_width 16 414 m (all K/P roads; TERR-3-W);
    - junction 1 684 m;
    - width_varies 336 m;
    - width_partial 252 m;
    - building 242 m;
    - nvdb_z_sentinel 204 m;
    - width_disagreement 124 m;
    - short_after_trim 54 m;
    - structure 28 m.
  - 76 of 444 car segments have one observed width.
- **Compile cost.** v1 161.6 s wall / 154.8 s CPU / 1.79 GB peak, against base 161.9 / 157.9 / 1.79 GB, so equal within
  noise. The planning step itself takes 0.2-0.3 s.
- **Widening attempt** (join_continuations: continuation segments of equal width merged at degree-2 nodes; scratch region
  in frozen/ only, ber_v1j):
  - 155 m treated, gate PASS, statuses and n_findings unchanged.
  - BUT road_vs_source segments_below_cover_min 117->118. Not green, so it stays default off. The cause was not
    investigated (likely precedence of the wider platform over a neighbouring walk segment).

## Residuals / caveats
- Coverage is tiny. Observed widths exist only on E/F roads, which run through dense junctions. The streets that hold the
  slope problem (K/P, 94 % of over-limit area) have no observed width. V1 therefore does not move the region-wide slope
  numbers. Widening needs a width source for K/P roads (FKB/point cloud, unauthorised and unavailable) or an explicit
  decision to treat INFERRED widths.
- Junction trimming (1.7 km) is the next lever. It needs the junction partition that V1 deliberately avoids.
- Ring faces are steeper than the base terrain in places. That is honest earthwork at the 1:1.5 prior, but no
  wall/closure validator judges ring steepness on non-drivable classes.
- The DTM plane fit inherits DTM errors under vehicles or vegetation. Rmse is recorded per stretch.
- There is one new 1 m marking break on 805748-96-11 at s ~ 19 m (the platform-width transition).
- Only Bergen was run. Rotterdam has no NVDB widths; the option is NO-profile only.
- **Overlap:**
  - Other agents have uncommitted edits in native/*, compiler/native_bridge.py, compiler/real/markings/release.py and
    tests. None of them are in my frozen tree.
  - My only tracked-file edits are compiler/real/scene_no.py and compiler/real/pipeline_real.py (step_effects +
    code_digest).
  - QUAL-1 edited compiler/real/scene.py earlier: no conflict, since I override ground_z in scene_no only.
- The checkpoints are handoffs/TERR-3-V1-{1,2,3}.md.
