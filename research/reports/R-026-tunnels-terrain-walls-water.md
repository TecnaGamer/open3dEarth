# RESEARCH REPORT: Tunnels and underground structure, terrain/walls/cuttings/embankments, and water (WS05-07)

- Task: R-026   Workstream: WS05, WS06, WS07   Author model: Sonnet 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Method and limits: desk synthesis of the repo's own reports and matrix. **Nothing was downloaded, installed, fetched or run this session.** There is no LOCAL-MEASURED item.
  Every PUBLISHED label below is inherited: it means "PUBLISHED as reported in <report>", not re-verified here. Claims marked "background knowledge" come from the
  author's prior knowledge, were not checked this session, and carry no PUBLISHED label. Licence statements are conservative and are **not legal advice**.
  No representation, format, DB, language, CRS, index or renderer is chosen (AGENTS rule 5). No traceability item is marked VERIFIED.
- Reads: AGENTS, R-023, requirements/traceability.md (A3, A4, A5, A8, B1, B2, B4, B5, B6, F2, F4, F5 and neighbours), R-001a/b-by-reference through R-001c and R-001e, R-002, R-003, R-003b,
  R-014, R-015, R-017 (grep-level), R-019b, R-021, R-021b, datasets/source_catalog.yaml. R-001b and R-019 were read only through R-001c, R-023 and R-019b.
  Candidate names F1-F10 below are the R-001a/R-001c representation families, not the traceability F-issues.

## 1. Executive summary
1. Tunnels (A3/A4), walls and cuttings (A8/B1) and water (B5/A4/B4) are all **interface** problems: one physical thing is claimed by terrain, road/structure and water at the same place. The BNE-reported root causes
   (A3 S54-57) are about identity and process disagreement, not about any one terrain format (DEDUCED from traceability).
2. Tunnel vs cut vs embankment vs bridge is largely **unidentifiable from a DSM alone** (R-003b §5.2 items 1, 5, 6, DEDUCED). Evidence has to come from tags, crossings, lidar returns and portal records, and
   "prior-determined" must be a distinct output state from "inferred". Insufficient evidence on how often portal and bore data exist anywhere (A3 limits).
3. A heightfield alone cannot hold a bore, an overhang or a vertical wall (R-019b table, R-001a, R-001c). Whether the fix is a mask plus exceptions, a layered field, a cell complex or a feature graph is **not decided**;
   R-001e's hybrid (an authoritative interface record plus per-region evaluators) is one candidate, HYPOTHESIS.
4. Terrain data in the sources the repo has catalogued is already a **classifier output**: lidar DTMs remove bridges, keep culverts, and hydro-flatten streams (USGS Lidar Base Spec, as reported in R-003b). Using a
   DTM as ground truth under structures or water is circular (R-003b, DEDUCED).
5. Water has no catalogued source for **water level, flow direction, tide state or river bathymetry**. GEBCO (~450 m) and a NOAA entry with UNCLEAR-BLOCKING licence are the only bathymetry rows. The vertical reference for the
   water surface is missing from every report (R-023 §1.3). Insufficient evidence for any planetary river/coast pipeline.
6. Two decisions cross three workstreams and cannot be settled inside this report: the vertical policy and geoid ownership (R-015 V-a/b/c, split WS07/WS15) and the terrain-side overlap rule for cut/fill footprints (R-003 Q2).
7. Eleven bounded, CPU-only, synthetic experiments are proposed (section 8). All need methodology review and user approval before any run.

## 2. Requirements and problem IDs
Issue text is from requirements/traceability.md. All matrix statuses are UNVERIFIED; none is changed here. "BNE-reported" facts are historical inputs, not evidence of what is true elsewhere.

| ID | Issue (short) | What this report contributes | Key BNE-reported fact (source line) |
|---|---|---|---|
| A3 | Tunnel portals, lids, approaches, bores | Identifiability, data sources, interface options, fixtures | Per-cell clipped parts of one fid; per-process decisions disagree (S54-57); DEM vs OSM conflicts |
| A4 | Sub-sea tunnels | Water vs dry-exclusion ownership, datum | Sea WaterBlocks lie under land; approach trenches below sea level show water; >25 % wet parts dropped whole (S68-69) |
| A5 | Grading beside and under roads | Terrain-side overlap rule (open, R-003 Q2) | Neighbour blending as root cause (via R-003) |
| A8 | Retaining walls, cuttings | Inference and parameterisation of walls | Smoothed 2 m DEM turns a wall into a slope of at least ~4 m (S103-105) |
| B1 | Smoothed DEM, cliffs, steep slopes | Source resolution, breaklines | 2 m grid, bilinear only; z16/17 only in lidar areas |
| B2 / F5 | Terrain holes, SW-corner rule | Canonical openings must be physical, lattice-free | Hole sample removes the square whose SW corner it is (S136-137) |
| B4 | Curvature and long sight lines | Water surface vs ellipsoid | Flat plane diverges 0.3 m at 2 km, 7.8 m at 10 km |
| B5 / F4 | Water, coasts, bays, rivers | Sources, datum, bed vs surface, flow | Engine water objects flat, one per vehicle, newest wins (S153-154, S280) |
| B6 | Placement near portals and walls | Dependency only | 10 m slot near Wabash portal; trees on cut/fill faces |
| A2 | Deck-end continuity | Abutment terrain interface only | Abutment rule within 14 m of a bridge end |
| A6 / D2 | Rail/road grade separation | Embankment-with-opening failure | Embankment drawn as solid block across a road |
| A11 / F9 / F2 | Graph through tunnels; spawn-in-tunnel readiness | Dependency only | AI_TUNNELS False; colliders park until the car is near |
| D1, D3, B3 | Source conflict, DSM contamination, polar gaps | Source-conflict handling for tunnel/cut and water | "lidar shows open trench, OSM says tunnel" (A3) |

