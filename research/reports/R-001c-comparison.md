# RESEARCH REPORT: Comparison of independent representation tracks R-001a and R-001b

- Task: R-001c   Workstream: WS01 (inputs to WS15, WS16, WS17, WS19, WS20)   Author model: claude-opus-5-5 (Claude family; synthesis role)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Inputs read in full: `AGENTS.md`, `research/reports/R-001a-representation.md` (track A, Claude family), `research/reports/R-001b-representation.md`
  (track B, Codex family), handoffs R-001a-1/2 and R-001b-1, `requirements/traceability.md` rows A1, A2, A3, A4, A5, A8, B1, B6, and
  the handoffs R-003-1 and R-015-1 (for their interfaces only).
- Family caveat: this synthesis is Claude-family, the same family as track A. A reviewer from another family should check sections 1-2 for bias toward track A.
- No architecture is recommended. Nothing was installed or run. There are **no LOCAL-MEASURED numbers**. Spot-checks were made by fetching
  web pages on 2026-12-03, and two PDFs were converted to text with `pdftotext` in the scratchpad.

---

## 0. Headline findings

1. **No fabricated citation was found** in the 26 spot-checks (13 per report). 19 were VERIFIED, 2 were PARTIAL and 5 were UNREACHABLE (section 3).
2. **Track A makes three claims in its body that have no entry in its reference list** (section 3.3). One of them, the Arches follow-up on
   precision, carries one of the "literature disagreements" in A §6.3. Treat all three as unsourced until a citation is added.
3. **Both tracks' arithmetic is correct line by line** (DEDUCED; all recomputed). Track A has **four internal inconsistencies** between its
   stated assumptions and its table or summary ratios. Its executive-summary ratio "15-200x" and its "B-rep within 2-10x of heightfield" do not follow
   from its own §5.2 (section 4.1). Track B has no arithmetic error. Its baselines rest on deliberately dense, uncompressed assumptions (section 4.2).
4. **Most agreement between the tracks is not independent evidence.** Both inherit the same project inputs: the traceability "Prevention" lines,
   the BNE root causes, and very likely the same family list in the task statement. Their headline storage figures use the same formulas and the
   same assumed constants (section 2).
5. **The real disagreements are about which candidates survive** (A drops a full volumetric field on cost; B keeps a labelled field as a complete
   candidate) **and about tolerance values** (position step, slope, placement contact, export gating). Section 5 merges the two experiment lists. All
   thresholds there are PROPOSED and need user approval before any run.
6. **Insufficient evidence** to rank the families. Neither track ran anything, and this synthesis does not change that.

## 1. Side-by-side comparison

### 1.1 Where the tracks agree (DEDUCED from reading both)

| Topic | Track A | Track B | Independence of the agreement |
|---|---|---|---|
| No family selected; evidence insufficient | §1.6, §9.5 | §1, §9 | Not independent: both were set the same "do not decide" framing (AGENTS.md rule 5) |
| A single-valued heightfield cannot hold overhangs or stacked surfaces | §4 F2 | §9 "Bare terrain grids alone cannot encode this case set" | Mathematical fact; no source needed. Agreement adds nothing |
| NeRF/3DGS give appearance, not geometry authority | F6 | Implicit/radiance row | Partly independent: both cite Kerbl 2023; only B also cites NeRF |
| Point clouds are evidence or input, not authority | F7 | Point-cloud row, §9 | DEDUCED in both, from different format sources (A: COPC; B: LAS 1.4). The conclusion is reasoning, not citation |
| Solve domains must be independent of delivery tiles | §6.2, S9 | §4 contract, §8.3 | Not independent: this is the traceability A3 "Prevention" line, which both read |
| Authority must stay separate from derived/cache forms | §6.2, §9.1 | §4 hybrids row ("keep acceleration caches distinct") | Not independent: it follows from the BNE A1/A2 root causes both read |
| Conflict = overlap/coincidence between owners, detected not overwritten | O1 | §2 common contract | Not independent: R-COH plus the traceability A1 acceptance line |
| Determinism needs fixed ordering, tie rules and canonical output | §6.2, F9 | §4 preamble | Substantively independent wording; A adds exact predicates (Shewchuk), B adds frozen manifests. No shared citation |
| Volumetric band cost ~24-29 MB/km2 at 1 m | §5.2 | §5 | Not independent: same formula (area x 6-voxel band x 4 B), with areas of 1.2x10^6 vs 1.0x10^6 m2 |
| Point cloud 300 MB/km2 raw | §5.2 | §5 | Not independent: same constants (10 pts/m2, 30 B record) |
| 3DGS 236 B per Gaussian | §5.2 | §5 | Not independent: same 59-float parameterization in both |
| Thin features alias in volumes; lattice teeth for walls | F5, A8 | Sparse-voxel row, A8/B1 row | Not independent: both take this from the traceability A8 row and from sampling theory |
| Wall deviation threshold 0.05 m | E4 | §8.1 | Coincidence, not independence. Both are unsourced proposals |

### 1.2 Where the tracks disagree

