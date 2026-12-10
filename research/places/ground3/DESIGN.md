# GROUND-3 design note: sidewalk shape, walk height, shared-corner ramps, tactile paving (generic profile, Fells Point)

Task GROUND-3, design agent (Claude Sonnet 5.5), 2026-12-10. DESIGN ONLY: no code, no build, no CPU job, no test was run
(game-test pause). Everything below is DEDUCED from reading code and the two audits unless a label says otherwise.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. "AUDIT" = research/places/ground1/AUDIT.md,
"G2R" = research/places/ground2/REPORT.md, "KD" = compiler/real/DESIGN_KERB1.md. Numbers quoted from those documents are
LOCAL-MEASURED there (same-flight lidar, same-data caveat of ACC-1 applies); this note measured nothing.
Sections 1-4 are the pre-registration (sha256 of the text before the line "## 5." is recorded in handoffs/GROUND-3-1.md,
written BEFORE any measured number is added to this file). Section 7 stays empty until the CPU steps of section 6 run.
Evaluation-only data (city sidewalk slices, ADA layers, trees, hydrants, signals, meters; also the Edge of Pavement for the
accuracy metrics) never enters a build and is never copied (research/places/LICENCES_BALTIMORE.md). The area of the owner's
home is outside every sample, figure and measurement of this task.

## 1. Audit: who owns what today (DEDUCED from code, file:line)

### 1.0 The chain that makes a walk
- OSM `highway=footway|path|pedestrian|steps|cycleway` becomes a candidate in `scene_osm.build_roads` (scene_osm.py:321-360):
  WALK table (scene_osm.py:52-53), width = `road_width` ladder (scene_osm.py:101-119; Fells: `footway` 2000 mm from
  `highway_widths_mm`, region fellspoint_place3_pier1.json:153-165), geometry = `buffer(line, w/2, flat caps)` cut to the box
  (scene_osm.py:351), precedence `PREC["road_walk"]=4` (scene_no.py:51) so carriageway (2), buildings (1) and ramps (3, K5) cut it.
  `area=yes` highways are never built (scene_osm.py:301-302). `sidewalk=*` tags on car ways are not read anywhere (grep).
- The level-0 partition gives each piece its faces; everything not owned becomes terrain tiles (`_unowned`, scene_no.py:1204-1218).
- Heights: ONE function. `ground_z` = the 2 m block-mean DEM field, box-smoothed inside the road footprints only
  (terrain.py:164-180, scene.py:319). KERB-1 adds `o(x,y)=h*w(d)` (kerb_osm.py:370-382; w=1 for d<=2.5 m, linear to 0 at 4.5 m,
  `kerb_band_mm` 2500, `kerb_blend_mm` 2000, kerb_osm.py:32-35). Walk pieces and terrain tiles drape on `rest_z = ground_z + o`
  (scene_osm.py:367-368, 534-535, scene_osm.py:574-575 attribute, scene_no.py:1218); carriageway pieces drape on `ground_z`.
