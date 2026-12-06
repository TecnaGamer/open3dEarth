# DESIGN TERR-3: one transportation-corridor mechanism for road surfaces and their terrain (design only, 2026-12-06, Opus 5.5)

Task TERR-3b (design agent). Nothing here is implemented; no production code, config, gate or threshold was edited.
Authority: requirements/USER_DIRECTIVE_2026-12-06_terr3_foundation.md (TERR-3, slope, BRG-4/KERB-2, DETAIL-1 sections).
Inputs: docs/SLOPE_ANALYSIS_BERGEN.md + handoffs/TERR-3a-final.md, handoffs/BRG-4-S2b-final.md, handoffs/REG-3-final.md,
DESIGN_REF1/REF2/BRG3/BRG4 (+S2/S2b), DESIGN_DETAIL1, kerbs.py (M3-K), scene_no.py, terrain.py, refline/{core,integrate}.py,
validate/policy.py, ownership_exact.py. New evidence: probe P1 (section 0.2), script and output in
/home/tecnagamer/open3dearth-data/out/terr3b/ (xsec_probe.py, xsec_probe.json).

Labels: [P] PUBLISHED, [M] LOCAL-MEASURED, [D] DEDUCED, [E] ESTIMATE, [H] HYPOTHESIS. Untouchable and unchanged:
ownership_exact Policy (T = coincide_mm 50, theta_F 60 deg, alpha), validate/policy.py thresholds (drivable_grade_max 0.15,
step_max_m 0.05, grade_break_max 0.05, ...), BRG-3/4 rule constants. Units everywhere: grade g = tan(theta) (dimensionless,
also written as %), angle theta = atan(g) in degrees; 0.15 = 8.53 deg, 1.0 = 45 deg.

---------------------------------------------------------------------------------------------------------------------
## 0. Facts the design must fit

### 0.1 From TERR-3a and BRG-4 (re-stated, not re-measured)
1. [M] Bergen drivable area over 0.15: 18.55 % of plan area (23 948 of 129 106 m2), over 45 deg 3.45 % (4 452 m2);
   Rotterdam 0.73 % / 0.02 %. 94.5 % of Bergen over-limit area is NVDB "Enkel bilveg", z_rule dtm_field, width_rule
   lanes(2)x3250mm (a 6.5 m DEFAULT, not a surveyed width).
2. [M] The delivered LONGITUDINAL grade already follows NVDB-Z and the DTM to 0.01-0.02 per street (Fjellveien 0.24/0.25/0.25,
   Forskjonnelsen 0.17/0.17/0.17). Genuine steep (> 0.15 on 20 m windows) is 2.1 km (NVDB-Z) to 3.3 km (DTM) of 22.3 km.
3. [M] The problem is LATERAL: 52 % of over-limit area is lateral-only, 29 % both; 52 % of road area at 2-3 m offset is over
   0.15 vs 8 % within 1 m. Delivered crossfall equals DTM crossfall (the mesh drapes faithfully a strip wider than any
   plausible carriageway crossfall supports).
4. [M] Structure complexes (C4): at-grade roads beside the Nygardstangen viaducts: NVDB-Z window 0.07 vs DTM 0.37 vs mesh 0.34;
   93 % of that cluster within 6 m of a structure. 11.7 % of over-limit area is structure-adjacent.
5. [M] Micro-relief (triangle over limit, 6 m mean not): 12 % Bergen, 64 % Rotterdam. Poorly conditioned triangles 0.3 %
   (Bergen), 5 % (Rotterdam; 76 % of Rotterdam road triangles by count are poor).
6. [M] BRG-4 S2b cluster B: neighbours CUT by a unit strip get only their boundary vertices conformed (NVDB-Z, e.g. 9.17 m)
   while interior vertices stay DTM-draped (7.3-7.8 m): 0.85-3 m steps/cliffs (road_road_steps 14 -> 24, void_edges 5 -> 14,
   kerb_steps PASS -> FAIL). S2b root cause A: dense DTM samples (25/5 m) out-voted NVDB-Z (6/5 m) in the unit fit inside a
   tunnel plan (z(0) 14.36 vs NVDB 7.1-7.6).
7. [M] Code facts: refline.core.Road = RefLine (C2, arc length s, normal t) + elev/xfall/shape Spline1D (z = a + b t + c t^2,
   KKT pins, curvature penalty), ONE station set, shared-row strips (joint step 0 by construction). refline.integrate cuts
   level-0 by the contact region and conforms ONLY vertices on the cut boundary (Conformer, cut_pass2). scene_no._road
   drapes every level-0 road face on ground_z (z_rule dtm_field). terrain.build_field (NL) box-smooths the field inside road
   footprints ("graded"; crossfall not modelled). kerbs.py (M3-K) decides kerb/flush per edge group between two TINs.
8. [M] Bergen raw NVDB inputs are vegnett (veglenkesekvenser_segmentert: node topology, feltoversikt, 3D Z), Bru (60) and
   Tunnellop (67). No road-width object (e.g. NVDB "Vegbredde") is in the input set: every non-bridge Bergen road width is
   INFERRED from the lane count.

### 0.2 New probe P1: what the 1 m DTM says across hillside carriageways [M]
xsec_probe.py: for every live NVDB car segment of 11 named streets, stations every 5 m, DTM (Hoydedata 1 m, EPSG:25833,
bilinear) sampled at t = -10..+10 m (0.25 m), lateral slope = |dz/dt|. "Platform" = contiguous interval around the
flattest point within +-1.5 m of the centreline where |dz/dt| <= 0.08 (w08) or <= 0.15 (w15).

