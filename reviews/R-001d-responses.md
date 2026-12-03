# R-001d responses to T-008 (review of R-001c)

- Responder: claude-opus-5-5 (Claude family; same family as R-001a and R-001c). Date 2026-12-03.
- Inputs: `AGENTS.md`, `reviews/T-008-verdict.md`, `research/reports/R-001c-comparison.md` (first version), `R-001a-representation.md`,
  `R-001b-representation.md`, `requirements/traceability.md` rows A1, A2, A3, A5, A8, B1 (and B6 for the Wabash provenance).
- Same-day re-checks of primary sources: CityJSON PDF (raw text via `pdftotext`), val3dity 2.7.0 definitions, CGAL Nef_3 manual and Shewchuk page
  (web-fetch extracts), CityGML user guide 20-066 (downloaded HTML, tags stripped, read as raw text), and Kutzner 2020 (auth redirect, failed).
  Downloads went to separate scratchpad directories. Nothing was executed from them.
- Revised report: `research/reports/R-001c-comparison.md` (edited in place; "Revision log" at the end). All thresholds remain PROPOSED. No architecture decision.
- **Counts — main findings T-008-01..07: 7 ACCEPT, 0 PARTIAL, 0 DISPUTE.** Sub-items in T-008's cross-check tables: 2 DISPUTE (A-1, A-2 compound
  verdicts, on new evidence), 1 PARTIAL (A-4), all others ACCEPT (section 8 below).

Notation: A, B and C are line references into R-001a, R-001b and the *first* version of R-001c (as in T-008). T is traceability.md. "C′ §x" is a
section of the revised report.

## 1. T-008-01 (citation tally, evidence depth): ACCEPT

Verification. I recounted the first-version rows. Track A: A-1..A-10 are labelled VERIFIED (including the qualified variants "in substance",
"bibliographic", "cover via search"), A-11 PARTIAL, A-12/13 UNREACHABLE. Track B: B-1..B-10 VERIFIED, B-11 PARTIAL, B-12/13 UNREACHABLE. That is
20/2/4. C16 stated 19/2/5, an arithmetic error. C137's "primary sources opened" was also inaccurate: A-9 rests on a third-party bibliographic index
("bibliographic indexes via search; publisher not opened"), and A-10 rests on cover details obtained via search.

Change (C′ §0.1, §3.0-3.2):
- An explicit rule: VERIFIED only when every substantive subclaim is supported. Bibliographic fields not shown are noted, not downgraded.
- A separate depth column: D = direct raw text, Q = reported quotation (web-fetch extract through a summarizing model), M = metadata/snippet, X = failed.
- Applying the rule, with same-day re-checks:
  - A-3 → PARTIAL. The Nef_3 page "only recommends exact kernels. It never states that Nef_polyhedron_3 requires or uses exact arithmetic." Quoted
    text: "We recommend the use of the Cgal kernels"; "The Exact_predicates_exact_constructions_kernel uses filtering". A's claim was "its
    implementation uses exact arithmetic to avoid floating-point failures".
  - B-11 → VERIFIED (raw text of 20-066): "two geometries may reference the same geometry, which is in the boundary of both ... The surface describing
    the area where both solids touch may be represented only once and it is referenced by both solids". Also: "Physical spaces ... are further
    classified into occupied spaces and unoccupied spaces"; and the section heading "7.4.6. Terrain Intersection Curves".
  - A-1 and A-2 stay VERIFIED on new text (section 8).
- Result: **20 VERIFIED / 2 PARTIAL / 4 UNREACHABLE** (A 9/2/2; B 11/0/2). Depth: D 3, Q 15, M 4, X 4.
- C137's heading is now "Citation spot-checks (26; accessed 2026-12-03)".

## 2. T-008-02 (val3dity and exact-predicate scope): ACCEPT

Verification.
- A84 calls val3dity "a working, open precedent for *automatic ownership-conflict detection*". The re-fetched definitions support geometric checks
  only. CompositeSolid: "their interior should not overlap" and "their union should form one Solid". Aggregates: members "can overlap or be
  disconnected". Validating a MultiSolid "simply means that each Solid is validated individually". val3dity "can validate these with a user-defined
  tolerance" to "ignore small overlaps/gaps". It has no owner or interface semantics. Its tolerance option conflicts with a zero-unapproved-overlap gate.
