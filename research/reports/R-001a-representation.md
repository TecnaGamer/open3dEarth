# RESEARCH REPORT: Candidate canonical world representations (track A)

- Task: R-001a   Workstream: WS01 (with WS17 storage, WS16 compile, WS15 tiling inputs)   Author model: claude-opus-5-5 (Claude family, independent track A)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Independence note: this track did not read R-001b or any other agent report. Sources are listed in section 11. Where
  track B cites the same primary sources, the two tracks do not count as independent evidence (AGENTS.md rule 4).
- Depth of source checking: most sources were checked at abstract, metadata, table-of-contents or documentation-page
  level. No full standards text was read end to end (the CityGML 3.0 HTML was too large to fetch). Claims about a
  source's detailed content are marked accordingly. Nothing was installed, downloaded or measured; there are **no
  LOCAL-MEASURED numbers in this report**.

---

## 1. Executive summary

1. No single family evaluated here meets all the requirements on its own (DEDUCED from section 5). Families sort into
   ones that can hold **authority** (who owns which surface or volume, and why) and ones that only make good **derived
   products** (render, collision or streaming forms).
2. The strongest *authority* candidates are (a) a semantic feature graph with explicit 3D space partitioning (CityGML 3.0
   style spaces and boundaries, IFC 4.3 / OpenDRIVE-style parametric alignments) and (b) a topological B-rep/cell complex.
   Both need exact or fixed-point predicates to make conflict detection deterministic (DEDUCED; HYPOTHESIS until E6 runs).
3. 2.5D heightfields (grid or TIN) cannot represent overhangs, true vertical faces or stacked surfaces (DEDUCED). They
   remain the cheapest store for the ~"one surface per xy" majority of land (ESTIMATE about 0.5-2 MB/km2 at 1 m),
   but only if they are *derived from or subordinate to* the authority, never co-authoritative (lesson of A2/A5).
4. Volumetric forms (VDB, SVO, SDF) express every listed case but cost about 15-200x a 1 m heightfield per km2 (ESTIMATE),
   carry no feature identity by themselves, and quantize the surfaces A1/A2 need at centimetre tolerance.
5. NeRF/3DGS are appearance-only; point clouds are evidence/input, not canonical geometry (DEDUCED from their published design).
6. **Insufficient evidence to choose.** The deciding unknowns are measurable: conflict-detection determinism, tile-shift
   invariance, storage per environment type and incremental rebuild locality. Nine discriminating experiments with
   pre-set acceptance criteria are proposed in section 8. This report makes no decision.

## 2. Requirements and problem IDs

Addressed: R-COH, R-3D, R-NET (interface only), R-SRC (provenance carrier only), R-GLB (tiling invariance only), R-OFF,
R-DET, R-ECO, R-INT. Issues: **A1, A2, A3, A5, A8** (failure-mode analysis required), plus A4, B1, B6 (expressiveness),
E2, E3, E4 (determinism, identity, seams) as constraints on the representation.

Requirement checklist used for every family (derived from task statement and traceability rows):

| Code | Requirement | Source |
|---|---|---|
| X1 | Terrain with cliffs, cuttings, retaining walls (true vertical/overhanging faces, no lattice teeth) | A8, B1 |
| X2 | Stacked/overlapping surfaces (multilevel decks, twin carriageways at different heights) | A1 |
| X3 | Bridges and supports, deck-to-ground transitions | A1, A2 |
| X4 | Underground infrastructure, tunnel bores, portals, excavation | A3 |
| X5 | Water bodies and dry-exclusion volumes (sub-sea tubes, approach trenches) | A4, B5 |
| X6 | Building parts and overhangs | C1 |
| O1 | Single geometry ownership per physical surface; conflicts *detected*, never silently overwritten | R-COH |
| O2 | Provenance and uncertainty per property | R-SRC |
| O3 | Stable feature identity across source updates and tiling | R-SRC, A3, E4 |
| O4 | Offline compile, deterministic, incremental rebuild | R-OFF, R-DET, E2, E3 |
| O5 | Cheap planetary storage | R-ECO, E1 |
| O6 | Tiling/seam invariance | R-GLB, E4 |
| O7 | Export to open standards | R-INT |

## 3. Existing research and implementations

Grouped by family. "Checked at" says how deep the source was read.

**Semantic feature models / standards**
- OGC CityGML 3.0 Conceptual Model (OGC 20-010), approved standard, UML model split into requirement classes incl.
  Building, Tunnel, Transportation (PUBLISHED; checked at search-result/TOC level). CityGML 3.0 introduces *spaces*
  (volumetric) and *space boundaries* (areal) that delimit and connect spaces; 17 modules (PUBLISHED, Kutzner, Chaturvedi
  & Kolbe 2020, PFG, abstract level). GML encoding is OGC 21-006 with separate Bridge and Construction schemas (PUBLISHED, search level).
- CityJSON: JSON encoding of the CityGML data model; the 2019 paper measured files about 6x smaller than whitespace-
  stripped CityGML (range about 4.4-8.1), partly from shared vertices and integer coordinates (PUBLISHED, Ledoux et al. 2019, abstract/summary level).
- IFC 4.3 is ISO 16739-1:2024 (published March 2024), with IfcAlignment reworked (horizontal, vertical, cant segments)
  and Road, Rail, Bridge, Ports and Waterways extensions; the tunnel extension (IFC-Tunnel) targets IFC 4.4 (PUBLISHED; ISO
  catalogue page plus secondary sources: OSArch wiki, AEC Magazine, TUM paper. Exact current IFC 4.4 status not verified).
- ASAM OpenDRIVE 1.9.0 (released 2026-05-19): roads modelled along a reference line; plan-view geometries (line,
  spiral, arc, parametric cubic, deprecated cubic polynomial), road elevation methods, lane offset/lane geometry,
  junctions, objects including Tunnels (13.11) and Bridges (13.12), railroads, road reference-line coordinate systems
  (PUBLISHED; ASAM page + v1.9.0 spec table of contents). Superelevation/lateral shape were not confirmed from headings
  alone. Free download after accepting ASAM terms (PUBLISHED).
- OGC CDB 1.2 (15-113r6, 2021) is a simulation "common database" standard with a defined physical store structure;
  1.2 added GeoPackage vector encoding; CDB 1.3 and 2.0 (23-034) exist (PUBLISHED, search level). Relevance: an existing
  industry precedent for a *tiled, layered* simulation world store (rasters + vectors + models). Its internal handling of
  overlaps/ownership was **not** checked.