| street (stations) | w08 p10/p50/p90 m | w15 p50 | share w08 < 6.5 m | platform centre offset p50/p90 | DTM crossfall +-2 m p50/p95 | DTM lat. slope at +-3.25 m p50/p90 | NVDB-Z - DTM p5/p50/p95 m |
|---|---|---|---|---|---|---|---|
| Forskjonnelsen (209) | 0.7 / 2.0 / 4.3 | 2.5 | 0.96 | 0.38 / 1.0 | 0.14 / 0.49 | 1.15 / 2.11 | -0.38 / -0.04 / 0.10 |
| Fjellveien (205) | 0.75 / 2.0 / 4.5 | 2.5 | 0.97 | 0.38 / 1.25 | 0.14 / 0.43 | 0.93 / 1.49 | -0.71 / -0.06 / 0.27 |
| Ovre Kalfarlien (170) | 0.75 / 2.0 / 5.8 | 2.5 | 0.91 | 0.5 / 1.9 | 0.21 / 0.49 | 1.00 / 1.91 | -0.32 / -0.06 / 0.19 |
| Byfjellene (112) | 0.75 / 1.5 / 2.75 | 2.1 | 0.98 | 0.62 / 1.0 | 0.19 / 0.48 | 1.02 / 1.83 | -0.17 / -0.02 / 0.20 |
| Beiteveien (53) | 0.25 / 1.75 / 6.0 | 2.75 | 0.94 | 0.38 / 1.75 | 0.17 / 0.56 | 0.67 / 1.41 | -0.26 / -0.07 / 0.13 |
| Kalfarveien (389) | 2.0 / 7.75 / 14.8 | 11.75 | 0.40 | 0.88 / 3.5 | 0.02 / 0.24 | 0.12 / 0.84 | -0.20 / 0.03 / 0.31 |
| Lungegardskaien (222, flat control) | 11.0 / 17.5 / 20 | 20 | 0.05 | 0.69 / 4.1 | 0.01 / 0.04 | 0.04 / 0.10 | -0.45 / 0.01 / 0.46 |
| Sotraveien (387, structures) | 0.65 / 6.25 / 15.75 | 13.75 | 0.50 | 1.5 / 3.6 | 0.06 / 0.17 | 0.09 / 0.40 | -10.2 / -0.04 / 3.64 |

Readings:
- [M] On the C1 hillside streets the DTM shows NO flat platform of carriageway width: median 1.5-2.0 m flat at 0.08,
  91-98 % of stations narrower than 6.5 m, lateral slope ~1.0 (45 deg) at +-3.25 m, and 0.14-0.21 crossfall already at
  +-2 m. Flat control streets show 11-17 m platforms, so the probe is not biased flat-vs-steep by construction.
- [M] At the centreline NVDB-Z and DTM agree on ground streets (p50 -0.02..-0.07 m, p5..p95 within -0.71..+0.27 m).
- [D] Either the true carriageways are much narrower than 6.5 m, or the 1 m DTM smears the walls/cut faces that bound
  them (bilinear 1 m support, retaining walls), or the NVDB centreline is laterally offset (platform-centre offset p50
  0.4-0.6 m, p90 1-1.9 m), most likely a mix. A crossfall of 0.14-0.21 at +-2 m is not a carriageway (normal crossfall is
  a few percent [H, see Appendix A]). CONSEQUENCE: the DTM is a valid LONGITUDINAL observation of these streets (centre
  band) but NOT a valid observation of their cross-section; the DTM beside them is a valid observation of the GROUND.
  Probe limits: one threshold pair, no point cloud, bilinear 1 m, no field truth; width truth stays unknown [D].

---------------------------------------------------------------------------------------------------------------------
## 1. Root invariants (what must hold; the mechanism in section 3 is the ONE way to make them hold)

- **INV-C1 (one height law at level 0).** Every level-0 vertex in the region gets its height from ONE function H(p):
  inside a corridor carriageway H = the corridor surface z_r(s,t); everywhere else
  H(p) = clamp(DTM(p), F(p), C(p)) where F is the fill envelope and C the cut envelope of the carriageway edges within reach
  (section 3.5). Outside every reach H = DTM exactly. Consequences: (a) every carriageway edge has step 0 by construction
  (at the edge F = C = z_edge); (b) a neighbour road can never be "conformed at its boundary only" (cluster B is impossible:
  there is no post-hoc conform; every vertex, interior or boundary, reads the same H); (c) terrain edits are local and
  bounded by reach, never global.
- **INV-C2 (one profile per route, pinned at shared nodes).** A route is a chain of NVDB veglenke segments through degree-2
  nodes (NL: NWB wegvak chain). Its longitudinal profile a(s) is ONE robust spline fit. At every shared node (degree >= 3,
  structure interface, region-box end excluded) all incident routes are pinned to ONE node height z_n estimated once,
  before any route fit, from observations within r_node of the node. Pins flow node -> route only; nothing flows back, so
  the constraint graph is a DAG regardless of cycles in the road network.
- **INV-C3 (cross-section from a declared law, not from a drape).** b(s) (crossfall/superelevation) and c(s) (crown) are
  OBSERVED only where lateral observations pass a resolution/consistency test (section 3.3); otherwise they come from a
  declared prior law (crown or one-sided crossfall, superelevation from curvature). The DTM's lateral variation across a
  carriageway is never copied into the carriageway when it fails that test.
- **INV-C4 (observations are preserved or declared).** Each observation used by a profile is either within its stated
  tolerance of the fitted surface, or declared rejected in the corridor's contradiction register with source and residual.
  Priors (vertical-curve smoothness, crossfall law, side slopes) never override an accepted observation; no clamp of grade
  or crossfall exists anywhere (a fixture asserts a 0.24 observed grade is reproduced).
- **INV-C5 (identity independent of heights).** Ownership is decided in PLAN by the level-0 arrangement (one planar
  partition); heights come only from H. Changing a height never changes an owner; changing an owner's polygon never changes
  heights outside that polygon's reach.
- **INV-C6 (structures are sections of the same corridor).** Deck, connector, approach, at-grade, tunnel and portal are
  section kinds on ONE route surface (REF-2/BRG-4 sections generalised). A structure never repairs itself by editing a
  neighbour: a neighbour that meets it is a corridor pinned at the shared node, and the terrain between them is H.
- **INV-C7 (determinism and locality).** H, every pin and every profile are pure functions of (sorted inputs within a
  bounded influence radius, params). Influence radii are declared (r_node, knot support, envelope reach d_max). An input
  change re-builds only the routes/tiles whose influence region intersects it.