- Visible/drawn: the BeamNG adapter decides the surface per walk feature and per pocket of unclassified ground
  (adapters/beamng/road.py `walk_feature` :152, `_ground_pockets` :905, `NEAR_WALK_M=4.0` :106, `POCKET_DOMINANT` :107), plus
  per-OSM-id overrides (waterfront.py, paving.py via road.py overrides, keyed by the walk feature's OSM way key).

### 1.1 P1 Sidewalk shape (AUDIT finding 1)
| Role | Owner | Where |
|---|---|---|
| Writer of walk polygon | `build_roads` buffer of OSM line, fixed 2 m | scene_osm.py:351 |
| Writer of the rest (pockets) | partition leftover -> `terrain` class tiles, drawn by road.py pocket rule | scene_no.py:1204; road.py:905 |
| Readers | KerbField: K = carriageway edges shared with ANY non-carriageway draped face, walk or unowned (kerb_osm.py:311-316, 339-345); adapter kerb bands/gutters from released carriageway edges (road.py:28-88); osm_furniture keep-clear (osm_furniture.py:44, 291) | |
| Not an owner | OSM `sidewalk=*`, `area:highway`, building footprints as walk limit | none |
Consequence (DEDUCED): where a real walk is 3-4 m wide from kerb to facade, the 2 m strip lies centred on the OSM line and the
rest is a terrain pocket whose look is a visual guess (NEAR_WALK 4 m, dominant-border rule). Class, collision and height of the
pocket ground are the same as a walk's (both on `rest_z`), so only class/material/footprint are wrong, not z.
Coverage fact (LOCAL-MEASURED, AUDIT 3.2): 121 `footway=sidewalk` ways, 7.40 km, against 6.48 km of car ways (two sides would be
about 13 km): sidewalk lines exist for roughly half the street sides (DEDUCED ratio). No sidewalk `width` tag on any of them.

### 1.2 P2 Walk height +0.10 m (AUDIT finding 2)
| Role | Owner | Where |
|---|---|---|
| Base field | ONE DEM field `ground_z` (carriageway MAE ~2 cm, median +0.003 m: ACC-1) | terrain.py:164-180 |
| Raise | `KerbField.offset` adds h (lidar per-way median or 150 mm) in a 2.5 m band, blend 2 m | kerb_osm.py:370-382 |
| Raise applied to | walk pieces, ramp margins, terrain tiles (via `rest_ground_z`) | scene_osm.py:367, 584-601; scene_no.py:1218 |
| Reader | wall top = `rest_z` at kerb vertices (kerb_osm.py:395-419), shore wall tops (scene_osm.py:537-559), instances via Ground.kerb_tree, adapter | |
Cause (DEDUCED, NOT yet measured): the 1 m DEM is bare earth of the SAME lidar and already contains the walk level on the walk
side; the kerb face itself is smeared over about 2 cells (KD section 2, AUDIT 3.2). Adding the full h on top of a DEM that is already
at walk level puts the walk about h too high (ACC-1: walk median +0.097 m with typical h 0.125 m). The audit named the cause as
likely, not proven; the first pending measurement (section 6, M1) tests it.
K1-K5 interplay (KD): K2 needs `o >= 60 mm` on every raised C|R edge vertex and exact 0 on flush C|ramp vertices; a fix may change
`o` away from the kerb line but must keep those two vertex rules.

### 1.3 P3 Dropped corner ramps (AUDIT finding 3)
| Role | Owner | Where |
|---|---|---|
| Sites | `ramp_sites`: crossing ways x carriageway outline + crossing nodes, one site per crossing end | kerb_osm.py:125-217 |
| Plan and drop | `plan_ramps`: sorted by key, a site whose zone Z touches an already kept zone is DROPPED (`overlap`) | kerb_osm.py:236-257 (rule at 250-252) |
| Geometry | `ramp_rects`: Z = 2.0 m ramp + margin 0.4 m on 3 sides + 0.5 m carriageway side; R = ramp rectangle run 1.8 m (+0.3) | kerb_osm.py:220-233 |
| Heights | `KerbField.ramp_z` (o*min(1, depth/run), 0 on carriageway vertices); fail-closed check against another owner's raised ground | kerb_osm.py:387-393, 359-365 |
| Emit | `_kerb_ramp` (one feature per ramp piece, class footway), `_kerb_emit` returned faces | scene_osm.py:584-627 |
| Readers | osm_furniture keep-clear radius 0.9 m (osm_furniture.py:44) | |
Counts (LOCAL-MEASURED, KERB-1-final): 243 crossing points; 7 `kerb=raised` (no ramp); 167 ramps built (120 OSM `kerb=lowered`,
47 INFERRED); 69 dropped for zone overlap (DEDUCED: two crossings that end at one corner). `kerb=lowered` nodes in the box: 241.
Cause (DEDUCED): K2 requires every 0..h taper to lie inside ONE owner; the code protects that by dropping the second ramp
instead of giving two ramps one owner.

### 1.4 P4 Tactile paving (AUDIT finding 4)
Nobody reads `tactile_paving`: `osm_nodes` keeps nodes with highway=crossing / kerb / barrier=kerb only and passes the tag dict
on (kerb_osm.py:109-122), `ramp_sites` reads only `kerb` from the nearest kerb node (kerb_osm.py:164-169), the ramp attrs carry
`ramp_evidence` and `osm_kerb` (scene_osm.py:594-596); adapter: no code. Tag counts in the box (LOCAL-MEASURED, AUDIT 3.2):
`tactile_paving=yes` 55, `no` 149 (204 tags; per the OSM PWG note in G2R section 6 the tag is often wrong on crossing ways, PUBLISHED
as read through a summarising tool, to be re-read before it goes into a terms record). Whether a tagged node is a kerb node, a
crossing node or a crossing-way end node has not been counted (pending M6).

## 2. Root invariants and the ONE mechanism for each

### P1 Sidewalk shape
- Invariant W1: a walk piece is the land between the carriageway edge and the frontage limit on one side of an OSM sidewalk
  line, and nothing in the generator may invent a walk edge that no data bound. Evidence for the two edges: inner edge = the
  carriageway (already lidar-measured on 78 % of car-way length, AUDIT 1); outer edge = nearest building footprint (OSM,
  also the Baltimore building footprint layer, cleared by 9-8, DEDUCED from LICENCES_BALTIMORE row 48) within a cap.
- Alternatives compared (G3 candidates, AUDIT section 4): (a) kerb-to-footprint fill (chosen); (b) ortho-digitised polygons
  (needs a detector or hand labels; 0.08 m GSD; terms allow with acknowledgement, AUDIT 3.2; no tool exists; kept as the
  EVALUATION reference); (c) city `sidewalk_slices` (not cleared; evaluation-only if at all).
- Mechanism (ONE, replaces the fixed 2 m buffer ONLY for sidewalk lines that have a frontage; opt-in region param
  `walk_fill`, default off): in `build_roads`, for each walk way of `footway=sidewalk`: for stations every 1.0 m along the line,
  measure on the side AWAY from the nearest car way (a) the distance to the nearest building footprint edge d_b (ray cast, cap
  `walk_out_cap_mm` 4500 ESTIMATE, equal to road.py NEAR_WALK 4 m + 0.5) and (b) the distance to the carriageway edge on the
  road side (the existing lidar-offset buffer polygon). Outward half-width = clip(d_b, 1000, cap) when a footprint is hit, else
  1000 (today's half width, no invention); inward half-width = distance to the carriageway edge + 0.3 m overlap (cut by
  precedence 2) capped at the same cap. Station values are median-filtered over 7 m so a gap between rowhouses or a driveway does
  not make the walk bulge or pinch; the polygon is the union of station strips with flat ends, cut to the box. Everything else
  (precedence, draping, class, key = OSM way key) stays: no new owner, no new role, no new height rule. Key stability: the
  walk feature keeps `way/<id>`, so FELLS-5 / PAV-1 overrides keep matching (DEDUCED from road.py keying; to be tested).
- What it replaces: the 2 m buffer for those lines. What it does NOT replace: the adapter pocket rule (stays as the fallback for
  ground with no walk piece; with W1 it covers far less ground, measured in M3).
- Why this is low-risk (DEDUCED): z is a pure function of (x,y) per side of the kerb (K1), so moving a face from the terrain
  class to the walk class cannot change any vertex height; K = C|R edges, with R = walk or unowned alike, is unchanged. The
  invariant to test is exactly that: released ground z field identical to 1 mm at every xy that exists in both releases.
- Missing sidewalk lines (about half the street sides, 1.1): NOT synthesised in this task. A synthetic sidewalk from
  `sidewalk=both|left|right` tags is a possible later rung, but no tag count was taken (pending M2), so there is no evidence now.

### P2 Walk height
- Invariant H1: the drawn and driven walk surface equals the measured walk surface, and the kerb step equals the measured kerb
  height: z_walk(x,y) = lidar walk level at (x,y), z_road(x,y) = lidar road level, and (z_walk - z_road) at the kerb = h. The DEM
  is the walk level beyond the smear; the raise must only repair the DEM's smeared kerb face, never stack on a walk level that
  is already there.
- Alternatives: (a) shrink `kerb_band_mm`/`kerb_blend_mm` so the raise dies inside the smear width (a parameter change only; the
  taper still adds h at d=0 and still ignores whether the DEM is already high); (b) lower bound rule: z_R = max(ground_z,
  z_ref(k) + h(k)*w(d)) where z_ref(k) = ground_z at the nearest kerb segment midpoint (the carriageway level there); the raise
  is only the deficit to the road level plus h, and is 0 where the DEM already holds the walk; (c) measure the walk level per
  kerb station into `kerb_obs` and drape the walk on it (a new lidar measurement; most accurate; needs the measurement tool and
  a new pinned document version).
- Chosen mechanism (ONE): (b) inside `KerbField.offset`/`rest_z` (kerb_osm.py:370-385), opt-in param `kerb_raise_mode:
  "deficit"` (default "add" = today). K2 vertex rules are kept by construction: at a kerb vertex d=0, z_ref = z_C there (the
  carriageway vertex uses `ground_z` unchanged), so z_R = z_C + h >= z_C + 60 mm; ramp vertices on the carriageway stay exactly 0
  (`ramp_z` unchanged, it uses `offset` only for the taper, which must use the same deficit form; both read ONE function).
  Escalation: if M1 shows the deficit rule still leaves |walk - lidar| > bar, move to (c) in a second round; do not tune (b) twice
  (AGENTS.md root-cause rule).
- Replaces: the additive raise. Wall tops, shore wall tops, terrain tile raise, instances and the adapter all read `rest_z`, so
  one change moves all of them consistently (one owner).

### P3 Corner ramps
- Invariant R1: every crossing end that is not `kerb=raised` gets a ramp, and every 0..h taper lies inside ONE owner (K2). Two
  ramps whose zones touch must be ONE owner, not one ramp plus a dropped one.
- Alternatives: (a) merge overlapping zones into one cluster feature (chosen); (b) shrink the margin or move the second ramp
  along the crossing (changes sites, still can collide at tight corners); (c) delete K2's margin (rejected: it is the gate
  invariant).
