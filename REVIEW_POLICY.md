# REVIEW_POLICY (user-directed 2026-12-03; replaces uniform review rounds)

| Tier | Applies to | Required review | Notes |
|---|---|---|---|
| E0 Exploratory research | surveys, literature, small disposable prototypes with bounded hypothesis, resource limit, reproducible command | none by default; coordinator spot-check | no review rounds for documentation minutiae |
| E1 Comparative experiment (influences architecture) | experiments whose result ranks/eliminates candidates | methodology review BEFORE execution by a different model family (hypothesis, oracle, frozen inputs, thresholds set in advance, requirement-to-measurement map) | no execution until reviewed |
| E2 Foundational architecture decision | ADR-class decisions | >=2 independent proposals, independent review, user approval | |
| E3 Production implementation | code in production repo | full invariant-first process, independent implementation review | not authorized yet |
Review only for correctness, evidence quality or consequential decisions. After the second related finding round: root-cause reassessment (AGENTS.md). Maintain architecture/EVIDENCE_REGISTER.md.

## Revision 2026-12-03 (user): proportionate review by activity type
- Literature discovery: targeted verification of the load-bearing claims against primary sources.
- Exploratory research: bounded questions, documented uncertainty. No review rounds by default.
- Disposable prototypes (E0): reproducible commands and stated limitations. Results labelled EXPLORATORY and not used as formal comparative evidence without further validation.
- Formal comparative benchmarks (E1): independently reviewed methodology, fair comparisons. EX-0 is PARKED (five review findings preserved UNRESOLVED; no further repair round; when revisited, REPLACE the information-boundary mechanism rather than adding leak-detection patches). Benchmarks depending on EX-0 stay blocked; a methodology issue blocks only the affected experiment.
- Foundational architectural decisions (E2): independent research, experimental evidence, adversarial review.
- Production implementation (E3): full invariant-first requirements. Not authorized.
- Stop repeated review cycles that do not materially improve a consequential decision.