- **INV-C8 (validation cannot be gamed by classification).** Moving area out of a drivable class is allowed only where the
  declared carriageway width (with provenance) does not cover it; an additive coverage check proves it (section 6).

---------------------------------------------------------------------------------------------------------------------
## 2. Can the reference-line model become the shared corridor mechanism? (evaluation)

### 2.1 What REF-1/2, BRG-3/4 already provide [M from code and design records]
| capability | where | status for corridors |
|---|---|---|
| C2 plan line with (s,t), paramPoly3 export, max deviation recorded | core.RefLine | reuse as is |
| z(s,t) = a + b t + c t^2, penalised spline fit, KKT pins, robust IRLS | core.Spline1D, sites fit | reuse; pins become node pins (INV-C2) |
| ONE station set (plan and height chord error), lateral fractions incl. lanes | Road.stations, lateral_fracs | reuse; add side-zone fractions |
| sections with kind/level (deck, approach, connector) | Road.sections, S2 chain units | generalise kinds: at_grade, deck, connector, tunnel, portal |
| shared-row strips: joint step 0 by construction | Road.strip | reuse (carriageway mesh) |
| slab/fascia/abutment on shared nodes | Road.slab, integrate | reuse for deck sections |
| per-property provenance (plan/elevation/crossfall/width/lanes) | REF-2 | reuse; extend to the evidence classes of section 4 |
| conflict register, reject-only exact window gate | BRG-3 | reuse per corridor component |
| trim at tunnel plan (S2b) | scene_sites.trim_at_tunnels | absorbed: tunnel is a section kind, not a trim |
| route graph by NVDB node ids | BRG-4 design (S0) / markings release | the corridor graph |

### 2.2 What must change
1. **Scope**: from "configured Bru + continuation" Sites to EVERY car route (NVDB detaljniva != Vegtrase; NL NWB). Approaches
   cease to exist as a concept: an approach is the adjacent at-grade section of the same route.
2. **Observation weighting by stated accuracy, not by sample density** (S2b root cause A [M]). Each source contributes at
   most one effective observation per source per metre with weight 1/sigma^2 from its declared accuracy (NVDB geometry
   quality where present, DTM sigma, PC-1 fit residual). Within a tunnel/deck plan the DTM is not an observation of the road.
3. **Cross-section law** (INV-C3) instead of "b penalty-extrapolated flat" (REF-1 Bergen: crossfall not observed).
4. **Side zones and the earthwork envelope** (section 3.5): new. This is the "second mechanism" BRG-4 S2b asked for, but as
   the SAME law that also fixes the hillside streets, not a bridge-head patch.
5. **Level-0 integration**: corridor carriageway outlines and envelope reach lines are noded into the ONE level-0 arrangement
   (meshing.conform_partition extra_lines, as M2-a/M2-b already do for deck outlines); all level-0 vertices read H.
   This REPLACES integrate.cut_pass1/cut_pass2/Conformer/Canon for corridor-covered features (they remain only for the
   reject-only window gate path during migration).
6. **Junctions**: node pins (INV-C2) + one interface warp rule (section 3.4); multi-route ELEVATED complexes (K_A) keep the
   BRG-4 coupled fit as the degenerate "equal-rank component" case.
7. **Cost**: REF-1 measured fit 0.2 s and mesh 0.1-0.4 s per road [M]; ~440 Bergen routes -> ~2-4 min Python [E]; native
   port (RUST-3 path) later; measured, not assumed.

Verdict [D]: YES, the reference-line model generalises; the generalisation is a corridor = route + sections + cross-section
law + side zones, coupled ONLY through node pins and the commutative envelope. Bridges stop being an exception: they are
section kinds.

---------------------------------------------------------------------------------------------------------------------
## 3. Alternatives (evidence-weighed) and the ONE mechanism

| alt | idea | evidence | verdict |
|---|---|---|---|
| A1 patch-on-patch | keep drape; add conform taper for cut neighbours (S2b proposal), per-triangle grade clamp, landing blend clamps | [M] S2b: boundary-only conform made 0.85-3 m cliffs; each patch fixed one site and exposed another (cluster B grew at the trimmed start). AGENTS.md: a second repair round triggers redesign. Clamping forbidden by directive. | REJECTED (this is the BNE pattern the directive names) |
| A2 terrain-first | improve the terrain under roads: smoothing/flattening of the field inside road footprints (NL box grading generalised), or breaklines only | [M] P1: at +-2 m the DTM crossfall is 0.14-0.21 and at +-3.25 m ~1.0 on C1 streets; a smoothing that makes that drivable needs windows of many metres (= flattening the hillside, forbidden). Breaklines (terrain_adaptive refine lines) add vertices, not heights. Does not give a travel direction, crossfall law or junction topology. | REJECTED as mechanism; NL box grading is to be REPLACED (stage S5) |
| A3 monolithic optimiser | one global QP over all route profiles + terrain heights with soft/hard constraints (BNE-style QP profile, extended) | [D] Every change perturbs the whole solution (incremental rebuild impossible to bound); conflicting observations get averaged unless an explicit robust layer exists; BRG-4 needed coupling only inside a 2-7 Bru unit; TERR-3a shows longitudinal profiles are already right per route (no global coupling demanded by the data). [M] REF-1: per-road fits are 0.2 s; no evidence a global solve buys accuracy. | REJECTED as primary; kept ONLY as the local coupled fit inside an equal-rank elevated component (BRG-4 INV-3) |
| A4 one height field per corridor network | bivariate minimum-curvature Z(x,y) over all road polygons | BRG-4 A4 [D]: invents cross slopes on narrow curved ramps, loses route frame, lane semantics and superelevation | REJECTED |
| A5 raise tolerances / reclassify steep road triangles | | forbidden; INV-C8 | REJECTED |
| **CHOSEN: corridors with node pins and a commutative earthwork envelope** | sections 3.1-3.6 | [M] REF-1/2: shared rows give 0 mm joints (vs 159-5604 mm independent profiles); [M] TERR-3a: profiles from NVDB-Z/DTM along the centreline are already correct, the cross-section is what is wrong; [M] P1: centreline NVDB-Z ~ DTM, lateral DTM not a carriageway observation; [D] max/min envelopes are order-independent, so no precedence and no cycles | ADOPT, staged and opt-in (section 8) |