- Mechanism (ONE), opt-in param `ramp_merge` (default false = today's drop): in `plan_ramps` (kerb_osm.py:236-257) build zones
  as now, drop only water/box-edge sites, then union-find the remaining sites by `Z_i intersects Z_j` over the key-sorted list;
  a cluster becomes ONE `kerb_ramp` candidate: `data["site"]` = sites list (first site stays the key base, key suffix `~<n>`),
  `data["ramp"]` = union of the R rectangles, `data["zone"]` = union of the Z rectangles, geometry = zone union, ramp outlines =
  boundaries of each R. `KerbField` already tests `contains_xy(data["ramp"])` and uses the pure `ramp_z`, so one owner with a union
  ramp needs no new height rule; the fail-closed edge check (kerb_osm.py:359-365) stays and must still pass. `_kerb_ramp` attrs
  carry the list of evidence values (`ramp_evidence`: sorted union, plus `ramp_sites` count).
- Cluster guard: a cluster whose union ramp area exceeds `ramp_cluster_max_m2` (ESTIMATE 12 m2, about three ramps) is split
  back to single ramps in key order (the later ones dropped, counted) so a plaza of crossings cannot become one huge slab.
- Replaces: the `overlap` drop. Counts change from "dropped_overlap" to "merged_sites" (report keys stay additive).

### P4 Tactile paving
- Invariant T1: a detectable-warning pad is drawn only where OSM says `tactile_paving=yes` on the node that belongs to a built
  ramp, and `no`/absent draws nothing; the node-to-ramp association is made ONCE, by the compiler (which already makes the
  site-to-kerb-node association at kerb_osm.py:164-169), never re-derived by the adapter (two owners of one rule).
- Mechanism (ONE): compiler: `osm_nodes` also keeps nodes with `tactile_paving`; `ramp_sites` assigns each such node to its
  nearest site within `kerb_tag_reach_mm` (3 m) once (a node serves one ramp; ties by key order), recording `tactile` in {yes, no,
  unknown} in the site tuple and in the ramp attrs `osm_tactile`. Opt-in via the same new region variant (`kerb_tactile`). Adapter:
  new opt-in `--tactile` (road.py owns surfaces, so a small visual-only decal builder next to the MARK-2 pattern): for ramps with
  `osm_tactile=yes` draw a pad = ramp width x pad depth (ESTIMATE 0.61 m, from US detectable-warning practice; the primary values
  of ADA/PROWAG must be re-read from the primary text before they are fixed: HYPOTHESIS until then, MARK-2 registry/validator
  pattern: a rules JSON with value, label, source, validator range, sha256 in the report) at the walk end of the ramp, yellow,
  lift +0.02 m (above gutter 0.008, kerb top 0.012), visual only, no collision, a truncated-dome relief only if the triangle
  budget allows (flat decal first). Every pad record carries `fact: OBSERVED-by-OSM-tag`, node id, ramp key.
- Replaces: nothing (new).

## 3. Failure cases (all four; `T` = the 50 mm exact-gate coincidence distance)

| Case | P1 walk shape | P2 height | P3 ramps | P4 tactile |
|---|---|---|---|---|
| Shared corner | two sidewalk lines meet at a corner: station strips overlap; precedence+partition keep one owner each; union must not self-intersect (validate polygon, repair by union) | corner vertices belong to both walks; z is pure so equal | the case itself: cluster | one node serves one ramp; second ramp unknown |
| Crossing | crossing ways are lines in the carriageway; never filled; walk fill stops at the carriageway edge | none | ramp sites unchanged | node on the crossing way end counts |
| Driveway | a driveway car way (prec 2) cuts the walk fill; station median bridges the mouth; apron NOT created here (out of scope, listed in 8) | kerb lines on both sides of the driveway keep h (existing behaviour) | none | none |
| Building frontage | footprint gap (alley, stoop recess) -> default half width via median; a footprint inside the cap that is NOT a frontage (rear wing) is excluded by the side-away-from-road ray rule; wall skip within 100 mm of a facade stays (kerb_osm.py:402-407) | walls near buildings unchanged | ramp zones avoid buildings already (kerb_osm.py:133-137) | none |
| Stairs, stoops | `highway=steps` and the stoop band stay as they are (steps remain a flat strip; no riser geometry: not this task) | steps/stoops: the deficit rule must not lower anything: z_R >= ground_z always (shore rule holds) | none | none |
| Missing data | no footprint in the cap -> today's 2 m strip (no invention); no kerb_obs -> kerb_default h, rule still runs | h = 150 mm default; z_ref from ground_z; works without kerb_obs | no kerb node -> INFERRED ramp as today | no tactile tag -> unknown -> no pad |
| Determinism | sorted keys, fixed stations, no randomness; same inputs -> same bytes | pure function; nearest-segment query uses existing STRtree order | union-find over sorted keys | node order by key |
| Default byte identity | param absent -> code path not entered; test: every non-manifest product of the existing Fells release recompiled with the new code equals the stored one | same | same | same; adapter flag absent -> output identical |
| Reused ids / stale | walk key = OSM id (unchanged); cluster key = first site key + `~n`; release identity pinned as today | pin unchanged | cluster key deterministic | node id recorded |
| Crash / partial write | the compiler writes products only after the gates (KD section 6, unchanged) | same | same | adapter writes its zip last (existing) |
| Cross-platform | shapely/numpy float use as in KD; no new sort of floats | same | same | same |
| Collision/budget | walk class and terrain class are both drivable ground: total collision area unchanged; triangles move between features | wall heights change with `rest_z` (fewer sliver walls above T? kerb walls only need >T above carriageway: still true) | merged cluster has fewer fail-closed edge risks; triangle count about equal | visual only, +quads per pad |

Gate risks that must be tested, not assumed: (1) exact gate on the new release (gate and policy files untouched); (2) no wall
vertex pair with 0 < height <= T; (3) no ramp face edge touching another owner's raised ground (the fail-closed error must not
fire on any cluster); (4) walk fill polygons stay inside the box and disjoint from buildings (partition guarantees; the test
checks).