**Validation of 3D solids**
- val3dity validates ISO 19107 primitives (MultiSurface, CompositeSurface, Solid, MultiSolid, CompositeSolid); a
  CompositeSolid's members must not overlap in their interiors and their union must be one solid, while MultiSolid members may
  intersect; errors include 501 INTERSECTION_SOLIDS and 601 BUILDINGPARTS_OVERLAP; it handles only linear/planar geometry
  (PUBLISHED, Ledoux 2018 + docs, abstract/doc level). Relevance: a working, open precedent for *automatic ownership-conflict detection*.

**Topological B-rep, CSG and robustness**
- CGAL `Nef_polyhedron_3`: 3D B-rep supporting regularized Boolean operations; its implementation uses exact arithmetic
  to avoid floating-point failures (PUBLISHED, CGAL manual + Hachenberger dissertation, doc level). Bruderlin (1990)
  instead describes robust regularized Booleans in floating point (PUBLISHED, report listing level): a real methodological split (section 6.3).
- Shewchuk (1997): adaptive-precision exact orientation/incircle predicates on IEEE-754 hardware (PUBLISHED, abstract level).
  Relevance: exact predicates make "do these two surfaces intersect?" independent of thread count and CPU (DEDUCED).

**Layered / multi-level terrain**
- Arches (Peytavie, Galin, Grosjean, Merillou, CGF 28(2) 2009): a grid of material-layer stacks with an implicit
  (convolution) surface, representing overhangs, arches and caves compactly; a later paper by the same group notes that stored
  material stacks limit precision (PUBLISHED, abstract/secondary level).
- Galin et al. 2010, "Procedural Generation of Roads": anisotropic shortest-path road placement over terrain, with
  terrain excavated along the path and generic road, bridge and tunnel models instanced (PUBLISHED, abstract level). Relevance:
  precedent for "road first, terrain conformed to it" and for parametric bridge/tunnel instancing.

**Volumetric**
- VDB/OpenVDB (Museth, ACM TOG 32(3):27, 2013): hierarchical sparse grid with a dynamic-size root, fixed-branching
  internal nodes, constant "tiles" and a background value for unrepresented space; Apache-2.0 (PUBLISHED; FAQ + citation).
- Efficient Sparse Voxel Octrees (Laine & Karras, I3D 2010): child descriptors with valid/leaf masks plus "contours"
  (bounding plane pairs) to sharpen surfaces (PUBLISHED, abstract/secondary level).
- Adaptively Sampled Distance Fields (Frisken, Perry, Rockwood, Jones, SIGGRAPH 2000): distance values in an
  adaptively refined octree (PUBLISHED, listing + secondary level).

**Implicit / neural appearance**
- 3D Gaussian Splatting (Kerbl et al., ACM TOG 42(4), 2023): scene as optimised 3D Gaussians, real-time (>= 30 fps)
  1080p novel-view synthesis (PUBLISHED, abstract level). NeRF is known from the literature but was **not re-verified in this
  task**, so no NeRF-specific claim is made beyond "volumetric radiance field for view synthesis" (unverified, treat as background).

**Point clouds**
- COPC: a valid LAZ 1.4 file with points in a clustered octree, info + hierarchy VLRs, point formats 6-8 only
  (PUBLISHED, from secondary mirrors of the copc.io spec; the normative text was not read).

**Procedural / instancing**
- CGA shape grammar, Müller et al., "Procedural modeling of buildings", ACM TOG 25(3):614-623, 2006 (PUBLISHED, metadata level).
- OGC 3D Tiles 1.1 (22-025r4, approved 2022-12-17) includes implicit (quadtree/octree) tiling (PUBLISHED, TOC level). It is a
  delivery format, not a canonical store; listed because it constrains export.

**Not found / not verified (gaps)**
- No peer-reviewed head-to-head comparison of these families for *planetary, simulation-grade* road/terrain worlds was found
  in this task's searches. Industry systems (Google photorealistic 3D tiles, Microsoft Flight Simulator, game engines) publish
  little about their internal canonical representation, so they are **not used as evidence** here.
- Storage figures for real CityJSON/3DBAG, LAZ compression ratios, mesh compression ratios and 3DGS compression were **not
  verified**; section 5.2 uses arithmetic estimates only.

## 4. Candidate approaches

Ten families, on equal footing. For each: what it is; expressiveness (X1-X6); ownership/conflict detection (O1);
provenance/uncertainty (O2); identity (O3); determinism and incremental rebuild (O4); tiling (O6); export (O7);
implementations. Storage is compared in section 5.2.

### F1. Semantic feature graph with explicit 3D spaces (CityGML 3.0 / IFC 4.3 / OpenDRIVE-like)
- What: typed features (road, deck, pier, abutment, tunnel bore, portal, wall, water body, building part) with stable IDs,
  attributes, relations ("supported-by", "passes-over", "bounded-by") and geometry per feature, as parametric (alignment +
  cross-section) or explicit B-rep. CityGML 3.0 adds volumetric *spaces* and areal *space boundaries* (PUBLISHED).
- Expressiveness: X1-X6 all expressible as features (DEDUCED). Terrain itself is awkward: a planetary terrain surface is not
  naturally a "feature", so F1 nearly always pairs with F2/F4 for bare earth (DEDUCED).
- Ownership: the model *can* encode ownership (each boundary surface belongs to one space or feature), but none of the standards
  *enforces* single ownership or non-overlap between features of different themes (HYPOTHESIS; not verified against full
  standard text). Conflict detection must be an added validator (val3dity-style CompositeSolid rules show it is feasible for
  planar solids; PUBLISHED).
- Provenance: attributes can carry metadata. Per-property provenance needs a schema extension (CityGML ADE / IFC property
  sets / OpenDRIVE userData); none of these was verified to define a lineage model meeting R-SRC (insufficient evidence).
- Identity: feature IDs are native. *Stability across source updates* is a conflation problem (WS02), not given by the format (DEDUCED).
- Determinism: data model is order-free; the risks sit in the solvers that produce geometry (DEDUCED).
- Incremental: edits are feature-local, but derived geometry (terrain conformance, clipping) has a dependency footprint that
  must be tracked explicitly (DEDUCED).
- Tiling: features span tiles (a 2 km bridge); identity and solve can be tile-independent if features are solved in their own
  domain and only *derived* products are tiled (DEDUCED; matches A3 prevention row).
- Export: directly maps to CityGML/CityJSON, IFC 4.3, OpenDRIVE (each lossy relative to the others; see 6.3).
- Implementations: CityGML/CityJSON tooling, IFC toolkits, OpenDRIVE tools exist (PUBLISHED as standards; specific tool
  maturity not assessed).

### F2. 2.5D heightfield (grid or TIN) with explicit exceptions
- What: one elevation per (x,y) for bare earth (regular grid or TIN with constrained breaklines), plus an exception list:
  cut-outs/holes, breaklines, and separate objects (decks, tubes, walls) that sit above/below/through it.