Invariants touched (from R-001c common rules, R-003 INV-T1, R-003b INV-J2/J3, R-015 INV-G): one identity per physical thing independent of tiling; one authoritative owner per surface at a transition; conflicts
emitted, not hidden; unknown is not zero; result independent of tile, process, zoom and rebase.

## 3. Existing research and implementations
All items are inherited from repo reports. None was re-opened. Labels carry the original report's status.

### 3.1 Tunnels and underground structure
- **Standards as carriers (R-019b, PUBLISHED via raw text where noted):** CityGML 3.0 has a Tunnel module, OccupiedSpace/UnoccupiedSpace, WaterBody and DTM as the over/underground boundary (R-019b l.111, l.122). IFC 4.3.x has earthworks
  and geotechnical strata but **no IfcTunnel** (R-019b, DEDUCED from a repo search; agrees with R-001a secondary source; IFC-Tunnel targets 4.4, secondary). OpenDRIVE 1.9 has tunnel objects along roads (§13.11), not bore solids
  (R-019b l.113). OpenDRIVE has no terrain or water.
- **Parametric networks:** Galin et al. (road generation on terrain; terrain excavated along the path, generic parameterised bridge/tunnel models instanced) is VERIFIED at abstract level in R-001c A-7. It is a precedent for
  road-first-then-terrain. The 2011 hierarchical-network paper is SEARCH-ONLY (R-021b).
- **Joint design optimisation:** Kim, Jha, Schonfeld 2007 (J. Transp. Eng. 133(2)) decides "whether and where bridges or tunnels are preferable to embankments or deep cuts" (R-003b §3.1, PUBLISHED abstract). It is a design-side tool; its
  reverse use (infer the structure from observations) is HYPOTHESIS.
- **DSM+OSM road reconstruction:** Chen et al. 2022, Remote Sens. 14(22):5746 lowers tunnel end nodes by 4.5 m by rule, reports MAE 1.94 m and states tunnel heights are over-estimated where OSM is misplaced (R-003b, PUBLISHED, CC BY 4.0).
- **Volumetric hole risk:** range-integration methods fill gaps between empty and never-observed space (Curless and Levoy, R-001c B-3). Whether that seals an open portal is R-001c's DEDUCED risk, not a result in the paper.
- **val3dity** is credited for geometric validity checks only, not for ownership semantics (R-001c §2.3).
- Systems surveyed in R-021/R-021b (3dfier, City3D, roofer and others) do not address bores. 3dfier lifts a 2D partition to one watertight 2.5D surface and cannot represent stacked surfaces (R-021 §3). Insufficient evidence of any open
  maintained tunnel-inference pipeline (R-021b §9, absence of evidence).

### 3.2 Terrain, walls, cuttings and embankments
- **Tag semantics (R-003b, PUBLISHED):** OSM `barrier=retaining_wall` has a "lower side is right" convention and optional `height`; related tags `man_made=embankment`, `embankment=*`, `cutting=*`. DEDUCED: walls carry a side convention but usually
  no height, so height must be estimated.
- **Lidar practice (R-003b, PUBLISHED, current spec revision not checked):** bridges are removed from bare-earth DEMs and breaklines under bridges are deliverables; unclear bridge/culvert defaults to culvert.
- **DSM to DTM:** FABDEM corrects GLO-30 with a random forest (forest MAE 2.88 m; coastal residual buildings; R-002, R-021b). CSF (Zhang et al. 2016, Remote Sens. 8(6):501) and SMRF are candidate ground filters (R-002 E7, R-003b).
- **Ground-led vs interface-led hybrids:** R-001e states "ground-led" (heightfield with masks and exceptions) and "interface-led" variants and notes that, if both give every interface the same ownership rules, they converge on one
  hybrid (R-001e l.78, DEDUCED). The meaningful comparison is which responsibilities stay with the base field.
- **Road-first terrain conformance:** R-003 §7.1 item 6 (terrain accepts road-owned cut/fill/wall/excavation regions with priority and provenance and never enters an envelope) is a requirement on terrain, not a representation.
- Slope/wall identifiability: R-003b §5.2 item 6 (DEDUCED): a wall versus a slope is invisible at 30 m; a wall is identifiable mainly by a space constraint (an unretained slope would overlap a neighbour envelope, building, water or
  right-of-way).

### 3.3 Water
- **Catalogued sources (datasets/source_catalog.yaml, R-014):** GEBCO (public domain per page, terms page unread; 15 arc-sec; "some shallow data non-MSL datum"; compilation includes land DEMs so not independent), NOAA NCEI bathymetry (page not
  fetched; licence UNCLEAR-BLOCKING in the catalog), ESA WorldCover (CC BY 4.0, includes a water class; 10 m), Overture Base (ODbL theme embedding ETOPO1 ODC-PDDL and GLOBathy CC0 "assumed per Overture"), OSM (ODbL).