## 4. Pre-registered acceptance bars (fixed now; ESTIMATE thresholds chosen BEFORE any result; none is weakened later)

Reference for every lidar bar: the held 2024 lidar (class 2 ground; class 1 above 2 m for facade lines), strips as in AUDIT 3.2,
same-flight caveat stated in every result. Evaluation-only references (city layers, Edge of Pavement, ortho hand labels) are
used offline, marked EVAL-ONLY, never in a build, never copied. Each metric reports n, label and independence.

P1 (flag `walk_fill` ON vs OFF, same release otherwise):
- A1.1 outer edge: median distance from the released walk's building-side boundary to the lidar facade line (class-1 returns
  0.5-2.5 m above ground, per station, fitted line) <= 0.30 m and p90 <= 0.60 m on stations with a footprint within the cap.
- A1.2 walk-area IoU against the lidar kerb-to-facade polygon (inner = lidar kerb offsets of KERB-1, outer = facade line) over
  sample blocks >= 0.80; today's buffer is measured in the same run as the baseline (expected lower, HYPOTHESIS).
- A1.3 held-out check: ortho hand-labelled walk polygons on 6 blocks chosen BEFORE the run (list written to the handoff, none
  at the private area), EVAL-ONLY: IoU >= 0.80, edge offset median <= 0.30 m. If the ortho terms are not accepted by the owner
  this check is skipped and reported as skipped, not passed.