- Expressiveness: X1 partly (a TIN with breaklines can hold sharp crests and near-vertical faces; a grid cannot; true vertical
  and overhanging faces are impossible in any single-valued z(x,y), DEDUCED). X2-X6 only via exceptions, i.e. through another
  family (F1/F4). This is BNE's current architecture, whose failures A1/A2/A5/A8 are documented (source hard list).
- Ownership: the heightfield and exception objects are separate geometries meeting at a seam; ownership of the seam is a rule,
  not a property of the data (DEDUCED). A2 is exactly a seam-ownership failure.
- Provenance: per-sample provenance is expensive; region masks or per-tile lineage are the practical encoding (ESTIMATE).
- Determinism: grids are trivially deterministic to store; resampling and blending (BNE grade_points) were the E2 hazard (source).
- Tiling: grids tile naturally; exceptions crossing tiles need shared identity (A3 root cause in the source list).
- Export: GeoTIFF/COG, quantized-mesh-like terrain tiles, LandXML TIN (format-level claims not verified here).
- Strength: cheapest coverage for the majority of land; mature tooling (DEDUCED, common practice).

### F3. Multi-layer / multi-level surfaces (layered DEM, material stacks, layered depth)
- What: each (x,y) cell holds an ordered list of intervals or surfaces (e.g. ground, deck underside, deck top, tunnel
  ceiling, tunnel floor), as in Arches' material stacks (PUBLISHED) or layered depth images.
- Expressiveness: X2, X4, X5 representable as intervals; X1 overhangs representable only to cell resolution; vertical faces
  still alias at cell edges (lattice teeth, A8) unless the implicit surface reconstruction smooths them, and the Arches follow-up
  notes precision limits (PUBLISHED). X3 decks become thin intervals per cell: support topology (pier under deck) is not
  native (DEDUCED). X6 possible but coarse.
- Ownership: an interval can carry an owner ID, so conflict = overlapping intervals with different owners, which is cheap
  to check per column (DEDUCED). But identity is per cell, so a feature is fragmented across cells (DEDUCED).
- Provenance: per-interval tags possible, at storage cost.
- Determinism/tiling: column-local, so tile-invariant if reconstruction is column-local (DEDUCED); any smoothing across columns
  reintroduces boundary dependence.
- Export: no standard format for layered terrain was found (insufficient evidence); export goes through mesh extraction.
- Implementations: research prototypes (Arches); production use not verified.

### F4. Topological B-rep / cell complex (half-edge, Nef polyhedra, CSG trees)
- What: explicit vertices, edges, faces, shells, solids with adjacency; Booleans for excavation (terrain minus tunnel bore),
  CSG histories for construction (cutting = terrain minus prism).
- Expressiveness: X1-X6 all exact (DEDUCED). Vertical faces, overhangs, bores, portals are just faces.
- Ownership: strongest native form: a *cell complex* (non-manifold partition of space) can assign every face to exactly one
  owner, and two owners sharing a face is visible as topology, not as coincident floating geometry (DEDUCED). Conflict detection
  is intersection testing; robust only with exact/adaptive predicates (CGAL Nef uses exact arithmetic, PUBLISHED).
- Provenance: per-face/per-feature attributes; fine-grained per-property lineage needs a side table (DEDUCED).
- Determinism: Boolean results depend on numeric robustness; exact arithmetic gives order-independent *results* if the
  algorithm's output is canonicalised (HYPOTHESIS; to test in E6). Exact arithmetic is reported as slower (not quantified here; insufficient evidence).
- Incremental: local Boolean edits are possible but global Booleans over large terrains are expensive (SPECULATION; not measured).
- Tiling: a global B-rep must be cut for delivery; cutting is a Boolean against tile prisms and is deterministic if
  predicates are exact (DEDUCED). Topology across tile seams must be re-stitched for consumers.
- Export: OBJ/glTF/3D Tiles meshes (topology lost), CityGML/IFC solids (topology partly kept).
- Implementations: CGAL (GPL/commercial dual licence for many packages; licence of each package not checked here), OpenMesh, others.

### F5. Volumetric (dense voxels, SVO, VDB, signed distance fields)
- What: occupancy or signed distance sampled on a (sparse) 3D grid; VDB stores active voxels in a shallow fixed-branching tree
  with constant tiles and a background value (PUBLISHED); SVOs with contours sharpen surfaces (PUBLISHED); ADFs refine adaptively (PUBLISHED).
- Expressiveness: X1-X6 all representable topologically (caves, bores, overhangs) (DEDUCED). Geometric accuracy is bounded by
  voxel size; sharp edges/thin decks (a 0.3 m deck at 0.5 m voxels) alias unless an SDF narrow band or contours are used (DEDUCED).
- Ownership: a per-voxel owner channel makes conflicts trivially detectable (two owners claiming one voxel), but ownership of a
  *surface* (the thing A2 needs at mm-cm tolerance) is only resolved to voxel size (DEDUCED).
- Provenance: per-voxel provenance is very expensive; per-region/per-feature only (ESTIMATE).
- Identity: none native; requires an ID channel or link back to F1 features (DEDUCED).
- Determinism: grid writes are order-independent if the merge rule is commutative (e.g. min of SDF, max-priority owner) (DEDUCED).
  CSG on SDFs is cheap (min/max) which helps excavation (DEDUCED).
- Tiling: VDB/SVO tiles are natural and boundary-invariant if the global grid is fixed (DEDUCED); a global fixed grid on an
  ellipsoid is itself a WS15 problem.
- Export: mesh extraction (marching cubes / dual contouring), then glTF/3D Tiles; no GIS standard stores VDB (insufficient evidence).
- Implementations: OpenVDB (Apache-2.0), NanoVDB (PUBLISHED via NVIDIA page listing; not read).

### F6. Implicit / neural appearance (NeRF, 3D Gaussian splatting)
- What: optimised radiance fields or Gaussian sets from imagery for view synthesis (PUBLISHED for 3DGS).
- Expressiveness: appearance of everything; geometry is not explicit, not watertight and not semantically separated (DEDUCED from
  method design). No ownership, no identity, no per-property provenance.
- Determinism: training is stochastic optimisation on GPUs; bit-reproducibility not claimed (DEDUCED; not verified).
- Role: candidate *appearance layer* bound to canonical features, never geometry authority (task statement; consistent with
  DEDUCED reasoning). Licensing of the source imagery is a WS14 gate.

### F7. Point-cloud based
- What: classified points (LiDAR/photogrammetry) as the stored world, streamed via octrees (COPC, PUBLISHED).
- Expressiveness: captures X1, X3, X6 shape where observed; no surfaces, no topology, no occluded parts (tunnel interiors,
  deck undersides often missing), no water volumes (DEDUCED).
