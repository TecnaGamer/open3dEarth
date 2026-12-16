# PROJECT_STATE (updated 2026-12-16; live detail in TASKS.md, DECISIONS.md, handoffs/)

CURRENT (2026-12-16, 9:30 AM EST): focus Fells Point, Baltimore; long goal = pregenerate Maryland as instruction files with two readers (browser, BeamNG); first step all of Baltimore City as a public demo. Hosting gate: no hosting/domain until instruction files replace 100% of baked geometry and the web reader is finished (tell owner then). OWNER 2026-12-16: 'Once the instructions and reader is ready. You can build the whole city' (requirements/USER_DIRECTIVE_2026-12-16_build_city.md): city build starts only when the reader is finished and the stored-geometry path is verified; stage 2 downloads APPROVED (3DEP 1 m DEM and Open Baltimore real property DONE in <data>/downloads/city-stage2/ ; lidar 277 tiles 15.56 GB IN PROGRESS, server gives ~110 KB/s per connection, 2 workers, ETA ~20 h); disk rule: stop if /home free < 100 GB; real-property CC BY 3.0 (credit 'City of Baltimore') is already registered (us.md.baltimore-city.real-property, scope: YEAR_BUILD/BLOCKLOT/lot geometry facade facts; owner/mailing/sale/value fields 'never requested' there): DATA-4 fetched 76 of 81 fields incl. sale/value, but the city build must use only the registered fields (YEAR_BUILD, BLOCKLOT, lot geometry) unless the scope is extended; owner/mailing fields NOT fetched. Old build outputs/scratch cleaned (manifest <data>/logs/cleanup_2026-12-16.txt).
- Reader core (Rust, native + wasm32, native/o3e-reader): R2-0..R2-3c committed and reviewed (container/digest, GEO2/names/HGRD decode, geometry pack, ABI v2 tile blob with shared-buffer chunks, core_glue/core_worker, reader.js chunk path behind ?core=1, default off). Latest commit 9610755. Decisions AE (policy) and AF (chunk path, items 1-8) in DECISIONS.md.
- Measured (JS path control, headless GPU run 2026-12-16): ~428 bufferData calls per large tile; main-thread work p99 5.9-8.6 ms vs 2 ms target; 3 ms/tile target open. Chunk path cuts fake-GL uploads 8,880 -> 718 (not yet real GPU timing). Next: ~35 min GPU window (RUN_PLAN steps 1-6, core=0 vs core=1), waiting on the BeamNG session (overnight game probe + release gate; they will message 'gpu clear 35 min').
- Next slices: R2-4 facade pack/quantise, R2-5/6 facade rules port, R2-7 rect records/levels/lattice, R2-8 native host helper, R2-9 default on / no JS fallback; then WASM expander port benchmark, heightfield pyramid, texture stream, KTX2/Basis trial (ask exact sizes before any download).
- Pending owner approvals: stage 2 data downloads (lidar 11-15 GB, 1 m DEM 1.4 GB, real property 0.3-1 GB; exact sizes via question UI), DATA-3 safety margin (90%) before any city build.
- Known: 3 pre-existing test_cal0 failures; map footer/Mapillary logo question open; BeamNG tests share this PC (GPU sharing protocol in memory).

Older state below (2026-12-05 and earlier):

CURRENT (2026-12-05): Phase 2, integration milestone (decisions U, V). Public repo MIT. Integrated Rotterdam/Bergen builds incl. markings + bridge records; refline decks 1/13 accepted (junction model BRG-4 next); Rust gate cross-check opt-in, Python authoritative; validators FAIL on both regions (register: docs/VALIDATION_REGISTER_INT1.md); no compiled products published (ODbL).
The text below is older history.

- Phase: 2 (from 2026-12-03): active development of the local offline compiler (M0..M5); research supports development. [Phase 1 text follows, historical:] 1 (independent research). Wave 1 ACCEPTED as completed exploratory research (not an architecture). Wave 2 APPROVED 2026-12-03. Implementation of the local compiler foundation IS authorized (user 2026-12-03); publication/downloads/installs/spending/remote still gated. Local git only (no remote/push/publish). Name provisional.
- Accepted decisions: none (foundational choices deliberately open; see DECISIONS.md "Undecided").
- Agents running: see TASKS.md (updated each hand-back).
- User limits: no purchases, large/model downloads, installs, SSH/remote, GPU experiments or storage-heavy work without approval; data policy in DATA_POLICY.md; compute inventory in RESOURCES.md.
- Hardware: Ryzen 7 5800XT, 64 GB, RX 7900 XTX (AMD); /home 83% used (653 GB free on 2026-12-03). NVIDIA host + other LAN machines unspecified/not connected.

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

