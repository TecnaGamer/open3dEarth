# DESIGN TERR-3: one transportation-corridor mechanism for road surfaces and their terrain (design only; rev 2, 2026-12-06, Opus 5.5)

Rev 1: task TERR-3b (design agent). Rev 2: task TERR-3c, resolving reviews/R-TERR3.md (Codex, CHANGES-REQUIRED). Change log:
Appendix B (finding -> section). Nothing here is implemented; no production code, config, gate or threshold was edited.
Authority: requirements/USER_DIRECTIVE_2026-12-06_terr3_foundation.md (TERR-3, slope, BRG-4/KERB-2, DETAIL-1 sections).
Inputs: docs/SLOPE_ANALYSIS_BERGEN.md + handoffs/TERR-3a-final.md, handoffs/BRG-4-S2b-final.md, handoffs/REG-3-final.md,
DESIGN_REF1/REF2/BRG3/BRG4 (+S2/S2b), DESIGN_DETAIL1, DESIGN_M3T3 (K3, M3-K), kerbs.py (M3-K), scene_no.py, scene.py,
terrain.py, terrain_adaptive.py, refline/{core,integrate}.py, validate/{policy,closure,connectivity}.py, ownership_exact.py.
Rev 2 adds: reviews/R-TERR3.md, research/reports/DR-1-norwegian-road-priors-and-width-sources.md (unverified Deep
Research), docs/NVDB_WIDTH_COVERAGE.md + handoffs/TERR-3W-final.md (coordinator width measurement). New evidence:
probe P1 (section 0.2; /home/tecnagamer/open3dearth-data/out/terr3b/xsec_probe.{py,json}) and rev-2 check E1
(section 3.5.8; /home/tecnagamer/open3dearth-data/out/terr3c/envelope_check.{py,json}, synthetic, numpy, 1 thread).

Labels: [P] PUBLISHED, [P?] PUBLISHED per DR-1 but NOT re-verified against the primary document (never encoded as a fact,
only as a provisional prior), [M] LOCAL-MEASURED, [D] DEDUCED, [E] ESTIMATE, [H] HYPOTHESIS. Untouchable and unchanged:
ownership_exact Policy (T = coincide_mm 50, theta_F 60 deg, alpha), validate/policy.py thresholds (drivable_grade_max 0.15,
step_max_m 0.05, grade_break_max 0.05, ...), BRG-3/4 rule constants. Units everywhere: grade g = tan(theta) (dimensionless,
also written as %), angle theta = atan(g) in degrees; 0.15 = 8.53 deg, 1.0 = 45 deg. Every numeric default marked [E] is
fixed here, before any measurement of the candidate, and may only change by a recorded design revision (never to pass).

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

Rev-2 additions (code facts the review pointed at; [M] read from code):
9. scene_no.PREC (lower wins): tunnel_cut 0, pier/building 1, road_car 2, road_lane 3, road_cycle/road_walk 4,
   road_sidewalk 5, road_stairs 6, water 7. Bergen roads currently win over water (rev 1 wrongly said the reverse).
10. scene.ground_z = Field.sample (bilinear on the field nodes) then the shore rule: a level-0 vertex shared with a water
    face is raised pointwise to wl + T + 1 mm (set_shore). Every draped triangle lies inside one field cell (Field.upper
    docstring; terrain_adaptive refinement lines are extra arrangement lines), so the delivered ground is a PL interpolant
    of bilinear samples on a triangulation refined inside cells. build_field grades nodes inside road footprints (NL).
11. The portal builder (scene_no._tunnel_wall_levels) shares vertical column levels between portal cut walls and bore walls
    at lattice keys (conforming vertical edges at the portal); the cut wall traces are ztop = max(field, zf) and
    wall_bot (scene_no._portal_fns).
12. Spline1D.fit is a dense penalised solve over ALL coefficients of a route (core.py fit): the curvature penalty and the
    KKT pins couple every coefficient, so one observation change can move the whole route (finite, decaying influence).
13. M3-K (DESIGN_M3T3): two flat surfaces sharing an edge with 0 < |dz| <= T overlap by micrometres in the gate projection
    (413 DOUBLE_OWNERSHIP in the first per-vertex kerb build): no vertical step on a shared edge may lie in (0, T]; a kerb is
    >= kerb_gate_min = T + 1 mm and never tapers along a shared edge; one decision per connected group.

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
  a few percent [H; DR-1 found no current N100 value, section 0.3]). CONSEQUENCE: the DTM is a valid LONGITUDINAL
  observation of these streets (centre band) but NOT a valid observation of their cross-section; the DTM beside them is a
  valid observation of the GROUND. Probe limits: one threshold pair, no point cloud, bilinear 1 m, no field truth; width
  truth stays unknown [D]. The probe cannot separate pavement width, raster blur and centreline offset (R-TERR3 s5).

### 0.3 Rev 2: width sources and priors (DR-1, TERR-3-W)
1. [M, TERR-3-W] NVDB has NO observed carriageway width for municipal (K) or private (P) roads in the Bergen slice. Of
   20.49 km slice road length 12.1 % has an observed carriageway width (838 Kjorebanebredde 9800 / 583 Kjorebanebredde
   5556), all on E/F/R roads. K (6.3 km) and P (4.9 km) have 0 %, and hold 94.4 % (22 157 of 23 472 m2) of the TERR-3a
   over-limit area; 2.5 % (577 m2) of over-limit area lies on features with >= 50 % observed width. Forskjonnelsen,
   Fjellveien, Ovre Kalfarlien, Byfjellene, Ole Irgens' vei: 0 width objects (bbox-free probe with positive control).
2. [M, TERR-3-W] Observed E/F/R widths are WIDER than the default (583 Kjorebanebredde median 7.37 m, 37 of 39 > 6.5 m;
   838 Dekkebredde median 8.09 m): no evidence for narrow hillside streets, and no evidence against them either.
3. [M, TERR-3-W] 583 is "historisk" (catalogue: use 838); 838 provenance fields are Grunnlag 9534, Datafangstmetode FKB 9535,
   dates 9533/13098, Noyaktighet grunnlagsdata 9539 (cm; 18-54 cm where present, missing on 357 of 389). Dekkebredde
   includes paved shoulder (an UPPER bound of the carriageway, DERIVED). DR-1's attribute name for 5556 was wrong. Licence:
   project records NLOD 2.0, the Les API OpenAPI document says NLOD 1.0 (unresolved; licensing owner).
4. [P?, DR-1] N100:2026 ed. 2.5 exists; crossfall, superelevation, max grade, vertical radii, widths and junction rules:
   NOT FOUND in the current N100. Historical V120 (May 2019) gives 3 % crown on paved two-lane tangents and an 8 % historical
   max superelevation for main roads, with insufficient evidence to carry them to Bergen urban/access streets. N200 (2024)
   tables: cuts in loose material 1:1.5 to 1:3 (moraine 1:2-1:2.5), fills 1:1.5 (stone/gravel) to 1:3, blasted-stone fill to
   1:1.25; rock cuts site-specific (no universal value); no automatic retaining-wall rule. FKB-Veg 5.0 edges: class 1,
   3/10 cm (FKB-A); redistribution of FKB-derived geometry for Bergen: insufficient evidence. Bergen 10 pkt point cloud
   2022/2024 catalogued, Norge digitalt licence, download status unconfirmed.
   Consequence [D]: every crossfall, superelevation, side-slope and vertical-radius value in this design is a provisional
   PRIOR (labelled [E]/[H]), never a norm; no N100 number is encoded.

### 0.4 Rev 2: review findings and the root cause (R-TERR3; second substantive round -> root-cause reassessment)
R-TERR3 raised six blocking findings (height law, junction partition, ownership/closure x2, gameable coverage guard, width)
plus failure-population, budget, determinism, parent-sampler and slice-order findings. They are related, and AGENTS.md
requires a root-cause answer rather than patches. Root cause [D]: rev 1 specified the right mechanisms, but as SEPARATE
emitters and derivations: heights (H), plan ownership (arrangement), the carriageway mesh (Road.strip), walls (meshing.walls),
junction attribution (nearest centreline) and the validators' footprint (the candidate's own declared width) were each
defined independently, with no single object that fixes, for every plan point, ONE owner, ONE height evaluator and, for
every discontinuity, ONE emitter; and no footprint fixed independently of the candidate. Every blocking finding is an
instance: conflicting walls (two placement rules), Road.strip vs arrangement subdivisions, nearest-centreline vs major-route
heights, wall-end traces, coverage gaming. Rev 2 therefore adds two authoritative objects and derives everything else:
- **L0C, the level-0 corridor complex** (sections 3.5-3.6, 5): one snapped planar arrangement per region; every face has
  exactly one owner and one height evaluator; level-0 corridor surfaces are CONTINUOUS (walls are steep envelope faces,
  not discontinuities); the only discontinuous level-0 edges are structure, kerb, water and building edges, each with
  two declared traces and exactly one emitter. Road.strip is no longer a separate level-0 emitter.
- **F_I, the intended footprint** (sections 3.3, 6): per route and sheet, computed from source records and a versioned
  width-rule table BEFORE meshing, by the validator's own code path, never from the candidate.

---------------------------------------------------------------------------------------------------------------------
## 1. Root invariants (what must hold; the mechanism in section 3 is the ONE way to make them hold)

- **INV-C1 (one evaluator per level-0 face; rev 2).** L0C partitions the level-0 region. Every face has ONE evaluator:
  CARRIAGEWAY faces z_r(s,t) (+ junction warp, 3.4), JUNCTION faces H_J (3.4), KERB-band faces (M3-K band, 3.5.6), SIDE
  faces and every other level-0 face inside the edit domain Omega H_R (3.5.5), faces outside Omega the baseline sampler B
  (3.5.2). The delivered surface is the PL interpolant of the evaluator at shared vertices, refined until
  |evaluator - linear| <= z_tol (2 mm, REF-2 value) at edge midpoints and centroids. Consequences: (a) H_R equals z_edge on
  every eligible platform edge (F = C = z_edge there, 3.5.5), so carriageway edges have step 0 by construction; (b) cluster
  B is impossible (no post-hoc conform: interior and boundary vertices of a neighbour read the same evaluator); (c) edits
  are confined to Omega, a noded region fixed by plan geometry, and the baseline SURFACE (not only vertex heights) is
  preserved outside it (3.5.2).
- **INV-C2 (one profile per route, pinned at shared nodes).** A route is a chain of NVDB veglenke segments through degree-2
  nodes and through the THROUGH pair of a junction (3.4; NL: NWB wegvak chain). Its longitudinal profile a(s) is ONE robust
  spline fit. At every junction (merged node cluster, 3.1) all incident routes are pinned to ONE node height z_n estimated
  once, before any route fit, from observations within r_node of the node. Pins flow node -> route only; nothing flows back,
  so the constraint graph is a DAG regardless of cycles in the road network. A pin fixes the centreline value at the node
  point only; interface position, width and grade are fixed by the junction partition (3.4), not by the pin.
