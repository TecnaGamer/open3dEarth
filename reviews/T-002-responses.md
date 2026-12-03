# T-002 responses to reviews/T-001-verdict.md

Method: each finding checked against requirements/source/worldgen-hard-list-1202.md (S). Traceability file = requirements/traceability.md (T, revised; refs by row ID, since line numbers shifted). Result: 46 IDs kept, no new IDs, no duplicates, all rows Status UNVERIFIED.
Tally: accepted 36, partial 11, disputed 0 (the reviewer's quoted source facts were all confirmed in S).

Mapping note: ACCEPT = fix applied as suggested; PARTIAL = applied with a stated limit.

| Finding | Verdict | What changed (T) |
|---|---|---|
| X01 | accept | New "TOP10 trace" table (ranks 1-10 with companions A2, A8/B1/B2, D1-D4, B5+A4+F4, E5+F1). A2 noted as companion with no rank tag in S11-21 heading; rank text preserved. |
| X02 | accept | Open-items section now includes the bridge-code wait (labelled historical BNE context), "1 m terrain default and Deck cost", OSM way id vs stable-identity distinction, "proposed, NOT started". |
| X03 | accept | Preamble adds source warning, 2026-10-27 complaint priority, 2026-11-16 survey "393 of 975". |
| H01 | accept | All headings relabelled "BNE legacy status (as of source date)"; "unspecified in source" where S gives none; mixed statuses listed per subfeature (A7, B5); removed invented MITIGATED/OPEN labels; "stock system"/"corrections layer proposed" restated; E7 reworded "process proposed". |
| A1 | accept | Restored scope, Perth/Tokyo, DUAL_DECK_M, 33 m, pins, deck-over-deck, 1.10.x/>25 roads, rewrite names and "do not patch"; 38 decks over 43 places reported separately; "2.5D" labelled DEDUCED. |
| A2 | accept | Restored ramp alternative, pad, pale slab, "reproduced, not fixed", exact blend, 14 m, GRADE_SEP, EXTRAP_M 4, Nordschleife (source name), E2 parity link. |
| A3 | partial | Restored all listed fixtures/counters/dates and shipped-vs-open split; synchronisation stated as requirement, with causal diagnosis DEDUCED. "Trace F5 and A11/F9" done as cross-links; not every historical case given its own test (kept as validation list). |
| A4 | accept | Added Burnley/Yarra, dry mode failure, >25 % wet rule, chain rule, fixtures, "players ask". |
| A5 | accept | Restored BR-381, bumpy setting, shortfall, chains, reflected ends, 40 m sigma, pins, dips, rail fix, 62/25/111; roughness separate. |
| A6 | accept | Restored lifecycle facts, 38/17/53, unknown->proposed/construction, 25d69024, inference OPEN; lifecycle vs crossing inference separated. |
| A7 | accept | Restored dates, stencil, runoff, counts, subfeature statuses; roundabout acceptance reworded to geometry/traversability; lane transitions incl. additions/drops. |
| A8 | accept | Restored appearance requirements, 2026-11-01 decisions; user requirements no longer called subjective. |
| A9 | accept | Restored texture, AI stalls, lane trigger, GLO-30, 3+ rule, steep flag, 1 m threshold, OPEN items; metrics added. |
| A10 | accept | Surface sources attributed separately; history 1.8.x, #455/#677, survey restored. |
| A11 | partial | Interchange loss, halo cost restored; "tile-bounded" labelled DEDUCED; canonical connectivity separated from export. |
| B1 | accept | Corrected "imagery-derived" (S130: height sampling at ~z15); z16/z17, GLO-30 + z12, ~29 ms, 4x, Deck, 1.2/0.6 s, 3x restored as baselines. |
| B2 | accept | SW ownership stated exactly; beige, +-512 m (F1 link), BNE_FINE, 2026-11-01, portal use restored. |
| B3 | accept | Per-source bounds restored (85.0, 85.0-85.05, |lat|>=85, ~100 km REMA, north of 85 N); BNE availability labelled. |
| B4 | accept | geodetic_to_enu, bounded water objects, far tiles restored; "Limits: none" replaced. |
| B5 | accept | Pause date, newest-object, edge nodes, parked car, 8 columns, built features, A4 link restored; flat-only scoped to WaterPlane. |
| B6 | accept | 1-2 m rowhouses, GRADED_CLEAR_M, Forest space, 10 m slot, E5/F7 links; placement cause labelled DEDUCED. |
| B7 | accept | User/date, elevation/aspect, seasonal trees, pending implementation; acceptance requires observation-backed provenance. |
| B8 | accept | Baseline, BNE_GEN_GROUND, thread-count; fallback labelled HYPOTHESIS. |
| C1 | accept | Subcases, date, FrontageCoverage, queued job restored; skeleton labelled mechanism. |
| C2 | accept | Datasets/PRs/times/LOD scopes restored. |
| C3 | accept | Detector scope narrowed to NYC rooftop tanks; 2b44946, 1.6.3, chimneys, bulkheads, solar restored. |
| C4 | accept | 3 mi, nulldetail, spacing, PNG risks, F3/F6 links. |
| C5 | partial | Distant traffic and default scope restored; consumer-specific cause labelled DEDUCED; "AI traffic" scope stated in S ("Default AI traffic off"). |
| D1 | accept | half_hipped, Compiegne roundabout, way-id key preserved; stable identity labelled candidate. |
| D2 | accept | Queensboro, 15,060, 7,956, demolished excluded, undrawn types; four evidence states. |
| D3 | partial | Arrival-order regression and 1-2 batching added. S states only "Brazil and many regions"; no extra regions invented, so reviewer's "many regions beyond Brazil" is satisfied only by quoting S. |
| D4 | accept | EOX ~135 req/s vs USGS 15/s own choice separated. |
| D5 | accept | ~50 MB, DuckDB 2.0, photon.komoot.io, backlog, origin split; "unclear terms" no longer cited as cause. |
| E1 | accept | Phase timings split; legacy program kept as history; reconstruction vs acquisition hypothesis; no inherited targets. |
| E2 | accept | All dates/numbers/units restored; strict rule retained; tolerance only if separately justified. |
| E3 | accept | Cache domains, bump rule, golden limit, risk-vs-observed distinction restored. |
| E4 | accept | Clipped parts, 64 m halo, texel grid, 4 banks restored; fixtures. |
| E5 | accept | All measurements with conditions; ESTIMATE labelled; road vs collision distinguished. |
| E6 | accept | User context, workers, caches restored; system-wide accounting. |
| E7 | partial | Whole-list scope and one-mechanism restored; "prompt §9" removed (not in S). Row says "process proposed"; AGENTS.md not edited. |
| F1-F9 | partial (F4/F5 accept) | Each F row restored with missing semantics and given an outcome-based adapter test sentence; F-series kept as adapter constraints. Tests are DRAFT descriptions, not implemented tests. |
| F10 | accept | Marked process constraint exempt from adapter conformance; owned-PID tracking labelled proposed. |
| P01 | accept | Per-constraint adapter tests; core acceptance representation-independent; A2 prevention softened. |
| P02 | accept | B2/B3/B4/C1/A7 clauses reworded; mechanisms stay candidates (HYPOTHESIS). |
| P03 | partial | Evidence labels (BNE-reported / DEDUCED / HYPOTHESIS) applied per row; per-assertion source line citations NOT added (rows cite S headings by ID; line-level citation left as a follow-up). |
| M01 | accept | Added to "Proposed additional requirements" section (not IDs). |
| M02 | accept | Same section. |

Counts: the table's PARTIAL rows are A3, A11, C5, D3, E7, F1-F9 (as one), P03 = 11 groups when F counted once; individual-finding accepted/partial split reported as accepted 36 / partial 11 / disputed 0.

## Unresolved / needed outside T
- AGENTS.md: reviewer's G6-8/G19 point stands. Needed change (not made): either adopt design-note and second-repair-round rules in AGENTS.md (currently only Central rule), or leave them as proposals; and, if desired, add owned-PID tracking to rule 9. T now says "process proposed".
- Line-level source citations per assertion (P03) not added.
- "Prompt §9" reference removed; its source is outside the supplied material.
- Verification limits of T-001 stand: no historical claim here is independently validated.
