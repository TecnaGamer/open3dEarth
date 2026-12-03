# T-003 independent review

**Verdict — CHANGES-REQUIRED**

**Finding counts — 3 High, 4 Medium, 1 Low.**

**Evidence key.** S = requirements/source/worldgen-hard-list-1202.md. T = requirements/traceability.md. V = reviews/T-001-verdict.md. A = reviews/T-002-responses.md. G = AGENTS.md. All findings and audit dispositions are DEDUCED textual comparisons unless marked otherwise. Historical reports are attributed to S.

## Structural checks

- LOCAL-MEASURED — Parsed the issue headers and explicit project status fields at T44–377. The actual 46 IDs are unique and match S26–287, with A/B/C/D/E/F counts of 11/8/5/5/7/10. Every row has one explicit project status of UNVERIFIED. The source SHA-256 matches the prefix and suffix at T3.
- DEDUCED — Legacy status is distinguished from project verification by T11–14 and the row and section labels at T44–377. Historical status attribution still needs the corrections below. The matrix selects no language, DB, CRS, spatial index, tile/mesh format or renderer under G15. Named BNE mechanisms occur as history or adapter scope, and candidate mechanisms are identified at T18–21, T175–185 and T365–379.
- DEDUCED — M01, M02 and P01–P03 appear as review references in a separate draft section, outside the issue headers and explicitly excluded from the issue-ID ledger (T388–400).

## Findings

### Policy and evidence provenance

| ID | Severity | Evidence | Affected invariant | Correction |
|---|---|---|---|---|
| T003-01 | High | T360 and A61 describe design notes and second-repair reassessment as unadopted, but G31–33 explicitly requires them. T377 describes owned-PID tracking as proposed. That practice is absent from rule 9 itself (G19), but is required at G34. The exact scope and trigger in G32–33 differ from T360's paraphrase. Revising the labels did not resolve V16, V67 and V82 against the current file. | Process constraints reflect current authority and apply at the right scope. | Cite G19 and G31–34 directly. State the adopted scope and trigger verbatim or accurately summarize them. Keep process effectiveness under UNVERIFIED and preserve the F10 exemption. |
| T003-02 | High | A54 admits the citation gap from V90. T399 proposes the missing work. T14's convention adds attribution, but source excerpts, interpreted diagnoses and new claims still lack assertion-level references. T165 converts S138's sequence following lag/flicker into categorical causation. T342 labels “readiness policy” DEDUCED without a source basis for that causal diagnosis (S258–263). G13 specifies evidence classes, and T14 explicitly says its BNE-reported label is not a PUBLISHED citation. | Each causal or historical assertion is checkable and its evidentiary strength is explicit. | Attach source lines to individual assertions, preserve historical attribution alongside the applicable evidence label, report sequence as sequence, and frame unsupported causal explanations as hypotheses or remove them. |
| T003-03 | Medium | T89 attaches the 150–200 plus 30 corpus as A5's validation. S78 ties grading to the wide corpus and S290–291 gives the wider review instruction, without saying those sites specifically exercise BR-381 or shortfall. T385 calls 1 m a “BNE historical default,” while S106–107 and S132–133 describe a direction and S293 lists the default as open work. T72 asserts sparse portal geometry without support from S50–64. | Historical baselines retain their scope and unknown data coverage remains explicit. | Distinguish default work from the historical direction, identify the corpus as a general validation baseline, name specific grading fixtures, and qualify portal-data coverage as unknown or hypothesized. |
| T003-04 | Low | T13 describes headings as quoted status words or unspecified. T271 uses “fixes shipped” as a legacy status for D2, while S210–213 reports specific fixes without an overall status. T263 similarly gives a subfeature's proposal as the heading status, and S205–208 gives no overall status. F2–F9 headings use the abbreviated label “BNE status unspecified” under T367, and F10 has no legacy-status label under T377. | Header conventions distinguish issue status from subfeature history and tooling applicability. | Mark overall status unspecified for D1/D2 and retain subfeature history separately. Make the F-series wording consistent and mark F10 status as historically unspecified or inapplicable. |

### Disposition accounting