- Ownership: none; classification codes are a weak semantic label, not ownership (DEDUCED).
- Role: *evidence* for fusion (WS02/WS08), with provenance natively per dataset; not a canonical geometry candidate.
- Storage: large (section 5.2). Coverage is regional (B1 row).

### F8. Parametric / procedural with compact instancing
- What: geometry stored as generators plus parameters: road alignments (OpenDRIVE, IfcAlignment), cross-section templates,
  bridge/tunnel templates (Galin et al. 2010), building grammars (CGA), instanced assets (trees, lamps, piers).
- Expressiveness: very good for engineered features (X2-X6) and their continuity (curvature, grade); poor for natural
  terrain and irregular cliffs (X1) (DEDUCED).
- Ownership: a generator owns what it emits, so ownership is clear *within* a feature; conflicts between generators only
  appear after evaluation (DEDUCED).
- Provenance: parameters can each carry provenance (measured width vs inferred width), which matches R-SRC well (DEDUCED).
- Determinism: evaluation must be specified exactly (fixed tessellation rules, no platform libm in authority), otherwise
  E2-type drift recurs (DEDUCED; E2 evidence in source list).
- Storage: very compact (section 5.2).
- Export: OpenDRIVE and IFC 4.3 alignment natively; meshes after evaluation.

### F9. Constraint network over features (solver-based)
- What: canonical store = features + constraints (clearance >= h, grade <= g, C1 continuity at deck ends, deck rests on
  pier, portal opens to cutting, wall top meets terrain); geometry = solution of the network.
- Expressiveness: not a geometry representation by itself; it *produces* parameters for F8/F1/F4 (DEDUCED). Strongest match to
  A1/A2/A5 preventions in the traceability matrix ("vertical alignment solved as constraints").
- Ownership: constraints make conflicts explicit (an infeasible constraint set *is* the conflict report) (DEDUCED).
- Provenance: each constraint can carry its source (tag, standard minimum, inferred), and solver output can report which
  constraints were binding (DEDUCED).
- Determinism: largest risk. Non-linear solvers depend on start points, iteration order and floating point; reproducibility
  needs fixed ordering, fixed iteration counts or exact/rational arithmetic (DEDUCED; matches BNE E2 hazards). Global solves also
  couple distant features (a long viaduct), which harms incremental rebuild unless the network is partitioned into
  independent components (HYPOTHESIS).
- Implementations: geometric constraint solving is mature in CAD (not re-verified here; no citation used); application to
  planetary road networks: insufficient evidence.

### F10. Hybrids (illustrative, not proposals for adoption)
- H-a: **F1 + F8 + F9 authority, F2/F4 derived.** Features and constraints are canonical; bare earth is a 2.5D source
  surface that is *conformed* by the feature solve; volumes (bores, water, exclusion) are explicit solids in F1/F4; terrain
  tiles, meshes and collision are compiled products.
- H-b: **F4 cell complex as authority**, with F1 semantics attached to cells and F2 used only as compression for cells whose
  top surface is single-valued.
- H-c: **F2 + sparse F5 exceptions**: heightfield everywhere, VDB/SDF patches only where z(x,y) fails (portals, cliffs,
  interchanges), F1 for identity. Cheaper than full F5 but reintroduces a seam between two geometry kinds (DEDUCED).
- H-d: **F3 layered columns + F1 identity table** (owner IDs per interval).
- In all hybrids, F6 is an appearance binding and F7 is fusion evidence.

## 5. Comparative evaluation

### 5.1 Capability matrix (DEDUCED unless marked)

Legend: Y = native and exact; P = partial / to resolution / via another family; N = not representable; ? = insufficient evidence.

| Family | X1 cliffs/walls | X2 stacked | X3 bridges+supports | X4 tunnels/portals | X5 water + dry volumes | X6 building overhangs | O1 ownership + conflict detection | O2 provenance per property | O3 stable identity | O4 determinism risk | O6 tile invariance | O7 export |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 feature graph | P (terrain needs F2/F4) | Y | Y | Y | Y | Y | P (encodable, not enforced) | P (needs extension) | Y (IDs) / conflation open | low (data) | Y if solved in feature domain | Y (CityGML/IFC/OpenDRIVE) |
| F2 heightfield (+exceptions) | P (TIN breaklines) / N (grid, vertical, overhang) | N alone | N alone | N alone | N alone | N | N (seam rule) | P (masks) | N for terrain | low | Y (grid) / exceptions P | Y |
| F3 layered columns | P (cell-res) | Y (to cell) | P (no support topology) | Y (to cell) | Y (to cell) | P | P (per interval, fragmented ID) | P | P | low | Y if column-local | ? |
| F4 B-rep / cell complex | Y | Y | Y | Y | Y | Y | Y (with exact predicates) | P (side table) | P (faces renumber on edit unless managed) | medium (Booleans) | P (re-cutting) | P (meshes, solids) |
| F5 volumetric | P (voxel-res) | P (thin decks alias) | P | Y (topology) / P (accuracy) | Y | P | P (voxel-res) | N (per region only) | N native | low (commutative merge) | Y with fixed global grid | P (via meshing) |
| F6 neural appearance | N (geometry) | N | N | N | N | N | N | N | N | high | ? | N (as geometry) |
| F7 point cloud | P (observed only) | P | P | N (occluded) | N | P | N | Y per dataset | N | low | Y | Y (LAS/COPC) |
| F8 parametric | N (natural) / Y (engineered) | Y | Y | Y | P | Y (grammar) | P (within feature) | Y (per parameter) | Y | medium (evaluation) | Y | Y (OpenDRIVE/IFC) |
| F9 constraints | n/a (produces params) | Y via F8 | Y via F8 | Y via F8 | P | P | Y (infeasibility = conflict) | Y (per constraint) | Y | **high** (solver) | P (global coupling) | N directly |

### 5.2 Storage per km2 (all ESTIMATE; arithmetic shown; no measurements)

Assumptions S1-S8 are listed in section 6.4. All values are *order-of-magnitude*.

