# T-006 independent reviewer verdict

**DEDUCED — CHANGES-REQUIRED.** Three findings: one High, two Medium. Four of the five requested prior findings are resolved at the textual level. T003-02 remains open on citation accuracy and evidence labeling (T58, T112, T178, T187–205, T407–408; R21–30).

Evidence key: S = requirements/source/worldgen-hard-list-1202.md, T = requirements/traceability.md, R = reviews/T-003-verdict.md, A = reviews/T-004-responses.md, V = reviews/T-001-verdict.md, G = AGENTS.md. Line numbers refer to the reviewed files. Source statements are checked as historical reports.

## Closure of T003-01 through T003-05

| Prior ID | Result | Evidence |
|---|---|---|
| T003-01 | DEDUCED — Resolved | E7 accurately gives the scope of the design-note requirement and the trigger for reassessment. F10 cites rule 9 and the separate owned-PID requirement. Effectiveness remains UNVERIFIED, and F10 retains its conformance exemption (R21; G19, G31–34; T396–398, T413). |
| T003-02 | DEDUCED — Open | B2 now reports the lag/flicker sequence faithfully and E5 explicitly labels the proposed readiness explanation HYPOTHESIS (S136–139, S258–263; T175–178, T375–376). Assertion-level support and labeling remain incomplete, despite the author’s closure claim (R22; A10, A80; findings below). |
| T003-03 | DEDUCED — Resolved | A5 treats the wide corpus as a general baseline and names separate grading cases for fixture development, including BR-381 junction steps and underpass dip/shortfall. A8, B1 and Open items distinguish the historical 1 m direction from default work. A3 leaves portal data coverage and quality unknown and marks sparsity as a hypothesis (R23; T75, T89–95, T127, T172, T421; S50–64, S73–79, S106–107, S132–133, S290–293). |
| T003-04 | DEDUCED — Resolved | D1 and D2 explicitly mark overall status unspecified and give subfeature history separately. F2–F10 use a consistent legacy-status label with unspecified status, while F1 retains the stated mitigation (R24; T13, T287, T296, T404–413; S205–213, S275–287). |
| T003-05 | LOCAL-MEASURED — Resolved | The 55 distinct finding IDs in V13–16, V22–32, V38–50, V56–67 and V73–92 match A28–82 exactly, once each. The author tally is 42 accept, 13 partial, 0 dispute. The 13 partials are A3, A11, C5, D3, E7, P03, F1, F2, F3, F6, F7, F8 and F9 (A34, A42, A55, A58, A67–76, A80). The independent column is 32 resolved, 23 residual, with every entry matching R46–100. Both totals agree with A20–22 and use separate counting categories. |

## Findings

| ID | Severity | Evidence | Correction |
|---|---|---|---|
| T006-01 | High | DEDUCED — Two new root-cause references omit lines essential to their claims. A2 cites S44–45 at T58, but the deck/grading disagreement and the start of the blending explanation are at S43; S45 begins the mitigation. A7 cites S92–97 at T112, but vertex spacing and the per-vertex bump mechanism are at S91, continued at S92. The underlying historical claims are supported when the omitted lines are included (R22; A10). | Cite S43–44 for the A2 blend and disagreement. Split A7 into S91–93 for banking and S95–97 for width/lane causes and the user request. |
| T006-02 | Medium | DEDUCED — The new F4 and F5 inline references are incomplete. T407 cites only S280, which gives the surface, nudge and WaterPlane constraints. Newest-containing priority and edge-node scope come from S153–154. T408 cites only S281, which gives the shorthand hole rule and beige artifact; the precise sample ownership and kept-square condition come from S136–137. The claims are supported across those passages (R22; A10). | Add S153–154 to the priority/edge-node clause and S136–137 to the ownership/artifact clause. Keep S280 and S281 for the constraints and cost they support. |
| T006-03 | Medium | DEDUCED — The revised convention promises S references on root-cause lines, yet B3, B5 and B6 leave them at row level (T14, T185–187, T203–205, T212–214; S142–145, S153–156, S160–162). T14 still uses BNE-reported as an attribution without an applicable evidence class, and T178 applies both DEDUCED and HYPOTHESIS to one untested causal claim. R22 expressly requested an applicable class alongside historical attribution, consistent with G13. | Put precise references next to each causal or historical assertion. Label the textual attribution as a deduction from the supplied source while retaining BNE attribution. Label the proposed fine-mesh contribution HYPOTHESIS alone. |

## Citation sample

DEDUCED — The following 25 distinct rows were checked across A–F. Each pass identifies the assertion checked. The four incomplete references belong to T006-01 or T006-02.