| Topic | Track A | Track B | Nature |
|---|---|---|---|
| **Survivors for experiments** | Rank F1+F8(+F9), F3, F4 and hybrids H-a/H-b/H-c. F5 only as "sparse exceptions or derived caches" (§9.4, on storage cost). F2 alone is excluded as authority, but the F2 grid and TIN stay in the experiment set | Carry four complete candidates: boundary-first, ground plus replacements, multi-layer, **and a labelled field** (§9). Analytic, procedural and constraint authorities are tested on the same queries | Substantive. A demotes the full volumetric candidate before measuring it; B keeps it until measurement |
| **2.5D ground plus exceptions as authority** | Seam ownership is a rule, not data, so A rates it highest risk for A2 (F2 O1 = N) | One of B's two horizontal baselines, a complete candidate if the masks and contacts are part of ownership | Substantive difference in prior; neither track has evidence |
| **Taxonomy** | Separates F1 (semantic graph) from F4 (B-rep/cell complex). Analytic implicit fields appear only inside volumetric (ADF). F9 constraints is its own family | Merges the semantic graph with B-rep. Adds **analytic implicit fields** grouped with learned radiance. Constraint network is a row | B has a candidate (analytic implicit predicates as authority) that A does not cover |
| **Storage baseline resolution and encoding** | 1 m, 16-bit heights, 2-4x compression assumed, quantized meshes (10-20 B/vertex) | 2 m, float32 heights, no compression, unquantized indexed meshes (36 B/vertex for a regular grid) | Different assumptions, not an error. Ratios are not comparable across the reports without normalising (section 4.3) |
| **Planetary extrapolation** | Scales 1 m everywhere on land (~110 TB heightfield, ~4.3 PB VDB) | Refuses to extrapolate the dense fixture; requires a sum by stratum | Methodological. B's position is stricter. A labels its numbers order-of-magnitude |
| **Position step tolerance (A2)** | <= 0.005 m | <= 0.01 m | Threshold conflict |
| **Slope/tangent tolerance (A2)** | Slope jump <= 0.5 % (= 0.286 deg) | Tangent difference <= 0.2 deg (= 0.349 %) | Threshold conflict. B is tighter on slope, A is tighter on position |
| **Clearance criterion (A1)** | Reproduce the designed 5.0 m within 0.01 m | Continuous minimum >= 4.50 m in corridors authored at 4.55 m; finite probes must not certify | Different quantities: accuracy of reproduction vs a conservative continuous bound. They can be combined |
| **Placement contact (B6)** | 0 objects penetrating or floating > 0.05 m | Contact within 0.02 m; 0 forbidden-region penetrations; placement invalidated when its support surface changes | Threshold conflict. B adds an invalidation requirement |
| **Determinism fallback** | Bit-identical; otherwise a tolerance declared before the run | Identical normalized hashes; no fallback stated | A allows a pre-declared tolerance; B does not |
| **Export gate** | No pass threshold; fractions reported (informs WS19) | Validated schema, complete crosswalk, <= 0.05 m position error, machine-readable loss record | B gates; A only reports |
| **OpenDRIVE edition cited** | 1.9.0 (2026-05-19; VERIFIED current) | 1.8.1 (VERIFIED page; superseded edition) | B cites a stale edition. Not an error, but pin the version for experiments |
| **Ownership semantics** | One owner per face; conflict = overlap | Distinguishes a designed shared interface from independently claimed coplanar patches. Keeps occupied / empty / unobserved / contested states and stores alternative worlds | B's model is richer. A does not cover unknown or contested states |

### 1.3 Differences in assumptions (DEDUCED)

- **Coordinate frames.** Both tracks price vertices at 12 B (3 x float32) and do not say this needs a local frame. Float32 has a spacing
  of 0.5 m at Earth-radius magnitudes (2^22 < 6.4x10^6 < 2^23), so 12 B XYZ is only valid in a local frame of km scale (DEDUCED). A mentions
  "per-domain local frame" only under WS15; B does not state it. This is an interface to R-015.
- **Vertical quantization.** A's 16-bit heights leave the quantum and range unstated: 0.1 m covers 6,553 m and 0.01 m covers 655 m, so a per-tile offset is needed (DEDUCED).
- **Adaptive vs regular ground.** A assumes adaptive TINs of 10^4-10^6 vertices per km2. B assumes a regular 2 m triangulation of 250k vertices as the boundary
  baseline. B's B-rep figure is therefore an upper bound for a dense grid, which B says only indirectly ("adaptive ground encoding trades these counts").
- **Task framing.** Both enumerate essentially the same families in the same order. That suggests a shared family list in the task statement (BACKLOG Q1 and WS01 row). Agreement
  on taxonomy is therefore not independent.

### 1.4 Where each track is silent

| Silent in A | Silent in B |
|---|---|
| Analytic implicit fields as an authority candidate | OGC CDB as an industry precedent for a tiled, layered simulation store |
| Unknown / unobserved / contested occupancy states; storing alternative worlds | val3dity or any existing open validator for solid non-overlap (B gives no precedent for automatic ownership-conflict detection) |
| Correlation groups in provenance (two products from one survey) | Exact predicates and snap rounding by name (B says "robust predicates" with no citation) |
| Virtual (non-physical) portal caps for closed-volume queries | Arches / layered material-stack terrain precedent; Galin et al. road excavation precedent |
| Contradictory-evidence fixtures; "no default zero" for missing properties | Licence of CGAL by package, beyond a pointer (B gives the page; A flags it as unchecked) |
| 3DGS reference-code licence (non-commercial; see section 3) | Explicit literature-tension section with citations (B §6 tensions are methodological, as B itself says) |
| Independent oracle for the experiments | Exec-summary-level planetary numbers (B gives only scale checks) |
| Compile RAM, compile time, edit p50/p95 metrics | Threading beyond 1 and 8 workers; ARM vs x86 named explicitly |