| Form | Derivation | Rural (flat/hilly) | Dense urban |
|---|---|---|---|
| Grid heightfield, 1 m, 16-bit | 10^6 samples x 2 B = 2 MB raw; assume 2-4x lossless compression (S2, unverified) | 0.5-1 MB | 0.5-1 MB |
| Grid heightfield, 30 m float32 | (1000/30)^2 = 1111 x 4 B | 4.4 KB | 4.4 KB |
| TIN with breaklines | 10^4-10^5 vertices (S3) x ~12-20 B quantized vertex+connectivity | 0.1-0.5 MB | 1-2 MB |
| Layered columns (F3), 1 m | 2 MB x mean layer count k; k ~1.01 rural, ~1.1-1.5 urban (S4) + owner ID 2 B per interval | ~2-4 MB raw | ~4-8 MB raw |
| B-rep, in-memory half-edge | ~130 B/vertex (12 B position + ~6 half-edges x 16 B + faces) (S5) x 10^5-10^6 vertices | ~13 MB | ~130 MB |
| B-rep, on disk, quantized indexed mesh | ~10-20 B/vertex (S5) | 1-2 MB | 10-20 MB |
| VDB narrow-band SDF, 1 m voxels | surface area ~1.0-1.5x10^6 m2 (S6); 6-voxel band; 4 B float: 1.2x10^6 x 6 x 4 B; plus tree overhead | ~29 MB | ~40-60 MB (walls add area) |
| VDB narrow-band SDF, 0.25 m voxels | 16x more surface voxels: 1.9x10^7 x 6 x 4 B | ~460 MB | ~0.7-1 GB |
| Point cloud | 10 pts/m2 x 10^6 x 30 B (LAS point format 6 raw size, S7) = 300 MB; assume 5-10x LAZ compression (unverified) | 30-60 MB | 30-60 MB (more at higher density) |
| 3DGS (appearance) | 59 floats/Gaussian (3 pos, 3 scale, 4 rot, 1 opacity, 48 SH deg-3) = 236 B (DEDUCED from the paper's parameterization, not verified in full text); 10^6-10^7 Gaussians/km2 (SPECULATION) | 0.24-2.4 GB raw | same or more |
| Parametric roads (F8) | 10-20 km road/km2 urban, 1-2 rural; segment every 50-100 m; ~40-100 B/segment + cross-section refs | < 10 KB | < 100 KB |
| Explicit LOD2 buildings vs procedural | urban 1000-3000 buildings x ~2 KB explicit vs ~300 B footprint+params (S8) | small | 2-6 MB explicit / 0.3-1 MB procedural |
| Provenance overhead | 16-32 B per property record, dictionary-encoded by lineage set; 10-50% of vector size; per-sample raster provenance would ~double raster size unless region-masked | ESTIMATE only | ESTIMATE only |

Planetary scaling (ESTIMATE): land area ~1.49x10^8 km2 (commonly cited figure; not re-verified here).
- 1 m heightfield at 0.75 MB/km2: ~110 TB. 30 m everywhere (incl. oceans ~5.1x10^8 km2 total): ~2.2 TB raw.
- 1 m narrow-band VDB over all land at ~29 MB/km2: ~4.3 PB; 0.25 m: ~70 PB.
- Parametric roads/features: tens of GB to low TB scale (SPECULATION; depends on global road length, not checked).
- Reading (DEDUCED): full volumetric storage at sub-metre resolution is far outside any plausible budget for planetary storage; it is
  only plausible as sparse exceptions (H-c) or as a client/compile-time derived cache. Heightfield + parametric features dominate the
  cheap end; B-rep on disk is within 2-10x of heightfield. These ratios, not the absolute numbers, are what E5 must check.

### 5.3 Other criteria (DEDUCED unless marked)

- **Complexity**: F2 lowest; F1+F8 medium (schema + evaluator); F4 high (robust Booleans, topology maintenance); F9 high (solver
  design, reproducibility); F5 medium (mature libraries) but meshing back to exact surfaces is hard.
- **Planetary scalability**: F2, F8, F1 scale linearly with features/area; F4 global B-rep must be partitioned into domains
  (WS15); F5 scales with surface area x resolution^-2 (section 5.2).
- **Licensing of tools**: OpenVDB Apache-2.0 (PUBLISHED). CGAL package licences mixed (not checked; flag). Standards: CityGML/3D Tiles
  OGC documents public; OpenDRIVE free with ASAM terms; ISO 16739 is a paid ISO document while buildingSMART publishes IFC docs (the latter not verified here). Non-advice: licence readings must be confirmed by WS14.

## 6. Failure modes and limitations

### 6.1 Failure-mode analysis against A1, A2, A3, A5, A8 (DEDUCED unless marked)

For each family: the most likely way it reproduces the documented BNE failure.

**A1 Stacked interchanges (levels collapse, overpass on road below)**
- F1: decks exist as separate features, but heights still come from a solver/data; if vertical alignment is read from a DSM that
  contains interchange pads (source list), F1 faithfully stores wrong heights. Failure moves from representation to inputs (WS02/WS03).
- F2: cannot hold two surfaces at one xy; this is the documented root cause (traceability A1 row).
- F3: holds levels per cell; failure if interval merging (thin gap between decks below cell resolution or below a merge
  epsilon) collapses two levels into one.
- F4: holds levels exactly; failure if Boolean union of nearby decks with near-coincident faces is non-robust (floating point) and fuses them.
- F5: two decks closer than ~2 voxels merge in SDF/occupancy; clearance measured only to voxel size.
- F8: parametric decks fine; failure at junction/ramp merges where two generators must agree on a shared edge.
- F9: infeasible constraint sets (tag says layer=1 over layer=0 but available length forces > max grade) need an explicit
  resolution policy; a solver that silently relaxes constraints reproduces "ratcheting" (BNE deck lift up to 33 m, source).

**A2 Deck ends (steps, lips, pads)**
- F2+exceptions: the seam between heightfield and deck object is co-owned; blending lets a neighbour outvote the owner (source root cause). Highest risk.
- F3: transition is a change of interval count between adjacent columns; a step appears when the deck interval and the ground
  interval meet at a column edge rather than at the true abutment line (lattice dependence).
- F4: a shared edge in a cell complex makes C0 continuity a topological fact; C1 (slope) continuity is still a geometric condition to validate.
- F5: transition resolved to voxel size; mm-level steps invisible to the representation but still present in extracted meshes.
- F8/F9: deck profile and approach profile are both parametric; continuity becomes a constraint (C0/C1 at abutment station). Failure if
  terrain grading is a separate pass that doesn't take the road surface as master.
- F1: fails if ownership of the abutment surface is not defined (two features both emit it).

**A3 Tunnels (blocked portals, open trenches, per-cell clipping)**
- Common root cause in source list: per-cell clipping with the same fid across separate processes. **Any** family fails if solving is
  done per delivery tile. Representation helps only when the bore is one feature solved in a tile-independent domain.
- F2: portals need holes in a single-valued surface; hole shapes snap to the lattice (B2/F5 engine rule is an adapter instance of
  this, DEDUCED).
- F3: bore is an air interval inside rock; portal is where the interval reaches the surface; failure if lidar (open trench) and
  OSM (tunnel) disagree and the column takes one without provenance.
- F4: terrain minus bore solid is exact; failure from robustness in the Boolean, or from a missing/too-short bore solid (data, A3 "Hospental" ridge tunnels).
- F5: SDF subtraction is cheap and robust; failure in thin rock cover (< 2 voxels) producing spurious openings in the cover.
- F8: tunnel template instancing (Galin et al. 2010 style) gives closed bores; portal-to-terrain blending is the hard part, same as A2.
- F9: cover/burial tests become constraints; failure if cover constraint is infeasible and silently relaxed.

**A5 Grading beside/under other roads (spikes under grade separations, junction warping)**
- F2: terrain heights are blended from several roads per lattice point; documented failure (source).
- F3: underpass ground and overpass deck are distinct intervals, so a spike can occur only if terrain is regraded per column with
  input from the wrong interval.
- F4/F1: terrain conformance as Boolean or constrained surface fitting; failure if conformance runs per road segment rather than per network.
- F5: clearance-envelope subtraction (SDF min/max) is natural; failure at voxel resolution.
- F9: network-level solve is the prevention named in traceability; failure is global coupling (one edit moves distant grades) and
  non-determinism.
- All families: DSM contamination (GLO-30 pads, forest edges) is an input problem; representation can only carry provenance
  saying "this height came from a DSM, uncorrected".

**A8 Retaining walls and cuttings (thick walls covering road, lattice teeth)**
- F2 grid: a vertical step on a regular lattice produces teeth (source: up to 2.83 m); unavoidable by construction.
- F2 TIN with breaklines: near-vertical faces possible; overhang impossible; very steep thin triangles may degrade numerics.
- F3: teeth at column resolution unless reconstruction is sub-cell (Arches precision limit, PUBLISHED).
- F4: exact vertical faces; failure if the wall solid and terrain surface do not share an edge (gap/overlap); detectable.
- F5: walls alias at voxel size; contours (SVO) or SDF reduce it but thin concrete walls (0.2-0.3 m) need ~0.1 m voxels (ESTIMATE),
  at very high cost (section 5.2).
- F8: wall as parametric feature along alignment (height, batter, material) is compact and exact; failure where the wall's base must
  meet irregular terrain (needs F4-style junction).

**Additional: A4, B1, B6**
- A4: requires water volume and dry-exclusion volume as solids. Natively Y in F1/F4/F5, interval form in F3, impossible in F2 alone.
- B1: cliff fidelity is bounded by source data; representations differ only in whether they *lose* sharpness the source has (F2 grid, F3, F5 lose at their resolution).
- B6: placement must query final authoritative surfaces + exclusion volumes; families with a single queryable authority (F4, F5, H-a with
  a compiled query surface) make the check a point-in-solid/point-to-surface query; F2+exceptions require querying two geometries and a seam rule.

### 6.2 Cross-family failure modes (DEDUCED)
- **Authority vs derived confusion.** BNE's failures largely come from two geometries (terrain grid, road meshes) both acting as authority.
  Any hybrid that lets a derived form feed back into authority repeats this.
- **Floating-point Booleans and solvers** make conflict detection order-dependent (E2). Exact predicates (Shewchuk) solve predicate
  consistency but not constructed coordinates; constructions need a rounding/snapping policy (snap rounding) that is itself a contract.
- **Identity under re-tessellation.** Faces/voxels renumber on edit; feature identity must live above geometry (F1 layer), or E3 cache keys break.
- **Tile-dependent solving.** Representation-independent; the decisive mitigation is solve domains separate from delivery tiles (R-GLB).

### 6.3 Disagreements and tensions in the literature (with evidence level)
- **Exact vs floating-point robust Booleans.** CGAL Nef uses exact arithmetic to avoid floating-point failures; Bruderlin (1990)
  proposes robust regularized Booleans in floating point (PUBLISHED, both at abstract/listing level). Cost/robustness trade-off not quantified here.
- **Compactness vs precision in layered terrain.** Arches claims compactness; later work by the same group notes stored stacks limit
  precision (PUBLISHED, secondary level).
- **CityJSON size gain**: ~6x in the 2019 paper vs ~7x in a 2024 paper by overlapping authors (PUBLISHED). Small, but shows numbers depend on test datasets.
- **CityGML vs IFC vs OpenDRIVE semantics.** Each standard covers part of the problem (city/GIS solids, BIM/alignment, driving
  network). Their tunnel/bridge models differ (IFC tunnel still in progress for 4.4, PUBLISHED). Whether one can serve as canonical or
  all three must be export targets is not settled by any source found (insufficient evidence).
- **Neural representations as geometry.** 3DGS papers optimise appearance; whether derived surfaces meet simulation-grade accuracy is
  an active research question; no specific paper was verified in this task (insufficient evidence; flagged, not cited).

### 6.4 Assumptions
- S1: Requirements are those in REQUIREMENTS.md/traceability; tolerances are not yet set (traceability says TBD).
- S2: Lossless DEM compression 2-4x (unverified; depends on terrain and predictor).
- S3: Adaptive TIN densities of 10^4 (rural) to 10^5-10^6 (urban with structures) vertices/km2 (SPECULATION).
- S4: Mean layer count per 1 m column ~1.01 rural, 1.1-1.5 urban (SPECULATION; depends on bridges, buildings, tunnels counted as layers).
- S5: Half-edge memory ~130 B/vertex; quantized disk mesh ~10-20 B/vertex (DEDUCED from typical layouts; not measured).
- S6: Effective surface area per km2 1.0-1.5x10^6 m2 including relief and building walls (SPECULATION).
- S7: LAS point data record format 6 base size 30 B (stated from memory of the LAS 1.4 spec; not re-verified in this task); LAZ ratio 5-10x unverified.
- S8: Building counts 1000-3000 per urban km2; ~2 KB per explicit LOD2 building, ~300 B procedural (SPECULATION).
- S9: A planetary product will be split into solve domains independent of delivery tiles (R-GLB); without this, every family fails A3/E4.
- S10: "Authority" and "delivery" forms can differ; consumers get compiled products (R-OFF, R-ENG).

## 7. Cross-system dependencies

- **WS02 fusion/conflation**: stable identity across source updates (O3) and DSM-to-DTM correction (A5/D3) are fusion problems; the
  representation only carries the result and its provenance.
- **WS03/WS04 roads and bridges**: F8/F9 alignments and cross-sections are WS03's design space; the representation must define
  who owns the road surface vs terrain at abutments (A2). Ownership rule is a joint WS01/WS03/WS06 decision.
- **WS05 tunnels, WS07 water**: need solids (bore, excavation, water body, dry exclusion) as first-class; rules out F2 alone as authority.
- **WS06 terrain**: decides breaklines/TIN vs grid vs layered for bare earth; must be subordinate to feature ownership.
- **WS15 geodesy/indexing**: solve domains, global fixed grids for F5, CRS for exact arithmetic (fixed-point coordinates need a local frame per domain).
- **WS16 compile/determinism**: exact predicates, snapping policy, canonical ordering, content addressing of features and derived products.
- **WS17 storage**: section 5.2 figures are inputs to be replaced by measurements (E5).
- **WS19 interop**: CityGML 3.0/CityJSON, IFC 4.3, OpenDRIVE 1.9, 3D Tiles 1.1, glTF are export targets; none assumed sufficient.
- **WS20 validation**: val3dity-style rules (non-overlap of composite solids) as the conflict detector; synthetic fixtures.
- **Ownership conflicts between workstreams**: terrain (WS06) vs road (WS03) vs water (WS07) vs buildings (WS10) all want to emit
  surfaces at their shared boundaries; the representation must make one owner explicit per boundary face/volume or detect the clash.

## 8. Recommended experiments and acceptance criteria (set BEFORE running; not authorized in Phase 0)

Thresholds below are **proposals** for the coordinator/user to confirm or change before any run; once set they must not be moved after
seeing results. Candidate sets per experiment: F1+F8 (feature/parametric), F2 grid, F2 TIN+breaklines, F3, F4, F5 (VDB), and at least
hybrids H-a and H-c. F6/F7 excluded as authority candidates (section 4), included only where noted.

| # | Experiment | Fixture | Measured | Acceptance (proposed, fixed in advance) | Discriminates |
|---|---|---|---|---|---|
| E1 | Stacked interchange | Synthetic 3-level interchange: twin carriageways at different heights, ramp merge, deck-over-deck at 5.0 m clearance; plus invalid fixtures (deck pierced by terrain by 0.05 m; two decks coincident; clearance 4.0 m where 4.5 m required) | clearance error; owned-surface intersections; invalid-fixture detection | clearance reproduced within 0.01 m; 0 intersections on valid fixture; 100% of invalid fixtures flagged; 0 false flags on valid fixture | F2 vs F3 vs F4 vs F5 vs H-a on A1 |
| E2 | Deck-end transition | Synthetic abutment with deck at 4% grade meeting ground; I-405-like 0.3 m step as invalid fixture | position gap, slope jump at abutment line | gap <= 0.005 m, slope jump <= 0.5% on valid fixture; 0.3 m step detected | seam ownership (A2) |
| E3 | Tunnel + sub-sea tube | Synthetic ridge tunnel (short, Hospental-type, 8 m cover) and sub-sea tube with approach trench below sea level | bore closure, portal clearance, water∩dry-exclusion volume, cover | bore watertight (0 boundary edges); portal opening area >= design section; water∩dry = empty set; cover reported with provenance | A3, A4; F3/F4/F5 vs F2 |
| E4 | Sharp wall/cliff | 10 m vertical wall + 2 m overhang + 0.25 m thin parapet | max deviation from ground truth; storage | deviation <= 0.05 m at vertical face; overhang present; parapet not lost; storage reported | A8/B1; grid vs TIN vs F3 vs F4 vs F5 resolution |
| E5 | Storage density | 8 environment types (flat rural, mountain/Stelvio-like, forest, suburban, dense urban, interchange, coast/harbour, polar) | bytes/km2 (raw and compressed), per family meeting E1-E4 | report all; flag any family >10x the cheapest family passing E1-E4 at equal fidelity (flag, not reject; decision is the coordinator's) | O5 |
| E6 | Determinism | E1+E3 fixtures, conflict detection + derived meshes; thread counts 1/2/8/32; x86-64 and ARM64 (if available); input order shuffled 10 times | output hashes | authoritative outputs bit-identical across all runs; if not, declared tolerance must be stated *before* run | F4 Booleans, F9 solver, F5 merge |
| E7 | Tile-shift / rebase invariance | E1+E3 fixtures cut with 10 grid offsets incl. half-cell and a feature exactly on a seam; 3 origin rebases | canonical geometry hash; derived product diff | canonical hash identical for all offsets; derived products differ only inside the declared seam tolerance | O6, E4 |
| E8 | Incremental edit locality | Change one deck height by 0.5 m; add one wall | number of features/tiles whose content hash changes | only dependency-footprint items change; 0 unrelated hash changes; footprint size reported | O4, E3; F9 global coupling |
| E9 | Placement + provenance round trip | 10^5 random object placements (B6); export/import to CityJSON, IFC 4.3, OpenDRIVE, 3D Tiles | penetration/float distance; properties surviving with provenance | 0 placements penetrating or floating > 0.05 m; fraction of properties preserved reported per format (no pass threshold; informs WS19) | B6, O2, O7 |

Order suggestion (dependency, not priority): E1/E2/E4 first (cheap synthetic, kill obvious misfits), then E6/E7 on survivors, then E5/E8,
then E9. Real-site validation (Almondsbury, Four Level, Stuttgart, Elbtunnel, Stelvio, Fort McHenry) only after synthetic gates.

## 9. Recommendations supported by evidence

No decision is made. What the evidence supports:
1. (DEDUCED) Treat "authority representation" and "delivery representations" as separate choices; evaluate them separately.
2. (DEDUCED) F2 heightfields alone, F6 and F7 should **not** be authority candidates for R-3D/R-COH; they remain candidate derived products
   (F2) or appearance/evidence layers (F6, F7).
3. (DEDUCED + PUBLISHED precedent) Ownership/conflict detection is feasible as validation over solids (val3dity CompositeSolid rules);
   whichever family wins, a non-overlap validator with exact predicates should be in the experiment harness.
4. (ESTIMATE) Full-planet sub-metre volumetric storage is implausible on cost; F5 should be evaluated only as sparse exceptions or derived caches.
5. **Insufficient evidence** to rank F1+F8(+F9), F3, F4 and hybrids H-a/H-b/H-c. Run E1-E8 first.

## 10. Unresolved questions

1. Tolerances: what step, slope-jump, clearance and deviation thresholds are acceptable (traceability says TBD)? Section 8 values are proposals.
2. Is F9 constraint solving reproducible enough for R-DET, or must it be restricted (fixed iteration, partitioned components, exact arithmetic)?
3. Can exact/fixed-point geometry work at planetary scale without a per-domain local frame (WS15)?
4. Does any CityGML 3.0 / IFC 4.3 mechanism already express per-property lineage adequately, or is a project-specific extension required? (full standards text not read)
5. How does OGC CDB handle overlapping/stacked features and ownership? (not checked; an industry precedent worth reading)
6. What fraction of land per environment type actually needs more than one surface per xy (layer count statistics)? This drives F3/H-c cost.
7. What is the cost of exact-arithmetic Booleans at city scale (no measurement found)?
8. How do production planetary systems (flight simulators, map platforms) represent stacked roads internally? Not publicly documented in sources found.

## 11. Primary-source references (accessed 2026-12-03)

Licence column: licence of the *source document*, where known; "not checked" otherwise. Legal readings are not advice.

| # | Source | URL / DOI | Checked at | Source licence |
|---|---|---|---|---|
| 1 | OGC City Geography Markup Language (CityGML) 3.0 Conceptual Model, OGC 20-010 | https://docs.ogc.org/is/20-010/20-010.html | search results / TOC (HTML too large to fetch) | OGC document licence (not checked) |
| 2 | Kutzner, Chaturvedi, Kolbe (2020) CityGML 3.0: New Functions Open Up New Applications, PFG | https://doi.org/10.1007/s41064-020-00095-z | abstract/summary | open access per publisher (not checked) |
| 3 | OGC CityGML 3.0 GML Encoding, OGC 21-006r2 | https://docs.ogc.org/is/21-006r2/21-006r2.html | search summary | not checked |
| 4 | Ledoux et al. (2019) CityJSON: a compact and easy-to-use encoding of the CityGML data model, OGDSS 4:4 | https://arxiv.org/abs/1902.09155 | abstract/summary | arXiv (not checked) |
| 5 | ISO 16739-1:2024 (IFC 4.3) catalogue page | https://www.iso.org/standard/84123.html | catalogue metadata | ISO paid document |
| 6 | OSArch wiki: IFC alignment | https://wiki.osarch.org/ifc-industry-foundation-classes-ifc-alignment/ | secondary summary | wiki (not checked) |
| 7 | AEC Magazine: IFC for infrastructure | https://aecmag.com/collaboration/ifc-for-infrastructure/ | secondary summary | not checked |
| 8 | TUM paper on IFC-Tunnel (mediaTUM) | https://mediatum.ub.tum.de/doc/1701568/document.pdf | search summary | not checked |
| 9 | ASAM OpenDRIVE standard page (v1.9.0, 2026-05-19) | https://www.asam.net/standards/detail/opendrive/ | page read | ASAM terms (free download) |
| 10 | ASAM OpenDRIVE 1.9.0 specification (TOC) | https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.9.0/specification/index.html | TOC read | ASAM terms |
| 11 | OGC CDB 1.2 Volume 1 Core, 15-113r6 | https://docs.ogc.org/is/15-113r6/15-113r6.html | search summary | not checked |
| 12 | OGC CDB standard page (1.3, 2.0) | https://www.ogc.org/standards/cdb | search summary | not checked |
| 13 | Ledoux (2018) val3dity: validation of 3D GIS primitives according to the international standards, OGDSS 3:1 | https://doi.org/10.1186/s40965-018-0043-x ; https://val3dity.readthedocs.io/ | abstract + docs | open access (not checked) |
| 14 | CGAL manual, 3D Boolean operations on Nef polyhedra | https://doc.cgal.org/Manual/latest/doc_html/cgal_manual/Nef_3/Chapter_main.html | doc summary | CGAL docs (package licence not checked) |
| 15 | Hachenberger (2006) dissertation, Saarland University (Nef polyhedra, exact arithmetic) | https://jahrbib.sulb.uni-saarland.de/bitstream/20.500.11880/25961/1/Dissertation_1778_Hach_Pete_2006.pdf | search summary | not checked |
| 16 | Bruderlin (1990) robust regularized Boolean algebra (Utah report) | https://collections.lib.utah.edu/dl_files/f8/45/f8452eeb663ec58a66961e2c2358a95fd5619d52.pdf | listing/summary | not checked |
| 17 | Shewchuk (1997) Adaptive Precision Floating-Point Arithmetic and Fast Robust Geometric Predicates, DCG 18(3):305-363 | https://doi.org/10.1007/PL00009321 ; https://www.cs.cmu.edu/~quake/robust.html | abstract | publisher; code public domain per author page (not re-checked) |
| 18 | Peytavie, Galin, Grosjean, Merillou (2009) Arches: a Framework for Modeling Complex Terrains, CGF 28(2):457-467 | https://diglib.eg.org/handle/10.2312/CGF.v28i2pp457-467 ; https://hal.archives-ouvertes.fr/hal-01250530 | abstract/secondary | HAL (not checked) |
| 19 | Galin, Peytavie, Maréchal, Guérin (2010) Procedural Generation of Roads, CGF 29(2):429-438 | https://doi.org/10.1111/j.1467-8659.2009.01612.x | abstract | not checked |
| 20 | Museth (2013) VDB: High-Resolution Sparse Volumes with Dynamic Topology, ACM TOG 32(3):27 | https://doi.org/10.1145/2487228.2487235 | citation metadata | publisher |
| 21 | OpenVDB FAQ | https://www.openvdb.org/documentation/doxygen/faq.html | page read | OpenVDB code Apache-2.0 |
| 22 | Laine, Karras (2010) Efficient Sparse Voxel Octrees, I3D 2010 pp. 55-63 | https://research.nvidia.com/publication/2010-02_efficient-sparse-voxel-octrees | abstract/secondary | not checked |
| 23 | Frisken, Perry, Rockwood, Jones (2000) Adaptively Sampled Distance Fields, SIGGRAPH 2000 | https://history.siggraph.org/?p=118274 | listing only | not checked |
| 24 | Kerbl, Kopanas, Leimkühler, Drettakis (2023) 3D Gaussian Splatting for Real-Time Radiance Field Rendering, ACM TOG 42(4) | https://doi.org/10.1145/3592433 ; https://arxiv.org/abs/2308.04079 | abstract | arXiv/publisher (not checked) |
| 25 | Müller, Wonka, Haegler, Ulmer, Van Gool (2006) Procedural Modeling of Buildings, ACM TOG 25(3):614-623 | https://doi.org/10.1145/1141911.1141931 | metadata | publisher |
| 26 | OGC 3D Tiles 1.1 Community Standard, 22-025r4 | https://docs.ogc.org/cs/22-025r4/22-025r4.pdf | TOC (via search) | OGC (not checked) |
| 27 | Cloud Optimized Point Cloud (COPC) 1.0 overview | https://guide.cloudnativegeo.org/copc/index.html (normative spec at copc.io, not read) | secondary | not checked |
| 28 | Project inputs: requirements/source/worldgen-hard-list-1202.md; requirements/traceability.md | local | read in full (relevant rows) | project-internal |

Not cited (intentionally): NeRF original paper, LAS 1.4 spec, mesh/LAZ/3DGS compression ratios, industry internals, CAD constraint-solver
surveys: not verified within this task's budget. Any statement depending on them is labelled ESTIMATE/SPECULATION above.