- B does address ownership. B28: "A designed contact can share an interface while two independently claimed coplanar patches over the same physical
  area raise a conflict." B46: "Separate clearance, intersection and coincident-patch tests are required across shells." B84: "Explicit
  meshes/B-reps can be individually valid while one deck intersects a soffit or support ... Distinguish declared junctions and shared interfaces from
  overpass contact." C84's "B gives no precedent for automatic ownership-conflict detection" was literally true (B cites no tool) but understated B.
- Exact predicates. A399-400: "Exact predicates (Shewchuk) solve predicate consistency but not constructed coordinates; constructions need a
  rounding/snapping policy". The Shewchuk page also conditions correctness: "This code will not work correctly on a processor that uses extended
  precision internal floating-point registers ... unless the processor is configured to round internally to double precision." B42 requires "frozen
  input and transform manifests, versioned algorithms, deterministic tie rules and canonical serialization". B49 requires "robust predicates,
  explicit coplanar tie rules". C131 ("Exact predicates make conflict detection order-independent") overstated A's component evidence.

Change:
- C′ §2.3 splits the conflict row in two: "open validator checks geometric non-overlap of solids" (single-track PUBLISHED, geometric scope) and
  "project ownership-conflict detection" (insufficient evidence; B specifies semantics, A specifies one owner per face).
- The predicate row is restricted to component scope, with the platform condition. The whole-pipeline requirements of both tracks are tested in M6.
- C′ §1.1 determinism row now credits B's controls. C′ §1.4 silent-in-B rows are reworded.
- C′ §6.2 WS20 is representation-neutral. C′ §5.2 common rule 4 makes closed-volume, free-space and interface gates oracle-based for every candidate.

## 3. T-008-03 (F5 framing, candidate variants, analytic implicit): ACCEPT

Verification.
- A447-448: "Candidate sets per experiment: F1+F8 (feature/parametric), F2 grid, F2 TIN+breaklines, F3, F4, F5 (VDB), and at least hybrids H-a and
  H-c." A473: "F5 should be evaluated only as sparse exceptions or derived caches" (ESTIMATE, cost). So A does include a full F5 in its synthetic
  trials, and A's §8 and §9.4 are in tension. C5 ("A drops a full volumetric field on cost") and C54 ("A demotes the full volumetric candidate before
  measuring it") misstated A.