- A1.4 ground z invariance: for every xy vertex present in both releases, |z_new - z_old| = 0 mm (exact), kerb walls and ramps
  identical (hash of kerb and ramp features).
- A1.5 budget: total triangle count change within +/-3 %; no tile above its current worst tile + 10 %; physical collision
  area unchanged within 0.5 %.
- A1.6 pocket ground (unclassified, terrain-class urban ground within 4 m of a walk) area falls by >= 50 % (report the number; it
  is a consequence check, not a goal).
- A1.7 negative control: stations with NO footprint within the cap produce byte-identical walk geometry to today.

P2 (flag `kerb_raise_mode=deficit` vs `add`):
- A2.1 walk height: median (released walk z - lidar walk surface) in the walk strips of AUDIT 3.2 within +/-0.03 m (today +0.097),
  and the share with |e| > 0.10 m <= 10 %.
- A2.2 kerb step: median |package step - lidar step| at the kerb stations <= 0.04 m (ACC-1 target; today 3.2 cm: must not get
  worse than 0.04); held-out odd/even station split as in AUDIT 8.
- A2.3 carriageway unchanged: carriageway z byte-identical; every raised C|R edge vertex still has o >= 60 mm; every flush C|ramp
  vertex exactly 0; no wall vertex pair with 0 < height <= 50 mm (KD section 7 tests, unchanged).