- **INV-C3 (cross-section from a declared law, not from a drape).** b(s) (crossfall/superelevation) and c(s) (crown) are
  OBSERVED only where lateral observations pass the independent-support and plausibility test (3.3); otherwise they come
  from a declared prior law. The DTM's lateral variation across a carriageway is never copied into it when the test fails.
- **INV-C4 (observations are preserved or declared, measured on the DELIVERED mesh; rev 2).** Each eligible source window
  (fixed from source records alone, 6.2) is either within tolerance of the DELIVERED surface (after fit, warp, clearance pins
  and quantisation), or declared in the corridor's contradiction register with source, cause and residual. Priors never
  override an accepted observation. There is no grade or crossfall bound anywhere in the compiler (no clamp, no cap, no
  per-triangle limit); the soft vertical-curve prior is a penalty whose effect is itself measured by the delivered residual.
- **INV-C5 (identity independent of H; rev 2).** Plan ownership is decided before H from fixed inputs (source plan geometry,
  route surfaces z_r and prism heights, 5.2); H never changes an owner. Changing an owner's polygon changes H only inside
  Omega of the affected contributors.
- **INV-C6 (structures are sections of the same corridor).** Deck, connector, approach, at-grade, tunnel and portal are
  section kinds on ONE route surface (REF-2/BRG-4 sections generalised). A structure never repairs itself by editing a
  neighbour: a neighbour that meets it is a corridor pinned at the shared node, and the terrain between them is H.
- **INV-C7 (determinism and bounded rebuild; rev 2).** H, every pin, every profile and every L0C decision are pure
  functions of sorted inputs and params, with declared tie rules. Influence is declared per dependency (7.2); a route fit is
  a ROUTE-wide dependency (not knot-local), and invalidation is transitive over old and new footprints.
- **INV-C8 (validation cannot be gamed by classification; rev 2).** The drivable footprint is judged against F_I, which is
  fixed from source records and a versioned width-rule table before meshing and recomputed by the validator; no delivered
  face of a non-drivable class may lie inside F_I (beyond the declared discretisation tolerance), and missing area is
  judged as a spatial difference per route and sheet, never as a total.
- **INV-C9 (one continuous level-0 corridor surface; rev 2, new).** Within L0C, a vertical discontinuity exists only on a
  declared STRUCTURE, KERB, WATER or BUILDING edge interval; there its two traces differ by >= T + 1 mm along the whole
  interval or the interval is a declared conflict, and exactly one emitter closes it. Nowhere does a level-0 shared edge
  carry a step in (0, T] (M3-K representation limit of the exact gate).
- **INV-C10 (one delivered parent surface; rev 2, new).** Kerbs, DETAIL-1 displacements and asset placement, collision and
  markings read ONE sampler of the delivered parent geometry at ONE parent revision (section 8.1).

---------------------------------------------------------------------------------------------------------------------
## 2. Can the reference-line model become the shared corridor mechanism? (evaluation)

### 2.1 What REF-1/2, BRG-3/4 already provide [M from code and design records]
| capability | where | status for corridors |
|---|---|---|
| C2 plan line with (s,t), paramPoly3 export, max deviation recorded | core.RefLine | reuse as is |
| z(s,t) = a + b t + c t^2, penalised spline fit, KKT pins, robust IRLS | core.Spline1D, sites fit | reuse; pins become node pins (INV-C2) |
| ONE station set (plan and height chord error), lateral fractions incl. lanes | Road.stations, lateral_fracs | reuse; station rows and fractions become L0C lines (3.6) |
| sections with kind/level (deck, approach, connector) | Road.sections, S2 chain units | generalise kinds: at_grade, deck, connector, tunnel, portal |
| shared-row strips: joint step 0 by construction | Road.strip | reuse for ELEVATED sections only; level-0 carriageway faces are L0C faces on the same rows (3.6) |
| slab/fascia/abutment on shared nodes | Road.slab, integrate | reuse for deck sections (STRUCTURE edge emitter, 3.5.6) |
| per-property provenance (plan/elevation/crossfall/width/lanes) | REF-2 | reuse; extend to the evidence classes of section 4 |
| conflict register, reject-only exact window gate | BRG-3 | reuse per corridor component |
| trim at tunnel plan (S2b) | scene_sites.trim_at_tunnels | absorbed: tunnel is a section kind, not a trim |
| route graph by NVDB node ids | BRG-4 design (S0) / markings release | the corridor graph |

Evidence limits (R-TERR3 s2, [M]): REF-1 measured 0 deck-to-approach steps on shared rows; REF-2 accepted 1 of 11 Bergen
groups (rejections: deck overlaps, prism contacts, foreign deck ends); K_B's chained unit passed the exact gate but S2b moved
road_road_steps 14 -> 24 and void_edges 5 -> 14, failed kerb_steps and exposed a markings regression; K_A includes a merge, a
diverge and a lateral overlap with no shared node; BRG-4 S0 found 0 endpoint-Z spread at 728 nodes in its slice and left
K_A's sheet and Bru-to-node checks open. The evidence supports reuse WITHIN a route; the cross-route integration is new and
is gated by K_A and K_B (section 10).

### 2.2 What must change
1. **Scope**: from "configured Bru + continuation" Sites to EVERY car route (NVDB detaljniva != Vegtrase; NL NWB). Approaches
   cease to exist as a concept: an approach is the adjacent at-grade section of the same route.
2. **Observation weighting by stated accuracy, not by sample density** (S2b root cause A [M]). Each source contributes at
   most one effective observation per source per metre with weight 1/sigma^2 from its declared accuracy (NVDB geometry
   quality where present, DTM sigma, PC-1 fit residual). Within a tunnel/deck plan the DTM is not an observation of the road.
3. **Cross-section law** (INV-C3) instead of "b penalty-extrapolated flat" (REF-1 Bergen: crossfall not observed).
4. **Side zones and the earthwork envelope** (section 3.5): new. This is the "second mechanism" BRG-4 S2b asked for, but as
   the SAME law that also fixes the hillside streets, not a bridge-head patch.
5. **Level-0 integration (rev 2)**: corridor platforms, station rows, lateral fractions, junction boundaries, Omega and the
   envelope switching lines are noded into L0C, the ONE level-0 arrangement (meshing.conform_partition extra_lines, as
   M2-a/M2-b do for deck outlines); every level-0 face is emitted from L0C with its one evaluator. This REPLACES
   integrate.cut_pass1/cut_pass2/Conformer/Canon for corridor-covered features (they remain only for the reject-only window
   gate path and for legacy features during migration, 5.4).
6. **Junctions (rev 2)**: node pins (INV-C2) + ONE canonical junction partition with one surface evaluator and one interface
   warp rule (section 3.4); multi-route ELEVATED complexes (K_A) keep the BRG-4 coupled fit as the degenerate "equal-rank
   component" case, and BRG-4's COMPONENT_MULTI_SHEET rejection is preserved until a sheet split is designed.
7. **Cost**: REF-1 measured fit 0.2 s and mesh 0.1-0.4 s per road [M]; ~440 Bergen routes -> ~2-4 min Python [E]; native
   port (RUST-3 path) later; measured, not assumed.

Verdict [D]: YES, the reference-line model generalises within a route; across routes it generalises ONLY through L0C
(junction partition, envelope, ownership) and F_I. Bridges stop being an exception: they are section kinds.

---------------------------------------------------------------------------------------------------------------------
## 3. Alternatives (evidence-weighed) and the ONE mechanism

| alt | idea | evidence | verdict |
|---|---|---|---|
| A1 patch-on-patch | keep drape; add conform taper for cut neighbours (S2b proposal), per-triangle grade clamp, landing blend clamps | [M] S2b: boundary-only conform made 0.85-3 m cliffs; each patch fixed one site and exposed another (cluster B grew at the trimmed start). AGENTS.md: a second repair round triggers redesign. Clamping forbidden by directive. | REJECTED (this is the BNE pattern the directive names) |
| A2 terrain-first | improve the terrain under roads: smoothing/flattening of the field inside road footprints (NL box grading generalised), or breaklines only | [M] P1: at +-2 m the DTM crossfall is 0.14-0.21 and at +-3.25 m ~1.0 on C1 streets; a smoothing that makes that drivable needs windows of many metres (= flattening the hillside, forbidden). Breaklines (terrain_adaptive refine lines) add vertices, not heights. Does not give a travel direction, crossfall law or junction topology. | REJECTED as mechanism; NL box grading is to be REPLACED (stage S5) |
| A3 monolithic optimiser | one global QP over all route profiles + terrain heights with soft/hard constraints (BNE-style QP profile, extended) | [D] Every change perturbs the whole solution (incremental rebuild impossible to bound); conflicting observations get averaged unless an explicit robust layer exists; BRG-4 needed coupling only inside a 2-7 Bru unit; TERR-3a shows longitudinal profiles are already right per route (no global coupling demanded by the data). [M] REF-1: per-road fits are 0.2 s; no evidence a global solve buys accuracy. | REJECTED as primary; kept ONLY as the local coupled fit inside an equal-rank elevated component (BRG-4 INV-3) |
| A4 one height field per corridor network | bivariate minimum-curvature Z(x,y) over all road polygons | BRG-4 A4 [D]: invents cross slopes on narrow curved ramps, loses route frame, lane semantics and superelevation | REJECTED |
| A5 raise tolerances / reclassify steep road triangles | | forbidden; INV-C8 | REJECTED |
| A6 (rev 2) vertical retaining walls as discontinuities on platform edges | wall = vertical face between two traces at the platform edge (rev 1) | [D, R-TERR3 s1/s3] needs a placement rule per conflict, a taper through (0, T] at every wall end (M3-K: gate DOUBLE_OWNERSHIP), and a second emitter beside meshing.walls; [M E1] the rev-1 conflict rule is inconsistent at the reviewer's counterexample | REJECTED for corridor earthworks; vertical faces remain only for structures, kerbs, quays, buildings (existing emitters) |
| **CHOSEN: corridors with node pins, a canonical junction partition and a commutative earthwork envelope in ONE level-0 complex** | sections 3.1-3.6, 5 | [M] REF-1/2: shared rows give 0 mm joints (vs 159-5604 mm independent profiles); [M] TERR-3a: profiles from NVDB-Z/DTM along the centreline are already correct, the cross-section is what is wrong; [M] P1: centreline NVDB-Z ~ DTM, lateral DTM not a carriageway observation; [D] max/min envelopes are order-independent; [M E1] with pre-decided slope escalation F <= C everywhere, permutation-invariant, the counterexample closes | ADOPT, staged and opt-in (section 10) |