- **Vertical:** R-015 §4.2 V-a (ellipsoidal h), V-b (orthometric H), V-c (hybrid); item 9 (DEDUCED): lakes and the mean sea surface are not constant in h because the geoid undulation varies by tens of metres; EGM2008 bilinear on a
  5 arc-min grid can be off by up to 0.478 m versus the model (R-015 [R20], PUBLISHED via secondary). R-015 Q2 leaves the owner (WS07 or WS15) open.
- **USGS lidar rules (R-003b):** hydro-flattened streams must be continuous where bridge decks were removed. Hydro-flattening is therefore a documented property of lidar DEMs near water (see 6.3).
- **Standards:** CityGML 3.0 WaterBody. OpenDRIVE and glTF carry no water. R-019b contract item 7 proposes water as volumes with an explicit surface definition (flat, sloped, tidal) for adapters (R-019b l.319, a proposal not a fact).
- **Engine water (adapter, not canonical):** one water object per vehicle, surface at the object position, flat WaterPlane only (traceability F4). Adapter-only, listed to keep it out of the canonical model.
- Sources named only in background knowledge (not in the catalog, not fetched, licences UNVERIFIED): EMODnet bathymetry, national hydrographic offices, JRC Global Surface Water, OSM-derived water polygons, GSHHG shorelines, HydroSHEDS/MERIT Hydro,
  NHD/3DHP, SWOT, tide models (FES, TPXO, NOAA VDatum). See the table in section 4.3.

## 4. Candidate approaches
Candidates are not ranked as winners. "Authority" means which structure is the single writer of a given physical region (R-001e vocabulary).

### 4.1 Tunnels and underground structure (A3, A4)
| ID | Approach | Where the tunnel lives | Terrain/portal relation | Notes |
|---|---|---|---|---|
| T-a | Heightfield plus hole mask plus separately owned tunnel entity | Tunnel entity (bore, lining, caps) owns volume; field has a replacement domain | Mask boundary is shared with the portal rim; rim defined in physical coordinates, not on a lattice | The BNE-era shape. Vulnerable to mask resolution and lattice ownership rules (B2/F5). R-001e: critical failure where mask or offset is too coarse for contact (l.82) |
| T-b | Layered surfaces / multi-valued per cell (F3) | Ceiling and floor are extra layers at the (x,y) | Portal is a layer-count change between cells | Portal topology is implicit; side faces and rims are not first-class (R-001c, DEDUCED) |
| T-c | Cell complex / B-rep with excavation as a Boolean (F4) | Bore and excavation are solids; terrain minus bore | Portal is a face loop, exact | Boolean cost and determinism need exact predicates (R-016b); GPL risks for CGAL (R-023 L-07) |
| T-d | Volumetric occupancy (F5) | Bore is empty voxel/SDF region | Portal is the zero level set | Portal can be sealed by gap filling (B-3 risk). Rim error bounded by pitch; storage ESTIMATE in R-001c |
| T-e | Feature graph with parametric tunnel (F1/F8/F9): one feature ID, excavation operand, portal record, evaluator per region | Feature record owns the portal rim and bore section; evaluators derive meshes | Terrain and structure both terminate at the same rim record (R-001e l.57) | Evidence in R-001c is DEDUCED only; fixture M3 gates it |
| T-f | Bored vs cut-and-cover as a typed attribute on any of the above | z_s label per span (R-003b §4): tunnel (bored or cut-and-cover), cut, covered cut, underpass | Cut-and-cover leaves an open trench to be roofed; bored may need only portal faces | Not a representation choice. A modelling vocabulary needing evidence rules |

Interior surfaces (tunnel floor = road surface, ceiling, walls, lining) are the **road owner's** interior in R-003 §7.1 (road surface evaluated from (s,t)); lining thickness and bore section are structure parameters. Who owns the floor when the
tunnel is a bore feature and the road is a network element is an open ownership question (R-003 §7.3: "Tunnel bore vs terrain vs road inside the tunnel").

### 4.2 Terrain, walls, cuttings, embankments (A8, B1, A5, A2)
| ID | Approach | Notes |
|---|---|---|
| W-a | Heightfield (grid or TIN) with breaklines and a **wall/crest/toe** exception feature | Breaklines allow a vertical step in a TIN only if the representation permits duplicate-xy vertices; single-valued fields cannot hold overhangs (R-001e l.82, DEDUCED) |
| W-b | Terrain derived from the road and structure design: cut/fill footprints from a parametric cross-section, priority rules at overlaps | R-003 §7.1; overlap of many footprints is the unresolved rule (R-003 Q2). Fits Galin-style road-first (R-001c A-7) |
| W-c | Walls and cuts as first-class 3D features: wall solid (crest, toe, thickness, side) plus the terrain hole/clip it implies | R-001e F5 fixture family; requires wall inference to avoid fabricating walls from smoothing artefacts |
| W-d | Volumetric (SDF/VDB) terrain near walls only | R-001c F5; sparse exception storage estimates are ESTIMATE |
| W-e | Evidence-first: store observed DSM/DTM/lidar returns with provenance and derive wall/cut/embankment states by inference, emitted with confidence | Inference part from R-003b (joint reconstruction candidates, sequential rule-based vs joint solve); decoupled from the geometry store |

Parameterisation (DEDUCED from R-003b §4 unknowns): per span along an element, structure class z_s in {on-ground, embankment, cut, retained-fill, retained-cut, bridge/viaduct, tunnel, underpass}; wall top, base and face line
(w); excavation/fill footprints (e); slopes and wall heights. OSM supplies the side (retaining_wall) but rarely the height (R-003b). "Retained" classes need a space constraint (wall required when an unretained slope footprint
would hit a neighbour) rather than direct observation.

