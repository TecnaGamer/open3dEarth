# RESEARCH REPORT: Transportation networks (roads and rail as continuous 3D networks)

- Task: R-003   Workstream: WS03 (with WS04, WS05, WS06, WS13 interfaces)   Author model: claude-opus-5-5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope note: no other R-* reports were read (R-001a/b is independent). Where transport needs something from the world
  representation, this report states it as an interface requirement (section 7), not as a representation choice.
- Source-verification note: "[F]" = page fetched and read on 2026-12-03. "[S]" = seen only as a web-search snippet or
  title; the claim is weaker and must be re-checked against the primary document before anyone relies on it.
  Nothing was measured locally: there are no LOCAL-MEASURED claims.

## 1. Executive summary
1. Published standards already cover most of the *parametric* vocabulary: ASAM OpenDRIVE 1.9.0 (reference line made of
   straight/spiral/arc/parametric-cubic pieces, cubic elevation in s, superelevation, lateral shape / cross-section
   surface, lane sections, lane links, three junction types, bridges/tunnels as objects, OpenCRG surface) [F]. IFC 4.3 has
   separate horizontal, vertical and cant layouts with railway transitions [S]. PUBLISHED.
2. None of the surveyed standards *solves* the hard part of A1/A2/A5. They let you store a 3D stacked interchange, but
   they say nothing about how to derive one consistently from sparse, contradictory inputs (OSM `layer` is explicitly
   only a relative order at crossings) [F]. DEDUCED.