What it replaces (once a stage is accepted, for the features it covers): scene_no._road dtm_field drape of car roads;
integrate Conformer/cut_pass2 boundary conform for corridor-covered neighbours; scene_no landing_blend_clamp and portal-cut
z rules (nvdb_centreline_z_in_portal_cut, cut_walls_floor_to_ground) as section kinds (the portal cut-wall EMITTER and its
shared column-level contract are kept, 3.5.6); terrain.build_field road grading (NL, for corridor-covered roads);
refline Sites' approach truncation/FREE_END rules for at-grade continuations (FREE_END against a foreign ELEVATED surface
that is not a corridor section stays a rule). Kept: exact gate and window gate (reject-only), BRG-3 prism/carve predicates
for prisms, BRG-4 unit/coupled fit and COMPONENT_MULTI_SHEET rejection for elevated equal-rank complexes, KERB group
decision (as an edge attribute).

### 3.1 Corridor graph (C0)
- Nodes: NVDB vegnett node ids (startnode/sluttnode; already read by markings/release.py) [M]; NL: NWB junction ids.
- **Node merge (rev 2).** Two nodes are merged into one junction iff ALL hold: (a) they are joined by a car-network chain of
  plan length <= r_merge (3 m [E]; e.g. the 3 m KONNEKTERING at node 820498 [M BRG-4]); (b) every incident section at both
  nodes is level 0 (no deck, connector or tunnel section within r_merge of the node); (c) |z_n1 - z_n2| (NVDB endpoint Z)
  <= dz_merge (0.5 m [E], > tol_node). Plan proximity WITHOUT a joining chain never merges. Union-find over sorted pairs.
  Hence grade-separated routes (a ramp node under a deck, a tunnel node under a street) are never merged: they share no
  short chain, and/or fail (b)/(c). If two level-0 platforms that are NOT merged overlap in plan, the pair is
  STACKED_LEVEL0 (declared; both route intervals stay on the legacy path), the at-grade analogue of BRG-4's
  COMPONENT_MULTI_SHEET, which is itself kept unchanged for elevated components.
- Routes: maximal chains through degree-2 nodes AND through the THROUGH pair of each junction (two incident ends with the
  same vegsystemreferanse, else deflection < 35 deg, best by rank then key; BRG-4 continuation rule), same detaljniva
  class, car network only (Kjorefelt-level and Vegtrase-level are not mixed: Vegtrase stays alignment-only as today).
  Key = (veglenkesekvens id, start position, end position, vintage); sorted.
- Sections per route from Bru/Tunnellop stedfesting intervals (deck, tunnel), connectors (BRG-4 S2), at_grade otherwise.
  A route clipped by the region box ends free (no pin) and is declared clipped_by_region.

### 3.2 Longitudinal profile (C1)
- Node heights z_n (stage 1, before routes): robust median of the incident segments' NVDB endpoint Z (one coordinate per
  node [H, BRG-4 S0 to measure]); if absent, DTM in a disc of r_node = 2 m [E] around the node on ground nodes; on a
  structure node, the structure's own observation (deck fit / NVDB). Disagreement between incident sources above
  tol_node (0.25 m [E], from P1 p5-p95 spread) -> JUNCTION_OBS_CONTRADICTION (BRG-4 code), the node keeps the
  highest-accuracy source and the register lists the others. Never averaged across a contradiction.
- Route fit (stage 2): Spline1D.fit (h = 5 m, curvature penalty order 2, fixed 8 IRLS rounds, as REF-2) with pins at both
  junction nodes (interior pins for through routes). Observations: NVDB 3D Z (OBSERVED; weight from its accuracy), DTM along
  the centre band |t| <= 1 m [E] on at_grade sections only, outside every structure/tunnel plan (OBSERVED ground; weight by
  DTM sigma, one per metre). Deck sections: PC-1 / NVDB as in REF-2. Tunnel sections: NVDB only.
- Source disagreement: per station |NVDB-Z - DTM| > tol_src (0.5 m [E]; P1 ground streets p5-p95 -0.71..+0.27) ->
  NVDB-Z kept when its accuracy class is declared, DTM rejected and registered (this is C4: NVDB 0.07 vs DTM 0.37 beside
  the viaducts); with z_sentinel or no NVDB-Z -> DTM-only profile, evidence INFERRED.
- Vertical curves and grade continuity: C2 cubic spline -> grade continuous along the route by construction, vertical
  curve radius = 1/|a''| reported per knot. Design minimum radii are a SOFT prior only (penalty weight; no value is
  sourced, 0.3), and a radius below the prior is a REPORTED attribute, not an edit.
- **Grade fidelity rule (rev 2; no cap).** There is no longitudinal grade bound in the fit, the warp, the clearance pass or
  the mesher. The penalty weight lam is FIXED per region before measurement and is the only smoothing; its effect is not
  assumed harmless but measured: the fidelity check (6.2 check G2) compares DELIVERED mesh grades with every eligible source
  window. If a reliable steep window (accepted NVDB-Z) is flattened by more than tol_g, the route FAILS; lam is not tuned
  per route to pass (a lam change is a design revision applied to all routes). Fixtures: synthetic 0.24 and 0.35 grades,
  a 15 m 0.30 ramp between flat runs (short-extreme case), each reproduced within 0.005 on the delivered mesh.
- Clearance: tunnel cover (>= 0.5 m) and road headroom (>= 4.0 m) are CHECKS after the fit. A violation is a declared
  CLEARANCE_CONFLICT. Only in spans without any accepted observation (evidence INFERRED) may one deterministic active-set
  pass add a pin at the clearance bound (recorded as PROCEDURAL). No observation is moved to satisfy clearance; a pin that
  would move an accepted observation by more than its tolerance is a declared conflict instead.

### 3.3 Cross-section (C2) and width provenance (rev 2)
- **Width provenance contract** (per route s-interval, per side; first available wins; recorded as width_source):
  | rank | width_source | evidence class | notes |
  |---|---|---|---|
  | 1 | nvdb_838_kjorebane (9800) | OBSERVED | carriageway width from FKB base data; Noyaktighet 9539 recorded when present [M TERR-3-W] |
  | 2 | nvdb_583_kjorebane (5556) | OBSERVED (historic, weaker) | used only where no 838; Dataopprinnelse/date recorded |
  | 3 | bgt_outline (NL), nvdb_bredde on Bru | OBSERVED / DERIVED | as REF-2 |
  | 4 | nvdb_838_dekke_upper_bound (9537) | DERIVED upper bound | includes paved shoulder: width <= Dekkebredde; carriageway = lanes(n) x prior clipped to <= Dekkebredde |
  | 5 | osm_width (if ever sourced; ODbL, LIC-2) | DERIVED [H usefulness] | not in inputs today |
  | 6 | default_lanes (lanes(n) x 3250 mm) | INFERRED | NEVER labelled OBSERVED; carries the promotion blocker below |
  The width rule reads source records and the versioned width-rule table width_rules@N only (never slope, DTM or validator
  results; INV-C8). Narrowing an OBSERVED width is forbidden. Disagreement > 0.5 m [E] between two OBSERVED sources is
  registered. The table (rule order, lane prior, shoulder sh) is a versioned file whose digest enters the release inputs.
- **Bergen reality [M, 0.3]:** the C1 hillside streets are K/P roads with source rank 6 only. NVDB cannot carry C1's width.
- **Width promotion blocker (rev 2; R-TERR3 s5).** An INFERRED-width interval may become default ONLY if it passes the
  predeclared ground-displacement limit: on every station side, inside the INFERRED part of the carriageway, the observed
  ground displacement D_g = max |z_r(s,t) - B_obs(s,t)| over field nodes that are OBSERVED (not void-filled) is <= dg_max
  (0.30 m [E], fixed now; of the order of the P1 NVDB-DTM centreline spread on ground streets). Fallback when it fails: the
  interval is WIDTH_UNSUPPORTED; the default build keeps the legacy path for that route, opt-in builds keep the corridor
  geometry with the declaration, and the register lists D_g per station side. The other way to lift the blocker is an
  INDEPENDENT footprint (a width source of rank <= 5, or FKB-Veg / point-cloud kerb lines used at least as a local
  validation reference) - acquisition and licence are user/coordinator decisions (0.3 item 4), not assumed here.
  Expected outcome [D from P1: DTM lateral slope ~1.0 at +-3.25 m]: C1 K/P streets FAIL dg_max at the strip edge (about 1 m),
  so C1 cannot become default on NVDB + 1 m DTM alone. The design states this instead of hiding it in an edit register.
- Crossfall law b(s), crown c(s):
  OBSERVED only if, per station and side, (i) >= 3 INDEPENDENT supports lie inside the carriageway: distinct DTM raster
  cells (cell centres, not interpolated samples: several bilinear samples in one 1 m cell count once), distinct AHN/PC-1
  points, (ii) the source layer is ground-classified and registered to the plan line (lateral registration: the NVDB
  centreline offset measured as in P1 must be <= 0.5 m [E] at that station, else the layer is not admissible), (iii) the
  fitted plane/crown has residual <= sigma_lat (0.03 m [E]) AND its slope is PLAUSIBLE: |b| <= e_max_prior + 0.02 (a planar
  hillside passes a residual test but fails plausibility), over >= 60 % of the knot interval [E]. P1 shows (i)-(iii) fail
  on the C1 streets and would pass on flat NL streets.
  PRIOR otherwise: two-lane undivided = crown, one-way/ramp = one-sided, superelevation from |kappa| and a design-speed
  class prior, capped at a declared e_max; transition over a declared length. Values: provisional region params, labelled
  [H] (crown 0.025-0.03 after V120 2019 [P?], e_max 0.08 [P?] historical main-road value; no Bergen urban value found, 0.3).
- Lanes: NVDB feltoversikt (OBSERVED count), widths INFERRED (as REF-2).
- Shoulder: sh = 0.25 m [E] at carriageway crossfall on FLUSH/SLOPE sides; class road_verge (existing, non-drivable,
  walkable); the shoulder is OUTSIDE F_I (carriageway only), so it is never an in-footprint relabel.

### 3.4 Junctions: ONE canonical partition (rev 2; replaces rev-1 3.4)
Per junction J (merged node cluster, 3.1), in this order, from fixed inputs only:
1. **Incident ends and the major route.** Incident route ends are sorted by rank: NVDB vegkategori E > R > F > K > P, then
   lane count, then route key (no ties). The MAJOR is the highest-ranked THROUGH route (3.1) at J; J's node is an interior
   point of it. If J has no through pair: the highest-ranked end is the major, its surface is extended beyond its end by at
   most r_J along s with its end grade and crossfall (declared JUNCTION_NO_THROUGH). The rank rule is a PRIOR [H]: DR-1 found
   no N100 rule for which road keeps its profile.
