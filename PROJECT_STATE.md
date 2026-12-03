# PROJECT_STATE (updated 2026-12-03)

- Phase: 1 (independent research). Wave 1 ACCEPTED as completed exploratory research (not an architecture). Wave 2 APPROVED 2026-12-03. Production implementation NOT authorized. Local git only (no remote/push/publish). Name provisional.
- Accepted decisions: none (foundational choices deliberately open; see DECISIONS.md "Undecided").
- Agents running: see TASKS.md (updated each hand-back).
- User limits: no purchases, large/model downloads, installs, SSH/remote, GPU experiments or storage-heavy work without approval; data policy in DATA_POLICY.md; compute inventory in RESOURCES.md.
- Hardware: Ryzen 7 5800XT, 64 GB, RX 7900 XTX (AMD); /home 99% full (~68 GB free, user cleaning). NVIDIA host + other LAN machines unspecified/not connected.

## Wave 1 results (reports in research/reports/; synthesis = R-023-wave1-synthesis.md)
Matrix: 46 issues (A1-F10), all UNVERIFIED. T-001 technically-accepted with residuals (3 review rounds; criteria measurability deferred to T-005).
Reports: R-001a/b/c(+d) representation (insufficient evidence; frozen as comparison input; merged experiment plan NOT accepted per T-009), R-002 conflation, R-003 transportation, R-014 licensing (29 sources, several UNCLEAR-BLOCKING), R-015 geodesy/index, R-016 + R-016b compilation/determinism, R-017 storage economics, R-019 + R-019b interop, R-021 + R-021b existing systems.
Key cross-report findings: authority representation should be chosen separately from delivery forms; no standard carries stacked surfaces + underground + provenance + dynamics + single ownership; tolerance equality cannot serve as identity (determinism contract levels L0-L4 proposed); ODbL produced-work question for compiled 3D packages unresolved (not legal advice); GERS has no old-to-new ID map; float32 unusable for absolute ECEF; storage for planetary 1 m tiers is petabyte-scale (ESTIMATE).
Evidence caveat: 13/14 reports Claude-family; no non-Claude review yet of R-015, R-016b, R-003, R-002, R-014, R-017.
Coverage gaps: no research yet for WS04-07, 09, 11-13, 18, 20; issues with little/no coverage: A10, A11, B5, B7, B8, C2, C4, C5, E5-E7.

## Open tasks
T-000 awaiting-user. T-005 (measurable acceptance criteria, Phase 2) backlog. T-010 (experiment protocol design) backlog. R-022 backlog. Wave-2 proposals W2-A..W2-M in R-023 sec 5.2.

## Next actions (need user): decisions U-01..U-11 in research/reports/R-023-wave1-synthesis.md sec 6.

## Standing authorizations (user, 2026-12-03)
- Wave 2 research approved. CPU-only, no-download, no-install, no-remote experiments up to 2 GB CONDITIONALLY approved: each comparative experiment must pass methodology review (REVIEW_POLICY.md E1) BEFORE execution. Small bounded disposable prototypes allowed (E0).
- Not authorized: spending, large data acquisition, system modification, remote connections, provider contact/accounts/uploads, production implementation.
- Reports/decisions: report decisions that experiments actually support; avoid report volume. Use Codex for independent research as well as review.
- Licensing: unresolved questions block public redistribution, not permitted research. Process/layer separation is NOT assumed to resolve legal obligations.

## User decisions 2026-12-03 (later message)
- M-001 sources APPROVED (intended): Cloudflare Analytics & Logs (CDN bandwidth/requests/cache), R2 dashboards (storage, ops), Cloudflare billing (costs), existing sanitized BNE telemetry. User will PROVIDE aggregate exports/screenshots separately. I must NOT access authenticated dashboards, credentials, private telemetry or raw player records without further explicit authorization. Geographic popularity analysis DEFERRED unless existing data supports it. Do not modify BNE telemetry. Do NOT block R-024 or other research on these figures: use public measurements and labelled PROJECTED scenarios.
- T-010 SCOPE CUT APPROVED: freeze EX-0 independently (oracle validated on invalid fixtures; hidden-truth isolation; explicit candidate input/output boundaries; overlapping-ownership detection; representation vs reconstruction distinction). Independent review of EX-0 BEFORE execution. Formal expressiveness/storage/architecture comparisons wait for accepted prerequisites and methodology.
- EXPLORATORY PROTOTYPES (new tier, E0): distinct from formal comparative benchmarks. Small disposable CPU-only experiments within the approved 2 GB budget may be proposed and individually authorized with: specific research question; bounded implementation; reproducible commands; stated limitations; no architecture-selection conclusions. Results labelled EXPLORATORY; not formal comparative evidence without further validation. A methodology issue blocks only the affected experiment. Do not require the full comparative framework for exploratory prototypes. Objective: reduce architectural uncertainty efficiently; prioritize empirical evidence over refining theory documents.
- R-024 provider inquiries: NOT authorized (no emails, contact forms, accounts, sales). Keep reviewing public docs; record unresolved contractual questions; reconsider after measured storage density, object sizes, expected streaming workloads and realistic infra requirements.
- Continue all authorized, unblocked Wave 2 work within resource/concurrency/privacy/spending limits. Bring only decisions materially affecting architecture, scope, cost, security, licensing or external actions.