| ID | Severity | Evidence | Affected invariant | Correction |
|---|---|---|---|---|
| T003-05 | Medium | V13–16, V22–32, V38–50, V56–67 and V73–92 contain 55 findings. A10–56 contains 47 grouped entries, including a single F1–F9 entry with two accepts and seven partials. A58 enumerates seven partial-containing groups, rather than its claimed eleven. Expanding A50 yields **42 author-marked accepts and 13 author-marked partials**, with zero disputes. The six standalone partials are A3, A11, C5, D3, E7 and P03. The seven F partials are F1, F2, F3, F6, F7, F8 and F9. Neither grouping supports A4/A58's 36/11 tally. | Each previous finding has one auditable disposition at a stable counting unit. | Publish one entry per prior finding, count the 55 individual dispositions, and distinguish the author's dispositions from independently verified closure. |

### Acceptance needs observable outcomes and traceable cases

| ID | Severity | Evidence | Affected invariant | Correction |
|---|---|---|---|---|
| T003-06 | High | T368–376 restores F1–F9 history, but several draft checks name an exercise without the required outcome. T369 omits explicit expected gate behavior for roads.settledFor/floorZ and car/camera cases (S277–278, V74). T371 names nudge/priority/edge nodes and river kinds but omits an explicit object-surface-position check (S280, V76). T372 defines ownership but names only visual and cost tests (S136–137, V77). T375–376 gives generic platform verification and restart/recheck without explicit expected fault/compatibility results or check-before-upgrade order under acceptance (S284–286, V80–81). T20, T365, T377, T379 and T400 disagree in scope where “F-series” includes F10. | Every engine constraint has observable conformance criteria, and tooling stays outside adapter acceptance. | State what each fixture must observe, including readiness/safety, selected water surface and hole ownership, and expected platform and upgrade behavior. Use F1–F9 consistently for adapter scope and retain a separate tooling check. |
| T003-07 | Medium | V91 asks for row-level criteria linked to cases. T390–393 lists draft additions, and T97–99, T117–128, T203–208 and T222–227 add criteria. Remaining gaps include direct tests of missing versus intended wall gaps and labeled courtyard/height/sidewalk cases. V92 asks for independent stages and input/order/partition variations. T69–71, T321–322, T329–330 and T394–397 name mechanisms and proposed checks but do not define the paired runs and observables for same-feature portal decisions across processes/zooms or exact-versus-rounded and cross-release cache behavior. | Each criterion links to a fixture and observable outcome that can expose invariant failure. | Link the proposed subcriteria to row fixtures. State the expected result under each input or partition variation, including deliberately conflicting and stale inputs. Keep tests in draft until thresholds and harnesses are established. |
| T003-08 | Medium | T337 makes material banks and texel grids part of project acceptance although S253–255 describes BNE's historical mechanisms (V64 and V89). T321 imports the strict legacy rule by reference to S239 while T19 says historical numbers are baselines and T321 also allows separately justified tolerance. “Authoritative decisions identical” leaves the intended project output boundary unspecified (V62). T294 and T302 name licence-only validation even though T293 and T301 promise throughput/coverage and ingestion checks (V59–60). | Acceptance separates historical representations from project outcomes and specifies what is observed. | Test partition/rebase-stable geometry and material appearance with representation-specific checks conditional on the candidate. Define which outputs require exact equality and which measurements may use declared tolerances. Map D4 and D5 draft criteria to the corresponding performance and ingestion fixtures. |

## Prior finding audit

“Resolved” below means the original textual correction is present. “Residual” means at least one requested correction remains incomplete. This audit evaluates draft criteria as text. It does not require implemented tests at Phase 0 (G6–8, T11–19). The ledger covers V13–92 individually, including the expanded F group in A50.