2. **Junction region J_P (shared geometry).** For every incident route, r_J,route = the smallest s-distance from the node
   beyond which its carriageway neither overlaps nor touches (gap < 2 sh) any other incident carriageway, plus m_J = 1 m [E].
   J_P = union of the incident carriageways within their r_J (no fillets: no invented pavement; concave corners are left
   to the side zone, like the BRG-4 gore). The INTERFACE of a minor route m is its station row at s_I = r_J,m from the node,
   INSERTED into m's station set; its vertices (m's lateral fractions at s_I, snapped) are the shared vertices of J_P's
   boundary there. Because r_J includes every overlap, carriageways outside J_P never overlap: warp zones of different
   minors are disjoint in plan by construction.
3. **One owner, one evaluator.** J_P is ONE face set owned by the junction feature (key cor-j:<min node id>, class road,
   drivable). Its evaluator is H_J(p) = the major's surface extended laterally: z_M(s_M(p), t) for |t| <= w_M, and beyond the
   major's edge the edge value plus the edge crossfall times the extra offset (linear in t). s_M(p) = projection on the
   major's reference line; a non-unique projection within J_P (beyond the evolute) is JUNCTION_PROJECTION_AMBIGUOUS
   (declared; J stays legacy). Nearest-centreline attribution survives ONLY as a label (markings, lanes), never for heights
   or ownership.
4. **Warp (minor routes).** On minor m, for s in [s_I - L_w, s_I] (u = (s - s_I + L_w)/L_w in [0, 1]):
   z_m*(s,t) = z_m(s,t) + delta(t) (3u^2 - 2u^3) + L_w gamma(t) (u^3 - u^2), with delta(t) = H_J(interface point t) -
   z_m(s_I,t) and gamma(t) = dH_J/ds_m - dz_m/ds at the interface (cubic Hermite: value AND grade match at the interface, so
   the interface has no grade break by construction; zero correction and zero added slope at u = 0).
   Peak added grade (exact for constant delta, gamma; [M E1]): max|dz*/ds - dz/ds| <= 1.5 |delta|max / L_w + |gamma|max
   (the smoothstep term peaks at 1.5 delta/L_w at u = 1/2; the Hermite slope term has max |3u^2 - 2u| = 1 at u = 1).
   Added crossfall <= max_t |d delta/dt| + L_w (4/27) max_t |d gamma/dt| (reported).
   Limit (rule, not tuning): L_w = max(L_w0 = 10 m [E], 1.5 |delta|max / g_w) with g_w = grade_break_max = 0.05 (policy
   value used as the limit of the RECONSTRUCTION term). The gamma term is the observed grade difference between the two
   routes; it is not limited, it is reported as a vertical curve (radius >= L_w / (4 |gamma|)) and its effect on
   observations is a separate fidelity population (6.2 G2, junction windows). If the required L_w exceeds the available
   length (see 5), JUNCTION_WARP_EXCEEDS is declared and J stays legacy (never silently steepened).
5. **Overlapping warp zones along one route.** If a minor route has interfaces at both ends with s_I2 - s_I1 < 2 L_w, both
   warp lengths become (s_I2 - s_I1)/2; the limit of 4 is re-checked with that length.
6. **Route ends at a node.** A minor ending at J ends at its interface (normal case). A route entirely inside J_P (short
   KONNEKTERING) is absorbed (no warp, no own faces). A degree-1 end (cul-de-sac) is a free end: its end row is an eligible
   envelope edge (3.5.3). A region-box end is CLIP (no envelope, declared open boundary).
7. **Fixed (non-corridor) surfaces.** Where a corridor meets an observed deck end of a rejected (M2-c) group, a portal floor
   or a quay edge, the same warp with H_J replaced by that surface's delivered edge trace is used (one rule, many sites).
8. **Equal-rank ELEVATED complexes** (K_A merges/diverges on decks) keep the BRG-4 coupled fit with hard equality at
   interface vertices and COMPONENT_MULTI_SHEET rejection (unchanged); a deck-level junction is never an L0C junction.
9. **Delivered tests (6.2 G6):** grade break across every interface line on the DELIVERED mesh <= grade_break_max + 0.005
   (mesh tolerance [E]); delivered added grade vs the unwarped model <= the bound of 4 + 0.005. Fixtures: T, Y, 4-way with
   two through routes, two minors whose carriageways overlap before the node, a short route between two junctions (5),
   a route ending at J, a cul-de-sac, a ramp node under a deck within 3 m (NOT merged), two unconnected level-0 nodes within
   3 m at 0.4 m and at 2 m height difference (not merged; the overlapping pair -> STACKED_LEVEL0). K_B (single route) and
   K_A (multi-route, elevated) are the real-data integration gates (section 10).

### 3.5 Side zones: the earthwork envelope as ONE height law (rev 2; replaces rev-1 3.5)
#### 3.5.1 Domains
- Platform P_r of route r: carriageway [-wl(s), wr(s)] plus shoulder sh (FLUSH/SLOPE sides) or the kerb band (KERB sides,
  3.5.6), on at_grade, approach, portal and level-0 connector/contact sections. Its outer edge per side is the polyline
  through the station-row vertices at t = +-(w + sh) (ONE station set; the same snapped vertices L0C uses).
- Edge runs per side, maximal s-intervals of one type: KERB, SLOPE (FLUSH shoulder + cone), STRUCTURE (deck-end row, portal
  cut boundary, fascia), JUNCTION (interface, internal to the carriageway complex), WATER (platform edge on a water face),
  CLIP (region box).
- Hard owners (barriers): buildings, piers, tunnel_cut, water, every platform and J_P. Decks are NOT barriers (terrain
  continues under them; the clearance cap U handles them, 3.5.5).
- Edit domain Omega = union over eligible contributors of {p : d_i(p) <= d_max} minus the hard owners, with d_max = 8 m [E]
  (>= the NL grading-window radius, so every node whose grading changes is inside Omega). Side-zone regions R = connected
  components of Omega minus barrier interiors. Omega's boundary and the R boundaries are L0C lines.

#### 3.5.2 Baseline sampler, breaklines and what is preserved outside Omega
- B(p) = the existing ground_z: Field.sample (bilinear field nodes, NL grading applied ONLY under legacy roads, i.e. the
  grading mask is legacy road geometry minus corridor platforms), then the shore rule (0.1 item 10). B_obs = the same field
  with NO road grading (used inside Omega as the ground observation; void-filled nodes stay flagged INFERRED).
- Breaklines (all L0C lines): field cell lines (every draped triangle stays in one cell, existing), terrain_adaptive lines,
  platform edges, station rows, lateral fractions, J_P boundaries and interfaces, Omega and R boundaries, and the switching
  lines of 3.5.5 (traced at field resolution and refined to z_tol).
- **Preservation contract:** (a) no triangle crosses the Omega boundary (it is noded); (b) every delivered level-0 triangle
  outside Omega lies inside one field cell and has vertex heights == B bit-for-bit, so the delivered surface there is the
  same kind of PL interpolant of B as the baseline, within the existing terrain_adaptive bound; (c) in every field cell that
  does not touch closure(Omega), triangles and vertex heights are byte-identical to the baseline build. (c) is the
  "no global smoothing" gate; (b) covers cells cut by the Omega boundary, where the triangulation legitimately changes.
- **Shore rule after H:** applied last, pointwise, to non-carriageway level-0 vertices shared with water:
  z = max(H, wl + T + 1 mm). Carriageway and J_P vertices are never lifted; a carriageway vertex shared with water and below
  wl + T + 1 mm is SHORE_CONFLICT (declared, interval not promotable). The envelope stops at the water face (WATER edges are
  barriers); the quay/bank face is emitted by the existing bank rule (3.5.6).
- **Rotterdam road-graded nodes:** corridor platforms leave the grading mask; changed nodes lie inside platforms, and their
  bilinear influence (one cell) is inside Omega by d_max; outside Omega the graded legacy field is unchanged.

#### 3.5.3 Eligible contributors and the distance metric
- Eligible segments: platform outer-edge segments between consecutive station-row vertices on SLOPE runs (incl. FLUSH
  shoulders), the outer line of KERB bands, and the end rows of free (cul-de-sac) ends. NOT eligible: STRUCTURE, JUNCTION,
  WATER and CLIP edges (their adjacent surfaces are closed by their own emitters or are open boundaries).
- Contributor i is active in region R iff segment i lies on the boundary of R and d_i(p) <= d_max.
- Distance d_i(p) = Euclidean plan distance (region ENU frame, after 1 mm snap) from p to the CLOSED segment; z_i(p) = the
  segment's height at the closest point (linear between its two vertices, exactly the carriageway edge trace).
- Cones: F_i(p) = z_i(p) - mf_i d_i(p) (fill), C_i(p) = z_i(p) + mc_i d_i(p) (cut).

#### 3.5.4 Slope assignment: decided BEFORE H, as set functions of fixed inputs
1. Initial slopes mf, mc: material prior per region class (provisional 1:1.5 -> 0.67 for both [E after N200 per DR-1, P?];
   rock cut has no universal value [P?], so no steeper prior is assumed without a source).
2. Own-grade precondition: a run whose edge grade |dz/ds| exceeds min(mf, mc) gets both slopes escalated (rare; a steep
   ramp edge cannot carry a gentler cone consistently).
3. Pair conflict (directional, strict): i conflicts j iff there are points q_i on i, q_j on j (same R) with
   z(q_i) - z(q_j) > min(mf_i, mc_j) |q_i - q_j|, evaluated on snapped mm coordinates and 0.1 mm quantised heights; equality
   is NOT a conflict. Derivation [D]: F_i(p) > C_j(p) at some p iff z(q_i) - z(q_j) > mf_i a + mc_j b with a + b >= |q_i - q_j|.
4. Escalation (one pass over the INITIAL slopes, so order-free): for every conflicting ordered pair, the upper segment's
   FILL slope and the lower segment's CUT slope become m_w (wall batter 10, i.e. 1:10, 84.3 deg [E]; > theta_F so the gate
   class is steep, < 89 deg so it is not a validator "vertical" face). Daylight: a SLOPE segment whose cone does not
   contain B_obs on its free reach boundary (d = d_max, sampled at every field-cell crossing and station) gets the failing
   slope escalated. Run closing: escalated intervals shorter than L_run (5 m [E]) between escalated intervals are filled;
   no single-station flicker. Over-escalation is safe: steeper slopes only loosen [F, C] (fewer edits).