Relation to alignment: terrain in the road-first view is derived from the alignment plus design rules (R-003 §7.1, P1/P4). In the evidence-first view the alignment and earthwork are jointly inferred (R-003b J1/J2-style sequential vs
joint solve; no winner, R-003b §5.3 states BCD reaches only a fixed point). The wall/embankment decision depends on alignment (grade limits determine approach length; R-003b §5.2 item 8 gives a 6.5 m rise = ~108 m at 6 % vs ~325 m at 2 %, ESTIMATE, rail
grade standard not verified).

### 4.3 Water (B5, A4, B4)
Structure candidates:
| ID | Approach | Notes |
|---|---|---|
| H-a | Water as volumes with an explicit surface definition (flat, sloped, tidal), plus dry-exclusion volumes for sub-sea tunnels and portals | R-019b contract item 7, R-003 §7.1 item 7, traceability A4 prevention (HYPOTHESIS). Surface is **defined**, not inferred from the bed |
| H-b | Water as derived from terrain: water = region where DEM below a level | Hydro-flattened DEMs and lidar voids under water make this circular (R-003b, USGS spec) |
| H-c | Water as a 2D mask/polygon layer with attributes, level carried per feature | Maps to engine WaterPlane; loses 3D (sub-sea tunnels) |
| H-d | Hydrology network (centreline graph with width, level profile, flow direction) for rivers; area polygons for lakes/sea | Needs flow and level sources; coverage unknown |
| H-e | Bed and surface as separate surfaces under one water-body identity | Bed from bathymetry, surface from level model; bridge clearance read against the surface datum (R-003 §7.1 item 7) |

Sources by sub-topic (all "no downloads"; licences conservative, not legal advice; nothing below is VERIFIED):

| Topic | Source (status) | Licence per repo evidence | Coverage / limits | Failure/caution |
|---|---|---|---|---|
| Land/water classification, 10 m | ESA WorldCover (catalog; PUBLISHED R-014) | CC BY 4.0 | Global; accuracy 74-77 % overall (catalog); 2020/2021 only | Classification accuracy is for all classes, not water specifically (not stated) |
| Coast/lake/river polygons | OSM natural=water, waterway, coastline (catalog `osm`) | ODbL (share-alike; produced-work question U-01 open) | Variable; river centrelines, no level, no depth, no flow-reliability | ODbL layer separation (R-014 strategy B) |
| Water in Overture | Overture Base (catalog) | ODbL theme with embedded CC0/PDDL parts; GLOBathy CC0 "assumed per Overture" | Embeds ETOPO1, GLOBathy | GLOBathy licence is Overture's statement, not read at source |
| Global bathymetry | GEBCO (catalog) | "public domain... free of charge" per page; terms page unread | 15 arc-sec; TID grid marks measured vs predicted; some shallow data not MSL | Much seafloor is interpolated; resolution ~450 m cannot give bay/river bed shape |
| US coastal/multibeam bathymetry | NOAA NCEI (catalog) | **UNCLEAR-BLOCKING** in catalog (page not fetched) | UNVERIFIED | BNE-reported use (NOAA bathymetry) cannot be assumed here |
| Inland water lidar bathymetry | None catalogued | n/a | n/a | Typical topo lidar does not penetrate water (background knowledge); "hydro-flattened" DEMs deliberately flatten (R-003b) |
| Coastal/seafloor, regional | EMODnet, national hydrographic offices (background knowledge) | UNVERIFIED | UNVERIFIED | Not in catalog; research needed |
| Surface water extent | JRC Global Surface Water, Landsat/Sentinel-derived (catalog has `landsat`, `sentinel2` only) | UNVERIFIED for JRC | UNVERIFIED | Insufficient evidence |
| River networks / hydrology | HydroSHEDS, MERIT Hydro, NHD/3DHP (background knowledge) | UNVERIFIED | UNVERIFIED | Not in catalog |
| Tide and vertical datum | Geoid (EGM2008 per R-015); tide models (FES, TPXO), VDatum (background knowledge) | EGM2008 grid not in catalog (R-023 L-06); tide models UNVERIFIED (some are known to be restricted; **do not assume open**) | Models give predicted tides, not meteorological surge | Chart datum vs MSL vs geoid vs local datums differ by metres; GEBCO notes non-MSL |
| DEM over water | GLO-30/FABDEM/Mapterhorn (catalog) | see catalog; FABDEM NC (R-021b, text unread), GLO-30 commercial terms UNCLEAR | Radar DEMs over open water are undefined or flattened (background knowledge) | Do not read DEM elevation as water level |

Data availability is **not** established for rivers (width, level, slope), lakes (level, bathymetry), coast (shoreline at a defined tidal state) or flow direction beyond what OSM tags give. Insufficient evidence for a
global bathymetry source better than GEBCO that is also licence-clear.

## 5. Comparative evaluation
Qualitative only. No measurement exists. "Evidence" gives the strongest label behind each cell.