What it replaces (once a stage is accepted, for the features it covers): scene_no._road dtm_field drape of car roads;
integrate Conformer/cut_pass2 boundary conform for corridor-covered neighbours; scene_no landing_blend_clamp and portal-cut
z rules (nvdb_centreline_z_in_portal_cut, cut_walls_floor_to_ground) as section kinds; terrain.build_field road grading
(NL); refline Sites' approach truncation/FREE_END rules for at-grade continuations (FREE_END against a foreign ELEVATED
surface that is not a corridor section stays a rule). Kept: exact gate and window gate (reject-only), BRG-3 prism/carve
predicates for prisms, BRG-4 unit/coupled fit for elevated equal-rank complexes, KERB group decision (as an edge attribute).

### 3.1 Corridor graph (C0)
- Nodes: NVDB vegnett node ids (startnode/sluttnode; already read by markings/release.py) [M]; NL: NWB junction ids.
  Nodes closer than r_merge (3 m [E]) are merged into one junction (handles tiny KONNEKTERING segments, e.g. the 3 m one at
  node 820498 [M BRG-4]).
- Routes: maximal chains through degree-2 nodes, same detaljniva class, car network only (Kjorefelt-level and
  Vegtrase-level are not mixed: Vegtrase stays alignment-only as today). Key = (veglenkesekvens id, start position, end
  position, vintage); sorted.
- Sections per route from Bru/Tunnellop stedfesting intervals (deck, tunnel), connectors (BRG-4 S2), at_grade otherwise.
  A route clipped by the region box ends free (no pin) and is declared clipped_by_region.

### 3.2 Longitudinal profile (C1)
- Node heights z_n (stage 1, before routes): robust median of the incident segments' NVDB endpoint Z (one coordinate per
  node [H, BRG-4 S0 to measure]); if absent, DTM in a disc of r_node = 2 m [E] around the node on ground nodes; on a
  structure node, the structure's own observation (deck fit / NVDB). Disagreement between incident sources above
  tol_node (0.25 m [E], from P1 p5-p95 spread) -> JUNCTION_OBS_CONTRADICTION (BRG-4 code), the node keeps the
  highest-accuracy source and the register lists the others. Never averaged across a contradiction.
- Route fit (stage 2): Spline1D.fit (h = 5 m, curvature penalty order 2, fixed 8 IRLS rounds, as REF-2) with pins at both
  junction nodes. Observations: NVDB 3D Z (OBSERVED; weight from its accuracy), DTM along the centre band |t| <= 1 m
  [E] on at_grade sections only, outside every structure/tunnel plan (OBSERVED ground; weight by DTM sigma, one per metre).
  Deck sections: PC-1 / NVDB as in REF-2. Tunnel sections: NVDB only.
- Source disagreement: per station |NVDB-Z - DTM| > tol_src (0.5 m [E]; P1 ground streets p5-p95 -0.71..+0.27) ->
  NVDB-Z kept when its accuracy class is declared, DTM rejected and registered (this is C4: NVDB 0.07 vs DTM 0.37 beside
  the viaducts); with z_sentinel or no NVDB-Z -> DTM-only profile, evidence INFERRED.
- Vertical curves and grade continuity: C2 cubic spline -> grade continuous along the route by construction, vertical
  curve radius = 1/|a''| reported per knot. Design minimum radii (Appendix A) are a SOFT prior only (penalty weight), and
  a radius below the prior is a REPORTED attribute, not an edit. Grade is never bounded.
- Clearance: tunnel cover (>= 0.5 m) and road headroom (>= 4.0 m) are CHECKS after the fit. A violation is a declared
  CLEARANCE_CONFLICT. Only in spans without any accepted observation (evidence INFERRED) may one deterministic active-set
  pass add a pin at the clearance bound (recorded as PROCEDURAL). No observation is moved to satisfy clearance.

### 3.3 Cross-section (C2)
- Width per side wl(s), wr(s) with provenance ladder (first available wins, recorded per s-interval):
  OBSERVED: NL BGT rijbaan outline ray-cast (REF-2); NVDB Bredde on Bru; a future NVDB width object or FKB edge lines if
  sourced (Appendix A). DERIVED: OSM width tag (observed by mappers, ODbL) [H usefulness]. INFERRED: lane count x class
  lane-width prior (today 3.25 m for every class [M]; class priors in Appendix A). The width rule is chosen from sources
  and priors ONLY, never from slope or validator results (INV-C8). Narrowing an OBSERVED outline is forbidden.
- Crossfall law b(s), crown c(s):
  OBSERVED if lateral observations across the carriageway (AHN/PC-1 points, DTM nodes) are >= 3 per side per station and
  fit the plane/crown within sigma_lat (0.03 m [E]) over >= 60 % of the station's knot interval [E]; P1 shows this test
  fails on the C1 streets (lateral slope 0.14 -> 1.0 within 3 m) and would pass on flat NL streets.
  PRIOR otherwise: two-lane undivided = crown, one-way/ramp = one-sided, superelevation from |kappa| and a design-speed
  class prior, capped at a declared e_max; transition (superelevation runoff) over a declared length. Values: Appendix A
  (until then the region params hold provisional values, labelled provisional, e.g. crown 0.025-0.03, e_max 0.08 [H]).
- Lanes: NVDB feltoversikt (OBSERVED count), widths INFERRED (as REF-2).

### 3.4 Junction interfaces and merging corridors
- At a junction node every incident route is already at z_n (INV-C2), so centreline steps are 0; what remains is the
  cross-section mismatch along the interface (|b| w ~ 0.03 x 3.25 ~ 0.1 m [E]).
- Rank: major/minor from NVDB vegkategori + vegsystem (E > R > F > K > P), then lane count, then route key (deterministic).
  The major route's carriageway surface continues through the junction zone unchanged.