5. Verification: if any conflict remains among the final slopes (z difference > m_w x distance, e.g. two edges 0.3 m apart
   with 4 m height difference), ENVELOPE_NO_CLOSURE is declared for both intervals: they stay on the legacy path (opt-in
   build reports it); it is a promotion blocker for that interval. Same for a daylight failure with m_w.
   Sufficiency [D]: if no ordered pair conflicts, then F <= C everywhere (if F_i(p) > C_j(p) then z(q_i) - z(q_j) >
   mf_i |p - q_i| + mc_j |p - q_j| >= min(mf_i, mc_j) |q_i - q_j|, a conflict). [M E1]: 0 points with F > C after escalation
   in 40 random 5-segment sets (4 sets declared NO_CLOSURE instead).

#### 3.5.5 Evaluation (one formula per side-zone face)
- H_R(p) = min( clamp(B_obs(p), F_R(p), C_R(p)), U(p) ), F_R = max over active contributors of F_i, C_R = min of C_i
  (F_R = -inf, C_R = +inf where none is active), U(p) = min over elevated surfaces above p of (z_underside(p) - gap)
  (+inf where none). Every level-0 face inside Omega that is not a carriageway, J_P or kerb band reads H_R: side zones,
  terrain, legacy roads, footways and verges alike (so a legacy road meeting a corridor is continuous at the platform edge).
- Order independence [D]: max, min and clamp are commutative and associative; slopes are fixed before evaluation (3.5.4).
  [M E1]: all 120 permutations of the contributors give identical H (difference 0.0 m) on 40 random sets.
- Continuity [D]: every term is continuous; on an eligible edge F_R >= z_edge (own cone, d = 0) and C_R <= z_edge, and
  F_R <= C_R, so H_R = z_edge exactly (U permitting): no step at carriageway edges. At a free reach boundary the daylight
  condition makes contributor i inactive, so H_R is continuous across it. A wall-run end is a change of cone slope between
  adjacent segments that share a vertex: continuous, no trace to suppress, no taper through (0, T].
- Slope bound [D]: where a cone is active, |grad H| <= m_i + |segment grade| of the active segment ([M E1]: random-set
  central-difference maximum exceeds that bound by <= 0.11, the component-wise sqrt(2) artefact of the estimator); where the
  clamp is inactive H = B_obs (observed ground, not limited).
- U is the clearance cap under low decks (spill-through abutment fill cannot rise into the slab). It edits derived ground
  only, is continuous (a min), and is declared as an edit. If U < z_edge on a platform edge the deck is in contact there:
  the BRG-3 contact rule decides (contact cells become platform faces) and the register lists it.
- Face classes, by the active term at the face (switching lines are L0C lines, so each face has one active term up to
  z_tol; a face still mixed after refinement is classified by centroid and counted): clamp and U inactive -> the face's
  own source class (terrain, footway, legacy road ...); a non-escalated cone active -> road_side; an escalated cone active ->
  retaining_wall (steep up-facing face, collision physical); U active -> terrain with an edit record.

