# DESIGN TERR-3-V1: a thin corridor vertical slice inside the real compiler (Opus 5.5, 2026-12-07)

Status: opt-in (region param `corridor_v1`), Bergen profile only. Replaces nothing on the default path. The standalone
analytic corridor module (compiler/real/corridor/, R-TERR3*) is NOT extended; only its width resolver
(corridor/width.resolve_width) is reused.

## 1. Root invariant and the ONE mechanism
Level-0 surfaces already form one planar arrangement whose faces are draped by ONE pointwise height function,
`ground_z(x, y)` (scene.py: "one pointwise function, so shared vertices of neighbouring owners get identical heights").
That is the shared constraint. V1 changes only that function, inside declared corridor zones:

    Z(x, y) = ground_z(x, y)                                   outside every zone
    Z(x, y) = G + w(s) * (P(s, t) - G)                         on the platform  |t| <= hw
    Z(x, y) = G(x, y) + (1 - u) * (Z_edge - G_edge)            on the side ring hw < |t| <= hw + rw, u = (|t| - hw) / rw

G = ground_z (TIN + shore rule), (s, t) = projection on the stretch core line, Z_edge = the platform formula at the
platform-edge point on the same ray (proj + hw * (p - proj) / |p - proj|), G_edge = G there (so the ring carries the
edge displacement, decaying linearly to 0 at the outer edge, on top of the delivered ground's own shape), w(s) = min(1, s / Lt, (L - s) / Lt) the
longitudinal taper. Z is continuous and equals ground_z on the zone boundary and beyond, so:
- every owner (road, footway, terrain tile) draped with Z shares identical vertex heights on every shared edge: one
  ground/road boundary by construction, no conform pass, no second emitter, no T-junction;
- the platform edge, the ring outer edge and the core end caps are added as extra arrangement lines, so the ring is
  emitted as explicit triangles between the platform edge and the delivered ground (cut where G > Z_edge, fill where
  G < Z_edge);
- what replaces what: inside zones the draped DTM height is replaced by the platform; nothing else changes.

Platform P(s, t) = a(s) + b(s) t: per station (1 m), a least-squares plane z = a + b t + c ds fitted to G sampled on
|t| <= 0.8 hw, |ds| <= 1 m (the outer 20 % is excluded because the 1 m raster blurs the edge, DESIGN_TERR3 0.2).
a and b are INFERRED (R-TERR3V1): a local least-squares fit of the DTM, linearly interpolated between stations, is
explicit local smoothing of an observation, not a measurement of the pavement; they are labelled fitted centre
elevation and fitted crossfall. Linear interpolation between stations. No
smoothing beyond the 2 m x 1.6 hw fit window, no grade or crossfall clamp. NVDB centreline Z is reported against a(s)
(diagnostic), not used. Ring width rw per stretch = clamp(max |Z_edge - G_edge| / 0.667, 1, 4) m on a 0.5 m step
(0.667 = 1:1.5 fill/cut PRIOR, N200 [E]); a stretch needing more is rejected (`needs_retaining_wall`).

Coordinates (s, t) (R-TERR3V1 blocker 1, 2026-12-07): NOT nearest-point projection, which is discontinuous on the
inside of a bend (measured: 20 mm platform / 16 mm ring jump at 5.7 deg). The plane is cut by the angle bisector at every
interior core vertex (flat lines at the core ends); in the strip of segment i, t = signed distance to segment i's line and
s = cum_i + L_i d0 / (d0 + d1) (d0, d1 = distances to the strip's start / end bisector). Bisector points are equidistant
to both lines, so (s, t) is continuous; the contour |t| = r is exactly the MITRED buffer of the core, which is therefore
the zone and platform outline. A core whose neighbouring strips fold within |t| <= hw + rw is rejected (`strip_fold`).
Zones are never clipped by the region box (a clipped zone kept an active correction at the cut: 0.70 m step); cores keep
hw + rw_max + 1 m from the box edge (`region_edge`). The ring width rule is a sampled-displacement PRIOR (|Z_edge -
G_edge| / 0.667 at the stations), not a bound on the delivered ring slope.

## 2. Eligibility (narrow; everything else stays legacy with a recorded reason)
Per NVDB car segment part (after the existing tunnel/deck/z-filter cuts):
1. observed carriageway width: corridor/width.resolve_width over NVDB 838/583 Kjorebanebredde records mapped onto the
   segment by linear reference; the whole part must resolve to rank 1/2 sources (observed totals), one value within
   0.5 m (`no_observed_width`, `width_partial`, `width_varies`, `width_disagreement`);
2. core = part minus junction and structure neighbourhoods: other car-road polygons (buffer hw + 2 rw_max + 2 m),
   buildings / water (hw + rw_max + 1 m), decks, piers, tunnel cuts and bores (refline ext + hw + rw_max + 10 m);
   bends with radius < 2 (hw + rw_max) are cut out (projection ambiguity);
3. core pieces shorter than 2 Lt + 10 m are rejected (`short_after_trim`); zones of two stretches must not overlap.
The observed width is applied ONLY to segments that end with at least one treated stretch, and there ONLY on the
full-weight platform (core minus both tapers; width_rule `<source>(<w>mm)@platform+<legacy rule>`): where w(s) < 1 the
surface is still partly draped ground, so a widened strip there is drivable bank ([M] run 3: +6.3 m2 over-limit, all
in the 3 treated features at d = 3.4-3.8 m inside the tapers and on the draped ends). Outside the platform the legacy
footprint is kept, minus the inner zone; every other segment, including width-eligible ones whose core was trimmed away, keeps
its legacy polygon and lanes x 3.25 m width byte-for-byte. Zones are then re-checked against the FINAL car-road
footprints (`junction_recheck`): R-TERR3V1 blocker 2 - the final footprints (after restore and the platform rewrite) are
recomputed, a fresh index is built from them, and the check repeats until no stretch is removed (a removed stretch
restores a possibly wider legacy polygon). [M] The first opt-in compile applied the observed width to all 76 width-eligible
segments: 11 roads and 16 footways disappeared (wider car polygons swallowed neighbours), drivable area +11 000 m2,
bridge_end_steps 15 -> 18, road_headroom 25 -> 30 (out/terr3v1/ber_v1_bleed). That scope bleed is what this rule removes.
Option `join_continuations` (default off) merges eligible parts of equal width meeting end to end at a node where only two
car-road parts end, so only real junctions trim the core (dry run: 110 -> 155 m treated).

## 3. Ownership, labels, validation
No new owner type and no proof machinery: the EXISTING exact ownership gate (pipeline_real) and the release
validators judge the delivered mesh. Treated road features: z_rule `corridor_v1_platform`, height kind INFERRED (z_kind
already flags any vertex whose height differs from the field), provenance adds the width input and steps
`corridor-v1-width@1`, `corridor-v1-platform@1` (INFERS). Terrain/footway vertices moved by the ring are INFERRED by the
same rule; R-TERR3V1 blocker 3: every terrain tile and untreated road/footway with a vertex inside a zone ships
z_rule `dtm_field+corridor_v1_ring`, attr `corridor_v1` (stretch keys), the corridor steps and, when an OBSERVED-width
stretch is involved, the width inputs. Each stretch records `width_record_ids` (winning NVDB records). report.corridor_v1 lists every stretch (metres, width, rw, crossfall/grade stats) and every rejection reason
with metres.

## 4. Failure cases
- Platform far from ground (structure, wrong width): rw > 4 m -> rejected, never a wall.
- Projection ambiguity on tight bends: cut by the radius rule; any residual steep triangle is visible to validators
  (Z is a function, so no crack can arise).
- Shore: zones never touch water, so the shore raise and Z never compete.
- Decks/tunnels/refline sites read field.upper/lower and ground_z near structures: zones keep a margin larger than the
  refline extension, so no structure code reads a modified height.
- Buildings take base heights from field.sample: zones keep 1 m + rw from buildings.
- Determinism: stretch order = sorted segment keys; all inputs are digest-bound region inputs.
- Default output: every hook is behind `params.corridor_v1`; default region files are byte-identical (measured).

## 5. Acceptance (task brief)
Real Bergen opt-in compile passes the exact gate; no validator subcheck worse than out/reg4 (status, n_findings,
failing measures); report grade/crossfall before vs after on the treated area, coverage (metres treated, rejection
reasons), compile cost. Fail-first synthetic tests: compiler/tests/test_terr3v1.py.

## 6. Measured outcome (2026-12-07; handoffs/TERR-3-V1-final.md)
Bergen opt-in (run 4): exact gate PASS; no validator subcheck worse than out/reg4 (status, n_findings, failing measures);
treated 109.6 m (3 stretches, FV585); platform crossfall p50/p95 0.015/0.043 -> 0.006/0.023, area > 0.15 1.38 -> 0.14 m2;
default region output byte-identical to reg4. join_continuations (155 m) worsened road_vs_source
segments_below_cover_min 117 -> 118: kept off.

## 7. TERR-3-V3 root-cause reassessment (Opus 5.5, 2026-12-07; second repair round, R-TERR3V2)
Written before any code change. All R-TERR3V2 reproductions are fail-first tests in compiler/tests/test_terr3v3.py;
on HEAD f7ca926 they fail as reported (LOCAL-MEASURED: delivered vertex (40, 1.875) displaced 360 mm with the planner
register at 295; INFERRED bend footprint +0.0013 m2; join: owner at x = 80 is road A; footway shrunk 180 -> 90 m2 with no
receiver entry; spiral accepted with a height jump at x = 30.3).

**Coordinator hypothesis** (the planner accepts zones from predictions instead of judging the delivered result):
CONFIRMED for findings 3, 4, 5, REJECTED as the cause of 1, scope for 2, reporting for 6 (DEDUCED from the code):
| finding | what decided it on HEAD | kind of error |
|---|---|---|
| 4 displacement | `displacement()` samples a 0.25 m (s, t) lattice of the continuous platform | prediction; the delivered vertices are a different point set |
| 3 extent-only provenance | `touching()` on the SURVIVING vertices of each emitted surface | prediction; a surface that only shrank (or vanished) has no surviving vertex in the zone |
| 5 never wider | numeric cap `min(w, legacy w)` | prediction; the mitred platform is not inside the round-capped legacy buffer |
| 1 spiral | `folds()` tests only NEIGHBOURING strips at |t| = R | an incomplete precondition: the height law itself is ill-defined where non-adjacent strips overlap; no delivered comparison would state it |
| 2 join | `_units` gives every member the whole merged platform | broken ownership in an opt-in path that is off by default |
| 6 statistics | drivable-only over-limit area | the metric hides slope that moves between classes |
So the root cause is two-fold: (a) acceptance and provenance were derived from the planner's model of the result, not
from the result; (b) the height law's domain condition was asserted by a necessary-but-not-sufficient check.

**ONE authoritative step (replaces the sampled D_g decision, `touching`/vertex receivers, and the width cap as the only
never-wider guarantee): `corridor_v1.judge`.** The compile partitions the level-0 candidates twice through the SAME
scene partition routine: legacy (the unmodified candidates, no corridor lines: exactly the default path's arrangement) and
corridor (planned footprints + zone outlines). `judge` compares the two DELIVERED arrangements item by item (pieces by
(input, key), unowned remainder by terrain tile) and from that single comparison decides:
- acceptance: an INFERRED stretch passes iff max |Z(v) - G(v)| over the delivered level-0 vertices v inside its zone
  <= dg_max (300 mm). This replaces the sampler as a decision; the register reports the delivered maximum. OBSERVED (V1)
  stretches are measured and reported, not limited (V1 rule unchanged).
- rejection: `feature_set_change` (a level-0 item exists in one arrangement and not the other: a swallowed or a newly
  created surface; fail closed instead of shipping a vanished surface without provenance); `inferred_widens` (an INFERRED
  treated road delivered outside its legacy delivered footprint); `dg_exceeds_limit` (above).
- re-composition: rejected stretches are removed, the existing footprint recheck runs again (a removed stretch restores a
  legacy footprint), the corridor arrangement is rebuilt and judged again, until a round rejects nothing. Terminates: every
  round that does not stop removes at least one stretch. With no stretch left the delivered arrangement IS the legacy one.
- provenance: every receivable delivered item (draped ground: roads, footways, terrain tiles) whose footprint or any
  vertex height differs from legacy is a receiver of exactly the stretches whose zones contain the change; the emitters
  read this map (`CorridorField.receivers`) instead of testing vertices. Treated roads keep their own labels.
- locality (I2 below) is checked, not assumed: a change outside every zone raises (compile fails), because the design has
  no mechanism that could produce one.

**Invariants (each a test, fail closed):**
- I1 single-valued height law: the strip cells C_i = {d0_i >= 0, d1_i >= 0, |t_i| <= R} (convex quadrilaterals, corners
  `CoreMap.point`) have pairwise disjoint interiors and their union is the zone (area equality to 1e-9 relative + 1 mm2).
  Otherwise `strip_overlap` (replaces `strip_fold`, which only saw neighbours). Planner-side because it is a property of
  the law, not of the delivery.
- I2 locality: legacy and corridor arrangements differ (footprints, vertex heights) only inside zones. A difference
  counts only if it survives a 1 mm erosion (snap rounding moves vertices by <= sqrt(2)/2 mm; a long edge bent to a hot
  pixel makes a sliver thinner than that).
  Refinement after the first Bergen run (LOCAL-MEASURED, V1 run 1: a 24.8 m stretch rejected `nonlocal_change`): the
  unowned remainder is ONE surface binned into 100 m terrain tiles by face position; a TIN face straddling the tile line
  N6733900 was split by a zone outline and 0.243 m2 moved to the neighbouring tile, while the remainder itself did not
  change. So I2 / I3 judge the remainder as one item; each tile whose extent changed (re-binning included) is an extent
  receiver of the zones within 2 mm of the change (a tile change with no zone next to it raises).
- I3 feature set: no corridor creates or deletes a level-0 piece.
- I4 displacement (INFERRED): as above, at the delivered vertices. DEDUCED residual: inside a triangle the delivered
  surface is linear and G is bilinear per DTM cell; the same draping deviation exists in the legacy mesh.
- I5 provenance: receivers = changed receivable items (I2 attribution), never "vertex in zone".
- I6 never wider (INFERRED): the platform footprint is intersected with the legacy candidate (construction) and I6 is
  re-checked on the delivered footprints by `judge`.

**Scope cuts (instead of mechanisms):** `join_continuations` is removed; a region that sets it is refused (ValueError).
The sampled `displacement()` is removed from decisions (it remains neither as a pre-filter nor as a second opinion).
`touching()` and vertex-based receivers are removed. Planner-side rules that only REJECT stay (width eligibility, core
trims, ring feasibility, I1, zone overlap, region edge, footprint recheck): they are construction preconditions; nothing
is accepted before `judge` has seen the delivered result.

**Owners / readers / writers.** Writer of the decision: `corridor_v1.plan` (calls `judge`); partition: the scene's
`_partition` through `NorwaySceneBuilder._partition_l0` (snapshot wrapper: restores `report.dropped`, `_layer_faces`,
`_unowned` so only the adopted arrangement leaves side effects); readers: `scene_no.compose` (adopts the last judged
arrangement, no third partition), `_road` / `_terrain_tiles` (receivers), tools/eval (re-plans through the same entry).
Default path: untouched (every hook behind `params.corridor_v1`; the tile-key helper is shared, measured byte-identical).

**Failure cases.** Restored wider legacy polygon (recheck, unchanged); min-area release making a piece vanish or appear
(I3); hot-pixel slivers (erosion); duplicate (input, key) pieces (merged per key); shore raise, at-grade deck drop and
landing refinement run after the judgement: zones keep water/structure margins larger than their reach, so they cannot
act inside a zone (DEDUCED, residual stated in the handoff); determinism: sorted keys, deterministic partition; cost: one
extra partition per opt-in compile plus one per rejecting round (Bergen partition ~27 s, PERF-1) - default unaffected.

**Statistics (finding 6).** tools/eval/terr3v3_compare.py reports the ALL-CLASS up-facing area over grade 0.15 as the
headline (city-wide and per treated zone), drivable-only as secondary, and the drivable reduction not matched by an
all-class reduction as `reclassified_out_of_drivable_over_0.15_m2`.

**Acceptance.** test_terr3v3 fails on HEAD and passes after; test_terr3v1/v2 pass (fake builders gain the real
partition); default Bergen product bytes == out/reg4 (manifest code digest aside); V1 and INFERRED profiles pass the exact
gate; treated length and validator deltas before/after under the same validator version.