- C258-260 also merged B's "ground plus replacements" (B47: raster + mask + separately owned exceptions) with A's TIN + breaklines.
- C258-260 omitted A's H-b (A267-268) and B's volume-first-with-boundary-overrides hybrid (B55: "A volume-first alternative uses exact boundary
  overrides at critical interfaces").
- C258-260 marked analytic implicit "optional", although B114 says "Test analytic/procedural/constraint authorities on the same queries".

Change:
- C′ §0.5 and §1.2 now separate synthetic trial eligibility (not in dispute) from the planetary recommendation. A's internal tension is stated.
- C′ §5.2 lists 11 variants separately. Non-equivalence is stated (raster+mask vs TIN). Half-edge+CSG is documented as the same family as F4, with
  separate cost reporting. The "optional" label is withdrawn and identified as the earlier synthesis choice.
- Common rule 3 gives every candidate the same oracle and error budget. C′ §6.1 Q3 is reframed.

## 4. T-008-04 (A5 grading gate; M2 curvature and pad; M3 continuous opening): ACCEPT

Verification.
- T92-95 (A5): acceptance draft "no terrain protrusion into any clearance envelope; no step at junctions beyond tolerance TBD; shortfall handling at
  underpasses validated; roughness kept as a separate road attribute". Validation: "Phase 2 must name specific grading fixtures (BR-381 junction
  steps (S74), motorway-under-grade-separation, underpass dip/shortfall ..., coarse-data rail underpass)".
- B88: "Inject DSM contamination and alter one road observation. Compare influence and exact dependencies against a clean rebuild."
- First-version M5/M8 covered one protrusion and one deck observation only.
- T61 (A2): "position, slope, curvature"; "no pad over deck end". B85: "an equal-position slope discontinuity ... Verify the interface and the full approach strip."
- T72 (A3): "open unobstructed portal, terrain-excavation consistent with bore". B86: "Test connectivity and continuous clearance plus closed-volume
  accounting with nonphysical caps." First-version M3 had opening area and boundary edges only.

Change (C′ §5.2):
- New **M13** (G1 DSM contamination with provenance flag; G2 junction steps; G3 underpass dip/shortfall with a pre-declared expected outcome; G4
  coarse-data rail underpass; G5 roughness as a separate attribute with an unchanged D1 hash; G6 side-road warp).
- M8 E-A5 covers the observation edit.
- M2 adds the equal-position slope fault, full-strip evaluation and a clean no-pad gate. Curvature is **report-only**, because neither track proposes
  a value, and it is listed as user question Q2 rather than given an invented number.
- M3 adds PATH (continuous swept clearance) separate from OPEN (area), and EXC (excavation consistency), with virtual caps defined.
- M4 restores A's 10 m / 2 m / 0.25 m and adds wall-terrain CONTACT. Material/context is scoped out to WS12 and vegetation contact to M9.
- An obligation map ties every A1/A2/A3/A5/A8/B1 (plus A4, B6) acceptance item to a fixture and to gate or report-only.

## 5. T-008-05 (implicit decision rules): ACCEPT

Verification.
- A452 (5.0 m ±0.01 m) and B104 (4.55 m nominal, ≥4.50 m continuous) are different fixtures. First-version M1 said only "Clearance per 5.1".
- A457 "bit-identical" and B106 "identical normalized ... hashes" are different comparison objects. C243 picked one without saying so.
- C247's "union" left run coverage undefined.
- C271's "0 hash changes outside the provable dependency footprint" would fail legitimate coupled-edit propagation, which B107 treats as an outcome ("long network propagation is an outcome to measure").
- A456's flag says "at equal fidelity"; C273 dropped it.
- C277 "on survivors" was undefined.

Change (C′ §5.2):
- Common rules 2 and 5: frozen fixture x candidate matrix, units, oracle outputs and fault expectations; gate vs report-only marked; auditable
  eligibility, with failed candidates logged; "survivor" defined.
- M1 has CL-A, CL-B and a CL-NEG sub-probe obstruction.
- M6 defines D1 (normalized semantic hash, inputs listed) and D2 (raw bytes of the canonical serialization). Hash, normalization and serialization are
  frozen in the manifest. The merged default gates both, and the alternative is offered (C′ §5.1, §6.1 Q1).
- M7 is an explicit matrix (12 + 10 + 9 runs, plus T-proc and T-geo) and adds process/zoom portal synchronization (T72).
- M8 separates local edits (byte identity outside a pre-frozen footprint; revert equals original) from coupled edits (equivalence gate; propagation reported).
- M10 restores and defines "equal fidelity", names the eligibility gates, and keeps excluded configurations' costs as report-only.

## 6. T-008-06 (VDB overhead, lattice upper bound, frame): ACCEPT

Verification.
- A304: "1.2x10^6 x 6 x 4 B; plus tree overhead". At S6's 1.5x10^6 m2 the payload is 36 MB (recomputed), so urban 40-60 MB is consistent if
  overhead is 4-24 MB. C203's area-only inconsistency claim ignored the overhead A states. What remains valid is narrower: the rural ~29 MB equals
  payload alone, while urban apparently includes overhead, and the overhead size is unstated.
- C217's "upper bound" has no equal-fidelity argument. B59 says "Critical geometry may require sub-decimetre data" and lists excluded costs. B63 says
  "Trim/spline or adaptive ground encoding trades these counts against operation costs and error".
- Frame: B59 says "One local patch" (a domain extent), B98 "freeze transforms", B106 "in a common frame ... fixed reference transform". None of these
  is a numerical coordinate contract, and A gives none either (A436, A480). C72's "B does not state it" was too strong.

Change:
- C′ §4.1 VDB rows separate payload from overhead. C′ §4.2 calls B's 9 MB a scenario baseline.
- C′ §1.3 states the frame wording of both tracks and gives float32 spacing by magnitude against the error budget: under 16,384 m from origin for
  ≤0.5 mm rounding, a stated 1/10-of-5 mm choice.
- C′ §4.3 and §6.1 Q12 ask both tracks for the same disclosures.
- Also fixed, from T-008's arithmetic table: C224's "rescaled to B's basis" wording (C′ §4.3), and the slope conversion's dependence on base grade.
  At 4 %: 0.5 % = 0.2860 deg; 0.2 deg = 0.3497 %. C′ §5.1 now compares angles directly.

## 7. T-008-07 (counts and units): ACCEPT

Verification. C119 names Kutzner, ISO, OSArch, AEC, TUM, "OGC CDB 1.2 and the CDB page", val3dity, Hachenberger, Bruderlin, Shewchuk, Arches,
Galin, Museth, Laine & Karras, Frisken, Müller, COPC. That is 18 documents with CDB counted twice. ISO 16739-1 (A #5) is also in the shared IFC row
C112. I found the same overlap for OSArch, AEC and TUM (A #6-8, also in C112). The B list (C121) likewise included same-family documents (20-066,
cjio, IfcRoadPart, cityjson2ifc, esmini, 3DGS repository), and C122 bundled VISION.md/REQUIREMENTS.md into one item, even though A also uses REQUIREMENTS.md (A417).

Change (C′ §2): defined *document* and *source family*. Rebuilt 9 shared families and unique families: A 10 families / 11 documents; B 9 families.
Same-family documents (Kutzner vs 20-010, Museth vs OpenVDB FAQ, Hachenberger vs CGAL Nef, IFC secondary pages vs IFC) are marked not independent.
Arches and Galin share authors.

## 8. T-008 cross-check table and even-handedness notes

| Item | Response | Evidence |
|---|---|---|
| A-1 "partial for compound claim; no corroboration for integer coordinates" | **DISPUTE** (new evidence) | CityJSON raw text: "If we compare CityGML files without any spaces or carriage returns to the CityJSON files (integer coordinates), the average compression factor is about six"; "the compression obtained by encoding the vertices in integers ... can also be significant." The polygon-ID loss is the paper's reason (4), quoted directly. T-008's point was right on the first record. The record now supports VERIFIED |
| A-2 "partial; MultiSolid permission inferred; URL provenance" | **DISPUTE** on the verdict, **ACCEPT** on URL | Aggregates' members "can overlap or be disconnected" (definitions page, reported quotation), so the subclaim is supported, not inferred. A505 lists the docs root. The 404 path was one tried by C, not A's URL. C184's charge is withdrawn |
| A-3 partial in record | ACCEPT | See section 1 |
| A-4 algorithm scope / cross-platform determinism not substantiated | **PARTIAL** | Scope now supported: adaptive, orientation and incircle, "do only as much work as necessary to guarantee a correct result". Cross-platform determinism is A's DEDUCED relevance (A91), and the page conditions it on rounding mode. Recorded in C′ §2.3 and §3.1 |
| A-9 metadata only | ACCEPT | Depth M |
| B-1 30-byte core only | ACCEPT | Note added |
| B-3 distinguish method from portal risk | ACCEPT | C′ §2.3, §3.2 |
| B-4 supersession from separate check | ACCEPT | Note added |
| B-5 omission, not contradiction | ACCEPT | C′ §3.2, §3.3 |
| B-11 partial justified at TOC depth | ACCEPT at that depth; now upgraded on raw text | Section 1 |
| C245 should note B specifies permutations | ACCEPT | C′ §5.1, §1.4 |
| Uneven benefit of doubt (C144 vs C171) | ACCEPT | One rule now applies to both (C′ §3.0). Net change A-3 down, B-11 up |
| Criticism density | ACCEPT as framed (different defect types) | Same scans now run on B (C′ §3.3). A criticism withdrawn where unsupported |
| M1-M12 audit rows | ACCEPT | Incorporated in C′ §5.2 (Wabash provenance: traceability B6 row, BNE-reported, T213/T218) |

## 9. Residual-bias check (how)

1. **One rule, applied to all 26 rows.** I listed which rows moved (A-3 down, B-11 up). Re-fetches were limited to contested verdicts (four A, one
   B). UNREACHABLE rows on both sides were not retried.
2. **Symmetric scans.** Unsourced literature claims: three in A, none found in B. Missing bibliographic fields: present in both, and both now
   reported. I withdrew the val3dity URL criticism of A, where my own evidence did not support it.
3. **Own-terms restatement.** For each B position I quoted or cited B's own section (B28, B42, B46, B49, B55, B59, B74, B84-88, B104-108, B114). I
   removed ranking adjectives from the comparison tables ("richer", "stricter", "demotes", "stale") in both directions.
4. **Framing audit.** I traced where A's solid-validator framing had shaped conclusions (2.3, WS20, gates) and replaced it with representation-neutral
   oracle checks. I also checked the "silent in B" table for entries that were deliberate B choices (planetary totals, literature tensions) and moved them out.
5. **Defaults provenance tally** (C′ §5.1): stated explicitly. No value was invented where neither track proposed one.
6. **Limits.** This is a same-family self-check. The new synthesis content needs review by a non-Claude reviewer before threshold approval: the
   obligation map, the M7 matrix, the M13 fixtures and the D1+D2 default. Process note: I wrote no handoff checkpoint, because this assignment
   allowed edits to these two files only.