- A2.4 worst tile: tile-wise median walk error, no tile worse than +/-0.06 m; list the worst 5 tiles.
- A2.5 walk never below carriageway: min(z_R - ground_z) >= 0 everywhere (shore rule).

P3 (flag `ramp_merge`):
- A3.1 counts: ramps built + merged sites = crossing points - kerb=raised - water/box-edge drops (zero "overlap" drops); report
  ramps (features), merged_sites, clusters; expected total sites 236 (243 - 7 raised: DEDUCED upper bound before the water/edge
  drops) versus 167 today.
- A3.2 recall: OSM `kerb=lowered` nodes (241) with a released ramp within 1.5 m >= 0.90 (today <= 167/241 = 0.69: DEDUCED bound);
  precision: ramps with a lowered/flush node or a lidar-flush crossing >= 0.85 (lidar flush = step < 0.05 m at the ramp centre,
  M5).
- A3.3 ramp flush step: |lidar step at ramp centre - package step| <= 0.03 m (AUDIT 8 `ramp.flush_step_m`).
- A3.4 gate: exact gate OK, fail-closed edge check silent, 0 clusters above `ramp_cluster_max_m2`, 0 ramp faces higher than the
  ramp rule allows (slope run/rise at most 1:12 = 0.083 at the ramp axis: PUBLISHED convention in the KD ramp run choice; the
  ADA ramp slope text must be re-read before the bar is called PUBLISHED).