#### 3.5.6 The only level-0 discontinuities: traces and ONE emitter each (INV-C9)
| edge interval | trace 1 | trace 2 | emitter | rule |
|---|---|---|---|---|
| KERB run (carriageway | kerb band) | z_r at the edge | band surface z_r(edge) + b(s) (t - t_edge) + h_g | kerb emitter (M3-K, unchanged rule) | one decision per connected group, h_g >= T + 1 mm, no taper; band blend L to H_R is affine per face (M3-K K3'); run ends follow M3-K group ends (fixture) |
| STRUCTURE deck-end row (approach | under-deck ground) | deck top (shared row with the deck strip) | H_R (with U) | slab/abutment emitter (REF-2) | trace difference = slab + gap >= T + 1 mm by the clearance rule; abutment closes [H_R, underside], slab end closes [underside, top] |
| STRUCTURE portal cut boundary | portal floor z_r | H_R outside the cut | portal builder (existing _portal_fns with field.sample replaced by H_R and zf by the portal section's z_r) | column levels shared with the bore walls at lattice keys (contract kept); where the traces come within T + 1 mm the cut wall ENDS at a vertex where they are equal (cut boundary vertex inserted at the exact crossing), never tapers through (0, T] (fixture) |
| WATER (side zone or platform | water) | H (shore-lifted) | water level | existing bank/quay rule | shore rule guarantees >= T + 1 mm |
| BUILDING footprint | H_R | building base = H_R resampled (buildings_ground) | prism emitter | base follows H (fixture) |
Every other level-0 shared edge carries ONE trace (shared vertices). Two emitters on one interval are caught by the exact
gate (S x S coincident same-facing = DOUBLE_OWNERSHIP); a gap by closure (6.2 G9). The decision which emitter owns an
interval is the edge-run type, fixed before meshing.

#### 3.5.7 Edits register
Every vertex with H != B is an EDIT: per corridor, run and side: area, volume, max |H - B|, active term (cone, escalated
cone, U), evidence class (DERIVED if the platform edge width is OBSERVED, INFERRED if INFERRED), plus D_g of 3.3.

#### 3.5.8 Reviewer counterexample, worked [M E1]
Lower edge A at 0 m, eligible edge B 2 m away at 4 m, unit slopes. Rev 1: at A, F = 2 m > C = 0 m; F > C at all 9 samples
between A and B (the rev-1 law is undefined there). Rev 2: (B over A) conflicts (4 > 1 x 2), so B's fill and A's cut become
m_w = 10; verification: 4 <= 10 x 2, closed. Result: F <= C everywhere, H(A) = 0 = A's carriageway edge, H(B) = 4 = B's edge,
and on a smeared 1 m DTM between them (2 m per m) H = B_obs, i.e. the observed ground survives; where the DTM falls below
B's steep cone, a retaining_wall face below B appears; where it rises above A's steep cone, one above A. Wall placement is
decided by the ground, not by a precedence rule. With B only 0.3 m away (4 > 10 x 0.3): ENVELOPE_NO_CLOSURE (declared).

### 3.6 Mesh: everything from L0C (rev 2)
- L0C = meshing.conform_partition over all level-0 owner polygons + extra_lines (3.5.2 breaklines), snap-rounded to the
  1 mm lattice ONCE. Carriageway station rows and lateral fractions are L0C lines, so carriageway faces are the strip cells
  with every inserted vertex (junction interface, shoulder, switching-line crossings): Road.strip and the arrangement can no
  longer disagree, because level-0 carriageway faces are not emitted by Road.strip at all. Vertex z = the face evaluator at
  the snapped vertex; a vertex shared by faces with one trace gets one value (computed once, keyed by lattice key).
- Elevated sections: unchanged REF-2/BRG-4 paths (Road.strip on the same station set). The deck-end row vertices are
  computed once and shared by the deck strip and L0C (STRUCTURE edge, 3.5.6).
- Refinement: until |evaluator - linear| <= z_tol at edge midpoints and centroids (BRG-4 rule); outside Omega the
  terrain_adaptive rule is unchanged.
- Coverage by construction: L0C partitions the region box; every face is emitted unless it is a declared opening (portal
  floor handled by the portal builder, region boundary). A removed road cell cannot leave a hole: its face still exists and
  is re-owned by the per-cell rule (5.2).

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
| nodes | [node id, z_n_mm, source, contradictions, merged_with] | per node |
| plan | paramPoly3 pieces, max_dev_mm | OBSERVED + DERIVED smoothing |
| profile | poly pieces per knot; per-knot class (OBSERVED if >= 1 accepted obs in the knot interval else INFERRED); residual p95/max per source; rejected obs per source; lam | per knot |
| sections | [(s_a, s_b, kind, level)] kinds at_grade, deck, connector, tunnel, portal | OBSERVED (stedfesting) or INFERRED (connector) |
| width | runs [(s_a, s_b, wl_mm, wr_mm, width_source, class, width_rules version)] width_source per 3.3 table | per run |
| crossfall | runs [(s_a, s_b, law, b/c params, class, support counts)] law in {observed_fit, crown, one_sided, superelevation(kappa, class)} | per run |
| edges | per side runs [(s_a, s_b, type, mf, mc, escalated_by)] escalated_by in {pair:<route_key>, daylight, grade, closing} | KERB per KERB-2; SLOPE PROCEDURAL; JUNCTION DERIVED |
| junctions | [(junction id, major, interfaces [(route, s_I, L_w, max delta, max gamma, peak added grade)])] | DERIVED/PROCEDURAL |
| envelope | mf, mc, m_w, d_max, material class source | INFERRED (priors) |
| edits | per side run: area_mm2, volume, max_abs_mm, active term, class, D_g | DERIVED/INFERRED |
| conflicts | register (BRG-3 style, sorted, every rule evaluated) incl. ENVELOPE_NO_CLOSURE, STACKED_LEVEL0, WIDTH_UNSUPPORTED, SHORE_CONFLICT, JUNCTION_* | - |
| retired | legacy feature keys and crossing references replaced by this route (5.4) | identity |
Feature classes emitted: carriageway `road` (drivable, unchanged class), J_P `road` (feature cor-j:...), shoulder `road_verge`
(existing), side faces `road_side` (NEW: non-drivable, walkable, up-facing), escalated faces `retaining_wall` (NEW: steep
up-facing, collision physical, not walkable, not drivable). Validator class sets (additive, 6.1): road_side in WALKABLE and
UP_FACING; retaining_wall in a new STEEP_FACE set (judged by closure as a closing face where vertical, otherwise as an
ordinary up-facing surface whose free edges must be joined). Corridor features also emit their reference line as a
`road_centerline` line feature (policy LINE_CLASSES; VISUAL_ONLY) so the validator can measure direction without
compiler internals. Feature keys `cor:<route_key>:<section>:<part>[:side]`, `cor-j:<node>`.

---------------------------------------------------------------------------------------------------------------------
## 5. Ownership and closure (rev 2; replaces rev-1 section 5)

### 5.1 Precedence (the EXISTING table, extended, never reordered)
scene_no.PREC is kept exactly (tunnel_cut 0, pier/building 1, road_car 2, road_lane 3, road_cycle/road_walk 4,
road_sidewalk 5, road_stairs 6, water 7): roads keep winning over water in Bergen as today. Corridor carriageway and J_P
take the road_car slot; within a slot a corridor candidate precedes a legacy candidate (this is the ownership transfer),
then key order. New slots below water: corridor side zone 8, terrain 9 (unowned). Shoulders belong to their platform.

### 5.2 ONE per-cell contact/stack decision (BRG-3 height-aware predicate generalised)
For every L0C cell with more than one candidate, from fixed inputs (z_r of corridors, prism extents; H is not used, so the
order is DAG: profiles -> ownership -> H):
1. Vertical occupancy: candidate X competes with corridor surface z_r on this cell iff occupies(z_X, z_r) := z_X_top >=
   z_r - gap on some positive-area piece (integrate.occupies, exact piece-vertex evaluation as in exact_centre_carve).
   A bore or tunnel safely below (z_top < z_r - gap everywhere on the cell) and an elevated surface above (underside >=
   z_r + gap) are STACKED, not competitors: they become declared crossings for the exact gate (stack order, clearance) and
   the tunnel-cover / headroom checks. This preserves BRG-3: a prism that occupies the roadway removes the corridor cell
   (carve; a carve on a centreline column is CARVE_ON_CENTRELINE, declared), a bore below never does.
2. Among competitors: the 5.1 precedence. 3. Ties: corridor before legacy, then key.
Consequences: valid pavement is never removed by a stacked bore; terrain under a deck is never suppressed (it is a level-0
face with U); a legacy claim beneath a replacement cannot survive (5.4).

### 5.3 Exact gate and geometric closure, both on the EXPORTED mesh
- Exact gate unchanged and authoritative for conflicts and stack order (coverage is outside its verdict, ownership_exact
  header). It is not evidence of drivability, clearance or completeness (directive).
- Geometric closure and coverage are separate checks on the exported mesh (6.2 G8-G9): every L0C face emitted, no void
  edge except declared openings, every discontinuous interval of 3.5.6 closed over its full length by exactly one emitter.
- Gate-sensitive spots, each with a fixture: wall-run ends (continuous by 3.5.5; fixture asserts no shared edge with a step
  in (0, T]); portal cut end where traces meet; deck-end row abutment; daylight lines grazing a foreign vertex within the
  1 mm snap; building base on H; M3-K kerb group end.

### 5.4 Migration: ownership transfer and retirement
- A corridor route RETIRES every legacy feature whose source id (veglenkesekvens interval) it covers: the legacy polygon,
  its dtm_field drape, its integrate cut/conform records, and its crossing references (BRG-3/M2 declared crossings, bridge
  records' road references, markings bindings). Each retired key is listed in corridor.retired; each crossing reference is
  re-bound to the corridor key or removed with a declaration.
- Check (6.2 G10): no delivered feature may carry a source id covered by a corridor route (no legacy claim beneath a
  replacement); no crossing may reference a retired key.
- Mixed legacy/corridor joins: the legacy road outside the corridor platform is a level-0 face reading H_R inside Omega,
  so it is continuous with the corridor edge (F = C = z_edge there); its own polygon is clipped by 5.2. Fixture required
  before regional expansion (section 10, S1a).

---------------------------------------------------------------------------------------------------------------------
## 6. Validators (rev 2; additive or equal-or-stricter; no existing threshold or check is changed)

Kept unchanged: connectivity.drivable_slope (combined |grad z|, plan area, 0.15), continuity.* (road_road_steps,
grade_break 0.05, centreline_profile), coverage, closure, fidelity (Bergen centreline cover 0.95; NL class IoU 0.98).

### 6.1 Population changes made explicit
Existing checks select faces by class. Rev 2 declares, per new class, the population it joins: road_side -> WALKABLE,
UP_FACING (judged by up-facing, walk-step, ground-contact, closure), not DRIVABLE, not TRAVEL; retaining_wall -> STEEP_FACE
(new set; up-facing non-vertical triangles: closure requires their free edges joined; not walkable, not drivable);
road_verge unchanged. The drivable_slope population therefore shrinks by construction: every such shrink is judged by G1.
Every report shows the population per check before/after (area, count), so a population change is visible, not silent.

### 6.2 New checks, their failure populations, and status (D = diagnostic, report-only; G = gate)
Each reports plan area, 3D area, triangle count, centreline length, grade (tan) and angle (atan, deg).
| id | check | failure population (fixed independently of the candidate) | status |
|---|---|---|---|
| G1 | **footprint (replaces rev-1 carriageway_coverage)**: F_I per route and sheet (level 0 / deck / tunnel) recomputed by validate/corridor_footprint.py from source records (digest-bound, as TERR-3a stage B) and width_rules@N, with explicit clip rules (region box, J_P union, structure sheets). Delivered drivable union D per route/sheet: missing = F_I \ D, extra = D \ F_I, each <= chord tolerance x boundary length (0.02 m [E]); ANY non-drivable face inside F_I beyond that tolerance = in-footprint relabel FAIL; a source route with no delivered road_centerline / binding = FAIL (not "axis unavailable") | every source car route interval in the region | G from S1b (slice) |
| G2 | **source_profile_fidelity**: every 20 m window at 2 m steps along every NVDB car segment with valid 3D Z (and the DTM centre band where NVDB-Z is absent), at_grade per source stedfesting. Each window is ACCEPTED, REJECTED (compiler register, with cause) or EXCLUDED by a fixed rule list (inside structure plan, region-box margin 10 m, segment < 20 m); counts sum to the population. ACCEPTED: per-window |g_mesh - g_src| <= 0.02 and |z_mesh - z_src| <= 0.15 m [E] at every window sample (max, not p95). REJECTED windows are still evaluated and listed with their residual; rejected share and causes reported. Junction warp windows and seam windows (tile seams, section rows, interfaces) are separate sub-populations with their own max. 5 m windows reported (D). | all source windows | G (accepted, per-window max) from S1b; rejected budget D until S4 |
| G3 | drivable_slope_direction: per drivable triangle g_long, g_cross with tau/nu from the delivered road_centerline; the TERR-3a decomposition table; crossfall per STATION in the declared cross-section direction nu: |b_mesh - b_law| <= 0.01 per station (max), crossfall_max 0.10 [E] | every corridor carriageway station | G from S1b |
| G4 | side_slope: per road_side / retaining_wall face, slope along the station normal <= m of its active cone + |segment grade| + 0.005, with the active cone read from the run record; runs with different limits on adjacent intervals tested at their boundary (fixture) | every side face | G from S1b |
| G5 | terrain_preservation: Omega recomputed from F_I + d_max; outside it every triangle inside one field cell with vertices == B (3.5.2 b); cells not touching Omega byte-identical to the baseline (3.5.2 c); face-based, not vertex-based | every level-0 triangle | G from S1b |
| G6 | junction_interfaces: delivered grade break across every interface <= 0.05 + 0.005; added grade <= 1.5 max|delta|/L_w + max|gamma| + 0.005 | every interface | G from S1a fixtures, S2 real |
| G7 | residual budget attribution (6.3) | every over-limit triangle | G (corridor carriageway) from S1b; region % D |
| G8 | coverage/closure on the exported mesh: L0C faces all emitted, void edges only at declared openings | region | existing checks; must not regress |
| G9 | discontinuity closure: each 3.5.6 interval covered over its full length by exactly one emitter (from emitter records AND sampled closure) | every discontinuous interval | G from S1a |
| G10 | retirement: no delivered feature with a corridor-covered source id; no crossing to a retired key | region | G from S1b |
| D1 | surface_roughness: |g - g_6m| area-weighted p95 on carriageway, roughness_max 0.05 [E] | carriageway | D until S5 (Rotterdam N 64 %), then G |
| D2 | triangle_conditioning: aspect > 20 or 3D area < 0.005 m2, share and count | drivable | D always |
| D3 | edits register per corridor and region (area, volume, max, D_g) | Omega | D always; D_g feeds the width promotion blocker (3.3) |
Mutation / invalid fixtures each new check must FAIL (fail-first for new behaviour): equal-area substitution (a 20 m2 patch
inside F_I relabelled road_side plus 20 m2 extra pavement elsewhere: total unchanged, G1 FAILS); missing centreline binding;
a rejected window silently dropped from the register (G2 FAILS on population sum); a 10 m 0.30 bump whose p95 passes (G2
max FAILS); crossfall flipped on one station (G3); a road_side face 0.1 steeper than its run; a vertex outside Omega moved
1 mm, and a triangle crossing the Omega boundary (G5); an interface with a 0.08 grade break (G6); a wall interval emitted
twice / not at all (G9); a legacy feature left under a corridor (G10).
Thresholds above are fixed here, before the first measurement; "D until" stages are part of the promotion prerequisites.

### 6.3 Residual budget with a fixed denominator (replaces the rev-1 5 % / 0.05 % targets)
- Denominator FIXED: the REG-3 baseline drivable up-facing plan area A0 = 129 106 m2 (Bergen), 90 708 m2 (Rotterdam) [M].
  Region percentages are always reported against A0 (and, separately, against the candidate's own drivable area).
- Every over-limit triangle (combined grade > 0.15) of the candidate is attributed to exactly one bucket:
  S source-supported: on a corridor carriageway, g_long <= g_src(window) + 0.02 and g_cross <= law + 0.01 (G2/G3 values);
  X declared: inside a register entry (junction warp/gamma, clearance pin, ENVELOPE_NO_CLOSURE, WIDTH_UNSUPPORTED interval
  in opt-in builds); A artefact: on a corridor carriageway and neither S nor X; M migration residual: on a non-corridor
  drivable feature (legacy, refline, bridge_structure, tunnel_road).
- Gates (no invented precision): A over 45 deg = 0 m2 and A over 0.15 = 0 m2 on corridor carriageways (any A triangle FAILS;
  [D] with crossfall <= e_max and supported grades the combined grade of a carriageway triangle cannot exceed ~0.31);
  M per feature not above its baseline value unless attributed to a named physical cause accepted by review. S and X are
  reported, not limited (S is reality; X is a register reviewed item by item).
- Baseline sizes for orientation [M TERR-3a, Bergen, over 0.15 / over 45 deg]: total 23 948 / 4 452 m2; C1 16 643 / 3 643;
  rest of region over 45 deg 809 m2; taxonomy L (longitudinal macro) 5 359, X-cross 9 680, S structure-adjacent 2 794,
  N micro-relief 2 917, Q 76, M axis-undetermined 3 122 m2; upper bound for genuine steep: 6 061 m2 on features with an
  NVDB-Z window > 0.15. [M TERR-3-W]: 94.4 % of over-limit area is on K/P roads without observed width, so in the default
  build most of it stays bucket M until the width blocker is lifted (3.3). These are baselines, not targets.

---------------------------------------------------------------------------------------------------------------------
## 7. Failure cases, determinism and incremental rebuild

### 7.1 Failure cases
| case | handling |
|---|---|
| missing NVDB-Z (z_sentinel) / no NVDB (NL) | DTM/AHN centre-band profile, knots INFERRED where unobserved; P1 confirms centre-band DTM ~ NVDB-Z on ground |
| NVDB-Z vs DTM conflict > tol_src | NVDB-Z with declared accuracy kept, DTM rejected and registered; inside structure/tunnel plans the DTM is not an observation at all |
| node sources disagree > tol_node | JUNCTION_OBS_CONTRADICTION; highest-accuracy source; route fits report residual at the node |
| partial data in the region box | routes clipped_by_region end free (CLIP edges); envelope reach clipped by the box (declared open boundary) |
| cyclic road network | no cyclic constraints: nodes are fixed before routes (DAG); loops only mean several pins per route |
| tiny segments, KONNEKTERING, close nodes | merge rule 3.1 (chain + level + dz); absorbed into J_P; routes shorter than 2 knots get a linear profile between pins (declared) |
| grade-separated nodes within 3 m | never merged (3.1); overlapping level-0 platforms -> STACKED_LEVEL0 |
| hairpins / parallel roads within d_max | pair conflict -> slope escalation (3.5.4); no closure -> ENVELOPE_NO_CLOSURE |
| several walls meet | max/min of escalated cones: corners form by cone intersection, continuous (3.5.5) |
| daylight not reached within d_max | escalation; with m_w still not reached -> ENVELOPE_NO_CLOSURE |
| stacked roads (bridge over road) | envelope at level 0 only; deck not a barrier; U cap; headroom check; stack order declared (5.2) |
| tunnel portals | portal section; portal builder with shared column levels (3.5.6); cover check; no DTM observation in the tunnel plan |
| width unknown / default | INFERRED; D_g displacement limit; WIDTH_UNSUPPORTED fallback (3.3); never tuned to pass |
| conflicting width sources | ladder order; disagreements > 0.5 m [E] between OBSERVED sources registered |
| buildings within reach | barrier; building base resampled from H (fixture) |
| water within reach | barrier; shore rule after H; SHORE_CONFLICT for carriageway vertices |
| crash/partial writes/restarts | pure functions in the scene step; content-addressed products; no state outside |
| reused/stale ids | route keys from source identity + vintage; feature keys cor:/cor-j:; retired keys listed (5.4) |
| cross-platform float drift | fixed iteration counts; single-threaded dense solves; coefficients and H canonicalised to 0.1 mm (round half to even on integers) before meshing; double compile; native-vs-Python on quantised output with flips counted (7.2) |
| BLAS/thread differences | 1 thread enforced in the corridor step (as RUST-3 rules) |

### 7.2 Determinism and incremental rebuild (rev 2; separate proofs)
- **Dependency graph (transitive).** observation -> node z_n (if within r_node) -> route fit (ROUTE-WIDE: the penalised solve
  couples all coefficients, 0.1 item 12) -> junction H_J (if the route is a major) -> warp of every minor at that junction
  -> platform edges of the route and of warped minors -> escalation decisions of every segment pair within 2 d_max
  (conflicts are pairwise) -> H_R in every region R touching a changed contributor -> clearance caps U of decks above the
  changed area, clearance pins of routes above/below -> kerb groups (a whole connected M3-K group) -> DETAIL attachments and
  markings on changed parents (8.1) -> tiles. Width-table or param changes dirty every route they apply to.
- **Invalidation region** = (old footprint UNION new footprint) of every dirty route/junction, dilated by d_max + max L_w,
  plus every region R it touches; deletions and topology changes (node merge set, through pairs, sections) dirty every
  route incident to the OLD and the NEW junctions. Stable identities: route keys and feature keys never depend on build
  order or geometry; attachments keep their ids and are rebased (8.1).
- **Tests.** (1) Incremental output == clean rebuild, byte for byte, for: one changed NVDB Z vertex, a deleted segment, an
  added segment that creates a junction, a width-table change, a DTM tile change. (2) Outside the predicted dirty set every
  product is byte-identical to the previous release (soundness); inside it, "dirty but unchanged" is counted and allowed.
  (3) Clean rebuild twice, and in a fresh process with a different hash seed: byte-identical.
- **Tie and snap tests.** A vertex at a snap boundary (0.5 mm +- 1 ulp); quantisation at a 0.05 mm rounding boundary;
  F_i = F_j exactly; a pair conflict at exact equality (not a conflict); an edge grade exactly min(mf, mc); node distance
  exactly r_merge and dz exactly dz_merge (inclusive); rank and key ties at a junction; IRLS weight at its threshold; a
  daylight test exactly on the reach boundary. Each must give one documented answer and identical bytes across two runs;
  a 1-ulp input perturbation reports how many quantised outputs flip (diagnostic; expected small, never silently ignored).

---------------------------------------------------------------------------------------------------------------------
## 8. Interaction with KERB-2, DETAIL-1, BRG-4, RUST-3

### 8.1 ONE delivered parent surface (rev 2; INV-C10)
- Sampler P(feature, rev)(x, y) = vertical ray on the DELIVERED triangles of the parent feature (after warp, refinement and
  quantisation), feature-wide across tiles (tiles are cuts of one feature mesh, not separate surfaces). rev = sha256 of the
  parent's delivered geometry (all its triangles), not the route digest: a junction warp or an L0C change that alters the
  delivered surface changes rev even when the route profile does not.
- Consumers: kerb traces (the carriageway trace IS the delivered edge: same vertices), DETAIL-1 displacements (detail mesh =
  refinement of the parent's delivered triangles, z = P + disp; collision checked against the same spec), asset placement
  (z and frame from P at the anchor), markings (INT-3 drape onto delivered triangles, unchanged rule, now with rev).
- Attachment rule: anchor = (parent key, plan position quantised to 1 mm, authored yaw, local key). When rev changes, z and
  frame are recomputed from P at the same plan position; a plan position no longer inside the parent footprint is ORPHANED
  (declared, never moved silently); identity never changes; the rebase is recorded (old rev -> new rev).
- Tests: a manhole and a pothole straddling a tile seam on (a) a crowned parent (c != 0) and (b) a parent inside a junction
  warp zone: no crack or T-junction across the seam, collision == spec within the DETAIL-1 tolerance, material boundary ids
  stable; then change the parent (crossfall law, and a node height that moves the warp): rebased, same ids, bytes outside the
  dirty tiles unchanged.
- KERB-2: the kerb/flush decision (M3-K group rule) is the KERB edge-run attribute; the carriageway-side trace is the
  delivered z_r edge; the rest band is the M3-K band (3.5.6) whose outer line is an eligible envelope contributor; the kerb
  wall mesh and kerb_gate_min = T + 1 mm are reused unchanged. KERB-2 regressions at bridge ends are re-measured in S3a.
- DETAIL-1 residuals closed by this contract: "non-flat parents" and "rebase when parent changes" (by tests above, not by
  assertion).

### 8.2 BRG-4, RUST-3
- BRG-4: K_B unit = one route with deck/connector/deck sections; its neighbours (805617-10-14, 804742-2-7/-4-11,
  2505681-1-3, 804835, 805957, 806760 [M S2b]) become corridors pinned at the shared nodes and read H_R/z_r instead of the
  DTM drape and the boundary conform. K_A = equal-rank elevated component (BRG-4 S3), COMPONENT_MULTI_SHEET kept; its 374
  portal end = portal section of the same route when the tunnel road is a corridor section.
- RUST-3: route fits and envelope evaluation are parallel per route/region R and the native candidates after the Python
  reference is accepted (same Python-as-reference rule); the 7.2 quantisation-flip report is the comparison tool.

---------------------------------------------------------------------------------------------------------------------
## 9. Acceptance criteria (delivered releases, compiler validate + tools/eval/terr3a_slope_analysis.py; baselines TERR-3a)
1. Exact ownership gate OK, Bergen and Rotterdam (authority). Double compile byte-identical; incremental == clean (7.2).
2. Gates G1-G10 of 6.2 pass at the stage where they become gates; no unattributed A-bucket area on corridor carriageways
   (6.3); S, X, M and region percentages against the fixed A0 reported.
3. Rotterdam no regression: <= 0.73 % / <= 0.02 % of A0 (and with S5, micro-relief share reported).
4. No clamping: G2 per accepted window; synthetic 0.24 / 0.35 / short 0.30 ramp within 0.005; Fjellveien 0.24,
   Lungegardsbakken 0.16-0.17, Kalfarveien 0.18 windows reproduced within 0.02 on the delivered mesh.
5. Crossfall: G3 per station; crossfall_max check passes on corridor carriageways.
6. No global smoothing: G5 (face-based preservation outside Omega; byte identity in untouched cells).
7. INV-C8: G1 passes; Bergen drivable area change vs A0 reported per feature with width_source.
8. Width: every default-enabled INFERRED-width interval passes D_g <= dg_max, or is WIDTH_UNSUPPORTED and stays legacy.
9. BRG-4 heads (K_B opt-in build): road_road_steps, void_edges, kerb_steps at the unit heads not above REG-3 (14 / 5 / PASS);
   0 joints > 0.05 m between a corridor and a pinned neighbour at their shared node rows; markings_overlap not above REG-3.
10. Validator subcheck deltas reported in both directions; no subcheck newly FAIL vs REG-3 without a named physical cause
    that is accepted by review (never by threshold change).
11. Cost: compile CPU, wall, peak RSS reported vs REG-3 on a quiet machine; budget +25 % Bergen [E]; above it is a finding.

---------------------------------------------------------------------------------------------------------------------
## 10. Staged plan (rev 2; sizes ESTIMATE); every stage opt-in via NEW region files; committed configs untouched
- **S0 measurement + fail-first on the CURRENT path (0.5 round).** No geometry change. Corridor graph + node merge report +
  node z agreement; width_source report (3.3 table; expected [M TERR-3-W]: C1 all default_lanes); F_I builder in the
  validator (report-only); G2 population on REG-3; 6.3 buckets on REG-3 with A0. Fail-first (RED on the current path):
  (a) the delivered S2b cliff (neighbour boundary vertex at 9.17 m, interior 7.3-7.8 m) and its open-edge case (void edge at
  the approach end) as fixtures extracted from the S2b release; (b) KNOWN-WIDTH SYNTHETIC CONTROL: a 45 deg synthetic
  hillside with a 4.0 m true carriageway cut into it, DTM generated from it and blurred to 1 m bilinear; the current 6.5 m
  drape shows crossfall > 0.15; the corridor with OBSERVED 4.0 m must later pass G1-G5 and D_g; with INFERRED 6.5 m it must
  FAIL D_g (encroachment detected, not hidden); (c) OBSERVED-GROUND ENCROACHMENT fixture: a 1.5 m terrace wall 1 m outside
  a 4 m road inside a 6.5 m inferred strip: D_g FAILS, the edit register names it; (d) graph fixtures: 3 m KONNEKTERING
  (merged), a cycle (DAG holds), a clipped route, a ramp node under a deck within 3 m (not merged). Mutation fixtures of
  6.2 for every new check. Untouched-terrain and steep-grade pins are REGRESSION pins (may pass on the old path; labelled).
- **S1a contract fixtures, synthetic only (0.5-1 round).** compiler/real/corridor/{graph,profile,xsec,junction,envelope,
  l0c}.py behind a switch. Must pass before any real data: 3.5.8 counterexample; envelope order independence (all
  permutations, identical bytes); several walls meeting; wall-run end (no step in (0, T] on any shared edge); daylight at
  d_max; ENVELOPE_NO_CLOSURE; junction fixtures of 3.4 item 9 (incl. overlapping minors and the short route); MIXED
  LEGACY/CORRIDOR JOIN; PORTAL section with shared column levels and a cut-wall end; STACKED APPROACH (low deck end over a
  corridor, U cap, abutment traces); shore and building fixtures; kerb group end on a corridor; tie/snap tests of 7.2.
- **S1b C1 thin slice, real data (1 round).** bergen_slice1_terr3.json: routes of Forskjonnelsen, Fjellveien, Ovre
  Kalfarlien and their junctions, PAIRED with the S0 synthetic control and encroachment fixtures in the same test run, so
  a smoother 6.5 m strip cannot pass as evidence of correct reconstruction. Measure: TERR-3a numbers on the cluster
  (baseline 16 643 / 3 643 m2), 6.3 buckets, G1-G10, D_g per station side, edits, gate, validator deltas, cost. Expected
  [D]: geometry gates pass while C1 is WIDTH_UNSUPPORTED (stays opt-in).
- **S2 Nygardstangen K_B heads (0.5-1 round).** Builds on bergen_slice1_brg4b.json: K_B route and neighbour routes as
  corridors; integrate's cut/conform no longer touches corridor-covered neighbours. Fail-first: the S0 S2b cliff and
  open-edge fixtures RED under cut_pass2, GREEN under L0C; C4 roads (Sotraveien, Fjosangerveien) as corridors: NVDB-Z wins.
- **S3a portals, kerbs, K_A (1-1.5 rounds), BEFORE regional expansion.** Tunnel/portal section kinds replace portal z rules
  (fail-first: S2b portal start, Nygardstunnelen ost C6); KERB-2 as edge attribute (fail-first: S2b kerb_steps); BRG-4 S3
  (K_A) on the corridor graph with COMPONENT_MULTI_SHEET kept (fail-first: K_A's current rejections reproduced, then the
  ones the shared model claims to fix turn GREEN; the rest stay declared).
- **S3b consumers (0.5 round).** Markings consumer on corridor/junction features (fail-first: S2b markings_overlap), bridge
  records for unit chains, DETAIL-1 parent sampler tests of 8.1.
- **S4 Bergen region-wide corridors, opt-in (1 round).** All NVDB car routes; G-checks gate the build, D-checks report-only
  for one release with values published in the handoff; Nonnekloppen rebuilt as a corridor with a deck section (byte
  identity NOT expected; compared by validator and landing checks).
- **S5 Rotterdam (1 round).** NWB routes, BGT OBSERVED widths, AHN crossfall OBSERVED (support counting of 3.3), replaces
  box grading (opt-in); no-regression criterion 3; D1 becomes a gate after one report-only release.
- **Promotion gates (default switch), explicit prerequisites:**
  - P-Bergen: S0-S4 complete; section 9 items 1-11 on the S4 release; G1-G10 gates, D-checks reported for one release;
    K_B and K_A integration results recorded (accepted or declared); markings consumer (S3b) and KERB-2 (S3a) fail-first
    cases GREEN; S3a/S4 fail-first cases RED on the old path and GREEN on the new; width blocker: every interval to be
    default-enabled passes D_g or has a rank <= 5 width source; WIDTH_UNSUPPORTED intervals stay legacy in the default build
    (expected to include C1 on NVDB alone [D, 0.3]); LIC: width-source licences recorded (NLOD 1.0 vs 2.0 resolved);
    independent review (different model family) ACCEPT or ACCEPT-WITH-RESIDUALS.
  - P-Rotterdam: S5 complete; criterion 3; D1 gate after its report-only release; same review rule.
  - Until then: corridors, K_B units, NL grading replacement, new classes and FAIL-capable new checks stay opt-in /
    report-only, and committed region configs are untouched.

---------------------------------------------------------------------------------------------------------------------
## 11. Risks and open questions
1. **Width truth [M/D].** NVDB carries no observed width for K/P roads (0.3, TERR-3-W), and P1 shows the DTM cannot confirm
   6.5 m on hillsides. The blocker is now explicit (3.3): C1 cannot be default-enabled until an independent footprint source
   (FKB-Veg, OSM width, point-cloud kerb lines; licence unresolved) or a user-approved design rule exists. Decision needed
   from the user/coordinator: which source to acquire/evaluate, or whether an explicit design rule (street class, minimum
   crown width with an uncertainty band) is acceptable as INFERRED for default builds.
2. **Wall representation [H].** Battered 1:10 walls (m_w) keep level 0 continuous; real Bergen walls are often near
   vertical, so the plan position of a wall top can be off by up to h/10 (0.4 m for a 4 m wall). Accepted as INFERRED
   geometry; a vertical-wall representation would need the (0, T] taper problem solved first.
3. **Wall/gate/validator interplay [H].** Steep faces, U caps, portal cut ends and kerb group ends meet buildings_ground,
   bank/step closure and the exact gate's coincidence band. Mitigated by S1a fixtures before real data.
4. **Metric gaming risk [D].** New non-drivable classes shrink the drivable population by construction; G1 (F_I spatial
   comparison, relabel FAIL) must be reviewed as carefully as the geometry. F_I's independence is a data-path independence
   (source + width table, never the candidate); its logic is the same rule set and is tested by mutation fixtures.
5. Node z equality across NVDB segments is assumed [H] (BRG-4 S0 measured 0 spread at 728 nodes in its slice).
6. NVDB centreline lateral offset (P1 p90 1-1.9 m) is not corrected: plan stays OBSERVED; a lateral shift inferred from a 1 m
   DTM is not admissible (3.3 registration test only REJECTS lateral observations, never moves the plan).
7. Migration keeps two level-0 paths (L0C and legacy drape + integrate) until S4; retirement (5.4) prevents double claims.
8. Cost of ~440 Python route fits plus envelope and L0C evaluation [E 2-4 min plus L0C, unmeasured]; native port only after
   Python reference acceptance.
9. Junction rank and Hermite warp are priors [H]: N100 junction rules were not found (DR-1); gamma-driven vertical curves
   may flatten real steep approaches within L_w; G2 junction windows will show whether this happens.

---------------------------------------------------------------------------------------------------------------------
## Appendix A. Focused Deep Research assignment (executed as DR-1; status rev 2)
DR-1 (research/reports/DR-1-norwegian-road-priors-and-width-sources.md) answered the rev-1 brief with many NOT FOUND
entries (N100 crossfall, superelevation, max grade, vertical radii, widths, junction rules), N200 slope tables [P?], NVDB 583/838
definitions (attribute name of 5556 corrected by TERR-3-W), FKB-Veg accuracy and unclear redistribution, Bergen point cloud
catalogued with Norge digitalt licence. TERR-3-W measured NVDB coverage (0.3). Remaining focused questions, only if the user
wants an independent width source pursued: (1) FKB-Veg for Bergen: may derived carriageway outlines be used locally as a
validation reference and, separately, redistributed in derived meshes (Geovekst ch. 15 route)? (2) Bergen point cloud:
downloadable footprint over the slice, class inventory, licence for derived products? (3) OSM width/lanes coverage on the
C1 streets (ODbL, LIC-2). (4) Current N100 digital edition values (crossfall, junction profile rule) from the primary viewer.
No broad research is requested.

## Appendix B. Rev-2 change log (R-TERR3 finding -> section)
| finding (R-TERR3) | resolution | section |
|---|---|---|
| s1 height law underspecified; counterexample; wall placement inconsistent; daylight end, several walls, no closure | L0C one evaluator per face; eligible segments + metric; slope escalation as set function before H; walls as steep envelope faces; NO_CLOSURE; worked counterexample [M E1] | 0.4, 1 (INV-C1, C9), 3.5.1-3.5.8, A6 in 3 |
| s1 baseline surface, sampler, breaklines, shoreline lift, Rotterdam graded nodes; delivered residuals | B / B_obs, breaklines, preservation contract (face-based), shore after H, grading mask; fidelity on delivered mesh | 3.5.2, 3.2, 6.2 G2/G5 |
| s1 no explicit grade-cap-free rule | grade fidelity rule (no cap, lam fixed, delivered windows, short-extreme fixture) | 3.2, INV-C4 |
| s2 node pins insufficient; canonical partition; overlapping warps; route ends; grade-separated merge; 1.5 delta/L_w | junction partition J_P, one owner/evaluator, Hermite warp with peak formula and limit, merge rule with chain+level+dz, STACKED_LEVEL0, multi-sheet kept, delivered interface tests | 3.1, 3.4, 6.2 G6 |
| s3 identical subdivisions, wall ends, portal/bridge closure, one emitter | L0C emits all level-0 faces (Road.strip only elevated); discontinuity table with traces and one emitter; continuous wall ends; portal column contract kept | 3.5.6, 3.6, 5.3 |
| s3 plan ownership vs vertical occupancy; water precedence; BRG-3 prism/bore; migration transfer | existing PREC kept (roads > water); per-cell occupancy-then-precedence rule (DAG); retirement of legacy keys and crossings | 0.1 item 9, 5.1, 5.2, 5.4 |
| s4 gameable coverage guard; class populations | F_I independent footprint, spatial union per route/sheet, relabel FAIL, mutation fixtures; road_side/retaining_wall populations | 6.1, 6.2 G1 |
| s4 failure populations, extremes, side slope direction, gates vs diagnostics | fixed window population with rejected/excluded accounting, per-window max, seam sub-populations, station crossfall, side slope by active cone, G/D table with stages | 6.2 |
| s4 5 % / 0.05 % targets | fixed denominator A0, buckets S/X/A/M, A = 0 gate, TERR-3a/TERR-3-W baselines only | 6.3, 9 |
| s5 width promotion blocker; independence of lateral observations | width provenance contract (TERR-3-W ranks), D_g limit with fallback, independent-support + registration + plausibility test; C1 blocked on NVDB alone | 0.3, 3.3, 9 item 8, 10 |
| s5 determinism / incremental rebuild | route-wide dependency, transitive invalidation over old+new footprints, clean-rebuild equality, tie/snap tests | 7.2 |
| s5 kerbs and DETAIL-1 parent surface | one delivered-parent sampler + revision, attachment rebase rule, seam tests on crowned/warped parents | 8.1, INV-C10 |
| s6 first slice and promotion | S0 pairs C1 with known-width control and encroachment fixture, fail-first on the current path; S1a fixtures (mixed join, wall end, portal, stacked approach) before real data; S3a/S3b before region-wide; explicit promotion prerequisites | 10 |
Unchanged from rev 1 (not criticised): 0.1, 0.2, 2.1, 3.2 (except grade fidelity and clearance wording), alternatives A1-A5,
data-contract vocabulary, most failure cases.