### 5.1 Tunnels
| Criterion | T-a mask+entity | T-b layered | T-c cell complex | T-d volumetric | T-e feature graph + evaluators |
|---|---|---|---|---|---|
| Closed bore, exact portal rim | Depends on mask scale and rim ownership | Weak (implicit) | Exact | Pitch-limited | Exact if the rim record is authoritative |
| Overhang / stacked decks | Via entity | Yes (layers) | Yes | Yes | Yes |
| Tile/process independence | Needs frozen domain + tie rules | Same | Needs deterministic Boolean | Needs deterministic cell order | Needs one ID and frozen operands |
| Complexity | Low base, high at joins | Moderate | High (exact arithmetic, GPL libraries risk) | Moderate | High (semantics) |
| Planetary scalability | Good for base field | Moderate | Unknown | Storage-heavy in strata (ESTIMATE) | Metadata scale unknown (R-016 X13) |
| Licensing | Low | Low | CGAL GPL/LGPL (R-023 L-07) | OpenVDB: unverified | Depends on adapters |
Evidence: DEDUCED (R-001c, R-001e). No measurement. M3, M4, M7 would supply LOCAL-MEASURED later.

### 5.2 Walls, cuttings, embankments
| Criterion | W-a field+breaklines | W-b road-derived | W-c wall features | W-d sparse volume | W-e evidence-first |
|---|---|---|---|---|---|
| Vertical face, lattice-free | Needs duplicate-xy support | Yes if the wall is part of the cross-section | Yes | Yes, pitch-limited | Not a geometry method |
| Works when no road owns the wall (cliff, natural face) | Yes | **No** | Yes, if source exists | Yes | Yes |
| Source need | Breaklines (rare globally) | Alignment and design rules | Wall tag + height estimate | Lidar/observation | Many |
| Ownership clarity | Split | Road owns terrain footprint | Wall owns face | Split | Provenance only |
| Failure | Teeth at sharp steps (A8) | Footprint overlap (A5), wrong when OSM misplaced | Fabricated walls where smoothing only | Cost | Prior-determined labelled as inferred |
Evidence: DEDUCED (R-003b §5.2, R-001e), BNE-reported symptoms.

### 5.3 Water
| Criterion | H-a volumes | H-b terrain-derived | H-c 2D mask | H-d network | H-e bed+surface |
|---|---|---|---|---|---|
| Sub-sea tunnel dry exclusion | Yes | No | No | No | Yes |
| Shoreline consistency | Needs shoreline-terrain contact rule | By construction but unreliable (hydro-flattening) | Via polygon | N/A | Needs contact rule |
| Datum clarity | Explicit | Implicit | Per feature | Per profile | Explicit |
| Source realism | Level unknown nearly everywhere | Only where DEM is reliable | OSM/Overture polygons | Partial | Bed sources sparse |
| Engine mapping | Adapter approximation | Adapter | Direct | Adapter | Adapter |
Evidence: DEDUCED. Source coverage: UNVERIFIED beyond the catalog.