| Prior finding | Independent disposition and evidence |
|---|---|
| X01 | Resolved. The rank table preserves all ten entries and identifies the named and inferred companions, including A2 and A4 (S11–21, V13, T26–39). |
| X02 | Residual. Bridge wait and the proposed OSM way-ID correction are restored. Terrain default attribution remains inaccurate (S207–208, S289–293, V14, T382–385, T003-03). |
| X03 | Resolved. Warning, dates and survey denominator restored (S3–9, V15, T5–8). |
| H01 | Residual. Legacy/project separation and most status corrections are present. Heading convention and adopted process claims still need correction (S6–7, S205–213, V16, T11–14, T263–271, T360, T367–377, G31–34, T003-01/04). |
| A1 | Resolved. Scope, sites, mitigations, rewrite and the separate deck/place counts are restored. The heightfield interpretation is identified as a deduction (S27–36, V22, T44–51). |
| A2 | Resolved. Symptoms, exact blend, historical mitigations, Nordschleife and parity are restored (S41–47, V23, T54–61). |
| A3 | Residual. Historical shipment, counters, open cases, risks and links are restored. Several named cases remain historical only and the multi-process/zoom fixture is underspecified (S50–64, V24, A16, T64–72, T397, T003-07). |
| A4 | Resolved. Wet-drop chain behavior, failed dry mode, demand and dry-portal/adjacent-part cases are explicit (S66–70, V25, T74–80). |
| A5 | Residual. Historical facts and roughness separation are restored. The general corpus and acceptance text do not map BR-381 and the underpass shortfall to explicit validation cases (S72–79, S290–291, V26, T83–90, T003-03). |
| A6 | Resolved. Lifecycle and crossing evidence are separated, with historical behavior and distinct fixtures retained (S81–88, V27, T93–100, T390–393). |
| A7 | Resolved. Subfeature histories, user request, lawful lane additions/drops and geometry-based roundabout acceptance are present (S90–98, V28, T103–109). |
| A8 | Resolved. Historical appearance constraints, mitigations and decisions are restored and draft contact/material checks are present (S100–108, V29, T112–120). |
| A9 | Residual. Historical facts and consumer AI separation are present. T127 calls for parapet-gap and texture metrics without specifically checking missing walls or wall gaps, and T128 names only the site (S110–115, V30, T122–129, T391, T003-07). |
| A10 | Resolved. Separate source attribution, preserved unknowns, known surface rendering and history are explicit (S117–119, V31, T132–139). |
| A11 | Resolved at the textual level. Cost and inference are labeled and export is separate. Interchanges are named in acceptance and graph edges in linked F9, though A marks the row partial (S121–123, S285–286, V32, A24, T141–148, T376). |
| B1 | Resolved. Height sampling and BNE baseline conditions restored, and 1 m alternatives left for comparison (S128–133, V38, T153–161). See X02 for the separate open-items error. |
| B2 | Resolved for history and representation separation. Exact SW ownership, beige artifacts, portal use and links are present (S135–139, V39, T163–169). F5 still needs a stronger acceptance check under T003-06. |
| B3 | Resolved. Per-source bounds, availability scope, and coverage/display distinctions restored (S141–145, V40, T171–177). |
| B4 | Resolved. Legacy water-plane limits and implementation restored, with separate curvature and rebase criteria (S147–149, V41, T179–185). |
| B5 | Resolved. Historical status/feature splits and draft adapter fixtures are present (S151–157, V42, T187–193). See F4 for a remaining test gap. |
| B6 | Resolved. BNE measurements, fixes, placements and links restored, with the diagnosis identified as an inference (S159–163, V43, T195–201). |
| B7 | Resolved. Policy, observation-backed provenance, local effects and seasonal vegetation are distinguished (S165–168, V44, T203–208). |
| B8 | Resolved. Experimental status, photos, toggle, thread-count equivalence and fallback hypothesis are present (S170–172, V45, T210–216). |
| C1 | Residual. History and draft sidewalk/courtyard/height checks are restored, but the validation field names only cities and LOD2 sets without linking subcases to tests (S177–182, V46, T221–227, T392, T003-07). |
| C2 | Resolved. Dataset/location distinctions, times, PR history and material/LOD checks are present (S184–186, V47, T229–235). |
| C3 | Resolved. NYC detector scope, gas-station history, industrial details, solar TODO, and acceptance checks are present (S188–192, V48, T237–243). |
| C4 | Resolved. Historical behavior and adapter links/checks across LOD and alpha inputs are restored (S194–197, V49, T245–250). |
| C5 | Resolved at the textual level. Distant traffic and AI-specific default are restored. The deduction is labeled, with schema validation and acceptance scoped to layer isolation and adapter defaults (S199–200, V50, A37, T252–258). |
| D1 | Resolved. Historical key, proposal status, examples and inferred diagnosis are distinguished from candidate identity and replay (S205–208, V56, T263–269, T384). |
| D2 | Resolved for substantive history and evidence states (S210–213, V57, T271–279). Header convention remains under T003-04. |
| D3 | Resolved at the textual level. Same-manifest arrival-order regression, US lidar failure and batching are present. “Brazil and many regions” matches the source and warrants no additional geographic claims (S215–217, V58, A40, T281–287). |
| D4 | Residual. Provider versus self-imposed throttling fixed. Throughput/coverage appear in acceptance, while validation names only a licence audit (S219–220, V59, T289–294, T003-08). |
| D5 | Residual. Inputs, origins, backlog and legal distinction restored. Validation names only licence review, leaving the drafted ingestion checks without validation cases (S222–225, V60, T296–302, T003-08). |
| E1 | Resolved. Historic timing, measurements and program restored, with independent stages and no inherited thresholds (S230–236, V61, T307–314). |
| E2 | Residual. Historical exactness and regression cases restored. The draft's exact output boundary and validation cases remain underspecified (S238–244, V62, T316–322, T003-07/08). |
| E3 | Residual. Domains, versions and risk wording are restored and acceptance names cross-release/atomic checks. The listed test mutates inputs without explicitly exercising release mixing or revisit validity (S246–250, V63, T324–330, T003-07). |
| E4 | Residual. Fixtures restored, but legacy material-bank and texel-grid details were copied into acceptance (S252–255, V64, T332–338, T003-08). |
| E5 | Resolved. Historical conditions, estimate, measurements and goals are distinguished. Collision, roads and harness ray have separate draft checks (S257–263, V65, T340–346). |
| E6 | Resolved. Historical user/worker/cache context and whole-system resource accounting are present (S265–267, V66, T348–354). |
| E7 | Residual. Whole-list recurrence and one-mechanism correction restored, and the prompt citation removed. Current AGENTS.md adoption is misreported (S269–271, V67, T356–362, G31–33, T003-01). |
| F1 | Resolved at draft level. High-count swap/probe, collision versus rendering and measured readiness are specified (S275–276, V73, T368, A50). |
| F2 | Residual. History restored and scenario named, with expected outcomes missing from acceptance (S277–278, V74, T369, T003-06). |
| F3 | Resolved at draft level. DDS, alpha and slot reuse are explicit in adapter conformance (S279, V75, T370, A50). |
| F4 | Residual. Restored semantics and named tests do not cover object surface position explicitly (S153–156, S280, V76, T371, T003-06). |
| F5 | Residual. Ownership and visual/cost context restored. Add an explicit ownership outcome to the conformance fixture (S136–137, S281, V77, T372, T003-06). |
| F6 | Resolved at draft level. Multi-level glow and visibility through LOD transitions present (S282, V78, T373, A50). |
| F7 | Resolved at draft level. Sentinel scope and each placement, transform and classification case are explicit (S283, V79, T374, A50). |
| F8 | Residual. Platform/version history is restored, but generic supported-configuration verification does not map observable results to the named fault and patch conditions (S284, V80, T375, T003-06). |
| F9 | Residual. Historical ordering and graph behavior restored, and tests separated. Compatibility-check ordering and expected restart behavior should be explicit test outcomes (S285–286, V81, T376, T003-06). |
| F10 | Residual. Its explicit exemption and separate shell check are present. Blanket F wording conflicts with the exemption and the PID policy claim is wrong against current G (S287, V82, T20, T365–379, T400, G19, G34, T003-01/06). |
| P01 | Residual. A2 ownership is representation-independent and most adapter checks are drafted. Per-constraint outcome and F10 scope gaps remain (V83, T58–59, T367–379, T400, T003-06). |
| P02 | Residual. The cited A7/B2/B3/B4/C1 clauses were improved and no named technology was selected. Legacy E4 material-bank and texel-grid acceptance still narrows the mechanism (V89, T108, T168, T175–176, T183–184, T225–226, T337, T398, G15, T003-08). |
| P03 | Residual. Evidence categories have improved and assertions still lack source-line citations and consistent evidence labeling (V90, A54, T14, T165, T342, T399, G13, T003-02). |
| M01 | Residual. Separate draft criteria added, with some case-to-test links absent (V91, T97–99, T117–128, T203–208, T222–227, T390–393, T003-07). |
| M02 | Residual. Draft criteria name all major cases and remain separate. Paired runs and expected observables are incomplete for portal, cache and parity checks (V92, T69–71, T321–330, T394–397, T003-07). |

## What could not be verified

- DEDUCED — The five-file review establishes textual traceability only. Historical measurements, survey totals, shipped fixes, current upstream status, licensing, source availability and actual engine behavior could not be independently established from the attributed source (S3–9, S230–287, T8, T52, T269, T279, V94, A64).
- DEDUCED — Workstream assignments, phase placement and requirements references in the prior verdict could not be checked within this scope (T17–19, T379, V61–66, V89, V94). A63 says the old prompt reference is outside the supplied material, so only its absence from the current E7 row was checked (T356–362).
- DEDUCED — Execution, threshold adequacy, experimental validity and model-family independence could not be established from these files. The criteria are drafts, project status is UNVERIFIED, and the governing file points to routing information outside the review scope (T11–19, T388–400, G28–32, V94).