3. Four genuinely different approaches are compared: P1 alignment-first with terrain derived; P2 terrain-first with roads
   fitted (roughly BNE's lineage); P3 mesh-owned surfaces; P4 a network-wide constraint solver. Each prevents a
   different subset of A1/A2/A5/A7/A9, and none covers all of them alone (section 5.2). DEDUCED.
4. A recurring pattern: approaches that make the road surface authoritative and treat terrain as derived (P1, P4, and
   P3 with an ownership rule) remove the A2/A5 "neighbour outvotes owner" class *by construction*. They still need an
   honest DSM-to-DTM step and grade-separation inference (A6/D2), which no standard provides. DEDUCED.
5. Fitting clothoid/arc alignments to noisy polylines is published (G1 Hermite clothoid fitting, mobile-lidar alignment
   extraction). I found no evidence quantifying its accuracy on OSM-type chords with 90-114 m vertices. That is an
   evidence gap, so experiment X4 is proposed. PUBLISHED + gap.
6. No architecture is chosen. Section 8 gives eight experiments with acceptance criteria fixed in advance (synthetic
   stacked interchange, invalid fixtures, tile-shift invariance, fit accuracy, deck-end continuity, DSM contamination,
   lane-graph continuity, roughness independence).

## 2. Requirements and problem IDs
- Primary: A1, A2, A5, A7, A9, A11. Secondary interactions: A3/A4 (tunnels), A6 (rail), A8 (walls), A10 (surface),
  B1/B5 (terrain, water), D2/D3 (missing grade separation, DSM contamination), E4 (seams).
- Requirements: R-NET (primary), R-COH (single owner per drivable face), R-3D (stacked surfaces), R-GLB (domains
  independent of tiles), R-SRC (provenance and inferred vs measured), R-DET, R-VAL.
- Candidate invariants proposed for later ADRs (HYPOTHESIS, not decisions):
  - INV-T1 Single owner: every drivable or railable surface point has exactly one owning network element.
  - INV-T2 Continuity: along any connected path, position is C0 and heading is G1. Curvature, grade and crossfall
    change only through explicit transition elements (spiral, vertical curve, runoff), within spec bounds.
  - INV-T3 Clearance: for every pair of elements that cross without connecting, the vertical separation is at least
    the clearance envelope plus the structure depth. The terrain never enters any clearance envelope.
  - INV-T4 Lane conservation: lane count changes only at explicit lane-section boundaries with a taper. Every lane has
    a defined predecessor and successor or an explicit terminal reason.
  - INV-T5 Tile invariance: geometry, topology and IDs are identical whatever the delivery tiling, origin rebase or
    worker order (R-GLB/R-DET).
  - INV-T6 Attribute independence: roughness and surface material change no alignment, and alignment changes no
    roughness provenance.
  - INV-T7 Provenance: each height, level, lane count and crossing type carries measured | corroborated | inferred |
    procedural | unknown.

## 3. Existing research and implementations

### 3.1 Parametric road description standards
- **ASAM OpenDRIVE 1.9.0** [F], PUBLISHED:
  - Reference-line geometry is built from "Straight line", "Spiral", "Arc" and "Parametric cubic curve"; the cubic
    polynomial is deprecated (s.9.3-9.7).
  - Elevation is a cubic in ds along the reference line ("Roads shall be elevated along their road reference line").
  - Superelevation is "the roll angle of the road cross section around the road reference line" and applies to the
    whole cross section; lanes can be excluded with `@level`.
  - Shape is a cubic in t. A cross-section surface with strips exists from 1.8.0 on, and "shall not be used in
    combination with road shape or superelevation"; shape combined with superelevation is deprecated (s.10.5).
  - Also covered: road CRG surface (s.10.6), lane sections, lane linkage and lane geometry (s.11.4/11.6/11.7), common,
    direct and virtual junctions plus crossings (s.12.2/12.6/12.7/12.8), tunnels and bridges as objects (s.13.11/13.12),
    and georeferencing (s.8.5).
  - DEDUCED from the fetched TOC: the TOC has no explicit stacking/level concept. Vertical relations between roads
    exist only implicitly, through each road's own elevation.
  - URL: https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/index.html
- **ASAM OpenCRG 2.0.1** (2026-05-19) [F], PUBLISHED. It is a grid along a road reference line in which "each cell ...
  has a value, typically the elevation", and it can also hold friction or grey values. It can be included in
  OpenDRIVE. Access requires accepting ASAM terms; the licence of the bundled C/MATLAB libraries is not stated. For
  this project it is the published precedent for INV-T6: roughness is stored as a separate field on the
  reference-line frame, not baked into the alignment.
- **IFC 4.3 alignment** [S], PUBLISHED via secondary snippets only, because the buildingSMART lexical pages returned
  403 or redirected.
  - Business logic is split into IfcAlignmentHorizontal, IfcAlignmentVertical and IfcAlignmentCant.
  - Horizontal segment types include lines, arcs, clothoids and non-linear transitions (Helmert, Bloss and others).
  - Geometry is represented as IfcCompositeCurve (horizontal), IfcGradientCurve (vertical) and
    IfcSegmentedReferenceCurve (cant applied).
  - The cant enumeration CLOTHOID was renamed LINEARTRANSITION.
  - The ISO 16739-1:2024 identity was not verified.
- **OGC LandInfra (15-111r1) / InfraGML** [S for parts 0/3/5, F for part 4], PUBLISHED.
  - LandInfra is the conceptual model; InfraGML is its GML encoding.
  - Part 3 Alignment (16-103r2) [S], Part 4 Roads (16-104r2, approved 2017-06-02) [F] and Part 5 Railways (16-105r2,
    cant and transitions) [S].
  - Part 4 contains Road, RoadCrossSection and StringLine geometry; Alignment is optional [F].
  - Lane connectivity was not found in the fetched part (the fetch was truncated, so absence is not proven).
- **CityGML 3.0 Transportation** (via Beil, Ruhdorfer, Coduro, Kolbe 2020, IJGI 9(10):603) [F], PUBLISHED.
  - Concepts: Section/Intersection, TrafficSpace and AuxiliaryTrafficSpace with TrafficArea as the lower boundary, and
    ClearanceSpace.
  - Granularity area/way/lane; predecessor/successor relations make routes explicit.
  - Stated limits: no linear referencing or stationing ("needs further work"). Parametric OpenDRIVE must be converted
    to explicit geometry first, which "can produce overlapping geometries" (r:trån plus FME used). Traffic logic is
    richer in OpenDRIVE/GDF.
  - DEDUCED: CityGML gives explicit 3D volumes, including clearance as a volume (useful for INV-T3), but no alignment
    semantics.

### 3.2 Lane-level / HD-map frameworks
- **Lanelet2** [F]: C++ with Python bindings, BSD-3-Clause, "2D and 3D" support, routing graph (lanelet2_routing),
  WGS84-to-metric projection, and "consistent modification of shared geometry". Citation: Poggenhans et al., ITSC 2018.
  PUBLISHED. The primitive details were not on the fetched page, so they are not claimed here.
- **libOpenDRIVE** [F]: Apache-2.0, targets OpenDRIVE 1.4, parses files, computes XYZ from road coordinates, generates
  a network mesh and offers a lane routing graph. PUBLISHED.
- **SUMO netconvert, OpenDRIVE import/export** [F]:
  - Generally supports version 1.4.
  - Splits edges at every lane section and speed change.
  - Samples curves into polylines.
  - Generates junction shapes itself because "OpenDRIVE does not encode them".
  - Elevation handling is not documented on the page.
  - PUBLISHED. DEDUCED: converting parametric data into a traffic graph loses geometry; a canonical lane graph must
    not be that lossy derivative.
- Commercial HD-map formats (for example NDS.Live) were not verified in this session. INSUFFICIENT EVIDENCE.

### 3.3 Crowd and open map data and their limits
- **OSM `layer`** [F]: it is valid "exactly only in the precise location" where features cross. It "provides
  absolutely no information about relative or absolute height difference", and "a change in layer should not be used
  to indicate a change in elevation". PUBLISHED. DEDUCED: `layer` is a crossing-order constraint, not a height. Using
  it to drive height is the A1 root cause noted in the traceability matrix.
- **OSM `lanes`** [F]: consumers "can mostly treat the lanes tag as a minimum". Ways must be split where lanes change.
  `width:lanes:start/end` exists for tapering lanes. The transition location is not addressed on the page. PUBLISHED.
- **OSM `bridge:structure` / `bridge:support` / `man_made=bridge`** [F]: span structure type, support positions and
  bridge outline. No deck height or clearance tag is described on that page. PUBLISHED.
- **Overture transportation** [F]:
  - Segments (centrelines) and connectors (topology).
  - Linear referencing (`between` ranges) applies a property to part of a segment without splitting it.
  - `level_rules` "Defines the Z-order, i.e. stacking order".
  - `width_rules` and `road_surface` exist; no lanes are described.
  - PUBLISHED. DEDUCED: Overture level is a z-order like OSM layer, not an absolute height. Overture Transportation is
    ODbL (per the R-014 checkpoint, not re-verified here).

### 3.4 Design standards (parameter sources only)
- FHWA material [S], PUBLISHED and secondary:
  - Common emax is 10 %, 12 % in some cases.
  - 6 % where snow and ice prevail (park road standard).
  - Tangent runout Lt = e_NC x Lr / e_d.
  - 60-80 % of the runoff on the tangent for two-lane roads.
  - The superelevation spreadsheet is based on the 2018 Green Book.
  - URLs: https://www.fhwa.dot.gov/publications/research/safety/17098/004.cfm ,
    https://flh.fhwa.dot.gov/resources/design/pddm/Chapter_09.pdf ,
    https://highways.dot.gov/federal-lands/design/tools/superelevation-tables
- These are jurisdiction-specific defaults for *inferred* geometry only. Real roads (Stelvio, old interchanges) violate
  them, so they must never override measured geometry. DEDUCED.
- Clearance minima, vertical-curve K values and RAS (Germany) values were not verified. INSUFFICIENT EVIDENCE.

### 3.5 Alignment fitting from noisy data (literature)
- Bertolazzi and Frego, "Fast and accurate clothoid fitting" (arXiv 1209.0910; DOI 10.1002/mma.3114) [F] covers G1
  Hermite clothoid interpolation via one nonlinear equation and Newton iterations. A curvature-continuous clothoid
  spline paper (2017) and the open-source "Clothoids" library [S].
- Cudrano et al. 2022 (IEEE Vehicular Technology Magazine) [S]: smoothing spline on GPS, then G1 clothoid fitting for
  lane-level HD maps.
- Holgado-Barco et al. 2014 [S]: semiautomatic horizontal alignment (line/arc/clothoid) from mobile lidar, reported
  relative accuracy under 2 %.
- Wang, Ibrahim, Mansoor, Tareque, Mian 2025 (arXiv 2502.07486, DICTA 2024) [F]: lidar road extraction and centreline
  fitting, 67 % IoU, 73 % after post-processing (Perth CBD).
- PUBLISHED. Gap: no source found that evaluates fits from OSM-like sparse chords (vertex spacing 90-114 m per source
  A7) with ground truth. DEDUCED: that gap matters for A7/A9.

### 3.6 Road-generation tools
- Verified only: libOpenDRIVE (mesh) and SUMO netconvert (graph). Other OSM-to-OpenDRIVE or procedural road tools
  were not verified in this session and are not cited. INSUFFICIENT EVIDENCE.

## 4. Candidate approaches (no winner chosen)

**P1: Parametric alignment-first, terrain derived.**
- Each road or rail element is a horizontal alignment (line/arc/spiral), a vertical profile (grades plus vertical
  curves), cant/superelevation, cross-section templates and lane sections, as in OpenDRIVE/IFC.
- The surface is evaluated from (s, t). Terrain is conformed afterwards (cut/fill/retaining).
- Structures (bridge, tunnel, wall) are attached by s-ranges.

**P2: Terrain-first, roads fitted to terrain.**
- The DEM/DTM is authoritative. Each road is draped and then smoothed or graded locally; structures are exceptions
  carved into terrain.
- This is the lineage of the BNE system per the source document (grade_points, pins, abutment rules).

**P3: Mesh-owned surfaces.**
- Every drivable face is an explicit mesh/B-rep patch with one owner ID. Junctions are explicit patches. Terrain is a
  separate surface clipped against owned patches.
- Alignment may exist only as provenance or as a generator, not as the canonical form.
- CityGML TrafficArea/ClearanceSpace is the closest published model.

**P4: Network constraint solver.**
- The canonical unknowns are network-wide: vertical profiles of all elements, plus optionally the horizontal fit.
- They are solved jointly under hard constraints (continuity at connectors, clearance at non-connecting crossings,
  max grade/curvature, crossing order from `layer`/z-order) and soft objectives (fit to DTM, fit to measured points,
  smoothness).
- Output can be stored as P1 alignments or P3 meshes. It is a solving method rather than a storage form, so it
  combines with P1 or P3.

## 5. Comparative evaluation

### 5.1 Matrix (all DEDUCED unless marked; no measurements exist)
| Criterion | P1 alignment-first | P2 terrain-first | P3 mesh-owned | P4 constraint solver |
|---|---|---|---|---|
| Curvature/banking quality (A7) | Native: curvature from arc length; spirals/runoff explicit | Depends on smoothing; per-vertex curvature artefacts (BNE A7 history) | Only as good as its generator | Native if output is P1 |
| Stacked levels (A1) | Representable; consistency NOT guaranteed per element | Fundamentally 2.5D, so worst fit | Representable; consistency NOT guaranteed | Clearance as hard constraint; directly targets A1 |
| Deck-end continuity (A2) | Single profile through deck and approach, so no step by construction | Two authorities meet at abutment, the A2 root cause | Needs explicit stitching rule | Continuity constraint at s-range boundary |
| Grading interactions (A5) | Terrain derived, so road cannot be outvoted; terrain must handle overlaps of many cut/fill footprints | Neighbour blending is the A5 root cause | Terrain clipped by owned patches; overlap rules still needed | Joint solve can include shared terrain footprint |
| Lanes/junctions (A7, A11) | OpenDRIVE/Lanelet2 lane links; junction surfaces weakly specified (SUMO note) | Not addressed by the approach itself | Junction as explicit patch; lane graph separate | Not addressed by itself |
| Hairpins (A9) | Needs fit with uncertainty; fixed-radius spirals may fail on real hairpins | DEM blur reproduces waviness | Can carry measured detail directly | Fit residual as objective; scale is a risk |
| Interop | OpenDRIVE, IFC, LandInfra direct | Weak | CityGML, glTF-like meshes | Through P1/P3 |
| Tile invariance (E4) | Elements identical across tiles if evaluated in an element frame | Tiled DEM grading invites seam steps | Patches must be split deterministically | Global or domain-decomposed solve must be order-independent; hard |
| Planetary scale cost | Compact (parameters); evaluation cost at compile | Cheap per tile, fixes local only | Heavy storage | Solver cost unknown; needs domain decomposition: ESTIMATE high risk |
| Determinism | Closed-form evaluation; Fresnel numerics need care | Float order in blends (E2 history) | Mesh ops need robust predicates | Iterative solvers order-sensitive; HYPOTHESIS: fixed-order or exact arithmetic needed |
| Licensing | Standards free to read (OpenDRIVE/OpenCRG need ASAM terms acceptance [F]); data licences apply equally | same | same | same |

### 5.2 BNE failure mapping (DEDUCED; every "prevents" is a HYPOTHESIS until section 8 experiments pass)
| Failure | Prevented by (mechanism) | Requirements still unmet by that approach |
|---|---|---|
| A1 stacked interchanges | P4 (clearance as hard constraint across non-connecting crossings), with P1 or P3 as storage. P1/P3 alone only make it *representable*. | Correct crossing inventory requires grade-separation evidence (D2/A6), which is input not solved. Clearance minima per jurisdiction unverified. Deck structure depth unknown without data. DSM contamination still biases the soft DTM objective (D3). |
| A2 deck-end steps | P1 (one vertical profile spans approach + deck + approach). P4 (C0/G1 constraint at structure boundaries). P3 only with an explicit owner-stitch rule. | Terrain must conform to the road at the abutment (terrain-side interface, section 7). Abutment/wingwall geometry unspecified in OSM [F]. |
| A5 grading beside/under roads | P1/P4 (road authoritative; terrain derived from union of cut/fill footprints with priority rules). P3 (terrain clipped by owned patches). | Overlapping cut/fill footprints of adjacent roads need a terrain-side resolution rule (unresolved). DSM-to-DTM correction (data fusion) is required by every approach. Terrain resolution limits sharp steps (B1/A8). |
| A7 banking, lanes, width, roundabouts | P1 (spirals, runoff, lane sections with taper, OpenDRIVE/Lanelet2 lane links). P4 adds nothing for lanes. | Lane counts are a "minimum" in OSM [F]; transition location unknown. Junction/roundabout surfaces are not encoded by OpenDRIVE (SUMO generates them [F]), so a junction-surface model is still needed. Roundabout circularity needs a fitting/snapping rule. |
| A9 hairpins | P1 with a fit that carries uncertainty plus roughness as a separate field (OpenCRG precedent [F]). P3 if measured high-res geometry exists. | Source resolution (GLO-30 and GPS 5-20 m per source A9) limits every approach. Fit accuracy on real hairpins unknown (X4). Parapet/wall gaps are structure attributes outside this report. |
| A11 graph continuity (secondary) | Any approach whose lane graph is derived from canonical network IDs, not per tile | Tunnels and bridges must be in the graph. Consumer-specific AI limits stay adapter issues. |

## 6. Failure modes and limitations
- **P1** (DEDUCED):
  - Parametric primitives may not fit irregular old urban streets, so residuals are hidden.
  - Junction areas are not parametric in OpenDRIVE (junction shapes generated by consumers [F]).
  - Many elements' cut/fill footprints overlap on terrain, so A5 moves to the terrain side rather than disappearing.
  - Absolute positions along long alignments need a local frame (precision and earth curvature, B4).
- **P2** (DEDUCED from source A1/A2/A5 history): 2.5D cannot express stacked surfaces; DSM pads re-enter as road
  shape; neighbour-blending and ownership conflicts are structural, not tuning problems.
- **P3** (DEDUCED):
  - Large storage.
  - Editing one alignment needs mesh regeneration.
  - Conversion from parametric data "can produce overlapping geometries" (Beil et al. [F]).
  - Lane semantics must be kept separately.
- **P4** (HYPOTHESIS):
  - Infeasibility when inputs contradict (e.g. `layer` order versus short span and max grade). The solver must report
    infeasibility with provenance, not silently relax.
  - Global coupling across large metros threatens incremental rebuild (R-DET) and tile invariance.
  - Iterative numerics threaten bit-identical results (E2).
- **All approaches**:
  - OSM/Overture levels are z-order, not heights [F].
  - Lane data incomplete [F].
  - Bridge deck height and clearance absent from the bridge tags page [F].
  - DSM contamination (source D3).
  - Inference results must be labelled "inferred" (R-SRC).
- Design-standard defaults ([S] FHWA) are jurisdictional. Using them as hard constraints on measured roads would
  distort real geometry (Stelvio class).

## 7. Cross-system dependencies and interfaces needed

### 7.1 From the world representation (WS01, R-001); requirements, not choices
1. **Stable element IDs** independent of tiling and clipping. One identity per road/rail element, bridge, tunnel and
   wall, even when the source arrives clipped per cell (source A3/E4).
2. **Ownership registry**: query "who owns this surface point/volume?" and reject a second owner (INV-T1, R-COH).
3. **True 3D, multi-valued at one (x, y)**: several drivable surfaces, plus terrain, plus tunnel bores, at the same
   planimetric location (R-3D).
4. **Curvilinear frames**: evaluate and store attributes in (s, t, h) along an element. This covers linear referencing
   (Overture `between` precedent [F]) and roughness grids (OpenCRG precedent [F]).
5. **Clearance envelopes as first-class volumes** (CityGML ClearanceSpace precedent [F]), with intersection queries
   against terrain, structures, buildings and water.
6. **Terrain conformance interface**: terrain accepts road-owned constraint regions (cut/fill/wall/excavation
   footprints with priority and provenance) and returns a terrain that never enters an envelope. It must support
   discontinuities (walls, portals), per A8/B1.
7. **Water interface**: water volumes with dry exclusion volumes for sub-sea tunnels and portals (A4); bridge-over-water
   clearance against water level datum.
8. **Computation domains independent of delivery tiles** (R-GLB), with deterministic partition of network solves.
9. **Coordinate precision**: a local frame per element or domain that is stable over long alignments.

### 7.2 From data fusion (WS02, WS14)
1. Source geometry with positional uncertainty per vertex or source, so fitting can weight it.
2. Per-attribute provenance and confidence: lanes, width, level/layer, bridge/tunnel flags, surface.
3. **Grade-separation evidence**: tagged crossing type, NBI/Wikidata-like structure records (licence per R-014), lidar
   evidence, all with confidence (A6/D2).
4. DTM vs DSM classification and correction with provenance (D3). Masks for structure footprints so decks are not
   read as ground.
5. Measured profiles where they exist (lidar, mobile mapping) as soft constraints.
6. A corrections layer keyed by stable IDs (D1).

### 7.3 Ownership conflicts to resolve in ADRs
- Terrain vs road at cut/fill and abutments.
- Bridge structure vs road deck (who owns the deck top).
- Tunnel bore vs terrain vs road inside the tunnel.
- Rail vs road at level crossings (a shared surface patch needs one owner).
- Retaining wall vs terrain vs road shoulder.
- Building footprints vs road corridors (source C1).
- Lane graph (TOPO) vs surface geometry (GEOM): the graph must reference geometry IDs, never be a separate truth.

## 8. Recommended experiments and acceptance criteria (set BEFORE running)
Thresholds below are ESTIMATE proposals for coordinator ratification. They are fixed now so results cannot move them;
any change must be recorded before a run. Each experiment runs every candidate approach that applies, on identical
inputs.

**X1. Synthetic stacked interchange fixture** (A1, A2): a four-level directional interchange plus parallel twin
carriageways and ramp merges, with known ground-truth alignments.
- Inputs: centreline polylines sampled at 20 m and 100 m, crossing order only (like `layer`), and terrain with
  smeared pads.
- Pass requires all of:
  - All non-connecting crossings have separation of at least clearance + structure depth (5.0 m + 1.5 m default
    fixture value).
  - Zero intersections between owned drivable surfaces.
  - Max deck grade at most fixture spec + 0.5 %.
  - Ramp-merge position step at most 0.01 m and heading jump at most 0.5 degrees.
  - Result identical in 3 repeated runs.

**X2. Invalid fixtures** (all invariants): contradictory `layer` with too-short span, lane count jumping with no
section, gap of 0.05 m at a connector, two owners on one face, terrain spike inside an envelope, tunnel portal blocked.
- Pass: each is *detected and reported* with the violated invariant ID and the input provenance. 100 % detection, no
  silent repair.

**X3. Tile-shift invariance** (E4, R-GLB, A11): run X1 and one real-like corridor with tile origins shifted by
(0, 0), (17.3 m, 41.9 m) and half a tile, plus a different worker count.
- Pass: canonical geometry is bit-identical, or within 1e-9 m if that is the declared contract. Element and lane IDs
  are identical. The lane graph is strongly connected across every tile boundary.

**X4. Alignment fit accuracy** (A7, A9): generate ground-truth line/spiral/arc chains, including hairpins of R 10-15 m.
Sample them as OSM-like chords (vertex spacing 90-114 m and 10-30 m) with noise sigma 0, 2, 5, 10 and 20 m.
- Pass for the fitter under test: at sigma at most 2 m, lateral error at most 0.5 m RMS and curvature error at most 10 %
  on curves of R 200 m or more.
- Report (no pass) at sigma 5-20 m: the error curves define the uncertainty that must be attached as provenance.

**X5. Deck-end continuity** (A2): a bridge whose approach terrain is a DSM with a pad.
- Pass: across each deck end, step at most 0.01 m, grade change at most the vertical-curve spec, no terrain above the
  road surface within the corridor.
- Fail-first: the BNE-like baseline must fail (step > 0.3 m reproducing the I-405 class) to prove the fixture is
  sensitive.

**X6. DSM contamination** (A5, D3): synthetic DTM plus forest-edge and pad bumps of 20-38 % (source A5 figure).
- Pass: road vertical profile deviation from ground truth at most 0.2 m, and no grade oscillation above 1 % over
  50 m windows.

**X7. Lane-graph continuity** (A7, A11): lane-count transitions 2-3-2, a roundabout, a tunnel and a bridge.
- Pass: every lane has a successor and predecessor or a declared terminal. Taper length at least the fixture value.
  Roundabout ring radius deviation at most 0.1 m from a circle. Graph is identical under X3 shifts.

**X8. Roughness independence** (A9, A10): change roughness/material fields only.
- Pass: alignment and surface-geometry hashes are unchanged. Reverse test: changing the alignment keeps the
  roughness-field provenance.

## 9. Recommendations supported by evidence
- **Treat OSM `layer` and Overture `level_rules` as crossing-order constraints only, never as heights.** This is
  directly supported by OSM wiki text and the Overture schema definition [F]. PUBLISHED + DEDUCED.
- **Keep roughness/surface as a separate field in an along-road frame.** The OpenCRG precedent [F] and A9/A10 support
  this. DEDUCED.
- **Evaluate OpenDRIVE 1.9, IFC 4.3 alignment and CityGML 3.0 Transportation as export/interop targets and as
  vocabulary.** None is evidently sufficient alone: no stacking semantics in the OpenDRIVE TOC, no linear referencing
  in CityGML, IFC unverified first-hand. DEDUCED.
- **Run X1, X2, X3 and X5 before any approach decision.** These four discriminate between P1-P4 on the top-ranked
  failures.
- **Insufficient evidence** on: P4 solver scalability; fit accuracy on OSM chords; commercial HD-map formats;
  clearance and K-value minima; OSM-to-OpenDRIVE generation tools. No architecture decision is made.

## 10. Unresolved questions
1. Which jurisdictional parameter tables (AASHTO/RAS/others) are licensable for use as defaults? See R-014.
2. Terrain-side rule when several roads' cut/fill footprints overlap. This is shared with WS06.
3. Can a network constraint solve be domain-decomposed and still be bit-deterministic and tile-invariant?
4. Junction and roundabout surface model: parametric template, mesh patch, or solved surface?
5. How to represent rail (cant, gauge, catenary clearance) in the same element model. IFC/LandInfra rail parts were
   seen via search only.
6. Ground truth for real stacked interchanges (Almondsbury, Four Level): which open lidar or design data exists, and
   under which licence?
7. Level crossings: one shared surface owner (road or rail) or a dedicated crossing element?
8. Grade-separation inference (A6/D2): what precision/recall target makes inferred structures acceptable to publish?

## 11. Primary-source references (accessed 2026-12-03)
- [F] ASAM OpenDRIVE 1.9.0 specification (TOC and s.10.5 elevation).
  https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/index.html
  and .../10_roads/10_05_elevation.html. Licence: ASAM publication; terms not reviewed.
- [F] ASAM OpenCRG product page, v2.0.1. https://www.asam.net/standards/detail/opencrg/ . Download requires accepting
  ASAM T&C.
- [S] IFC 4.3 alignment documentation (buildingSMART, IFC4X3_ADD2, "under development" banner per snippet).
  https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcAlignment.htm (403 on fetch);
  https://ifc43-docs.standards.buildingsmart.org/IFC/RELEASE/IFC4x3/HTML/lexical/IfcAlignmentCant.htm ;
  https://github.com/buildingSMART/IFC4.x-IF/issues/145
- [S] OGC LandInfra Conceptual Model 15-111r1. https://docs.ogc.org/is/15-111r1/15-111r1.html
- [S] OGC InfraGML Part 3 Alignment 16-103r2. https://docs.ogc.org/is/16-103r2/16-103r2.html ;
  [S] Part 5 Railways 16-105r2. https://docs.ogc.org/is/16-105r2/16-105r2.html
- [F] OGC InfraGML Part 4 Roads 16-104r2 (approved 2017-06-02). https://docs.ogc.org/is/16-104r2/16-104r2.html
  (fetch truncated at 100k of 921k characters).
- [F] Beil C., Ruhdorfer R., Coduro T., Kolbe T.H. (2020). Detailed Streetspace Modelling for Multiple Applications:
  Discussions on the Proposed CityGML 3.0 Transportation Model. ISPRS IJGI 9(10):603.
  https://www.mdpi.com/2220-9964/9/10/603 (open access).
- [F] Lanelet2 repository (BSD-3-Clause); Poggenhans et al., ITSC 2018.
  https://github.com/fzi-forschungszentrum-informatik/Lanelet2
- [F] libOpenDRIVE (Apache-2.0). https://github.com/pageldev/libOpenDRIVE
- [F] SUMO netconvert OpenDRIVE import. https://sumo.dlr.de/docs/Networks/Import/OpenDRIVE.html
- [F] OSM wiki Key:layer https://wiki.openstreetmap.org/wiki/Key:layer ; Key:lanes
  https://wiki.openstreetmap.org/wiki/Key:lanes ; Key:bridge:structure
  https://wiki.openstreetmap.org/wiki/Key:bridge:structure (wiki content CC BY-SA 2.0).
- [F] Overture Maps transportation guide https://docs.overturemaps.org/guides/transportation/ and segment schema
  https://docs.overturemaps.org/schema/reference/transportation/segment/
- [F] Bertolazzi E., Frego M. Fast and accurate clothoid fitting. arXiv:1209.0910; DOI 10.1002/mma.3114.
  https://arxiv.org/abs/1209.0910
- [S] Bertolazzi and Frego, Clothoids library (MATLAB File Exchange 64849 / GitHub ebertolazzi/Clothoids).
- [S] Cudrano P. et al. 2022, clothoid-based lane-level HD maps, IEEE Vehicular Technology Magazine.
  https://read.nxtbook.com/ieee/vehicular_technology/vehiculartechnology_dec_2022/clothoid_based_lane_level_hig.html
- [S] Holgado-Barco A. et al. 2014, Semiautomatic extraction of road horizontal alignment from a mobile LiDAR system.
  https://eld.bl.uk/catalog/100025127075_0x000001
- [F] Wang X., Ibrahim M., Mansoor A., Tareque H., Mian A. (2025). Automated Road Extraction and Centreline Fitting in
  LiDAR Point Clouds. arXiv:2502.07486. https://arxiv.org/abs/2502.07486
- [S] FHWA: Self-Enforcing Roadways (FHWA-HRT-17-098) ch.3
  https://www.fhwa.dot.gov/publications/research/safety/17098/004.cfm ; FLH PDDM ch.9
  https://flh.fhwa.dot.gov/resources/design/pddm/Chapter_09.pdf ; superelevation tables
  https://highways.dot.gov/federal-lands/design/tools/superelevation-tables (US government works; used as parameter
  sources only).
- Project-internal: requirements/source/worldgen-hard-list-1202.md; requirements/traceability.md (A1-A11).
- Legal readings above (ASAM terms, ODbL) are not legal advice.