- A3.5 budget: triangles +/-1 %; ramp feature count change reported.

P4 (compiler `kerb_tactile` + adapter `--tactile`):
- A4.1 association: every OSM node with `tactile_paving=yes` within 3 m of a built ramp is matched to exactly one ramp; report
  matched / unmatched (of 55 yes in the box; unmatched ones are listed with the reason: no ramp, raised, outside box).
- A4.2 pad count = number of ramps with `osm_tactile=yes`; zero pads on `no`/unknown; pad geometry inside its ramp R rectangle
  within 0.05 m, lift 0.02 m, no collision (visual only), measured depth equals the rules-JSON value.
- A4.3 default identity: without `--tactile` the build is byte-identical; with it only added visual geometry differs (hash of
  every non-pad object equal).
- A4.4 rules table verified against the primary text before use (MARK-2 pattern); unverified values stay UNKNOWN and are not
  drawn (a flat yellow pad of unverified depth is labelled ESTIMATE and reported).

## 5. Tests (fail-first where an old implementation exists; greenfield: deliberately invalid fixtures are detected)

All unit-level, synthetic geometry, no game, no lidar; they follow compiler/tests/test_kerb1.py (exact-gate fixtures).
New file compiler/tests/test_ground3.py (not written now).
1. P1 fail-first: a 3 m wide synthetic walk between a kerb line and a footprint 3.2 m from the OSM line; old code (2 m buffer)
   leaves a pocket (assert FAILS before the change), new code fills to the footprint within 0.05 m. Gap in the footprint line:
   fill width stays within +-0.1 m of the median. Footprint beyond the cap: unchanged strip (negative control). Rear wing not on
   the frontage side: ignored. Invalid fixture: self-intersecting station union must be repaired or rejected.
2. P1 invariant: two releases (fill off/on) of a tiny synthetic scene: z at all shared vertices identical, K lines identical.
3. P2 fail-first: synthetic DEM with a walk plateau at road+h; old rule gives walk = plateau + h (assert FAILS), deficit rule gives
   plateau within 1 mm; DEM with a smeared ramp-shaped kerb: result >= road + h at d=0 and equals DEM beyond the smear. The exact
   gate fixtures of KD (a 30 mm taper between owners is rejected) re-run against the new `offset`.
4. P3 fail-first: two crossings ending at one corner: old plan drops one (assert FAILS), new plan yields one cluster feature,
   `ramp_z` is 0 on carriageway vertices and rises to h; the fail-closed edge check passes; a cluster above the area cap is split
   and counted; determinism: shuffled site input -> identical output.
5. P4: node assignment once (two ramps, one node -> nearest only); `no` and absent -> no pad; pad inside R; rules JSON validator
   rejects an out-of-range depth (invalid fixture).
