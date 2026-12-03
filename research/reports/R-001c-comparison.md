# RESEARCH REPORT: Comparison of independent representation tracks R-001a and R-001b

- Task: R-001c (revised under R-001d)   Workstream: WS01 (inputs to WS15, WS16, WS17, WS19, WS20)   Author model: claude-opus-5-5 (Claude family; synthesis role)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Inputs read in full: `AGENTS.md`, `research/reports/R-001a-representation.md` (track A, Claude family), `research/reports/R-001b-representation.md`
  (track B, Codex family), handoffs R-001a-1/2 and R-001b-1, `requirements/traceability.md` rows A1, A2, A3, A4, A5, A8, B1, B6, and
  the handoffs R-003-1 and R-015-1 (for their interfaces only). The R-001d revision also read `reviews/T-008-verdict.md` (independent Codex review).
- Family caveat: this synthesis is Claude-family, the same family as track A. T-008 (Codex family) reviewed the first version. Its findings and
  the response to each are in `reviews/R-001d-responses.md`. Section 9 states how the revision was checked for residual bias toward track A.
- No architecture is recommended. Nothing was installed or run. There are **no LOCAL-MEASURED numbers**. Spot-checks were made by fetching
  web pages on 2026-12-03. Three documents were read as raw text in the scratchpad: two PDFs converted with `pdftotext` and one HTML guide with its tags stripped.

---

## 0. Headline findings

1. **No fabricated citation was found** in the 26 spot-checks (13 per report). Verdicts: **20 VERIFIED, 2 PARTIAL, 4 UNREACHABLE** (A 9/2/2, B 11/0/2).
   Evidence depth differs from verdict. 3 rows rest on direct text read locally, 15 on reported quotations (fetch-tool extracts), 4 on metadata or
   search snippets, and 4 on failed access (section 3). The rule for a compound claim is in section 3.0.
2. **Track A makes three claims in its body that have no entry in its reference list** (section 3.3). One of them, the Arches follow-up on
   precision, carries one of the "literature disagreements" in A §6.3. Treat all three as unsourced until a citation is added. The same scan of
   track B found no literature claim without a reference entry (section 3.3).