## Research workflow adjustment (user, 2026-12-03, after EX-0 review)
- EX-0 PARKED; five findings preserved UNRESOLVED; no repair round; replace the information-boundary mechanism when revisited. Formal benchmarks depending on EX-0 blocked.
- Exploratory prototypes AUTHORIZED: XP-02 (0.4 Bayes error is an exploratory REPORTING threshold, not an acceptance criterion; separate theoretical Bayes error from measured classifier error; document priors, distributions, chance baselines; report continuous results, confusion matrices, noise sensitivity; investigate which added observations resolve ambiguity; poor classifier performance is NOT proof of inherent ambiguity), XP-04, narrowed XP-01 (scope in experiments/XP-01/SCOPE.md). ~1 CPU-h each; 2 GB aggregate; CPU-only, no download/install/remote.
- STANDING exploratory authorization to the coordinator for small disposable experiments that: address an existing research question; state a hypothesis; stay within limits; use own code and authorized tools; need no downloads/installs/remote/spending/private data; do not touch production code; give reproducible commands and limitations; are not presented as formal comparative evidence. Coordinator may pick reasonable exploratory thresholds and reversible parameters. Budget NOT expanded.
- Research philosophy: discover existing solutions first; prefer existing implementations; do not assume sophisticated is better than simple. Each research task answers: what did we learn that we did not know; which existing solutions found; which assumption validated/challenged; which decision affected; cheapest next step. Not measured by report length, citation count or task count.
- Diversify: use Codex for independent research (not only review) and obtain independent investigations before agents see each other's conclusions on consequential questions. User may supply external Deep Research reports: treat as inputs, not authority. No new tooling installed/purchased without approval.
- External research assignments EXT-001..006: prompts in external-research/ (self-contained; no private data/infra; no preferred candidates). User decides which to run.
- Evidence quality: primary-source verification of consequential claims; record unavailable sources; repeated citations are not independent evidence.
- Track research effectiveness per agent/tool (new findings, existing implementations found, citation accuracy, depth, usefulness, challenge, experiment quality, cost per useful finding, duplicate work). No word-count metrics.
- Priorities: 1 exploratory prototypes, 2 external prompts, 3 finish Wave 2, 4 incorporate external findings, 5 which candidates remain plausible, 6 which experiments discriminate them, 7 formal methodology only when necessary. No production implementation; no architecture finalization.
- Next consolidated report: measurements, discoveries, reusable technologies, rejected hypotheses, unresolved uncertainties, better-informed decisions, coverage gaps, next experiments, external assignments ready. Concise summary; evidence in files.

## Phase 2 transition (user, 2026-12-03)
- Seven external Deep Research reports stored in research/external/ (EXT-01..07); synthesis in research/external/SYNTHESIS.md (in progress).
- Directive: requirements/USER_DIRECTIVE_2026-12-03_implementation.md (invariants ACCEPTED; M0..M5; autonomy; escalation list; defer list).
- Code lives in compiler/. M0 dispatched. Backlog: BACKLOG.md. Resource request pending user: RESOURCE_REQUEST.md.
- EX-0 stays parked. Research is supporting; bounded experiments replace broad research.

## Resource envelope APPROVED (user, 2026-12-03)
RESOURCE_REQUEST.md approved with modifications (see its header). Env: /home/tecnagamer/open3dearth-data/envs/py (Python 3.14 venv; numpy, pytest, pyproj,
shapely, rasterio, laspy, pyarrow, duckdb, trimesh, pygltflib, manifold3d, pillow; lock: compiler/requirements.lock). Not yet installed: PDAL (no conda/pixi
present; evaluate pixi/micromamba standalone), GDAL CLI, 3dfier/Roofer/val3dity/City4CFD (GPL/AGPL, local evaluation only, separate from core).
Priority: finish M0, then real-data ingestion (Rotterdam, Bergen); obtain a real inspectable scene; next report must include commands, artifact paths, tests,
time, peak memory, size, screenshots, limitations, next tasks.
