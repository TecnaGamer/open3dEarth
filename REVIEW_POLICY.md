# REVIEW_POLICY (user-directed 2026-12-03; replaces uniform review rounds)

| Tier | Applies to | Required review | Notes |
|---|---|---|---|
| E0 Exploratory research | surveys, literature, small disposable prototypes with bounded hypothesis, resource limit, reproducible command | none by default; coordinator spot-check | no review rounds for documentation minutiae |
| E1 Comparative experiment (influences architecture) | experiments whose result ranks/eliminates candidates | methodology review BEFORE execution by a different model family (hypothesis, oracle, frozen inputs, thresholds set in advance, requirement-to-measurement map) | no execution until reviewed |
| E2 Foundational architecture decision | ADR-class decisions | >=2 independent proposals, independent review, user approval | |
| E3 Production implementation | code in production repo | full invariant-first process, independent implementation review | not authorized yet |
Review only for correctness, evidence quality or consequential decisions. After the second related finding round: root-cause reassessment (AGENTS.md). Maintain architecture/EVIDENCE_REGISTER.md.