## 6. Failure modes and limitations
### 6.1 Tunnels (A3, A4)
- **Same fid, multiple clipped parts, per-process decisions** (BNE-reported; DEDUCED sync requirement). Any candidate must resolve portal geometry identically across tile, zoom and process (R-001c M7 T-proc).
- **Tunnel vs cut ambiguity:** DSM trench vs OSM tunnel (R-003b §5.2 item 5). Must be emitted as a conflict, not resolved by priority.
- **Cut-and-cover vs bored is mostly unobservable from DSM**; a covered cut looks like a flat road with a lid. Tags (`tunnel=building_passage` etc.) are a background-knowledge item for the OSM wiki and were not read this session.
- **Missing or wrong portal coordinates** (OSM `tunnel=yes` marks a way, not a portal; portal position is typically the way's end; background knowledge, not checked). R-003b: tunnel heights are over-estimated where OSM is misplaced (Chen 2022).
- **Gap filling seals openings** in volumetric methods (R-001c B-3 DEDUCED).
- **Sub-sea:** water bodies plus approach trenches below sea level (A4). Whole-part drop by wet fraction (BNE) is a symptom of the lack of canonical dry-exclusion. Datum mismatch makes "below sea level" ambiguous (section 6.3).
- **Interior ownership:** road floor vs bore floor vs lining (R-003 §7.3). Open.
- **Graph and spawn:** canonical connectivity through tunnels is separate from per-consumer readiness (A11/F9/F2); not solved here.
- **Short ridge tunnels and cover rules:** BNE cover tests (8 m, 5 % grade, 150 m run) are BNE parameters, not requirements. Coverage of such short cases in data unknown.

### 6.2 Terrain, walls, cuttings (A8, B1, A5)
- **Smoothing** hides walls; a wall is only identifiable via space constraints (R-003b). Wall height is usually unknown (OSM `height` optional), so wall geometry is often a prior.
- **False walls:** fabricating a wall where only smoothing exists. The acceptance criterion needs a false-positive gate (see X-W5).
- **Thick-wall overlap:** wall so thick it covers the upper road (Stelvio) is a parametrisation error, not only a mesh error.
- **Overlap of cut/fill footprints** of adjacent elements: unresolved rule (R-003 Q2).
- **Source heterogeneity:** DEM resolution jumps at lidar-area boundaries (B1); seams need arrival-order-independent blending (R-002 E7).
- **DTM circularity:** a lidar DTM embeds someone else's bridge/culvert and wall classification (R-003b DEDUCED).
- **Partition dependence** of terrain solves: long-range smoothing and flow accumulation exceed halos silently (R-015 §6 item 5).
- **Terrain holes:** the SW-corner rule is adapter-only (F5); canonical openings must be physical, not sample-based (B2).

### 6.3 Water (B5, A4, B4)
- **Hydro-flattening:** lidar-derived DEMs set water bodies to a flat or monotonically sloping surface by specification (USGS Lidar Base Spec as reported in R-003b; current revision not checked). Consequences (DEDUCED): DEM values at water are
  *product conventions*, not measured levels; bed shape is absent. Radar DEMs (GLO-30) are undefined or filtered at open water (background knowledge, not checked).
- **Bridges over water:** deck removal plus interpolated terrain under the deck; hydro-flattened streams must be continuous (R-003b). A bridge over water needs clearance against a level datum (R-003 §7.1 item 7); the level is tide- and flow-dependent.
- **Tides and datum:** "sea level" is not one surface. Chart datums, MSL, geoid, and ellipsoid differ by metres; GEBCO records some shallow data as non-MSL (catalog). Canonical epoch and vertical policy are undefined (R-023 §1.3). Whether water is
  stored as an instantaneous level, a datum plus a tidal model, or a range is open.
- **Flow direction:** OSM waterway direction is a tag convention; many rivers lack level slope data (UNVERIFIED). Rivers on tilted planes versus river objects is an engine adapter question (F4).
- **Water vs bed:** bed shape under rivers/lakes is mostly unobserved except by sonar surveys; carving a bed from DEM edges is a prior (H-b risk).
- **Coastline:** the coastline is a tidal-state-dependent contour; polygon data ignores tides; harbours and breakwaters, artificial shorelines, ice shelves, and intertidal flats are special cases (background knowledge).
- **Curvature:** a flat water plane diverges from the ellipsoid/geoid (B4, R-015 §5.1); canonical surfaces must be geopotential or ellipsoid-aware (HYPOTHESIS, R-015 item 9).
- **Data blocks:** NOAA licence UNCLEAR-BLOCKING; no sourced bathymetry for inland water; overlap with ODbL for OSM water features.
- **Engine limits** (F4, B5): one object per vehicle, newest-containing wins, nudge needed, river near-mesh loss beyond 8 columns. These are adapter issues; the canonical model must not be shaped by them (traceability F-series).

### 6.4 Cross-cutting failure cases (AGENTS invariant method)
Partial writes and crashes: a tunnel feature updated partially (bore without matching terrain opening) must be impossible or detectable (R-016 X8 atomic release). Reused IDs: a tunnel ID reused after merge/split of OSM ways breaks continuity (R-002).
Stale versions: terrain and tunnel built from different source snapshots; per-source versions in cache identity (R-015 E3). Missing data: missing portal/bathymetry must stay "unknown", never 0 (B3, R-002). Cross-platform:
exact predicates in Boolean-based candidates (R-016b). Races: independent processes making hole/portal decisions (A3).

## 7. Cross-system dependencies
| Dependency | With | Content |
|---|---|---|
| WS01 representation / R-001e | DN-R | Which authority holds tunnel/wall/water volume. The heightfield-vs-volumetric-vs-feature-graph choice is open; this report adds only fixtures and interface requirements |
| WS02 identity (R-002) | DN-I | One tunnel/wall/water ID across clip/merge/split; conflict states; shared-origin independence (FABDEM/lidar DTM) |
| WS03/04 transport and structures (R-003, R-003b) | DN-T | Alignment owns profile; terrain conformance interface; structure class z_s; crossing order |
| WS15 geodesy (R-015) | DN-C | Vertical policy V-a/b/c, geoid model and interpolation (cache identity), frame for long water surfaces; owner of geoid undecided |
| WS16 determinism (R-016/b) | DN-D | Boolean-based tunnel/wall candidates need exact predicates; any hydrology solve needs declared halos |
| WS14 licensing (R-014) | DN-L | ODbL OSM water and walls separable layer (U-01); NOAA, FABDEM, EGM2008, tide models not catalogued or unclear |
| WS17 storage (R-017) | DN-S | Strata: coast/harbour, steep, tunnel-dense (N-03 incompatible lists) |
| WS18/19 adapters (F2, F4, F5) | DN-E | Engine holes, water objects, spawn gating; kept out of the canonical model |
| WS13 navigation (A11, F9) | W2-G | Canonical graph continuity through tunnels/bridges |
| WS20 validation (R-024-protocol, XR-12) | W2-A | Shared fixture library; M3, M4, M13 gates; the experiments below reuse its fixtures rather than defining new ones |
Ownership conflicts to be resolved elsewhere (from R-003 §7.3, R-001e): terrain vs road at cut/fill and abutments; tunnel bore vs terrain vs road floor; retaining wall vs terrain vs road shoulder; water vs terrain at shoreline; sub-sea
dry-exclusion vs sea body.

## 8. Recommended experiments and acceptance criteria (set BEFORE running)
All experiments are **proposals**: synthetic inputs generated by the experiment code, CPU-only, **no downloads, no installs, no GPU, peak disk and RAM each under 2 GB (ESTIMATE; the author has not measured)**. Each needs
methodology review (non-Claude reviewer preferred, R-023 §4.3) and user approval of Phase-3 runs before execution. Thresholds are PROPOSED defaults inherited from R-001c M3/M4/M7, R-003 X6 and R-001e F3/F5, and must be reconciled
under the W2-A harness (R-023 C-13..C-19) before approval. Fail-first: every experiment includes a deliberately invalid fixture or a baseline expected to fail.

| ID | Question | Method (synthetic) | Candidate set | Acceptance (PROPOSED) | Addresses |
|---|---|---|---|---|---|
| X-W1 | Can the portal rim stay identical across tile cuts, zoom/LOD requests and process boundaries? | Ridge bore with oblique portals; tile grids with cuts through the portal; two independent processes | Any candidate implementation in W2-A matrix; a deliberately per-tile-clipped baseline | Rim vertex set identical across runs for authoritative candidates; baseline expected to FAIL (otherwise the test is vacuous) | A3, F2, M7 |
| X-W2 | Closed bore, open unobstructed portal, excavation containing bore | R-001c M3 fixtures: CLOSE, OPEN, PATH, EXC, with seeded defects (solid cap, lip 0.03 m, sealed portal) | As X-W1 | All seeded defects flagged; 0 false flags on clean fixtures (inherited M3/M5 gates) | A3 |
| X-W3 | Identifiability of tunnel vs cut vs covered cut vs embankment from a synthetic DSM + tags + crossings | Synthetic DSM at 1 m, 2 m and 30 m with controlled noise; label sets with and without a passing waterway/road/ground return | Rule-based vs joint-solve inference (R-003b labels) | Output distinguishes inferred vs prior-determined; where truth is unidentifiable by R-003b §5.2, the output must not claim certainty (measured by the share of confident outputs on unidentifiable cases = 0) | A3, A6, D2 |
| X-W4 | Sub-sea tube: dry-exclusion, datum and wet-fraction behaviour | M3 WET fixture; sea level as a defined surface under each of V-a/V-b/V-c; approach trench below sea level; tide offset sweep (e.g. +/-2 m, ESTIMATE range) | Candidates from X-W1; whole-part-drop baseline expected to FAIL | Water and dry-exclusion interiors disjoint; query results correct both sides of lining; no whole-part drop caused by wet fraction | A4, B5 |
| X-W5 | Wall and cliff parameterisation: face recovery, false-wall rate, thick-wall overlap | R-001c M4 fixtures at 0, 7, 22.5, 45 deg to the lattice; smoothed-slope-only negative cases; walls of 0.25 m thickness above a road | W-a..W-d plus evidence-first inference | Critical-surface error <= 0.05 m; parapet present; no wall emitted for slope-only cases; wall footprint never overlaps the upper-road envelope | A8, B1, A9 |
| X-W6 | Terrain-side overlap rule for cut/fill footprints of adjacent elements | Two parallel roads and a crossing with overlapping footprints; deck-end abutment; varying priority rules | W-b with different priority definitions; arrival-order shuffles | Result identical across 20+ shuffles (C-17 set); terrain never enters any envelope; no step above the A2 gate at the abutment | A5, A2 |
| X-W7 | Tile and partition invariance of terrain cuts, walls and shorelines | R-015 X6 world plus a shoreline and a wall crossing the tile edge; 3 tile sizes, offsets, rebases | As X-W1 | Hash of canonical output identical, or declared partition input in the manifest (R-023 C-19) | A3, A8, B5, E4 |
| X-W8 | Water level and datum sensitivity | Synthetic coast with 3 vertical policies (V-a, V-b, V-c) and a geoid stand-in surface of 50 m amplitude generated by the experiment; bridge clearance read against the level | V-a/b/c | Report the maximum clearance and shoreline error versus the exact reference in each policy; no threshold approved until the user fixes accuracy semantics (R-023 U-06) | B4, B5, A4 |
| X-W9 | Hydro-flattening and bridge-removal circularity | Synthetic terrain with a river and a bridge; produce a "DTM" per the USGS rules reported in R-003b (deck removed, interpolated, stream flat); then derive water level and road profile from it | H-b vs H-a | Quantify error in derived water level and deck-end terrain versus the truth; H-b expected to show a level error equal to the flattening convention (a falsifiable expectation) | B5, A5, D3 |
| X-W10 | Shoreline-terrain contact and river continuity under source disagreement | Polygon water vs DEM-implied water that disagree by 0, 5, 20 m; river centreline broken by a bridge | H-a, H-c, H-d, H-e | Conflicts reported (not silently resolved); river continuity preserved through the bridge; contact gap/overlap <= 0.05 m where authoritative | B5, D1 |
| X-W11 | Adapter isolation test | Canonical fixtures from X-W1/4/10 exported through a stub adapter with F4/F5 quirks (SW hole rule, one water object, flat plane) | Stub only | Canonical outputs byte-identical before and after adapter changes; quirks live only in the adapter output | B2, F4, F5 |

Not proposed here (blocked by licences or downloads or non-CPU needs): any real-site validation (Stuttgart, Elbtunnel, Fort McHenry, Burnley, Stelvio, McGraw-Graben, NOAA sites) needs authorised sources and sizes (DL), see R-023 XR-22. Real
data coverage surveys (portal availability, bathymetry coverage) need downloads; I propose only a **desk** survey: for 10 named tunnel sites, record whether tunnel portals, wall heights and water levels appear in OSM, Overture and national sources
by reading existing metadata, with outward contact and spending excluded and approval first (HYPOTHESIS about utility).

## 9. Recommendations supported by evidence
No architecture is recommended. Process and scoping recommendations, labelled:
1. **DEDUCED**: treat "tunnel vs cut vs covered", "wall vs slope" and "bridge vs embankment" as outputs of an inference with an explicit "unidentifiable from the data" state; do not let a prior pose as an observation (R-003b §5.2).
2. **DEDUCED**: any DTM/DSM used in these workstreams carries source-classifier provenance (lidar spec, FABDEM) and is not independent of structure inventories derived from the same lidar (R-003b, R-002 independence rule).
3. **HYPOTHESIS**: define tunnels, walls and water bodies as identity-bearing objects with physical (lattice-free) openings and contact rules, independent of tiles, as the traceability prevention lines already suggest. Which representation
   carries them is left to W2-A and R-001 follow-ups.
4. **DEDUCED**: resolve the vertical policy (R-015 V-a/b/c) and geoid ownership before any water-surface experiment can have an approved threshold; X-W8 exists to quantify the sensitivity, not to choose.
5. **DEDUCED**: add water-relevant sources to the catalog before any water work: EGM2008 grid, tide models, EMODnet/national hydrographic, GSW/hydrology products. Re-read GEBCO terms and the NOAA pages. Currently water has one usable bathymetry row.
6. **Insufficient evidence** for: portal-data coverage anywhere; wall-height availability; bathymetry coverage beyond GEBCO resolution; which heightfield/volumetric/feature-graph authority performs best for tunnels, walls, or water.
7. **Process:** reuse the R-001c M3/M4/M7/M13 and R-001e F3/F5 fixtures through the W2-A library rather than writing a parallel set (R-023 §3.2).

## 10. Unresolved questions
1. Who owns the road floor inside a tunnel: the network element or the bore feature? (R-003 §7.3)
2. What is the terrain-side overlap rule for cut/fill footprints of adjacent roads, and who writes it? (R-003 Q2; A5)
3. What vertical reference and epoch define the nominal water surface and sea level? Who owns the geoid model, WS07 or WS15? (R-015 Q1, Q2)
4. What state of the tide does the canonical coastline represent, and is tide part of the world state or a dynamic layer? (not covered in any repo report; HYPOTHESIS that it is a separate layer)
5. How often do portal geometry, wall height, river level and bathymetry exist in open sources, by region? (A3 limits; B5 limits)
6. Can OSM `tunnel`/`bridge`/`cutting`/`embankment`/`retaining_wall` tags be used under the ODbL working posture (U-01) in a compiled package, and are Overture-derived water features separable?
7. Which water features need a 3D body (sub-sea tunnels, locks, canals) and which are adequately a surface (open sea, wide rivers)?
8. Can short ridge tunnels, tunnels under buildings, and tunnels under rivers be treated by the same rule as long bored tunnels? Traceability A3 BNE-open cases suggest no, but no measurement exists.
9. Are NOAA, FABDEM and tide-model licences compatible with the project's licence posture? (R-014, R-021b)
10. Does the evidence-first inference (W-e) belong in WS04/05/06/07 or in WS02/WS08? Overlap with W2-C and W2-D scopes needs the coordinator.

## 11. Primary-source references
No new sources were fetched this session. Entries below are reports and catalog files in this repo, which in turn cite external sources. Access date is the date of the original report; external URLs must be re-opened before being relied on.

| Ref | Source | As used here |
|---|---|---|
| [1] | requirements/traceability.md (issue text A3, A4, A5, A8, B1, B2, B4, B5, B6, F2, F4, F5) | Issue statements and BNE-reported facts (UNVERIFIED) |
| [2] | research/reports/R-023-wave1-synthesis.md | Conflicts, experiment register, W2-C/W2-D scopes, licence gaps |
| [3] | research/reports/R-001c-comparison.md; R-001e-hybrid-authority.md | Candidate families F1-F10, M3/M4/M7/M13, F3/F5 fixtures, ownership vocabulary |
| [4] | research/reports/R-003-transportation.md; R-003b-joint-reconstruction.md | Terrain/water interfaces §7.1, ownership conflicts §7.3, identifiability §5.2; Jong and Schonfeld 2003 (Transp. Res. B 37(2)), Kim, Jha and Schonfeld 2007 (J. Transp. Eng. 133(2), DOI 10.1061/(ASCE)0733-947X(2007)133:2(71)), Chen et al. 2022 (Remote Sens. 14(22):5746), Zhang et al. 2016 (Remote Sens. 8(6):501, DOI 10.3390/rs8060501), USGS Lidar Base Specification, OSM wiki barrier=retaining_wall: all as reported in R-003b with that report's status labels |
| [5] | research/reports/R-015-geodesy-indexing.md | Vertical policy V-a/b/c, geoid errors, halo and water items |
| [6] | research/reports/R-019b-interop-review.md | Standards capability table (CityGML 3.0, IFC 4.3, OpenDRIVE 1.9), water contract item 7 |
| [7] | research/reports/R-002-conflation.md; R-021-existing-systems.md; R-021b-academic-followup.md | FABDEM, DSM-to-DTM, 3dfier, City3D, SEARCH-ONLY academic items |
| [8] | research/reports/R-014-licensing.md; datasets/source_catalog.yaml (osm, overture_*, copernicus_glo30, mapterhorn, usgs_3dep, esa_worldcover, gebco, noaa_bathymetry, other_national_open_dem) | Source licences and coverage as recorded; catalog status and retrieval dates are in the entries |
| [9] | research/reports/R-017-storage-economics.md | Coastal/ocean strata (GEBCO size) |
Background-knowledge items with no citation (not fetched, not claimed as PUBLISHED): EMODnet, national hydrographic data, JRC Global Surface Water, HydroSHEDS/MERIT Hydro, NHD/3DHP, SWOT, FES/TPXO/VDatum, GSHHG, OSM tunnel and
portal tagging details, radar DEM behaviour over open water, short-tunnel cover practice. Each requires a primary-source read and licence check before use.