3. **Both tracks' arithmetic is correct line by line** (DEDUCED; all recomputed). In track A, two table ranges do not match its stated assumptions
   (TIN range vs S3; B-rep vs TIN vertex counts). The VDB rows do not separate payload from tree overhead. Two summary ratios ("15-200x"; "B-rep
   within 2-10x") cannot be reproduced on any single basis in its §5.2 (section 4.1). Track B's figures reproduce. They are scenario baselines
   with stated exclusions, not upper or lower bounds (section 4.2).
4. **Most agreement between the tracks is not independent evidence.** Both inherit the same project inputs: the traceability "Prevention" lines,
   the BNE root causes, and very likely the same family list in the task statement. Their headline storage figures use the same formulas and the
   same assumed constants (section 2).
5. **The disagreements concern recommendation scope and tolerance values.** Both tracks put a full volumetric candidate into synthetic
   trials (A §8 lists F5 (VDB) in every candidate set; B §9 carries a labelled field). They differ on what to recommend for planetary authority. On an
   ESTIMATE of cost, A §9.4 recommends evaluating F5 only as sparse exceptions or derived caches. B declines to extrapolate before measurement.
   Tolerance values also differ: position step, slope, placement contact, export gating and determinism comparison object. Section 5 merges the
   experiment lists, adds a separate A5 grading experiment (M13) and states explicit decision rules. All thresholds are PROPOSED and need user approval before any run.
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
| Determinism needs fixed ordering, tie rules and canonical output | §6.2, F9 | §4 preamble (frozen manifests, versioned algorithms, tie rules, canonical serialization); half-edge row (robust predicates, explicit coplanar tie rules) | Substantively independent wording. A cites a predicate source (Shewchuk) and says predicates do not fix constructions (§6.2). B names more pipeline controls but cites none. Neither shows whole-pipeline order independence |
| Volumetric band cost ~24-29 MB/km2 at 1 m (payload) | §5.2 | §5 | Not independent: same formula (area x 6-voxel band x 4 B), with areas of 1.2x10^6 vs 1.0x10^6 m2 |
| Point cloud 300 MB/km2 raw | §5.2 | §5 | Not independent: same constants (10 pts/m2, 30 B record) |
| 3DGS 236 B per Gaussian | §5.2 | §5 | Not independent: same 59-float parameterization in both |
| Thin features alias in volumes; lattice teeth for walls | F5, A8 | Sparse-voxel row, A8/B1 row | Not independent: both take this from the traceability A8 row and from sampling theory |
| Wall deviation threshold 0.05 m | E4 | §8.1 | Coincidence, not independence. Both are unsourced proposals |

### 1.2 Where the tracks disagree

| Topic | Track A | Track B | Nature |
|---|---|---|---|
| **Volumetric field: trial eligibility vs recommendation** | §8 includes F5 (VDB) in the candidate set of every synthetic experiment. §9.4 recommends evaluating F5 for planetary use "only as sparse exceptions or derived caches", based on ESTIMATE storage cost. §9.5 leaves F5 out of its unranked list. §8 and §9.4 pull in different directions within A | Carries a labelled field as one of four complete candidates (§9). Says thin features and portals must meet the same error budget with local refinement (§10) | Synthetic trial eligibility is **not** in dispute: both include a full field. The difference is the planetary recommendation before measurement. A's rests on an extrapolated cost; B defers to measurement |
| **Other candidate variants** | H-b (F4 cell complex with F2 as compression for single-valued cells); H-c (F2 + sparse F5); TIN + breaklines + exceptions | Raster + one-bit replacement mask + separately owned exceptions (§4, §5); volume-first with exact boundary overrides (§4 hybrids); analytic implicit authority (§9 "test analytic/procedural/constraint authorities") | Different variants with different cost drivers. None is shown equivalent to another (section 5.2 lists each) |
| **2.5D ground plus exceptions as authority** | Seam ownership is a rule, not data, so A rates it highest risk for A2 (F2 O1 = N) | One of B's two horizontal baselines, a complete candidate if the masks and contacts are part of ownership | Substantive difference in prior; neither track has evidence |
| **Taxonomy** | Separates F1 (semantic graph) from F4 (B-rep/cell complex). Analytic implicit fields appear only inside volumetric (ADF). F9 constraints is its own family | Merges the semantic graph with B-rep. Adds **analytic implicit fields** grouped with learned radiance. Constraint network is a row | B has a candidate (analytic implicit predicates as authority) that A does not cover |
| **Storage baseline resolution and encoding** | 1 m, 16-bit heights, 2-4x compression assumed, quantized meshes (10-20 B/vertex) | 2 m, float32 heights, no compression, unquantized indexed meshes (36 B/vertex for a regular grid); exclusions listed (§5) | Different assumptions, not an error. Ratios are not comparable across the reports without normalising (section 4.3) |
| **Planetary extrapolation** | Scales 1 m everywhere on land (~110 TB heightfield, ~4.3 PB VDB), labelled order-of-magnitude | Declines to extrapolate the dense fixture; requires a sum by stratum (§5) | Methodological difference. Neither has measured bytes |
| **Position step tolerance (A2)** | <= 0.005 m | <= 0.01 m | Threshold conflict |
| **Slope/tangent tolerance (A2)** | Slope jump <= 0.5 % | Tangent difference <= 0.2 deg | Threshold conflict. At a 4 % base grade, 0.5 % = 0.286 deg and 0.2 deg = 0.350 % (DEDUCED). The conversion depends on base grade, so section 5 compares angle differences directly. B is tighter on slope, A is tighter on position |
| **Clearance criterion (A1)** | Reproduce the designed 5.0 m within 0.01 m | Continuous minimum >= 4.50 m in corridors authored at 4.55 m; finite probes must not certify | Different quantities: accuracy of reproduction vs a conservative continuous bound. Section 5 keeps both, each on its own fixture |
| **Placement contact (B6)** | 0 objects penetrating or floating > 0.05 m | Contact within 0.02 m; 0 forbidden-region penetrations; placement invalidated when its support surface changes | Threshold conflict. B adds an invalidation requirement |
| **Determinism comparison object** | Bit-identical authoritative outputs; otherwise a tolerance declared before the run | Identical normalized hashes of geometry, feature/owner IDs, properties and topology; no fallback stated | Different comparison objects (raw bytes vs normalized semantics), not only a stricter/looser value |
| **Export gate** | No pass threshold; fractions reported (informs WS19) | Validated schema, complete crosswalk, <= 0.05 m position error, machine-readable loss record | B gates; A only reports |
| **OpenDRIVE edition cited** | 1.9.0 (2026-05-19; VERIFIED current) | 1.8.1 (VERIFIED page; superseded by 1.9.0) | Pin one edition for experiments |
| **Ownership semantics** | One owner per face; conflict = overlap | Distinguishes a designed shared interface from independently claimed coplanar patches. Keeps occupied / empty / unobserved / contested states and stores alternative worlds | B specifies more states and the interface/coincidence distinction. A does not cover unknown or contested states |

### 1.3 Differences in assumptions (DEDUCED)

- **Coordinate frames.** Both tracks price vertices at 12 B (3 x float32). Neither states a numerical coordinate contract (origin, extent, rounding).
  A names a "per-domain local frame" under WS15 (§7) and as open question Q3. B prices "one local patch" (§5), asks WS15 to "freeze transforms"
  (§7) and compares seams "in a common frame" with "a fixed reference transform" (§8.3). Float32 spacing is 2^(floor(log2|x|)-23): 6.1x10^-5 m
  near 1 km, 9.8x10^-4 m for 8.2-16.4 km, 7.8x10^-3 m near 100 km and 0.5 m at Earth-radius magnitudes. Example (DEDUCED; the 1/10 budget
  fraction is a choice): to keep rounding error (half the spacing) within one tenth of the proposed 5 mm step tolerance, coordinates must stay
  below 16,384 m from the local origin. This is an interface to R-015 for both tracks.
- **Vertical quantization.** A's 16-bit heights leave the quantum and range unstated: 0.1 m covers 6,553 m and 0.01 m covers 655 m, so a per-tile offset is needed (DEDUCED).
- **Adaptive vs regular ground.** A assumes adaptive TINs of 10^4-10^6 vertices per km2. B assumes a regular 2 m triangulation of 250k vertices as the boundary
  baseline. Neither figure bounds the other without an equal-fidelity argument. An adaptive mesh needs fewer vertices on smooth ground but may need more where
  critical geometry requires sub-decimetre data (B §5). B says "adaptive ground encoding trades these counts against operation costs and error".
- **Task framing.** Both enumerate essentially the same families in the same order. That suggests a shared family list in the task statement (BACKLOG Q1 and WS01 row). Agreement
  on taxonomy is therefore not independent.

### 1.4 Where each track is silent or makes a different choice

| Silent in A | Silent in B |
|---|---|
| Analytic implicit fields as an authority candidate | OGC CDB as an industry precedent for a tiled, layered simulation store |
| Unknown / unobserved / contested occupancy states; storing alternative worlds | A published validator for solids (val3dity). B specifies the conflict semantics itself (§2 contract; §4 B-rep row "separate clearance, intersection and coincident-patch tests"; §6 A1 row) without citing a tool |
| Designed shared interface vs independently claimed coplanar patches | A cited source for its predicate requirement. B names "robust predicates" and "explicit coplanar tie rules" (§4) without a citation |
| Correlation groups in provenance (two products from one survey) | Arches / layered material-stack terrain precedent; Galin et al. road excavation precedent |
| Virtual (non-physical) portal caps for closed-volume queries | Licence of CGAL by package, beyond a pointer (B gives the page; A flags it as unchecked) |
| Contradictory-evidence fixtures; "no default zero" for missing properties | Threading beyond 1 and 8 workers; ARM vs x86 named explicitly; count of input permutations (B requires permutations, §8.3, without a count) |
| 3DGS reference-code licence (non-commercial; see section 3) | |
| Independent oracle for the experiments | |
| Compile RAM, compile time, edit p50/p95 metrics | |

Different choices, not silences: B gives scale checks only and declines planetary totals before measurement (§5). Both tracks discuss tensions between
sources. A §6.3 lists four published disagreements, two of which lack reference entries (section 3.3). B §6 lists methodological tensions with
citations and states that they are not head-to-head disagreements.

**Silent in both** (DEDUCED; required by the AGENTS.md invariant method):
- Failure behaviour of the authoritative store itself: partial writes, crashes during compile, restarts, reused IDs, stale versions. B touches
  "atomic revision publication" in §7 only.
- LOD and multi-resolution authority: is there one authoritative resolution, or several?
- Measured compile-time cost of exact arithmetic or Booleans at city scale (A Q7 names this as unknown).
- Tolerance values tied to any road or structure design code (traceability says TBD; both tracks set synthetic-instrument values only).
- A curvature tolerance for A2 (traceability A2 acceptance lists position, slope, curvature; neither track proposes a curvature value).
- Vegetation and building interiors beyond overhangs.

## 2. Source overlap analysis

**Counting units** (defined for R-001d). A *document* is one reference item as listed: one numbered row in A §11, or one linked document inside a
B §11 entry. A *source family* is one standard, library, paper lineage or project input. All documents about the same standard or implementation
belong to one family. Same-family documents are **not** independent support for each other, nor for different propositions about the same subject.

### 2.1 Source families cited by both tracks (agreement on these is NOT independent evidence): 9 families

| Family | A documents | B documents | Used for the same claim? |
|---|---|---|---|
| OGC CityGML 3.0 | #1 conceptual model 20-010 (HTML); #2 Kutzner et al. 2020; #3 GML encoding 21-006r2 | [1] 20-010 (PDF), 21-006r2, user guide 20-066 | Yes: spaces and boundaries. Kutzner 2020 describes the same standard and is not independent of it |
| Kerbl et al. 2023, 3DGS | #24 paper | [14] paper and reference implementation | Yes: appearance only; same 59-parameter Gaussian |
| OpenVDB / VDB | #20 Museth 2013; #21 FAQ | [10] overview, FAQ, repository licence | Yes: sparse tree, Apache-2.0. Museth 2013 is the same structure's paper |
| OGC 3D Tiles 1.1 | #26 | [18] | Yes: delivery format, not canonical |
| ASAM OpenDRIVE | #9 page (1.9.0); #10 1.9.0 TOC | [4] 1.8.1 elevation section; [5] esmini (implementation) | Same standard family, different editions |
| IFC 4.3 | #5 ISO 16739-1 page; #6 OSArch wiki; #7 AEC Magazine; #8 TUM IFC-Tunnel | [3] buildingSMART IFC 4.3.2.0, IfcRoadPart, cityjson2ifc | Same standard, different access routes. A's #6-8 are secondary pages about it |
| CityJSON | #4 Ledoux 2019 paper | [2] OGC overview, cjio | Same encoding, different documents and claims |
| CGAL | #14 Nef_3 manual; #15 Hachenberger 2006 (Nef dissertation) | [9] PMP, Nef I/O, licence | Same library, different claims (A: exactness; B: corefinement and licensing) |
| Project inputs | #28 traceability + worldgen hard list; S1 names REQUIREMENTS.md | §2: REQUIREMENTS, VISION, traceability, hard list | **Yes. This is the largest shared source.** The failure-mode analyses (A §6.1, B §6) both restate BNE-reported root causes. VISION.md is cited by B only |

### 2.2 Families unique to one track

- **Unique to A (10 families, 11 documents):** OGC CDB (2 documents: CDB 1.2 15-113r6 and the CDB standards page); val3dity (Ledoux 2018 + docs);
  Bruderlin 1990; Shewchuk 1997; Arches (Peytavie et al. 2009); Galin et al. 2010; SVO (Laine & Karras 2010); ADF (Frisken et al. 2000);
  CGA (Müller et al. 2006); COPC. Arches and Galin share authors (Galin, Peytavie), so they are not independent of each other.
- **Unique to B (9 families):** USGS 1 m DEM; GDAL; Shade et al. 1998 LDI; Curless & Levoy 1996; LAS 1.4 + PDAL (COPC, unique to A, is a LAZ 1.4
  profile, so the two tracks use related but different point-format documents); NeRF; OpenUSD PointInstancer; OR-Tools CP-SAT; PROV-O.
- The first version listed "17" unique to A and "17" unique to B. Those lists mixed the two units. The A list had 18 named documents and included
  four IFC documents that also appear in the shared IFC row. The B list included same-family documents (user guide 20-066, cjio, IfcRoadPart,
  cityjson2ifc, esmini, 3DGS repository) and counted VISION.md/REQUIREMENTS.md as one item.

### 2.3 Which conclusions have truly independent support

| Conclusion | Support | Verdict |
|---|---|---|
| Heightfield-only cannot be authority for R-3D | Mathematical, plus shared project inputs | Holds without sources. Agreement is not evidence, but none is needed |
| Appearance fields are not geometry authority | Kerbl (shared); NeRF (B only) | One independent source (NeRF, B) beyond the shared one |
| An open validator checks geometric non-overlap of solids | val3dity (A only): individual primitives validated; CompositeSolid members must not overlap in their interiors and their union must form one Solid; aggregate (MultiSolid) members "can overlap"; an optional user tolerance ignores small overlaps/gaps; linear/planar geometry only | **Single-track PUBLISHED support for those geometric checks only** (reported quotation, section 3) |
| Project ownership-conflict detection (owner and interface semantics: designed shared interface vs independently claimed coincident patches, legal contacts, supports) | No published precedent in either track. B specifies the semantics (§2 contract, §4, §6 A1). A specifies one owner per face with conflict = overlap (O1, F4) | **Insufficient evidence.** val3dity does not carry owners or interfaces, and its tolerance option would conflict with a zero-unapproved-overlap gate. Must be shown by experiment (M1, M5) |
| Exact predicates give consistent predicate signs | Shewchuk (A only): adaptive exact orientation/incircle tests. The author page conditions correctness on not using extended-precision registers unless rounding to double is configured. CGAL Nef (A only): closed under Booleans; exact kernels recommended | **Single-track support at component scope.** It does not establish order-independent conflict detection or whole-pipeline determinism. A §6.2 itself says constructions need a rounding/snapping contract. B §4 requires manifests, tie rules and canonical serialization. Both tracks' pipeline requirements are tested in M6 |
| Full sub-metre volumetric storage is implausible planet-wide | Same formula in both | **Not independent.** One deduction, done twice, with no measured bytes |
| Layered columns are a viable compact representation | Arches (A); LDI (B, a rendering precedent, "different objective") | Two independent precedents, both only analogous. Neither is a simulation-grade terrain result |
| Volumetric range integration fills gaps by tessellating between empty and unobserved regions | Curless & Levoy (B only; VERIFIED) | Single-track support for the method. That such filling could seal an open portal is B's DEDUCED risk, not a result in the paper |
| Choice is undecidable on current evidence | Both | Shared framing; not independent |

## 3. Citation spot-checks (26; accessed 2026-12-03)

### 3.0 Verdict rule and evidence depth

- **VERIFIED**: every substantive subclaim of the cited statement is supported by the evidence obtained. A bibliographic field that is merely not
  shown (for example an issue number) is noted but does not downgrade.
- **PARTIAL**: at least one substantive subclaim is unsupported, or is supported only at heading or snippet level.
- **UNREACHABLE**: access failed. Neither confirmed nor refuted.
- **Evidence depth** (separate column): **D** = direct text read by this author as raw text (local `pdftotext`, stripped HTML or raw API output);
  **Q** = reported quotation (extract returned by the web-fetch tool, which passes the page through a summarizing model); **M** = metadata or search
  snippet only; **X** = failed access.
- Rows re-examined in R-001d (same day): A-1 (PDF re-read as raw text), A-2, A-3, A-4 (pages re-fetched), B-11 (guide downloaded and read as raw text).
  The retry of A-11 hit the same authentication redirect. UNREACHABLE rows on both sides (two each) were not retried.

### 3.1 Track A (13 checked)

| # | Citation (A ref) | Claim in report | Result | Depth | Note |
|---|---|---|---|---|---|
| A-1 | Ledoux et al. 2019 CityJSON, arXiv 1902.09155 (#4) | ~6x smaller than whitespace-stripped CityGML, range ~4.4-8.1, partly from shared vertices and integer coordinates | **VERIFIED** | D | "If we compare CityGML files without any spaces or carriage returns to the CityJSON files (integer coordinates), the average compression factor is about six (it varies between 4.4 and 8.1)." "The compression obtained by encoding the vertices in integers ... can also be significant." Reasons for variation: (1) merged vertices, (2) verbose generic attributes, (3) simple files, (4) **loss of per-polygon gml:id**. Reason (4) matters for identity (O3). A did not mention it |
| A-2 | val3dity (Ledoux 2018 + docs) (#13) | CompositeSolid interiors must not overlap and the union must be one Solid; MultiSolid members may intersect; errors 501 INTERSECTION_SOLIDS, 601 BUILDINGPARTS_OVERLAP; linear/planar only | **VERIFIED** | Q | Docs 2.7.0. Definitions: CompositeSolid "interior should not overlap" and "union should form one Solid"; aggregates' members "can overlap or be disconnected"; validating a MultiSolid "simply means that each Solid is validated individually"; overlaps can be checked "with a user-defined tolerance". A lists the docs root URL. The 404 seen in the first check was on an unversioned errors path tried by this synthesis, not a URL A gave |
| A-3 | CGAL Nef_3 manual (#14) | Regularized Booleans; implementation uses exact arithmetic to avoid floating-point failures | **PARTIAL** (reclassified in R-001d) | Q | Supported: "closed under boolean set operations". Not supported on the page opened: the page recommends CGAL kernels (Homogeneous; Exact_predicates_exact_constructions "uses filtering") and does not state that the implementation requires or uses exact arithmetic. A also cites Hachenberger 2006 for this, which was not opened |
| A-4 | Shewchuk 1997 (#17) | Adaptive exact orientation/incircle predicates; DCG 18(3):305-363; code public domain | **VERIFIED** | Q | Author page: adaptive in that the predicates "do only as much work as necessary to guarantee a correct result"; 2D/3D orientation and incircle; DCG 18:305-363, 1997; "This code is in the public domain." Issue number not shown. The page warns the code "will not work correctly" on extended-precision registers unless configured to round to double. That bears on A's DEDUCED "independent of thread count and CPU" (section 2.3) |
| A-5 | ASAM OpenDRIVE page (#9) | v1.9.0 released 2026-05-19; free download after accepting terms | **VERIFIED** | Q | |
| A-6 | Kerbl et al. 2023 3DGS (#24) | >= 30 fps 1080p novel-view synthesis; TOG 42(4) | **VERIFIED** (abstract) | Q | The 59-float parameterization was not checked in full text (both tracks DEDUCED it). Journal issue not recorded in the evidence |
| A-7 | Galin et al. 2010 Procedural Generation of Roads (#19) | Anisotropic shortest path; terrain excavated along path; generic road/bridge/tunnel models | **VERIFIED** (page 1) | Q | Abstract: "excavating the terrain along the path and instantiating generic parameterized models"; intro names tunnels and bridges |
| A-8 | OpenVDB FAQ (#21) | Root with dynamic branching, fixed internal nodes, tiles, background value; Apache-2.0 | **VERIFIED** | Q | |
| A-9 | Museth 2013 VDB (#20) | ACM TOG 32(3):27, DOI 10.1145/2487228.2487235 | **VERIFIED** (metadata only) | M | Third-party bibliographic index via search; publisher not opened. No paper content verified |
| A-10 | OGC 3D Tiles 1.1, 22-025r4 (#26) | Approved 2022-12-17 | **VERIFIED** (dates only) | M | HTML exceeded fetch size. Cover details obtained via search: approval 2022-12-17, publication 2023-01-12 |
| A-11 | Kutzner, Chaturvedi, Kolbe 2020, PFG (#2) | Spaces and space boundaries; 17 modules | **PARTIAL** | M | Search snippets: 17 modules, new space concept. The publisher page redirects to authentication (retried in R-001d: same). A gives no volume/pages; snippet gives PFG 88(1):43-61 |
| A-12 | ISO 16739-1:2024 (#5) | IFC 4.3, published March 2024 | **UNREACHABLE** (HTTP 403) | X | |
| A-13 | Arches, Peytavie et al. 2009 (#18) | Material stacks, overhangs/arches/caves, compact | **UNREACHABLE** (HAL bot block; EG diglib 403) | X | |

### 3.2 Track B (13 checked)

| # | Citation (B ref) | Claim in report | Result | Depth | Note |
|---|---|---|---|---|---|
| B-1 | OGC LAS 1.4 Community Standard 17-030r1 [12] | LAS point observations; 30 B record used in §5 | **VERIFIED** | D | "Point Data Record Format 6 contains the core 30 bytes". Supports the 30 B core record only, not compressed size or file overhead. Also supports A's S7, which A gave from memory |
| B-2 | Shade et al. 1998 Layered Depth Images [8] | Multiple samples along each view ray, for rendering | **VERIFIED** | Q | Microsoft Research page: "multiple pixels along each line of sight". The ACM DOI redirected to an auth wall |
| B-3 | Curless & Levoy 1996 [11] | Volumetric range integration; fills gaps with plausible surfaces | **VERIFIED** | Q | "To fill gaps in the model, we tessellate over the boundaries between regions seen to be empty and regions never observed." Supports the method. A sealed portal is B's DEDUCED risk, not a reported result. No licence on page (B says unverified) |
| B-4 | ASAM OpenDRIVE 1.8.1 §10.5 elevation [4] | Longitudinal and lateral profiles | **VERIFIED** | Q | Four methods: elevation, superelevation, shape (deprecated with superelevation), cross-section surface (1.8.0+). Supersession by 1.9.0 is a separate fact taken from the ASAM page (A-5) |
| B-5 | OR-Tools CP-SAT docs [16] | Reports feasible, optimal, infeasible and unknown | **VERIFIED** | Q | B names four outcomes without claiming they are exhaustive. The documentation also lists MODEL_INVALID. That omission is relevant to failure-mode tests, not a contradiction |
| B-6 | OpenUSD PointInstancer [15] | Repeated prototypes with transforms; per-instance IDs | **VERIFIED** | Q | Optional 64-bit `ids` attribute |
| B-7 | 3DGS reference implementation [14] | "Project-specific licence; verify exact permitted uses" | **VERIFIED** | Q | LICENSE.md: Gaussian-Splatting License, **non-commercial research/evaluation only**; commercial use needs Licensor consent. B's wording is accurate but understated. **Flag for R-014/WS14** |
| B-8 | Repository licences: cjio [2], cityjson2ifc [3], esmini [5], OpenVDB [10], OR-Tools [16] | MIT, LGPL-3.0, MPL-2.0, Apache-2.0, Apache-2.0 | **VERIFIED** | M | GitHub API `license.spdx_id` (machine-detected metadata). PDAL reports NOASSERTION; B's "detailed terms unverified" is consistent |
| B-9 | CGAL licence page [9] | GPL/LGPL v3+ by package, or commercial | **VERIFIED** | Q | Kernel/Support LGPL; most algorithms GPL; commercial via GeometryFactory |
| B-10 | Mildenhall et al. 2020 NeRF [13] | Learns density and view-dependent radiance | **VERIFIED** (abstract) | Q | |
| B-11 | CityGML 3.0 [1] (checked via user guide 20-066) | Occupied/unoccupied spaces, boundary sharing, terrain intersection curves | **VERIFIED** (upgraded in R-001d) | D | Guide body text: "Physical spaces ... are further classified into occupied spaces and unoccupied spaces"; "two geometries may reference the same geometry, which is in the boundary of both ... The surface describing the area where both solids touch may be represented only once and it is referenced by both solids"; "the use of topology in CityGML datasets by sharing geometries is optional"; section 7.4.6 "Terrain Intersection Curves". First check was TOC-only |
| B-12 | buildingSMART IfcRoadPart [3] | IFC 4.3 globally identified entities | **UNREACHABLE** (HTTP 403; R-003-1 hit the same) | X | |
| B-13 | USGS 1 m DEM catalogue [6] | 1 m lidar-derived bare-earth DEM | **UNREACHABLE** (HTTP 403) | X | |

Tally: A 9 VERIFIED / 2 PARTIAL / 2 UNREACHABLE; B 11 / 0 / 2; total 20 / 2 / 4. Depth: D 3 (A-1, B-1, B-11), Q 15, M 4 (A-9, A-10, A-11, B-8), X 4.
The first version stated 19/2/5, but its own rows then read 20/2/4. Between versions, A-3 moved down and B-11 moved up, both under the rule in 3.0.

### 3.3 Fabricated or misdescribed citations, and unsourced claims (prominent)

- **Fabricated: none found** in 26 checks. **Seriously misdescribed: none found.**
- **Unsourced claims in track A** (cited as literature in the text, with no row in A §11):
  1. "~7x in a 2024 paper by overlapping authors" (A §6.3, CityJSON size gain). No reference given.
  2. "A later paper by the same group notes that stored material stacks limit precision" (A §3, §4 F3, §6.1 A8, §6.3). No reference given.
     **This is load-bearing** for A's "compactness vs precision" disagreement and for F3's A8 rating.
  3. NanoVDB "(PUBLISHED via NVIDIA page listing; not read)" (A F5). No reference row. Low impact.
  Recommended treatment: downgrade all three to UNVERIFIED until a citation is supplied.
- **Same scan of track B:** every literature statement in B §3 and §6 carries a bracketed reference. Statements without references are labelled
  DEDUCED, HYPOTHESIS or ESTIMATE. The B §6 statement that CGAL's mesh Boolean and Nef operations differ in admissible results is cited [9] but was not in the spot-check sample.
- **Minor inaccuracies and bibliographic gaps (both tracks):** A's Nef "exact arithmetic" wording goes beyond the manual page opened (A-3). B lists four CP-SAT
  outcomes; the documentation lists five. B cites a superseded OpenDRIVE edition. Both tracks omit some bibliographic fields: A gives no volume/pages
  for Kutzner 2020; B gives no venue for Curless & Levoy 1996 or NeRF 2020 and no journal issue for Kerbl 2023. The first version's charge that A's
  val3dity URL returns 404 is withdrawn (A lists the docs root; see A-2).
- **Coverage limit of this check:** UNREACHABLE items (ISO, Arches, IfcRoadPart, USGS) are neither confirmed nor refuted. Most checks rest on reported
  quotations (Q). Only A-1, B-1 and B-11 rest on raw text read by this author.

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
| VDB 1 m | Payload 1.2e6 x 6 x 4 B = 28.8 MB; at S6's 1.5e6 m2 ceiling, payload 36 MB | OK | **Overhead not separated.** A's derivation says "plus tree overhead". The rural ~29 MB equals payload alone. Urban 40-60 MB fits S6 only if tree/label overhead is 4-24 MB (11-67 % of a 36 MB payload). That overhead is unstated, and the rows treat it differently. (The first version called the urban row inconsistent with S6 by area alone. That ignored the overhead A states) |
| VDB 0.25 m | Payload 460.8 MB at 1.2e6 m2; 576 MB at 1.5e6 m2; A's urban 0.7-1 GB | OK | Same: the urban row implies roughly 0.1-0.4 GB unstated overhead at S6's ceiling |
| Point cloud | 300 MB raw, 30-60 MB at 5-10x | OK | LAZ ratio unverified (A says so). 30 B core record VERIFIED (B-1) |
| 3DGS | 236 B; 0.24-2.4 GB | OK | Gaussian count is SPECULATION (labelled) |
| Parametric roads | <= 40 KB urban, <= 4 KB rural | OK, inside the stated bounds | |
| Buildings | 2-6 MB / 0.3-0.9 MB | OK | |
| Planetary | 111.75 TB; 2.27 TB; 4.32 PB; 68.5 PB | OK | Land area figure not re-verified (A says so). B argues extrapolation should be done by stratum |
| **Exec summary "VDB ~15-200x a 1 m heightfield"** | Against compressed 0.5-1 MB: 29-58x (1 m rural) up to 1,920x (0.25 m urban, 960 MB / 0.5 MB). Against raw 2 MB: 14.4x (1 m) to 230-480x (0.25 m) | | **Not reproducible from §5.2 on a single basis.** The lower bound matches only the raw comparison; the upper bound understates the 0.25 m case either way |
| **§5.2 "B-rep on disk within 2-10x of heightfield"** | vs compressed grid: rural 1-4x, urban 10-40x; vs raw 2 MB: rural 0.5-1x, urban 5-10x | | **Not reproducible on a single basis.** Understates urban by up to 4x against the compressed grid |

### 4.2 Track B (§5)

Every row reproduces exactly: 9 MB, 1.1 MB, 0.031 MB, 2.24 MB, x400, 34.1 MB, 24/h^2 MB, 2,400 MB at 0.1 m, 0.32 MB, 4 MB, 236 MB, 300 MB, 0.504 / 2.604 MB, 1.2 / 11.3 MB,
2.13 / 4.53 / 12.5 MB, metadata 0.080 + 0.048 MB, 510 TB, 0.00444 MB. Assumption notes (DEDUCED):
- The 9 MB boundary figure is a **scenario baseline**: a regular 2 m triangulation in float32 with 32-bit indices (36 B/vertex). It is not an upper
  bound relative to adaptive or quantized meshes. At equal fidelity an adaptive mesh may need more vertices where critical geometry needs
  sub-decimetre data (B §5). Quantization trades bytes for error. B excludes container overhead, compression, LOD, indexes, history and shell/graph
  incidence (B §5). B lists these exclusions explicitly. A's tables state some exclusions and leave others implicit (for example, tree overhead size).
- The ground raster (2 m) and the field (1 m voxels) are compared at different resolutions. B states they carry "different errors", but a reader can still compare them by mistake.
- 12 B float32 XYZ needs a numerical coordinate contract (section 1.3).
- A 32-bit index caps a domain at about 4.29x10^9 elements. That is fine per km2 but is a domain-size constraint for WS15/WS16.

### 4.3 Cross-report normalisation (ESTIMATE)

As originally specified, A's 1 m 16-bit raw grid is 2 MB/km2 (10^6 x 2 B) and B's 2 m float32 raster is 1 MB/km2 (250,000 x 4 B). That is 4x the
samples at half the bytes per sample. At a common encoding and pitch the two formulas give the same figure (for example 1 MB at 2 m float32), so they
are consistent. B-rep differs by encoding (A: quantized disk, 10-20 B/vertex; B: raw, ~36 B/vertex) and by vertex count, at unstated fidelity.
**Neither report has a measured byte figure. Merged experiment M10 must replace all of them.** Both tracks should give the same disclosures before M10:
coordinate contract, payload vs overhead (tree, labels, indexes, metadata), and compression basis.

## 5. Experiment reconciliation and merged list

All thresholds below are **PROPOSED. User approval is required before any run. They must not be moved after results are seen** (A §8, B §8).
They are instrument tolerances against synthetic truth, not road-code values. Where the tracks conflict, the merged default takes the stricter
value of each and names the alternative. Neither track proposed "stricter of each". It is a synthesis choice for the user. Where neither track
proposes a value (curvature, twin-carriageway consistency), the item is **report-only** unless the user sets a gate. No value is invented.

### 5.1 Conflict table

| Metric | A | B | Merged PROPOSED default | Alternative for the user |
|---|---|---|---|---|
| Approach position step | <= 0.005 m | <= 0.01 m | <= 0.005 m | 0.01 m |
| Along-travel slope/tangent jump | <= 0.5 % grade jump | <= 0.2 deg | <= 0.2 deg tangent-angle difference, measured as an angle (not converted via grade) | 0.5 % grade jump at the fixture's base grade (= 0.286 deg at 4 %) |
| Curvature continuity (traceability A2) | none | none | report-only (max curvature discontinuity, 1/m) | user sets a gate |
| Clearance | design 5.0 m reproduced within 0.01 m | continuous min >= 4.50 m at 4.55 nominal; no probe certification | Two gates on **two named fixtures** (M1 CL-A, CL-B) | either alone |
| Invalid step/lip to detect | 0.3 m step; 0.05 m deck pierce; 4.0 vs 4.5 m clearance; coincident decks | 0.03 m lip, duplicated owner, inverted shell, solid portal cap, pier in corridor, protrusion, contradictory evidence, missing elevation | Union of all seeded defects; 100 % detected; 0 false flags on clean fixtures; ambiguous fixtures scored separately (M5) | none |
| Wall/rim/overhang error | <= 0.05 m at the vertical face | <= 0.05 m symmetric on wall, rim, overhang | <= 0.05 m symmetric (two-sided) | one-sided |
| Placement contact | <= 0.05 m float/penetration | <= 0.02 m contact; 0 forbidden-region penetrations | <= 0.02 m; 0 forbidden; invalidation and re-evaluation on support edit | 0.05 m |
| Determinism | bit-identical, or a tolerance declared before the run | identical normalized hashes | Both D1 (normalized semantic identity) **and** D2 (raw byte identity of canonical serialization) as gates; derived meshes report-only (M6) | D1 gate + D2 report-only; or A's pre-declared tolerance fallback |
| Thread counts | 1/2/8/32 | 1/8 | 1/2/8/32 | |
| Input permutations | 10 shuffles | required, count unspecified | 10 seeded shuffles (count from A) | |
| Platforms | x86-64 and ARM64 if available | available platforms; report uncovered | x86-64 + ARM64 if available; report gaps | |
| Tile shift | 10 offsets incl. half-cell and a feature on a seam; 3 rebases | 3 tile sizes (125/250/500 m) x 4 origins incl. cuts through portal and bridge interface; coordinate-identical rebase; geodetic wrap/polar | Explicit matrix in M7 | |
| Derived seam tolerance | "declared" (unset) | <= 0.01 m, exact interface identity, no missing or duplicate coverage | <= 0.01 m + B's identity/coverage rules | |
| Storage flag | flag > 10x cheapest family passing E1-E4 **at equal fidelity** (no reject) | frontier of geometry-passing configs only; ceilings later via WS17 | Both; flag informational, at equal fidelity as defined in M10 | |
| Export gate | none; report fractions | schema valid, full crosswalk, <= 0.05 m, loss record | B's gate + A's fraction reporting | report-only (A) |

Provenance of merged defaults (DEDUCED tally): from A, the 5 mm step, the 10x flag, worker counts, ten shuffles and three rebases. From B, 0.2 deg
tangent, 0.02 m contact, 0.01 m derived seam, the 0.05 m export gate and symmetric wall evaluation. Clearance and determinism combine both.

### 5.2 Merged experiment design (PROPOSED; not authorized in Phase 0)

**Common rules** (from B §8, compatible with A §8, made explicit in R-001d):
1. Identical scene descriptions for every candidate. An **independent analytic oracle** (boxes, swept corridors, clipped planes, labelled contacts) gives
   expected values. The oracle is not built from any candidate's representation.
2. Before execution, freeze a **fixture x candidate matrix**, named units, oracle outputs, and the expected outcome of every fault (detect / accept /
   preserve-as-ambiguous). Each metric is marked **gate** (pass/fail) or **report-only**. Changes after results are not allowed.
3. Variants: clean, sparse observation, contradictory and malformed. Every candidate records any companion representation it uses, and that companion
   counts toward its cost. Every candidate gets the same error budget.
4. Gate checks for closed volume, free space and interfaces are representation-neutral. They are evaluated by the oracle on each candidate's resolved
   query answers, not by a shell- or mesh-specific test.
5. **Eligibility is auditable.** A candidate that fails a gate is logged with the failing gate and measured values. It stays in the record and is
   excluded only from the later experiments that require that gate. "Survivor" in the order below means: passed all gates of M1, M2, M4, M5 and M13.

**Candidate set** (union; each cost-relevant variant listed separately; the user prunes):
1. Boundary-first / semantic B-rep (A F1+F4; B semantic graph + B-rep; B's half-edge + CSG row is treated as the same family with a different
   in-memory layout, and its cost is reported separately).
2. H-b: F4 cell complex as authority, with F2 used only as compression for single-valued cells (A).
3. Parametric/constraint authority F1+F8(+F9) with derived terrain (A H-a; B "procedural/constraint authorities").
4. F2 grid alone (control, A §8).
5. F2 TIN + breaklines + exceptions (A).
6. 2.5D raster + one-bit replacement mask + separately owned 3D exceptions, masks and contacts part of ownership (B). Not equivalent to 5: the lattice,
   mask and ownership rule differ.
7. Multi-layer / interval columns (A F3 / H-d; B multi-layer).
8. Labelled sparse field as a complete candidate (B; A §8 "F5 (VDB)").
9. H-c: F2 + sparse F5 exceptions (A).
10. Volume-first with exact boundary overrides at critical interfaces (B hybrids).
11. Analytic implicit authority with labelled operands (B §4, §9). The first version marked it "optional"; that was a synthesis choice. It is now
    listed like the others.
- F6/F7 only as inputs or products (both tracks agree).

#### Obligation map (traceability rows A1, A2, A3, A5, A8/B1, plus A4 and B6)

| Row | Obligation (traceability acceptance draft) | Experiment / fixture | Gate or report |
|---|---|---|---|
| A1 | every clearance >= minimum | M1 CL-A, CL-B, CL-NEG | gate |
| A1 | no two owned drivable surfaces intersect or coincide (legal contacts / declared interfaces excepted) | M1 OV; M5 coincident decks, duplicated owner | gate |
| A1 | deck grade/step within spec | M2 (step); deck max grade | step gate; grade report-only |
| A1 | twin carriageway height consistency | M1 TW | report-only (no proposed value) |
| A2 | continuous surface: position, slope | M2 | gate |
| A2 | curvature | M2 | report-only (neither track proposes a value) |
| A2 | no pad over deck end; no autodrive-blocking step | M2 PAD, STEP | gate |
| A3 | closed bore; open unobstructed portal | M3 CLOSE, OPEN, PATH | gate |
| A3 | terrain-excavation consistent with bore | M3 EXC | gate |
| A3 | identical result regardless of tiling and of process/zoom; portal synchronisation | M7 T-grid, T-offset, T-rebase, T-proc | gate |
| A4 | tube dry below sea level; approach dry; water exclusion validated | M3 WET | gate |
| A5 | no terrain protrusion into any clearance envelope (incl. DSM contamination) | M13 G1 | gate |
| A5 | no step at junctions beyond tolerance | M13 G2, G6 | gate |
| A5 | shortfall handling at underpasses | M13 G3, G4 | gate |
| A5 | roughness kept as a separate attribute | M13 G5 | gate |
| A5 | grading responds correctly to an observation edit | M8 E-A5 | gate |
| A8 | vertical faces without lattice artefacts | M4 | gate |
| A8 | wall meets terrain with no gap/overlap | M4 CONTACT | gate |
| A8 | material and context appropriate | out of scope for geometry trials (WS12 appearance) | not tested here |
| A8 | vegetation contact/embedding | M9 | gate |
| B1 | cliff height/slope recovered where data exists; unknown flagged elsewhere | M5 sparse variants (flag), M12 real sites | flag gate in M5; M12 report |
| B6 | no float/penetration; automatic check | M9 | gate |

#### Experiments

**M1 Stacked interchange geometry/topology** (A-E1, B-1). Fixture: 3 levels, twin carriageways at different heights, branching merge, support
beside lane, deck over deck. Named sub-fixtures:
- CL-A (A): deck-over-deck at 5.0 m designed clearance. Gate: |computed minimum clearance - 5.0| <= 0.01 m.
- CL-B (B): corridor authored at 4.55 m nominal. Gate: continuous minimum >= 4.50 m, computed by a continuous or conservative bounded method.
  Supports are inside the envelope.
- CL-NEG: an obstruction narrower than any probe spacing, inside a corridor. Gate: it must fail. A finite probe set must not certify it.
- OV: Gate: 0 **unapproved** owned-surface intersections or coincidences. Declared shared interfaces and legal contacts pass (B §2).
- TOPO: Gate: exact labelled adjacency and drivable connectivity. TW: twin-carriageway heights vs design, report-only.

**M2 Deck-end / approach continuity** (A-E2, B-1, B §6 A2). Fixtures: 4 % deck meeting ground (A); independent end heights; equal-position slope
fault (positions match, tangent differs above tolerance; B); branching ramp; nearby road at another height (B); 0.3 m step (A) and 0.03 m lip (B) as
invalid fixtures; clean no-pad fixture. Gates on clean fixtures: step <= 0.005 m and tangent-angle difference <= 0.2 deg, evaluated over the full
approach strip (B), not only at the abutment line; 0 terrain occupancy above the designed surface in the approach strip (no pad). Gates on faults:
step, lip and equal-position slope fault all detected. Report-only: curvature discontinuity (1/m).

**M3 Tunnels, portals, sub-sea tube** (A-E3, B-1/2, B §6 A3/A4). Fixtures: short ridge bore with 8 m cover (A), covered cut, open approach, two
identical mouth shapes (B), submerged bore with dry approach and flood barrier (B), thin lining. Gates:
- CLOSE: the closed accounting envelope (bore free space plus **virtual** portal caps) has 0 boundary edges, or the equivalent closed-volume query
  answer for non-mesh candidates. Caps have no physical occupancy or collision.
- OPEN: portal opening area >= design section (A).
- PATH: the design clearance section sweeps continuously through the whole bore, approach to approach, with 0 occupied intersection (B "connectivity
  and continuous clearance"). Kept separate from OPEN.
- EXC: excavation contains bore plus lining; terrain/rock ∩ bore free space = ∅; no void outside the declared excavation beyond 0.05 m.
- Rim: <= 0.05 m symmetric (B §8.1).
- WET: resolved water and dry-exclusion interiors disjoint (nominal operand may overlap). Occupied, dry, wet and unknown queries correct on both sides of the lining.
- Report-only: cover, with provenance.

**M4 Sharp wall / cliff / overhang / thin parapet** (A-E4, B-1, B §6 A8). Fixture: 10 m vertical wall, 2 m overhang, 0.25 m parapet (A). Wall
orientation swept against any lattice: 0, 7, 22.5 and 45 deg (synthesis choice, PROPOSED). Roads at the top and at the foot (B). Gates: <= 0.05 m
symmetric error on wall, rim and overhang faces; overhang present (two surfaces at one xy); parapet present, thickness error <= 0.05 m. CONTACT:
wall-terrain gap or overlap <= 0.05 m at top and foot contacts. Signed clearance at both roads correct. Report-only: storage.

**M5 Negative and ambiguous inputs** (B-2, A invalid fixtures). Three separately scored sets: (a) malformed: every seeded defect from 5.1 must be
detected; (b) clean: every clean fixture accepted, 0 false flags; (c) ambiguous: contradictory tunnel/open-cut evidence and missing design
elevation. All contributing claims and any unresolved outcome are preserved. No default-zero properties. These cases are not scored as defect or
clean. Sparse-observation variants must flag unknown where data does not support a value (B1). Full confusion matrix per candidate and defect class.

**M6 Determinism** (A-E6, B-3). Fixtures M1, M3 and M13. Workers 1/2/8/32; 10 seeded input shuffles; x86-64 and ARM64 where available, with
uncovered combinations recorded.
- D1 (gate): normalized semantic identity. Hash over canonical normalized records of geometry (in the declared frame, after canonical vertex order,
  face orientation and start vertex), feature/owner IDs, properties and topology (B §8.3). Applies to conflict output too.
- D2 (gate in merged default): raw byte identity. Hash over the canonical serialized authoritative artifact bytes as written (A §8).
- Hash algorithm, normalization and serialization are frozen in the manifest before the run.
- Derived meshes: report-only, unless the user upgrades them. Any fallback tolerance must be approved before the run and must name the comparison it relaxes.

**M7 Tile-shift / rebase / geodetic invariance** (A-E7, B-3). Matrix (synthesis choice, PROPOSED):
- T-grid: tile sizes {125, 250, 500 m} x origins {aligned; cut through portal; cut through bridge interface; feature exactly on a seam} = 12 runs.
- T-offset: at 250 m, A's 10 offsets: zero, half-tile, on-seam, and 7 seeded random offsets. For sampled candidates, add a half-sample-pitch offset.
- T-rebase: 3 coordinate-identical rebases x 3 tile sizes at the aligned origin = 9 runs, with a fixed reference transform.
- T-proc: the M3 tunnel fixture resolved in separate processes and at different LOD/zoom requests. Portal geometry must be identical.
- T-geo: antimeridian and polar fixtures, report-only until the R-015 frame contract exists.
- Gates: D1 hash identical across all T-grid, T-offset, T-rebase and T-proc runs; derived seams <= 0.01 m in the common frame; exact interface identity; no missing or duplicate coverage.

**M8 Incremental edit locality** (A-E8, B-4). The dependency footprint F is computed from the declared dependency graph and frozen **before** any rebuild is observed.
- Local edits: deck +0.5 m (A), add wall (A), deck observation change (B), portal profile change (B). Gates: incremental equals clean build (D1 and D2,
  including conflict and provenance output); 0 authoritative chunk byte changes outside F; after revert, output bytes equal the original build.
- E-A5: alter one road observation and inject DSM contamination near a grade separation (B §6 A5). Gate: incremental equals clean build. The
  influence set is reported and compared with exact dependencies.
- Coupled cross-domain edit (B): a propagation/equivalence test. Gate: incremental equals clean build. Changes outside the nominal footprint are
  **reported, not failed**, because legitimate network propagation is an outcome to measure (B §8.4).
- Report-only: rebuilt area, runtime, bytes rewritten, worst amplification.

**M9 Placement and support binding** (A-E9, B-2, traceability B6). 10^5 random placements (seed declared). A 10 m slot near a tunnel portal
modelled on the Wabash case (traceability B6 row, BNE-reported; synthetic analogue). A 1-2 m rowhouse case (traceability B6 validation line;
synthesis addition). A post-excavation edit. The affected placement set is defined before the run. Gates: contact <= 0.02 m on the intended
eligible owned surface; 0 forbidden penetrations; 100 % of placements on an edited support invalidated and re-evaluated against the correct surface,
with no stale binding to a nearby surface.

**M10 Storage and economics by stratum** (A-E5, B-5). Strata: A's 8 environment types plus deep ocean (B). Sweeps: sample/trim tolerance and
instance density (B §8.5). Eligibility: configurations passing all gates of M1, M2, M4, M5 and M13 at the frozen tolerances. **Equal fidelity**
means the same pass set at the same tolerances. Frontier: eligible configurations only. Excluded configurations are logged with their failing gate,
and their costs are kept as report-only. Report: raw and compressed authoritative bytes, lineage/history, derived bytes, companion bytes, peak RAM,
compile time, edit p50/p95, decode cost. Flag: > 10x the cheapest eligible family at equal fidelity (informational, not rejection).

**M11 Export / interop** (A-E9, B-5). Targets: CityJSON / CityGML 3.0, IFC 4.3, OpenDRIVE (one pinned edition), 3D Tiles 1.1. CityGML 3.0 is
added by this synthesis beyond A-E9 (A §7 lists it as a target); version and profiles need approval. Gates per advertised profile: schema valid;
complete crosswalk; <= 0.05 m on critical surfaces; machine-readable loss entry for every unsupported required property/relationship. Import side:
properties and provenance checked on re-import. Report-only: fractions preserved per format (A).

**M12 Real reference sites**, only after the synthetic gates, and only where reference data and reuse rights are verified (R-014). Site to
obligation map (traceability): Almondsbury, Four Level (A1); I-405, Nordschleife, Four Level (A2); Stuttgart, Elbtunnel, Fort McHenry, Burnley (A3/A4);
BR-381 and an underpass-shortfall site (A5; traceability says Phase 2 must name these); Stelvio, McGraw-Graben (A8/B1); Wabash (B6). Reference-quality
gates, rights and missing-truth treatment are fixed before comparison. Uncertainty and missing truth are reported separately.

**M13 Grading beside/under other roads (A5)** (added in R-001d; from traceability A5 and B §6 A5; synthetic). Fixtures and gates:
- G1 DSM contamination: motorway under a grade separation. The terrain observation carries an injected pad and a forest-edge bump (synthetic, in
  the 20-38 % bump range reported in traceability A5). Gates: 0 terrain protrusion into any clearance envelope (continuous test); every height
  taken from the contaminated input carries a "DSM, uncorrected" or corrected-with-lineage provenance flag.
- G2 Junction steps (BR-381 type): a road split at every connector. Gates: step <= 0.005 m and tangent-angle difference <= 0.2 deg at every junction.
- G3 Underpass dip/shortfall: a local-road overpass where available length cannot reach required clearance at design grade. The expected outcome is
  declared before the run (dip by declared rule, or explicit shortfall). Gates: continuous minimum clearance met, or shortfall flagged with
  magnitude, in 100 % of cases; 0 false shortfall flags on a clean fixture.
- G4 Coarse-data rail underpass (traceability A5): same gates as G3.
- G5 Roughness: a roughness attribute set on a road. Gate: changing roughness changes no authoritative geometry (D1 hash unchanged) and is stored as a separate attribute.
- G6 Side-road warp: a side road joins a main road. Gate: main-road profile deviation from design <= 0.005 m (the A2 "neighbour outvotes owner" root cause).

**Order:** M1/M2/M4/M5/M13 first (cheap, synthetic, eliminate misfits); then M3, M6, M7 on survivors (defined in common rule 5); then M8, M10; then
M9, M11; M12 last. Failed candidates stay in the log with their failing gate.

## 6. Unresolved questions and cross-system dependencies

### 6.1 Unresolved (merged from A §10, B §10 and this synthesis)

1. Tolerance values in section 5 (user decision). Is "stricter of each" acceptable? Should D2 raw byte identity be a gate or report-only?
2. Curvature (A2) and twin-carriageway consistency (A1): set a gate or keep them report-only?
3. Planetary role of a full volumetric field: both tracks put it into synthetic trials. A recommends sparse exceptions or caches on ESTIMATE cost;
   B defers to measurement. Only M10 at equal fidelity can settle the cost question.
4. Is F9 constraint solving reproducible enough for R-DET, and does network coupling defeat incremental rebuild (A Q2; B A5 row)?
5. Cost of exact or robust Booleans at city scale: no measurement exists in either track.
6. Can per-property provenance stay compact on re-trimmed faces and at voxel mixing boundaries (B Q1; A provenance-overhead row is ESTIMATE only)?
7. Do CityGML 3.0 or IFC 4.3 already provide adequate lineage and identity? CityGML geometry sharing is optional (B-11). CityJSON's ~6x saving partly comes from dropping per-polygon IDs (A-1). Both bear on O3.
8. How does OGC CDB handle stacked and overlapping features (A Q5; not checked by either track)?
9. Layer-count statistics per environment type, which drive F3/H-c cost (A Q6).
10. Supply citations for A's three unsourced claims (section 3.3), or remove them.
11. Failure behaviour of the authoritative store: partial writes, crashes, reused IDs, stale versions. Neither track covers it.
12. Both tracks should give the same disclosures before M10: coordinate contract, payload vs overhead, compression basis (section 4.3).

### 6.2 Cross-system interfaces (stated only; R-003 and R-015 are in progress)

- **R-003 transport → representation.** Alignment parameterization: reference line, plan geometry, elevation, superelevation, cross-section surface (OpenDRIVE 1.9.0
  per R-003-1). Lane topology and junctions. Clearance envelopes. Ownership of the road surface vs terrain at abutments (A2). Supplies F8/F9 parameters and the
  M1/M2/M8/M13 fixtures. Open: which OpenDRIVE edition to pin.
- **R-015 geodesy/indexing → representation.** Numerical coordinate contract: local frame or fixed point, extent and rounding (needed for 12 B vertices and exact
  predicates; section 1.3). Solve-domain partition scheme (candidates in R-015-1: S2, H3, HEALPix, DGGS), kept separate from delivery tiles. Dynamic datum and epoch.
  Geoid or vertical datum for the nominal water surface (A4). Antimeridian and polar fixtures for M7.
- **R-014 licensing.** 3DGS reference code is non-commercial (B-7). CGAL algorithms are mostly GPL. Real-site data rights for M12.
- **WS16 compile.** Canonical serialization, normalization and hash inputs (D1/D2), tie rules, content addressing; owner of the M6/M8 harnesses.
- **WS17 storage.** Replaces sections 4-5 estimates with M10 measurements; sets deployment ceilings.
- **WS20 validation.** Owns the conflict validator and the independent oracle. The validator applies owner/interface semantics (designed shared
  interface vs independently claimed coincident patches, legal contacts) equally to every candidate through the oracle. val3dity is one PUBLISHED
  geometric precedent for solids. It does not define the project's ownership semantics.

## 7. Recommendations supported by evidence

- No architecture is recommended. **Insufficient evidence** to rank families. Both tracks and this synthesis agree on that, under a shared framing.
- (DEDUCED) Before M1-M13, fix the coordinate contract and vertical quantization with R-015. Both tracks' byte estimates depend on them.
- (DEDUCED) Treat A's executive-summary ratios (15-200x; B-rep within 2-10x) as superseded by the recomputed ranges in section 4.1. Treat B's 9 MB and
  related figures as scenario baselines, not bounds. M10 measurements replace both.

## 8. Primary sources opened for this synthesis (accessed 2026-12-03)

| Source | URL | Outcome |
|---|---|---|
| Ledoux et al. 2019 CityJSON | https://arxiv.org/abs/1902.09155 ; https://arxiv.org/pdf/1902.09155 | Full text, compression sections read as raw text (`pdftotext`; re-read in R-001d) |
| val3dity docs 2.7.0 | https://val3dity.readthedocs.io/2.7.0/errors/ ; https://val3dity.readthedocs.io/2.7.0/definitions/ | Reported quotations (definitions re-fetched in R-001d) |
| CGAL Nef_3 manual | https://doc.cgal.org/Manual/latest/doc_html/cgal_manual/Nef_3/Chapter_main.html | Reported quotations (re-fetched in R-001d) |
| Shewchuk robust predicates page | https://www.cs.cmu.edu/~quake/robust.html | Reported quotations (re-fetched in R-001d) |
| ASAM OpenDRIVE page | https://www.asam.net/standards/detail/opendrive/ | Read |
| Kerbl et al. 2023 | https://arxiv.org/abs/2308.04079 | Abstract |
| Galin et al. 2010 | https://perso.liris.cnrs.fr/egalin/Articles/2010-roads.pdf | Page 1 |
| OpenVDB FAQ | https://www.openvdb.org/documentation/doxygen/faq.html | Read |
| Museth 2013 | bibliographic indexes via web search (e.g. https://researchr.org/publication/Museth13/bibtex) | Metadata |
| 3D Tiles 1.1 | https://docs.ogc.org/cs/22-025r4/22-025r4.pdf (cover details via search) | Dates |
| Kutzner et al. 2020 | https://mediatum.ub.tum.de/1551928 and search snippets; https://link.springer.com/article/10.1007/s41064-020-00095-z (auth redirect, R-001d) | Partial |
| ISO 16739-1:2024 | https://www.iso.org/standard/84123.html | 403 |
| Arches | https://hal.archives-ouvertes.fr/hal-01250530 ; https://diglib.eg.org/handle/10.2312/CGF.v28i2pp457-467 | Blocked / 403 |
| LAS 1.4 R15 | https://docs.ogc.org/cs/17-030r1/17-030r1.pdf | Raw text (`pdftotext`; PDRF 6) |
| Shade et al. 1998 | https://www.microsoft.com/en-us/research/publication/layered-depth-images/ | Abstract |
| Curless & Levoy 1996 | https://graphics.stanford.edu/papers/volrange/ | Abstract |
| OpenDRIVE 1.8.1 §10.5 | https://publications.pages.asam.net/standards/ASAM_OpenDRIVE/ASAM_OpenDRIVE_Specification/v1.8.1/specification/10_roads/10_05_elevation.html | Read |
| CP-SAT | https://developers.google.com/optimization/cp/cp_solver/ | Read |
| OpenUSD PointInstancer | https://openusd.org/release/api/class_usd_geom_point_instancer.html | Read |
| 3DGS licence | https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/LICENSE.md | Read |
| GitHub licences | `gh api repos/<owner>/<repo>` for cjio, cityjson2ifc, esmini, PDAL, openvdb, or-tools | SPDX ids |
| CGAL licence | https://www.cgal.org/license.html | Read |
| NeRF | https://arxiv.org/abs/2003.08934 | Abstract |
| CityGML 3.0 user guide | https://docs.ogc.org/guides/20-066.html | TOC in first check; body text read as raw text in R-001d (downloaded, tags stripped). 20-010 PDF exceeded the 10 MB fetch limit |
| IfcRoadPart | https://standards.buildingsmart.org/IFC/RELEASE/IFC4_3/HTML/lexical/IfcRoadPart.htm | 403 |
| USGS 1 m DEM | https://data.usgs.gov/datacatalog/data/USGS%3A77ae0551-c61e-4979-aedd-d797abdcde0e | 403 |

Licence of these documents: not assessed (this synthesis only reads them). Legal readings are not advice; confirm through R-014/WS14.

## 9. Residual-bias check (R-001d)

How the revision was checked for bias toward track A (same family as this author). DEDUCED; a self-check cannot replace a review from another family.
1. **One verdict rule for both tracks** (3.0), applied to all 26 rows. Net change: one A row down (A-3) and one B row up (B-11). Re-fetching was
   limited to verdicts that had been contested: four A rows and one B row. UNREACHABLE rows (two per track) were treated alike: not retried.
2. **The same scans were run on both tracks:** unsourced literature claims (3.3) and missing bibliographic fields (both have some). A criticism of A
   (val3dity URL) was withdrawn when the evidence did not support it.
3. **Each position in B's own terms.** Each B position is restated from its own text with section reference: full field as a complete candidate,
   ownership semantics, determinism manifests, stratum extrapolation, analytic implicit candidate. Wording that ranked one track over the other was
   removed from comparison tables ("richer", "stricter", "demotes", "stale").
4. **A's solid-validator framing removed.** It no longer drives the conflict claim (2.3), the WS20 interface (6.2) or the closed-volume gates
   (common rule 4). Exact predicates are credited at component scope only.
5. **Defaults by provenance** (5.1 tally): not weighted toward A. Where neither track supplies a value, nothing is invented.
6. **Remaining risk:** the obligation map, the M7 matrix and the M13 fixture details are synthesis choices by a Claude-family author. They should be
   reviewed by a non-Claude reviewer together with the threshold approval.

## Revision log

- 2026-12-03, R-001c: first version.
- 2026-12-03, R-001d: responds to T-008-01..07 (see `reviews/R-001d-responses.md`).
  - Citation tally corrected to 20/2/4, with an explicit verdict rule and a separate evidence-depth column. A-3 changed to PARTIAL and B-11 to
    VERIFIED after same-day re-checks. A-1 and A-2 kept VERIFIED on new text evidence. The val3dity 404 charge was withdrawn.
  - val3dity credited for geometric checks only. Exact predicates restated at component scope. WS20 made representation-neutral.
  - F5 framing corrected: A §8 includes F5. The candidate list now has each variant separately, including H-b, B's raster+mask, volume-first, and analytic implicit (no longer optional).
  - M13 (A5 grading) added. M2 now has curvature (report-only), the equal-position slope fault, the full strip and a clean no-pad check. M3 now has
    a continuous open path and excavation consistency. M4 dimensions restored. Obligation map added.
  - Decision rules made explicit: separate clearance fixtures; D1/D2 determinism objects; M7 matrix; M8 local vs coupled edits; M10 equal fidelity and eligibility; auditable exclusions.
  - VDB overhead, lattice-bound, coordinate-frame and normalisation wording corrected. Slope compared as an angle.
  - Source counts rebuilt by document and by family.
  - Residual-bias check added (section 9).