6. Default byte identity: recompile the existing Fells release (kerbs on, new params absent) and compare every non-manifest
   product to the stored release; same for the Rotterdam and Bergen regression tests already in the suite; adapter build without
   the new flag compares equal (GEN-4/MARK-2 pattern).
7. Report/attribute schema test: new report keys are additive integers (canonical), old keys unchanged.

## 6. Pending CPU/measurement steps (NONE run; each waits for the coordinator's end of the PC pause)

- M1 (P2 cause, first): kerb OFF vs kerb ON releases of the same Fells scene: walk z minus lidar walk plane per strip. If the
  kerb-off walk bias is about 0 and kerb-on about +0.10, the double raise is confirmed (DEDUCED -> LOCAL-MEASURED). Also the
  profile of (lidar walk level - ground_z) versus distance d from the kerb line (0 to 4.5 m) per station: gives the real smear
  width and decides whether (b) suffices.
- M2 (P1 data): count sidewalk-line coverage per street side (OSM `sidewalk=*` tags on car ways, sidewalk lines per side),
  footprint distances d_b distribution, share of sidewalk-line stations with a footprint within the cap, driveway and alley gaps.
- M3 (P1 baseline): measure the facade line from class-1 returns and the current walk/pocket areas (A1.1-A1.2, A1.6 baseline).
- M4 (P3 baseline): the clusters the merge would form (counts of 2-, 3-, 4-site clusters; area distribution), from the existing
  site list, before building.
- M5 (P3/P4 lidar): lidar step at each ramp centre and crossing (flush < 5 cm), for A3.2-A3.3.
- M6 (P4): of the 204 tactile tags, how many sit on kerb nodes, crossing nodes, crossing-way end nodes; how many lie within 3 m of
  a ramp site.
- Cost estimates (ESTIMATE; unmeasured): compiler re-run of the Fells place3 kerb release is the same job as the KERB-1 compile
  (the new flags add one pass over the walk lines and a union-find; negligible next to the partition); lidar strip measurements
  M1/M3/M5 reuse the KERB-1/ACC-1 scripts and the 3.78 M-point box LAS (minutes each, nice, one timing-sensitive job at a time);
  BeamNG adapter build as the current Fells build plus a small pad mesh. Disk: only derived tables and one extra release
  (a few hundred MB at most, ESTIMATE; check `df -h /home` first). No download is needed for any step.

## 7. Results

(empty: filled only after section 6 runs; this section is outside the hashed pre-registration)

## 8. Recommendation and scope notes

Implementation order (DEDUCED from risk and size; ESTIMATE of effort S/M):
1. P2 walk height (S): one function (`KerbField.offset`/`rest_z`), the largest systematic ground error (+0.10 m, AUDIT 1.3), and
   M1 settles the cause before any code. If the deficit rule misses A2.1, escalate once to per-station walk levels in `kerb_obs`
   (alternative (c)); do not tune twice.
2. P3 corner ramps (S-M): self-contained in `plan_ramps`; recovers up to 69 ramps; gate behaviour tested by the existing fixtures.
3. P1 sidewalk shape (M): biggest visual gain for the owner's "real shapes" goal, and z-neutral by invariant, so it can ride the
   same compile as P2/P3 (one release variant `kerb2`, all params opt-in, existing release untouched).
4. P4 tactile paving (S, after P3): needs the compiler association (cheap) and a verified rules table first.
Not in this task (listed, not designed): driveway aprons (G6), steps with risers and stoops, walks for street sides with no
sidewalk line, plaza paving (PAV-1), markings (MARK-2), cross-fall and crown (AUDIT 9 "next after these"). Open owner decisions:
(1) may the Edge of Pavement stay EVALUATION-ONLY (2000-2011 source date) or become a build rung (licence cleared by 9-8, DEDUCED);
(2) ortho terms for the held-out walk labels (A1.3); (3) the ADA/PROWAG primary values for pad depth and slope (verification step).