**Silent in both** (DEDUCED; required by the AGENTS.md invariant method):
- Failure behaviour of the authoritative store itself: partial writes, crashes during compile, restarts, reused IDs, stale versions. B touches
  "atomic revision publication" in §7 only.
- LOD and multi-resolution authority: is there one authoritative resolution, or several?
- Measured compile-time cost of exact arithmetic or Booleans at city scale (A Q7 names this as unknown).
- Tolerance values tied to any road or structure design code (traceability says TBD; both tracks set synthetic-instrument values only).
- Vegetation and building interiors beyond overhangs.

## 2. Source overlap analysis

### 2.1 Sources cited by both tracks (agreement on these is NOT independent evidence)

| Source | A ref | B ref | Used for the same claim? |
|---|---|---|---|
| OGC CityGML 3.0 Conceptual Model 20-010 (A: HTML; B: PDF) | #1 | [1] | Yes: spaces and boundaries |
| OGC CityGML 3.0 GML Encoding 21-006r2 | #3 | [1] | Yes |
| Kerbl et al. 2023, 3DGS (arXiv 2308.04079) | #24 | [14] | Yes: appearance only; same 59-parameter Gaussian |
| OpenVDB FAQ | #21 | [10] | Yes: sparse tree, Apache-2.0 |
| OGC 3D Tiles 1.1, 22-025r4 | #26 | [18] | Yes: delivery format, not canonical |
| ASAM OpenDRIVE (A: 1.9.0; B: 1.8.1 elevation section) | #9-10 | [4] | Same standard family, different editions |
| IFC 4.3 (A: ISO catalogue + secondary pages; B: buildingSMART) | #5-8 | [3] | Same standard, different access routes |
| CityJSON (A: Ledoux 2019 paper; B: OGC overview + cjio) | #4 | [2] | Same encoding, different documents and claims |
| CGAL (A: Nef_3 manual; B: PMP, Nef I/O, licence) | #14 | [9] | Same library, different claims (A: exactness; B: corefinement and licensing) |
| Project inputs: traceability + worldgen hard list | #28 | §2 | **Yes. This is the largest shared source.** The failure-mode analyses (A §6.1, B §6) both restate BNE-reported root causes |

### 2.2 Sources unique to one track

- **Unique to A (17):** Kutzner et al. 2020; ISO 16739-1 page; OSArch wiki; AEC Magazine; TUM IFC-Tunnel; OGC CDB 1.2 and the CDB page; val3dity; Hachenberger 2006;
  Bruderlin 1990; Shewchuk 1997; Arches 2009; Galin et al. 2010; Museth 2013; Laine & Karras 2010; Frisken et al. 2000; Müller et al. 2006; COPC.
- **Unique to B (17):** CityGML user guide 20-066; cjio; IfcRoadPart; cityjson2ifc; esmini; USGS 1 m DEM; GDAL; Shade et al. 1998 LDI; Curless & Levoy 1996;
  LAS 1.4; PDAL; NeRF; 3DGS repository; OpenUSD PointInstancer; OR-Tools CP-SAT; PROV-O; VISION.md / REQUIREMENTS.md.

### 2.3 Which conclusions have truly independent support

| Conclusion | Support | Verdict |
|---|---|---|
| Heightfield-only cannot be authority for R-3D | Mathematical, plus shared project inputs | Holds without sources. Agreement is not evidence, but none is needed |
| Appearance fields are not geometry authority | Kerbl (shared); NeRF (B only) | One independent source (NeRF, B) beyond the shared one |
| Automatic ownership-conflict detection over solids is feasible | val3dity (A only) | **Single-track support.** B does not address it |
| Exact predicates make conflict detection order-independent | Shewchuk + CGAL (A only); B asserts "robust predicates" without a source | **Single-track support** |
| Full sub-metre volumetric storage is implausible planet-wide | Same formula in both | **Not independent.** One deduction, done twice |
| Layered columns are a viable compact representation | Arches (A); LDI (B, a rendering precedent, "different objective") | Two independent precedents, both only analogous. Neither is a simulation-grade terrain result |
| Watertight reconstruction can wrongly close portals | Curless & Levoy (B only) | Single-track support (VERIFIED) |
| Choice is undecidable on current evidence | Both | Shared framing; not independent |

## 3. Citation spot-checks (26; primary sources opened 2026-12-03)

### 3.1 Track A (13 checked)