- ONE interface rule (warp): on the minor route inside its entry length L_w (from the interface back along s), the surface
  is z_minor(s,t) + w(d) * delta(s,t), delta = z_major(interface point) - z_minor(same plan point), w smoothstep from 1 at
  the interface to 0 at L_w. Interface vertices are SHARED (canonical, major's z). Bound: |delta|/L_w <= grade_break_max
  (0.05, unchanged policy) else JUNCTION_WARP_EXCEEDS (declared; never silently steepened). L_w default 10 m [E].
- Equal-rank ELEVATED complexes (K_A: merges/diverges on decks) use the BRG-4 coupled fit inside the component (hard
  equality at interface vertices); this is the only coupled solve and it is bounded by the component.
- The junction zone polygon (union of incident carriageways within the warp lengths) is one plan region in the level-0
  arrangement; attribution of its cells to routes follows BRG-4 INV-4 (nearest centreline, ties by key).
- The same warp rule is used where a corridor meets a FIXED surface that is not a corridor: an observed deck end owned by a
  rejected (M2-c) group, a portal floor, a quay edge. One rule, many sites; no site-specific patches.

### 3.5 Side zones: the earthwork envelope (local terrain reconciliation)
- Per carriageway edge (left/right, at every station) an edge type, recorded as runs on s:
  KERB (to footway/walkable: KERB-2 decides kerb or flush; h = kerb height), FLUSH (shoulder sh = 0.25 m [E] at
  carriageway crossfall), SLOPE (cut or fill face), WALL (vertical retaining wall), STRUCTURE (deck edge/fascia, portal),
  JUNCTION (shared with another carriageway).
- Envelopes over the edge points e_i of all corridors within reach d_max (8 m [E]): fill F(p) = max_i(z_ei - m_f d_i(p)),
  cut C(p) = min_i(z_ei + m_c d_i(p)), slopes m_f, m_c per material class (soil/rock priors, Appendix A). H(p) =
  clamp(DTM(p), F(p), C(p)). Max/min are commutative and associative: the result does not depend on the order of
  corridors (no precedence, no cycles). At an edge F = C = z_edge, so H is continuous onto the carriageway.
- Daylight: the SLOPE face ends where the envelope meets the DTM (daylight line, noded into the arrangement). If the
  daylight distance exceeds the available band (d_max, or a foreign plan owner is reached first: building, water, another
  carriageway, a structure prism) the run becomes WALL at the shoulder line: one vertical face between the corridor-side
  height and DTM-side height, emitted on the noded line; the side beyond keeps H = DTM. A WALL run's edge contributes to
  F/C only up to its shoulder line (so the wall stands at the road, not at d_max). The run decision is per station side
  with a minimum run length (5 m [E]) and a deterministic tie rule, so it cannot flicker. A wall run is emitted only where the
  jump exceeds T + 1 mm along the run (the KERB kerb_gate_min rule, M3-K); run ends are decided by the same rule.
- Envelope conflict between corridors (F > C at p: e.g. hairpins, a road above another within d_max) -> the fill wins
  (supports the upper carriageway) and a WALL is emitted on the lower corridor's edge where the jump > T + 1 mm; declared
  ENVELOPE_CONFLICT with both route keys.
- Edges of decks: no envelope under a deck section (clearance governs). At deck-end rows the envelope IS the approach
  embankment/abutment fill (bridge approaches become ordinary fill). Inside tunnel plans: none; portal sections use
  WALL runs (the existing portal cut walls become this edge type).
- Water/shore: envelope stops at the shore line (WALL = quay face) [D].
- Every vertex with H != DTM is an EDIT: the corridor's edit register stores area, volume, max |H - DTM| per run and side,
  and evidence class (DERIVED if the carriageway edge is OBSERVED, INFERRED if the width is INFERRED).

### 3.6 Mesh
- Carriageway: Road.strip on ONE station set (REF-2), lateral fractions include lane boundaries, edges and shoulder.
- Side zones and terrain: faces of the level-0 arrangement with carriageway outlines, shoulder lines, wall lines and
  daylight lines as extra_lines; vertex z = H. Walls: meshing.walls on the wall lines between the two side heights
  (as kerb walls today).
- Elevated sections: unchanged REF-2/BRG-4 paths. Terrain cut under contact/at-grade deck rows: the contact region is a
  carriageway region of the arrangement (no separate cut pass).

---------------------------------------------------------------------------------------------------------------------
## 4. Data contracts

Evidence classes per value (DETAIL-1 vocabulary): OBSERVED (a source measured it at adequate resolution), DERIVED (computed
deterministically from observed values, e.g. width from an observed outline), INFERRED (prior/default/model where no
adequate observation exists), PROCEDURAL (deterministic rule output with no physical claim, e.g. an active-set clearance
pin, wall placement), UNKNOWN.

Corridor record (per route, canonical integer JSON in report.corridors[] and feature attrs):
| field | content | evidence |
|---|---|---|
| route_key | veglenkesekvens id + positions + vintage (NL: wvk chain ids) | identity |
| nodes | [node id, z_n_mm, source, contradictions] | per node |
| plan | paramPoly3 pieces, max_dev_mm | OBSERVED + DERIVED smoothing |
| profile | poly pieces per knot; per-knot class (OBSERVED if >= 1 accepted obs in the knot interval else INFERRED); residual p95/max per source; rejected obs per source | per knot |
| sections | [(s_a, s_b, kind, level)] kinds at_grade, deck, connector, tunnel, portal | OBSERVED (stedfesting) or INFERRED (connector) |
| width | runs [(s_a, s_b, wl_mm, wr_mm, rule, class)] rule in {bgt_outline, nvdb_bredde, nvdb_width_object, osm_width, lanes(n)x<prior>} | per run |
| crossfall | runs [(s_a, s_b, law, b/c params, class)] law in {observed_fit, crown, one_sided, superelevation(kappa, class)} | per run |
| edges | per side runs [(s_a, s_b, type, params)] | KERB per KERB-2; SLOPE/WALL PROCEDURAL; JUNCTION DERIVED |
| envelope | m_f, m_c, d_max, material class source | INFERRED (priors) |
| edits | per side run: area_mm2, volume, max_abs_mm, class | DERIVED/INFERRED |
| conflicts | register (BRG-3 style, sorted, every rule evaluated) | - |
Feature classes emitted: carriageway `road` (drivable, unchanged class), side faces `road_side` (NEW, non-drivable,
up-facing, walkable like terrain), walls `retaining_wall` (NEW vertical physical class) or an existing wall class if its
semantics match (implementation decision, recorded in DECISIONS when made). Corridor features also emit their reference
line as a `road_centerline` line feature (policy LINE_CLASSES; VISUAL_ONLY) so the validator can measure direction without
compiler internals.

---------------------------------------------------------------------------------------------------------------------
## 5. Ownership rule (ONE) and compatibility with the exact gate

- Plan ownership is the level-0 arrangement (meshing.conform_partition) with this precedence for overlapping candidates:
  structure prisms/buildings/water (unchanged PREC) > corridor carriageway (incl. junction zones) > other source surfaces
  (footways, verges, BGT/OSM polygons) > corridor side zone (edge -> daylight/wall line) > terrain. Each face has exactly ONE
  owner; side zones never overlap carriageways; two corridors' side zones are one face set (heights from H) attributed to
  the nearer edge (ties by route key).
- Heights: H only (INV-C1/C5). Elevated sections are not level-0 and keep the REF-2/BRG-4 rules.
- Exact gate: adjacent level-0 faces share plan edges and vertices, so no positive-area overlap arises among them; walls are
  vertical (steep class) on noded lines like kerb walls (accepted by the gate today [M, M3-K]). The gate stays the only
  acceptance authority and is not edited. Exact-gate acceptance is NOT used as evidence of drivability or clearance
  (directive); those are judged by section 6 checks.
- Known gate-sensitive spots needing fixtures: wall run ends (jump within (0, T]); envelope faces meeting building bases
  (buildings_ground uses the new ground H); daylight lines that graze another feature's vertex within 1 mm snap.

---------------------------------------------------------------------------------------------------------------------
## 6. Validator changes (additive or equal-or-stricter; no threshold or existing check is changed)

Kept unchanged: connectivity.drivable_slope (combined |grad z|, plan area, 0.15), continuity.* (road_road_steps,
grade_break 0.05, centreline_profile), coverage, closure, fidelity (Bergen centreline cover 0.95; NL class IoU 0.98).
New (connectivity@N+1 / new module `corridor`), each reports plan area, 3D area, triangle count and centreline length, and
both grade (tan) and angle (atan, deg):
1. drivable_slope_direction: per drivable triangle, g_long = |grad z . tau|, g_cross = |grad z . nu| with tau from the
   nearest delivered road_centerline of the same feature (features without one: "axis unavailable", counted, never
   dropped). Report the TERR-3a decomposition table. Check A (longitudinal): per feature, 20 m window grade along the
   centreline <= max(0.15, source window grade + 0.02); windows above 0.15 that the source supports are listed as
   genuine_steep (findings, not failures); unsupported ones FAIL. Check B (crossfall): per feature, crossfall p95 <=
   crossfall_max (NEW provisional policy value 0.10 [E]: above any plausible e_max, so it flags drapes, not design).
2. carriageway_coverage (INV-C8 guard): per corridor feature, drivable plan area >= (1 - 0.02) x integral of declared
   width over the route length; area moved from a drivable to a non-drivable class between two releases must lie outside
   the declared carriageway; report drivable area per region before/after.
3. side_faces: road_side faces: slope <= declared m of their run or the run is WALL; every WALL edge closed (existing
   wall_closure semantics reused).
4. terrain_edits: every level-0 vertex with |H - DTM| > 1 mm lies within some corridor's reach; edit area/volume/max per
   corridor; a vertex outside every reach with an edit FAILS ("no global smoothing" made measurable).
5. surface_roughness: per corridor, |g - g_6m| area-weighted p95 on the carriageway <= roughness_max (NEW provisional
   0.05 [E]); report-only for one release, then a check (Rotterdam N category 64 %).
6. triangle_conditioning: share of drivable area and count with aspect > 20 or 3D area < 0.005 m2, report-only.
7. source_profile_fidelity (Bergen): per route, |mesh centreline window grade - NVDB-Z window grade| p95 <= 0.02 on
   at_grade sections whose NVDB-Z is accepted; this is the "no clamping" proof (Fjellveien 0.24 must stay 0.24 +- 0.02).
These become FAIL-capable only after one report-only release shows their values (no tuning to pass: thresholds are fixed
here before the first measurement).

---------------------------------------------------------------------------------------------------------------------
## 7. Failure cases
| case | handling |
|---|---|
| missing NVDB-Z (z_sentinel) / no NVDB (NL) | DTM/AHN centre-band profile, knots INFERRED where unobserved; P1 confirms centre-band DTM ~ NVDB-Z on ground |
| NVDB-Z vs DTM conflict > tol_src | NVDB-Z with declared accuracy kept, DTM rejected and registered; inside structure/tunnel plans the DTM is not an observation at all |
| node sources disagree > tol_node | JUNCTION_OBS_CONTRADICTION; highest-accuracy source; route fits report residual at the node |
| partial data in the region box | routes clipped_by_region end free; envelope reach clipped by the box (declared) |
| cyclic road network | no cyclic constraints: nodes are fixed before routes (DAG); loops only mean several pins per route |
| tiny segments, KONNEKTERING, close nodes | node merge within r_merge; routes shorter than 2 knots get a linear profile between pins (declared) |
| hairpins / parallel roads within d_max | commutative envelope; F > C -> wall on the lower edge, ENVELOPE_CONFLICT |
| stacked roads (bridge over road) | envelope acts at level 0 only; deck sections excluded; headroom check |
| tunnel portals | section kind portal with WALL runs; tunnel cover check; no DTM observation inside the tunnel plan (S2b root A) |
| width unknown / default | INFERRED width; edit register reports how much terrain the inferred width forces; never tuned to pass |
| conflicting width sources | ladder order; disagreements > 0.5 m [E] between two OBSERVED sources registered |
| buildings within reach | reach stops at the footprint (wall); building base re-sampled from H (fixture) |
| crash/partial writes/restarts | pure functions in the scene step; content-addressed products; no state outside |
| reused/stale ids | route keys from source identity + vintage; feature keys `cor:<route_key>:<section>:<part>[:side]` |
| cross-platform float drift | fixed iteration counts; single-threaded dense solves; profile coefficients and H canonicalised to 0.1 mm before meshing [E]; double compile and (later) native-vs-Python comparisons on the quantised output |
| BLAS/thread differences | 1 thread enforced in the corridor step (as RUST-3 rules) |

Incremental rebuild: dirty set = observations changed -> nodes whose r_node disc intersects -> routes with a changed pin or
observation -> corridors whose reach (d_max + warp L_w) intersects -> level-0 tiles intersecting those reaches. Digest per
route = sha256(sorted inputs within its buffer, pins, params, code version). Test: change one segment's Z input; the set
of changed feature digests must equal the predicted dirty set.

---------------------------------------------------------------------------------------------------------------------
## 8. Interaction with KERB-2, DETAIL-1, BRG-4, RUST-3
- KERB-2: the kerb/flush decision (M3-K group rule) becomes the KERB edge-type attribute of a corridor run; the carriageway
  side height is z_r(s,t) at the edge (not the TIN G_C); the walkable side starts at z_edge + h. The kerb wall mesh and
  the gate rule (kerb_gate_min = T + 1 mm) are reused unchanged. KERB-2 regressions at bridge ends are re-measured after S4.
- DETAIL-1: parent = corridor carriageway feature; attachment in the route's (s,t) frame (stable under re-meshing);
  the parent height sampler is z_r(s,t) (closes DETAIL-1 residual "non-flat parents"); tile keys include the route digest
  (closes residual "rebase when parent changes"); a pothole displacement is additive on z_r and never claims area.
- BRG-4: K_B unit = one route with deck/connector/deck sections; its neighbours (805617-10-14, 804742-2-7/-4-11,
  2505681-1-3, 804835, 805957, 806760 [M S2b]) become corridors pinned at the shared nodes, so their interior follows
  NVDB-Z and H instead of the DTM drape. K_A = equal-rank elevated component (BRG-4 S3), its 374 portal end = portal
  section of the same route when the tunnel road is a corridor section.
- RUST-3: route fits and envelope evaluation are embarrassingly parallel per route/tile and the native candidates after
  the Python reference is accepted (same Python-as-reference rule).

---------------------------------------------------------------------------------------------------------------------
## 9. Acceptance criteria (delivered releases, compiler validate + tools/eval/terr3a_slope_analysis.py; baselines TERR-3a)
1. Exact ownership gate OK, Bergen and Rotterdam (authority). Double compile byte-identical.
2. Bergen drivable_slope (unchanged check): over 0.15 plan-area share from 18.55 % to <= 5 % [E target, not a gate
   tuning]; over 45 deg from 3.45 % to <= 0.05 %; on corridor carriageways over 45 deg = 0 m2 (with crossfall <= e_max and
   genuine grades <= ~0.3 the combined grade cannot reach 1.0 [D]). EVERY remaining over-limit m2 is attributed: genuine
   steep supported by NVDB-Z, declared conflict, or non-corridor piece. Unattributed <= 1 % of drivable area.
3. Rotterdam no regression: <= 0.73 % / <= 0.02 % (and with S5, micro-relief share reported).
4. No clamping: source_profile_fidelity p95 <= 0.02; Fjellveien 0.24, Lungegardsbakken 0.16-0.17, Kalfarveien 0.18 windows
   reproduced within 0.02.
5. Crossfall: per corridor p95 within the declared law + 0.01; crossfall_max check passes on corridor carriageways.
6. No global smoothing: terrain_edits check passes; terrain vertices outside every reach byte-identical in height to the
   baseline drape; edit area and volume reported per corridor and per region.
7. INV-C8: carriageway_coverage passes; Bergen drivable area within +-2 % of baseline unless a width provenance changed
   (then listed per feature).
8. BRG-4 heads (K_B opt-in build): road_road_steps, void_edges, kerb_steps at the unit heads not above REG-3 (14 / 5 / PASS);
   0 joints > 0.05 m between a corridor and a pinned neighbour at their shared node rows.
9. Validator subcheck deltas reported in both directions; no subcheck newly FAIL vs REG-3 without a named physical cause
   that is accepted by review (never by threshold change).
10. Cost: compile CPU, wall, peak RSS reported vs REG-3 on a quiet machine; budget +25 % Bergen [E]; above it is a finding.

---------------------------------------------------------------------------------------------------------------------
## 10. Staged plan (sizes ESTIMATE, rounds as in BRG-4); every stage opt-in via NEW region files; committed configs untouched
- **S0 measurement (0.3 round).** Corridor graph + node z agreement report only (no geometry); validator checks 1, 4-7 in
  report-only mode against REG-3 (they need road_centerline lines: for S0 the eval tool reads NVDB like TERR-3a stage B).
  Fail-first: graph fixture with a 3 m KONNEKTERING (merged), a cycle (DAG holds), a clipped route.
- **S1 thin slice C1 hillside cluster (1 round).** compiler/real/corridor/{graph,profile,xsec,envelope,mesh}.py; region
  bergen_slice1_terr3.json limits corridors to routes of Forskjonnelsen, Fjellveien, Ovre Kalfarlien (and their junction
  nodes); every other feature unchanged. Fail-first tests (each RED on the current drape/integrate path):
  (a) synthetic 45 deg hillside with a 6.5 m default road: crossfall p95 <= law + 0.01 and side WALL/SLOPE runs exist;
  (b) H == DTM beyond reach (exact, vertex-wise); (c) envelope order independence (permute corridors, identical bytes);
  (d) T-junction of two corridors: interface vertices shared, warp <= 0.05, steps 0.
  Negative-behaviour pins (green before and after): (e) a 0.24 observed grade reproduced within 0.005 (no clamp);
  (f) an OBSERVED outline is never narrowed. Invalid fixtures that MUST be rejected/declared: (g) node with 1 m source
  disagreement -> JUNCTION_OBS_CONTRADICTION; (h) F > C hairpin -> ENVELOPE_CONFLICT + wall; (i) a width rule fed from
  slope results (API forbids: width rule inputs are source records only).
  Measure on the slice: TERR-3a numbers restricted to the cluster (baseline 16 643 m2 over / 3 643 m2 over 45 deg in
  cluster #1), edits register, gate, validator deltas, cost.
- **S2 Nygardstangen K_B heads (0.5-1 round).** Builds on bergen_slice1_brg4b.json: the K_B unit route and its neighbour
  routes as corridors pinned at the head nodes; integrate's cut/conform no longer touches corridor-covered neighbours.
  Fail-first: the S2b cliff fixture (neighbour boundary vertex conformed to 9.17 m, interior on 7.3-7.8 m DTM) RED under
  cut_pass2, GREEN under H. Plus C4 roads (Sotraveien, Fjosangerveien beside the viaducts) as corridors: NVDB-Z wins.
- **S3 Bergen region-wide corridors (1 round).** All NVDB car routes; checks 1-7 report-only for one release, then gating.
- **S4 tunnels, portals, refline migration (1 round).** Tunnel/portal section kinds replace portal z rules; Nonnekloppen
  rebuilt as a corridor with a deck section (byte identity NOT expected; compared by validator and landing checks);
  KERB-2 edge attribute; BRG-4 S3 (K_A) on the corridor graph.
- **S5 Rotterdam (1 round).** NWB routes, BGT OBSERVED widths, AHN crossfall OBSERVED, replaces box grading (opt-in);
  no-regression criterion 3; micro-relief check.
- **Default switch** only after S3 (Bergen) / S5 (Rotterdam) pass section 9 and an independent review (different model
  family) returns ACCEPT or ACCEPT-WITH-RESIDUALS. Until then: corridors, K_B units, NL replacement of grading, new
  classes and FAIL-capable new checks all stay opt-in / report-only.

---------------------------------------------------------------------------------------------------------------------
## 11. Risks and open questions
1. **Width truth [D/M].** Bergen carriageway widths stay INFERRED (lanes x 3.25 m); P1 shows the DTM cannot confirm them on
   hillsides. The envelope will then cut/fill/wall observed ground on the strength of an inferred width (edits of the order
   of 0.5-1.5 m at the strip edge [E]). Mitigation: edit register per corridor, width rule from priors only, Appendix A
   research for an observed width source. This is the main way the design could "overwrite genuine geometry".
2. **Wall/gate/validator interplay [H].** New walls and side faces meet buildings_ground, bank/step closure, void_edges and
   the exact gate's coincidence band (wall ends in (0, T]). Mitigated by fixtures and the slice, but regressions are likely
   on the first build.
3. **Metric gaming risk [D].** The new non-drivable class lowers the drivable population by construction; INV-C8 and the
   carriageway_coverage check must be reviewed as carefully as the geometry.
4. Node z equality across NVDB segments is assumed [H] (BRG-4 S0 measures it).
5. NVDB centreline lateral offset (P1 platform-centre offset p90 1-1.9 m) is not corrected: plan stays OBSERVED; a lateral
   shift inferred from a 1 m DTM is not admissible under INV-C3's resolution rule.
6. Migration keeps two level-0 paths (corridor H and legacy drape + integrate) until S4; convergence is measured, not assumed.
7. Cost of ~440 Python route fits plus envelope evaluation [E 2-4 min]; native port only after Python reference acceptance.

---------------------------------------------------------------------------------------------------------------------
## Appendix A. Focused Deep Research assignment (for the owner; not executed here)

Title: Road design priors and observed width sources for reconstructing Norwegian (Bergen) urban/hillside streets.
Purpose: provide PRIORS (never overrides) for INV-C3/C2 and section 3.5, and identify an OBSERVED carriageway-width source,
so that open3dearth does not infer cross-sections from a 1 m DTM that cannot resolve them.
Questions (cite exact document, edition/date, table/section; mark anything not found as not found):
1. Statens vegvesen handbok N100 (Veg- og gateutforming), current edition: (a) normal crossfall (tverrfall) for
   carriageways, crown vs one-sided rules; (b) superelevation vs horizontal radius and design speed, maximum
   superelevation, runoff/transition lengths; (c) maximum longitudinal grades by road class including municipal
   residential/adkomst streets and their allowed exceptions; (d) minimum vertical curve radii (crest/sag) by design speed;
   (e) standard cross-section widths (kjorebane, skulder) by dimensioning class for 2-lane undivided urban streets and
   adkomstveg; (f) rules for crossfall/grade at at-grade junctions (which road keeps its cross-section).
2. Handbok N200 (Vegbygging) or equivalent: standard cut and fill slope inclinations by material (soil, blasted rock),
   and when retaining walls replace slopes in urban settings.
3. Observed width sources for Bergen municipal streets: does NVDB hold a road-width object type (e.g. "Vegbredde") with
   carriageway width for kommunal veg in Bergen; object type id, attribute names, coverage, licence (NLOD?), API access
   (vegobjekter endpoint). FKB-Veg (Kartverket) road edge lines (kjorebanekant/vegkant): content, accuracy, licence terms
   and whether redistribution of derived geometry is allowed. OSM width tag coverage is optional.
4. Hoydedata: availability and licence of the classified LIDAR point cloud (not only DTM 1 m) for Bergen sentrum, typical
   point density, and whether it is downloadable for this tile; whether a 0.25-0.5 m DTM exists.
Deliverable: a table of values with citations, a list of sources with licences, and "insufficient evidence" where
applicable. No broad survey of other countries (CROW for NL is optional, one paragraph). Expected size: 2-4 pages.