| Row | Matrix | Source | Assertion checked and result |
|---|---|---|---|
| A1 | T47 | S30–32 | Pass. Deck-height inputs, shared carriageway height and 33 m ratcheting. |
| A2 | T58 | S43–45 | Incomplete. The reference omits the disagreement and the start of the blend. |
| A3 | T69 | S54–57 | Pass. Clipped tunnel parts share an fid, and divergent inputs across processes/zooms can separate holes from meshes. |
| A4 | T80 | S68–69 | Pass. WaterBlocks under land and whole-part dropping above 25% wet with an adjacency rule. |
| A5 | T90, T94 | S73–79, S290–291 | Pass. Smoothing split road parts, 2 m lattice and the general wide-corpus baseline. |
| A6 | T101 | S85–86 | Pass. Need for inference and Overture proposed/construction mapping. |
| A7 | T112 | S91–97 | Incomplete. The reference omits the vertex-spacing line and the start of the bump explanation. |
| A8 | T122, T127 | S103–107, S293 | Pass. Smoothed wall, lattice teeth and the distinction between direction and default work. |
| A9 | T133 | S113 | Pass. GLO-30 hairpin blurring and 5–20 m Mapillary GPS offset. |
| B1 | T167, T172 | S106–107, S130–133, S293 | Pass. Sampling and interpolation, historical 1 m direction and open default work. |
| B2 | T177–178 | S136–139 | Pass. SW sample ownership, pale square, collision limits and the chronology of parking fine mesh. |
| B7 | T221–222 | S166–168 | Pass. Real snow data, elevation/aspect locality and allowed seasonal bare deciduous trees. |
| C1 | T243 | S178–180 | Pass. Straight skeleton reported as an in-house mechanism. |
| C2 | T250–251 | S185–186 | Pass. Emissive times, named datasets and LOD2 regions. |
| C3 | T259–260 | S189–192 | Pass. Pin-error range, canopy fix and NYC rooftop tank detector scope. |
| D1 | T287–289 | S206–208 | Pass. Tag discrepancies and proposed, unstarted OSM-way-ID correction layer. |
| D2 | T296–304 | S211–213 | Pass. Untagged Queensboro case, shipped inventory counts and undrawn structures. |
| D3 | T308–309 | S216–217 | Pass. Late US lidar answers and the 1–2 survey guidance. |
| D4 | T317–318 | S220 | Pass. EOX throughput and BNE’s self-imposed USGS limit. |
| E1 | T337–338 | S231–233 | Pass. Three NYC readiness milestones and distinct 7 s goal. |
| E2 | T347–349 | S239–244 | Pass. Reduction, iteration, platform and thread hazards and observed rounding/order cases. |
| E5 | T374–376 | S258–263 | Pass. CPU-contention instance, separate road/collider distances and harness-ray cause. |
| F2 | T405 | S277–278 | Pass. Fallthrough, readiness gates and car proximity. |
| F4 | T407 | S153–154, S280 | Incomplete. Priority and edge nodes require the B5 passage. |
| F5 | T408 | S136–137, S281 | Incomplete. Exact hole ownership and kept-square condition require the B2 passage. |

## Matrix integrity and factual changes

- LOCAL-MEASURED — The issue headers in T44–413 match the source IDs in S26–287 in order, with family counts of 11/8/5/5/7/10. There are 46 distinct IDs and exactly one explicit project status of UNVERIFIED per issue.
- DEDUCED — The new citation defects above concern evidence placement and completeness. The cited historical assertions have support in the additional source lines listed. The substantive revisions identified in A9–12 yielded no confirmed invented historical fact in the reviewed changes (T75, T94, T127, T172, T175–178, T287, T296, T376, T396–398, T404–413, T421; S50–64, S73–79, S106–107, S132–139, S205–213, S258–263, S275–293; G19, G31–34).
- DEDUCED — T003-06, T003-07 and T003-08 remain assigned to Phase 2 task T-005 in A14–16 and A84. Their underlying acceptance criteria were outside this closure review (R36–38).

## What could not be verified

- DEDUCED — The supplied source attributes its history to earlier material and warns that statuses may have changed. Historical measurements, shipment, current behavior and actual data coverage cannot be independently established here (S3–9, S58–64, S130–145, S231–244; T8, T75).
- DEDUCED — Exact revision attribution for every matrix sentence would require the complete prior matrix. The available prior review gives selected excerpts and line references, while the response describes selected edits. The audit can establish which claims the current source supports and check the identified repairs (R21–30, R46–100; A9–16).
- DEDUCED — The individual author dispositions match the recount recorded by T-003. Direct verification against the original T-002 response is outside the supplied files (A20, A26–82; R30).