| # | Citation (A ref) | Claim in report | Result | Note |
|---|---|---|---|---|
| A-1 | Ledoux et al. 2019 CityJSON, arXiv 1902.09155 (#4) | ~6x smaller than whitespace-stripped CityGML, range ~4.4-8.1, partly from shared vertices and integer coordinates | **VERIFIED** (full text via arXiv PDF) | Text: "average compression factor is about six (it varies between 4.4 and 8.1)"; whitespace removed; reasons (1) merged vertices, (2) verbose generic attributes, (3) simple files, (4) **loss of per-polygon gml:id**. Reason (4) matters for identity (O3): part of the saving comes from dropping polygon IDs. A did not mention it |
| A-2 | val3dity (Ledoux 2018 + docs) (#13) | CompositeSolid interiors must not overlap and the union must be one Solid; MultiSolid members may intersect; errors 501 INTERSECTION_SOLIDS, 601 BUILDINGPARTS_OVERLAP; linear/planar only | **VERIFIED** (docs 2.7.0 errors + definitions) | The original docs URL path `/latest/errors/` returned 404; versioned path works. "MultiSolid members may intersect" is not explicit on the definitions page (implied by the aggregate definition). Minor |
| A-3 | CGAL Nef_3 manual (#14) | Regularized Booleans; exact arithmetic avoids floating-point failures | **VERIFIED in substance** | "closed under all boolean set operations"; exact kernels (Gmpz, Homogeneous, Exact_predicates_exact_constructions) recommended. The phrase "exact arithmetic" is A's paraphrase |
| A-4 | Shewchuk 1997 (#17) | Adaptive exact orientation/incircle predicates; DCG 18(3):305-363; code public domain | **VERIFIED** | Author page: DCG 18, 305-363, 1997; "This code is in the public domain." Issue number not on page |
| A-5 | ASAM OpenDRIVE page (#9) | v1.9.0 released 2026-05-19; free download after accepting terms | **VERIFIED** | |
| A-6 | Kerbl et al. 2023 3DGS (#24) | >= 30 fps 1080p novel-view synthesis; TOG 42(4) | **VERIFIED** (abstract) | The 59-float parameterization was not checked in full text (both tracks DEDUCED it) |
| A-7 | Galin et al. 2010 Procedural Generation of Roads (#19) | Anisotropic shortest path; terrain excavated along path; generic road/bridge/tunnel models | **VERIFIED** (author PDF, page 1) | Abstract: "excavating the terrain along the path and instantiating generic parameterized models"; intro names tunnels and bridges |
| A-8 | OpenVDB FAQ (#21) | Root with dynamic branching, fixed internal nodes, tiles, background value; Apache-2.0 | **VERIFIED** | |
| A-9 | Museth 2013 VDB (#20) | ACM TOG 32(3):27, DOI 10.1145/2487228.2487235 | **VERIFIED** (bibliographic indexes via search; publisher not opened) | |
| A-10 | OGC 3D Tiles 1.1, 22-025r4 (#26) | Approved 2022-12-17 | **VERIFIED** (document cover, via search) | HTML exceeded fetch size. Cover: approval 2022-12-17, publication 2023-01-12 |
| A-11 | Kutzner, Chaturvedi, Kolbe 2020, PFG (#2) | Spaces and space boundaries; 17 modules | **PARTIAL** | Search snippets: 17 modules, new space concept. The publisher page redirects to authentication. A gives no volume/pages: actual PFG 88(1):43-61 |
| A-12 | ISO 16739-1:2024 (#5) | IFC 4.3, published March 2024 | **UNREACHABLE** (HTTP 403) | |
| A-13 | Arches, Peytavie et al. 2009 (#18) | Material stacks, overhangs/arches/caves, compact | **UNREACHABLE** (HAL bot block; EG diglib 403) | |

### 3.2 Track B (13 checked)

| # | Citation (B ref) | Claim in report | Result | Note |
|---|---|---|---|---|
| B-1 | OGC LAS 1.4 Community Standard 17-030r1 [12] | LAS point observations; 30 B record used in §5 | **VERIFIED** (PDF to text) | "Point Data Record Format 6 contains the core 30 bytes". This also verifies A's S7, which A cited from memory |
| B-2 | Shade et al. 1998 Layered Depth Images [8] | Multiple samples along each view ray, for rendering | **VERIFIED** (Microsoft Research page) | "multiple pixels along each line of sight". The ACM DOI redirected to an auth wall |
| B-3 | Curless & Levoy 1996 [11] | Volumetric range integration; fills gaps with plausible surfaces | **VERIFIED** | "To fill gaps in the model, we tessellate over the boundaries between regions seen to be empty and regions never observed." No licence on page (B says unverified) |
| B-4 | ASAM OpenDRIVE 1.8.1 §10.5 elevation [4] | Longitudinal and lateral profiles | **VERIFIED** | Four methods: elevation, superelevation, shape (deprecated with superelevation), cross-section surface (1.8.0+). **Superseded edition**; 1.9.0 is current |
| B-5 | OR-Tools CP-SAT docs [16] | Reports feasible, optimal, infeasible and unknown | **VERIFIED** (minor omission) | Actual statuses also include MODEL_INVALID |
| B-6 | OpenUSD PointInstancer [15] | Repeated prototypes with transforms; per-instance IDs | **VERIFIED** | Optional 64-bit `ids` attribute |
| B-7 | 3DGS reference implementation [14] | "Project-specific licence; verify exact permitted uses" | **VERIFIED** (LICENSE.md) | Gaussian-Splatting License: **non-commercial research/evaluation only**; commercial use needs Licensor consent. B's wording is accurate but understated. **Flag for R-014/WS14** |
| B-8 | Repository licences: cjio [2], cityjson2ifc [3], esmini [5], OpenVDB [10], OR-Tools [16] | MIT, LGPL-3.0, MPL-2.0, Apache-2.0, Apache-2.0 | **VERIFIED** (GitHub API `license.spdx_id`) | PDAL reports NOASSERTION; B's "detailed terms unverified" is consistent |
| B-9 | CGAL licence page [9] | GPL/LGPL v3+ by package, or commercial | **VERIFIED** | Kernel/Support LGPL; most algorithms GPL; commercial via GeometryFactory |
| B-10 | Mildenhall et al. 2020 NeRF [13] | Learns density and view-dependent radiance | **VERIFIED** | |
| B-11 | CityGML 3.0 [1] (checked via user guide 20-066) | Occupied/unoccupied spaces, boundary sharing, terrain intersection curves | **PARTIAL** (table-of-contents level) | Guide TOC has "Rules for Surface Orientations of OccupiedSpaces and UnoccupiedSpaces" and "Terrain Intersection Curves"; boundary *sharing* not confirmed. 20-010 too large to fetch |
| B-12 | buildingSMART IfcRoadPart [3] | IFC 4.3 globally identified entities | **UNREACHABLE** (HTTP 403; R-003-1 hit the same) | |
| B-13 | USGS 1 m DEM catalogue [6] | 1 m lidar-derived bare-earth DEM | **UNREACHABLE** (HTTP 403) | |

### 3.3 Fabricated or misdescribed citations, and unsourced claims (prominent)

- **Fabricated: none found** in 26 checks. **Seriously misdescribed: none found.**
- **Unsourced claims in track A** (cited as literature in the text, with no row in A §11):
  1. "~7x in a 2024 paper by overlapping authors" (A §6.3, CityJSON size gain). No reference given.
  2. "A later paper by the same group notes that stored material stacks limit precision" (A §3, §4 F3, §6.1 A8, §6.3). No reference given.
     **This is load-bearing** for A's "compactness vs precision" disagreement and for F3's A8 rating.
  3. NanoVDB "(PUBLISHED via NVIDIA page listing; not read)" (A F5). No reference row. Low impact.
  Recommended treatment: downgrade all three to UNVERIFIED until a citation is supplied.
- **Minor inaccuracies:** A's val3dity docs URL (unversioned path) returns 404 for the errors page. B lists four CP-SAT statuses (there are five).
  B cites a superseded OpenDRIVE edition. A gives no volume or pages for Kutzner 2020.
- **Coverage limit of this check:** UNREACHABLE items (ISO, Arches, IfcRoadPart, USGS) are neither confirmed nor refuted. Depth was abstract,
  TOC or documentation level except for the CityJSON, Galin and LAS full texts.

## 4. Storage-per-km2 arithmetic audit

All lines were recomputed (DEDUCED, scratch Python). The numbers stay ESTIMATE; this audit checks only arithmetic and assumptions.

### 4.1 Track A (§5.2)

| Line | Recomputed | Arithmetic | Assumption issue |
|---|---|---|---|
| Grid 1 m 16-bit | 2 MB raw, 0.5-1 MB at 2-4x | OK | Quantum and vertical range unstated; 16 bits need a per-tile offset at cm/dm quantum. Compression ratio unverified (A says so) |
| Grid 30 m float32 | 4.44 KB | OK | |
| TIN | rural 1e4 x 12-20 B = 0.12-0.2 MB; urban upper bound under S3 (1e6 x 20 B) = 20 MB | OK for the stated rows | **Inconsistent:** S3 allows 10^5-10^6 urban vertices, but the table caps urban at 1-2 MB (10^5). Rural "0.1-0.5" implies up to 2.5x10^4 vertices, not 10^4 |
| Layered columns | rural (2+2) x 1.01 = 4.04 MB; urban 4.4-6 MB | OK within the stated ranges | Unstated: an interval needs top and bottom (2 heights), plus a per-column count or offset index. "2 MB x k" counts one height per layer, so it understates |
| B-rep in memory | 13 / 130 MB | OK | Rural uses 10^5 vertices while rural TIN uses 10^4. **The vertex counts for the same ground differ by 10x with no explanation** |
| B-rep on disk | 1-2 / 10-20 MB | OK | 10-20 B/vertex assumes quantization (and probably compression) without saying so |
| VDB 1 m | 1.2e6 x 6 x 4 B = 28.8 MB | OK | **Inconsistent:** urban 40-60 MB implies 1.67-2.5x10^6 m2 surface, beyond S6's stated maximum of 1.5x10^6 (which already includes walls) |
| VDB 0.25 m | 460.8 MB; urban 640-960 MB | OK | |
| Point cloud | 300 MB raw, 30-60 MB at 5-10x | OK | LAZ ratio unverified (A says so). 30 B record now VERIFIED (B-1) |
| 3DGS | 236 B; 0.24-2.4 GB | OK | Gaussian count is SPECULATION (labelled) |
| Parametric roads | <= 40 KB urban, <= 4 KB rural | OK, inside the stated bounds | |
| Buildings | 2-6 MB / 0.3-0.9 MB | OK | |
| Planetary | 111.75 TB; 2.27 TB; 4.32 PB; 68.5 PB | OK | Land area figure not re-verified (A says so). B argues extrapolation should be done by stratum |
| **Exec summary "VDB ~15-200x a 1 m heightfield"** | Against compressed 0.5-1 MB: 29-58x (1 m rural), up to 2,000x (0.25 m urban). Against raw 2 MB: 14.5x (1 m) to 230-500x (0.25 m) | | **Not reproducible from §5.2.** The lower bound matches only the raw comparison; the upper bound understates the 0.25 m case either way. The basis is unstated |
| **§5.2 "B-rep on disk within 2-10x of heightfield"** | rural 1-4x, urban 10-40x | | **Understates urban by up to 4x** |

### 4.2 Track B (§5)

Every row reproduces exactly: 9 MB, 1.1 MB, 0.031 MB, 2.24 MB, x400, 34.1 MB, 24/h^2 MB, 2,400 MB at 0.1 m, 0.32 MB, 4 MB, 236 MB, 300 MB, 0.504 / 2.604 MB, 1.2 / 11.3 MB,
2.13 / 4.53 / 12.5 MB, metadata 0.080 + 0.048 MB, 510 TB, 0.00444 MB. Assumption notes (DEDUCED):
- The boundary baseline is a regular 2 m triangulation in float32 with 32-bit indices (36 B/vertex), so it is an upper bound relative to adaptive or quantized meshes. B hints at this but does not quantify it.
- The ground raster (2 m) and the field (1 m voxels) are compared at different resolutions. B states they carry "different errors", but a reader can still compare them by mistake.
- 12 B float32 XYZ assumes a local frame (section 1.3).
- A 32-bit index caps a domain at about 4.29x10^9 elements. That is fine per km2 but is a domain-size constraint for WS15/WS16.

### 4.3 Cross-report normalisation (ESTIMATE)

Rescaled to B's 2 m float32 raw basis, A's 1 m 16-bit raw grid (2 MB) is 2x B's raster (1 MB): 4x the samples at half the bytes. The two are consistent.
B-rep differs by encoding (A: quantized disk, 10-20 B/vertex; B: raw, ~36 B/vertex), not by error. **Neither report has a measured byte figure. Merged experiment M10 must replace all of them.**

## 5. Experiment reconciliation and merged list

All thresholds below are **PROPOSED. User approval is required before any run. They must not be moved after results are seen** (A §8, B §8).
They are instrument tolerances against synthetic truth, not road-code values. Where the tracks conflict, the merged default takes the
stricter value of each and names the alternative. Taking the stricter of each was proposed by neither track, so it is itself a choice for the user.

### 5.1 Conflict table

| Metric | A | B | Merged PROPOSED default | Alternative for the user |
|---|---|---|---|---|
| Approach position step | <= 0.005 m | <= 0.01 m | <= 0.005 m | 0.01 m |
| Along-travel slope/tangent jump | <= 0.5 % (0.286 deg) | <= 0.2 deg (0.349 %) | <= 0.2 deg | 0.5 % |
| Clearance | design 5.0 m reproduced within 0.01 m | continuous min >= 4.50 m at 4.55 nominal; no probe certification | Both: abs error <= 0.01 m **and** a conservative continuous lower-bound test | either alone |
| Invalid step/lip to detect | 0.3 m step; 0.05 m deck pierce; 4.0 vs 4.5 m clearance | 0.03 m lip, duplicated owner, inverted shell, solid portal cap, pier in corridor, protrusion | Union of all seeded defects; 100 % detected, 0 false flags | none |
| Wall/rim/overhang error | <= 0.05 m at the vertical face | <= 0.05 m symmetric on wall, rim, overhang | <= 0.05 m symmetric (two-sided) | one-sided |
| Placement contact | <= 0.05 m float/penetration | <= 0.02 m contact; 0 forbidden-region penetrations | <= 0.02 m; 0 forbidden; invalidation on support edit | 0.05 m |
| Determinism | bit-identical, or a tolerance declared before the run | identical normalized hashes | bit-identical authoritative output; no fallback unless the user approves one in advance | A's declared-tolerance fallback |
| Thread counts | 1/2/8/32 | 1/8 | 1/2/8/32 | |
| Input permutations | 10 shuffles | unspecified | 10 | |
| Platforms | x86-64 and ARM64 if available | available platforms; report uncovered | x86-64 + ARM64 if available; report gaps | |
| Tile shift | 10 offsets incl. half-cell and a feature on a seam; 3 rebases | 3 tile sizes (125/250/500 m) x 4 origins incl. cuts through portal and bridge interface; coordinate-identical rebase; geodetic wrap/polar | Union (3 sizes x 4 origins + half-cell + on-seam; 3 rebases; wrap/polar) | |
| Derived seam tolerance | "declared" (unset) | <= 0.01 m, exact interface identity, no missing or duplicate coverage | <= 0.01 m + B's identity/coverage rules | |
| Storage flag | flag > 10x cheapest passing family (no reject) | frontier of geometry-passing configs only; ceilings later via WS17 | Both (flag is informational) | |
| Export gate | none; report fractions | schema valid, full crosswalk, <= 0.05 m, loss record | B's gate + A's fraction reporting | report-only (A) |

### 5.2 Merged experiment list (PROPOSED; not authorized in Phase 0)

Common rules (from B §8, compatible with A §8): identical scene descriptions; an **independent analytic oracle** (boxes, swept corridors,
clipped planes, labelled contacts); clean, sparse, contradictory and malformed variants; every candidate records any companion representation it uses,
and that companion counts toward its cost.

Candidate set (union, for the user to prune): F1+F4 boundary-first / semantic B-rep; F1+F8(+F9) parametric/constraint authority; F2 grid (control);
F2 TIN + breaklines + exceptions (B's "ground plus replacements"); F3 multi-layer; F5 labelled sparse field as a complete candidate (B) and as
sparse exceptions (A H-c); hybrid H-a; analytic implicit (B only; optional). F6/F7 only as inputs or products (both tracks agree).

| ID | Experiment | Sources | Key PROPOSED acceptance |
|---|---|---|---|
| M1 | Stacked interchange geometry/topology (3 levels, twin carriageways at different heights, branching merge, support beside lane, deck over deck) | A-E1, B-1 | Clearance per 5.1; 0 owned-surface intersections; 0 duplicate owners; exact labelled adjacency |
| M2 | Deck-end / approach continuity (4 % deck, branching ramp, nearby road at another height) | A-E2, B-1/2 | Step <= 0.005 m; tangent <= 0.2 deg; 0.3 m step and 0.03 m lip both detected |
| M3 | Tunnels, portals, sub-sea tube (short ridge bore with 8 m cover, covered cut, open approach, two identical mouths, submerged bore with dry approach and flood barrier, thin lining) | A-E3, B-1/2 | 0 boundary edges on the bore; portal opening >= design section; virtual cap non-physical; resolved water and dry-exclusion interiors disjoint (nominal operand may overlap); wet/dry/unknown queries correct on both sides of the lining; cover reported with provenance |
| M4 | Sharp wall / cliff / overhang / thin parapet, with wall orientation swept against the lattice | A-E4, B-1, B A8 row | <= 0.05 m symmetric; overhang present; 0.25 m parapet kept; signed clearance at both roads; storage reported |
| M5 | Negative and ambiguous inputs (seeded defects, contradictory tunnel/open-cut evidence, missing design elevation) | B-2, A invalid fixtures | 100 % of seeded defects detected; 0 false flags; contradictions preserved; no default-zero properties; confusion counts reported |
| M6 | Determinism (M1+M3 fixtures) | A-E6, B-3 | Per 5.1 |
| M7 | Tile-shift / rebase / geodetic invariance | A-E7, B-3 | Canonical hash identical; derived seams <= 0.01 m; no missing or duplicate coverage. Wrap/polar fixtures depend on R-015 |
| M8 | Incremental edit locality (deck +0.5 m, add wall, deck observation, portal profile, revert each, one coupled cross-domain edit) | A-E8, B-4 | Incremental == clean build incl. conflict and provenance output; 0 hash changes outside the provable dependency footprint; report rebuilt area, runtime, bytes rewritten, worst amplification |
| M9 | Placement and support binding (10^5 random placements; Wabash-type portal slot; post-excavation edit) | A-E9, B-2, B B6 row | Contact <= 0.02 m; 0 forbidden penetrations; 100 % of placements on an edited support invalidated |
| M10 | Storage and economics by stratum (A's 8 environment types + deep ocean) for geometry-passing configs only | A-E5, B-5 | Report raw/compressed authoritative, lineage/history, derived bytes, peak RAM, compile time, edit p50/p95, decode cost; > 10x flag informational |
| M11 | Export / interop (CityJSON/CityGML 3.0, IFC 4.3, OpenDRIVE pinned to one edition, 3D Tiles 1.1) | A-E9, B-5 | Schema valid; complete crosswalk; <= 0.05 m on critical surfaces; machine-readable loss record; fractions preserved reported |
| M12 | Real reference sites (Almondsbury, Four Level, Stuttgart, Elbtunnel, Stelvio, Fort McHenry, Wabash), after the synthetic gates only | A §8, B §8 | Only where reference data and reuse rights are verified (R-014); uncertainty and missing truth reported separately |

Order (both tracks are compatible): M1/M2/M4/M5 first (cheap, synthetic, eliminate misfits); then M3, M6, M7 on survivors; then M8, M10; then M9, M11; M12 last.

## 6. Unresolved questions and cross-system dependencies

### 6.1 Unresolved (merged from A §10, B §10 and this synthesis)

1. Tolerance values in section 5 (user decision). Is "stricter of each" acceptable?
2. Should the full volumetric labelled field enter M1-M5 as a complete candidate (B) or only as exceptions (A)? Only measurement (M10) can settle the cost objection.
3. Is F9 constraint solving reproducible enough for R-DET, and does network coupling defeat incremental rebuild (A Q2; B A5 row)?
4. Cost of exact or robust Booleans at city scale: no measurement exists in either track.
5. Can per-property provenance stay compact on re-trimmed faces and at voxel mixing boundaries (B Q1; A provenance-overhead row is ESTIMATE only)?
6. Do CityGML 3.0 or IFC 4.3 already provide adequate lineage and identity? Note that CityJSON's ~6x saving partly comes from dropping per-polygon IDs (A-1), which bears on O3.
7. How does OGC CDB handle stacked and overlapping features (A Q5; not checked by either track)?
8. Layer-count statistics per environment type, which drive F3/H-c cost (A Q6).
9. Supply citations for A's three unsourced claims (section 3.3), or remove them.
10. Failure behaviour of the authoritative store: partial writes, crashes, reused IDs, stale versions. Neither track covers it.

### 6.2 Cross-system interfaces (stated only; R-003 and R-015 are in progress)

- **R-003 transport → representation.** Alignment parameterization: reference line, plan geometry, elevation, superelevation, cross-section surface (OpenDRIVE 1.9.0
  per R-003-1). Lane topology and junctions. Clearance envelopes. Ownership of the road surface vs terrain at abutments (A2). Supplies F8/F9 parameters and the
  M1/M2/M8 fixtures. Open: which OpenDRIVE edition to pin.
- **R-015 geodesy/indexing → representation.** Local-frame or fixed-point coordinate contract (needed for 12 B vertices and exact predicates). Solve-domain partition
  scheme (candidates in R-015-1: S2, H3, HEALPix, DGGS), kept separate from delivery tiles. Dynamic datum and epoch. Geoid or vertical datum for the nominal water
  surface (A4). Antimeridian and polar fixtures for M7.
- **R-014 licensing.** 3DGS reference code is non-commercial (B-7). CGAL algorithms are mostly GPL. Real-site data rights for M12.
- **WS16 compile.** Canonical serialization, tie rules, content addressing; owner of M6/M8 harnesses.
- **WS17 storage.** Replaces sections 4-5 estimates with M10 measurements; sets deployment ceilings.
- **WS20 validation.** Owns the non-overlap validator (val3dity-style precedent, A only) and the independent oracle.

## 7. Recommendations supported by evidence

- No architecture is recommended. **Insufficient evidence** to rank families. Both tracks and this synthesis agree on that, under a shared framing.
- (DEDUCED) Before M1-M12, fix the coordinate-frame and vertical-quantization assumptions with R-015. Both tracks' byte estimates depend on them.
- (DEDUCED) Treat A's executive-summary ratios (15-200x; B-rep within 2-10x) as superseded by the recomputed ranges in section 4.1, until M10 measures them.

## 8. Primary sources opened for this synthesis (accessed 2026-12-03)

| Source | URL | Outcome |
|---|---|---|
| Ledoux et al. 2019 CityJSON | https://arxiv.org/abs/1902.09155 ; https://arxiv.org/pdf/1902.09155 | Full text read (compression section) |
| val3dity docs 2.7.0 | https://val3dity.readthedocs.io/2.7.0/errors/ ; https://val3dity.readthedocs.io/2.7.0/definitions/ | Read |
| CGAL Nef_3 manual | https://doc.cgal.org/Manual/latest/doc_html/cgal_manual/Nef_3/Chapter_main.html | Read |
| Shewchuk robust predicates page | https://www.cs.cmu.edu/~quake/robust.html | Read |
| ASAM OpenDRIVE page | https://www.asam.net/standards/detail/opendrive/ | Read |
| Kerbl et al. 2023 | https://arxiv.org/abs/2308.04079 | Abstract |
| Galin et al. 2010 | https://perso.liris.cnrs.fr/egalin/Articles/2010-roads.pdf | Page 1 read |
| OpenVDB FAQ | https://www.openvdb.org/documentation/doxygen/faq.html | Read |
| Museth 2013 | bibliographic indexes via web search (e.g. https://researchr.org/publication/Museth13/bibtex) | Metadata |
| 3D Tiles 1.1 | https://docs.ogc.org/cs/22-025r4/22-025r4.pdf (cover, via search) | Dates |
| Kutzner et al. 2020 | https://mediatum.ub.tum.de/1551928 and search snippets | Partial |
| ISO 16739-1:2024 | https://www.iso.org/standard/84123.html | 403 |
| Arches | https://hal.archives-ouvertes.fr/hal-01250530 ; https://diglib.eg.org/handle/10.2312/CGF.v28i2pp457-467 | Blocked / 403 |
| LAS 1.4 R15 | https://docs.ogc.org/cs/17-030r1/17-030r1.pdf | Read (PDRF 6) |
| Shade et al. 1998 | https://www.microsoft.com/en-us/research/publication/layered-depth-images/ | Abstract |
| Curless & Levoy 1996 | https://graphics.stanford.edu/papers/volrange/ | Abstract |
| OpenDRIVE 1.8.1 §10.5 | https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/10_roads/10_05_elevation.html | Read |
| CP-SAT | https://developers.google.com/optimization/cp/cp_solver/ | Read |
| OpenUSD PointInstancer | https://openusd.org/release/api/class_usd_geom_point_instancer.html | Read |
| 3DGS licence | https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/LICENSE.md | Read |
| GitHub licences | `gh api repos/<owner>/<repo>` for cjio, cityjson2ifc, esmini, PDAL, openvdb, or-tools | SPDX ids |
| CGAL licence | https://www.cgal.org/license.html | Read |
| NeRF | https://arxiv.org/abs/2003.08934 | Abstract |
| CityGML 3.0 user guide | https://docs.ogc.org/guides/20-066.html | TOC only |
| IfcRoadPart | https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/lexical/IfcRoadPart.htm | 403 |
| USGS 1 m DEM | https://data.usgs.gov/datacatalog/data/USGS%3A77ae0551-c61e-4979-aedd-d797abdcde0e | 403 |

Licence of these documents: not assessed (this synthesis only reads them). Legal readings are not advice; confirm through R-014/WS14.
