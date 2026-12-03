# RESEARCH REPORT: Exploratory prototype (E0) selection: ranked by uncertainty reduction per CPU-hour

- Task: XP-1   Workstream: cross-cutting (WS20 experiments)   Author model: Claude Opus 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Status: PROPOSALS ONLY. Nothing was run. Each prototype needs its own authorisation. All results would be labelled **EXPLORATORY**. None may be used as formal comparative evidence or to select an architecture, language, DB, CRS, index, format or renderer (DECISIONS.md "Undecided").

## 1. Executive summary
1. I picked and ranked **8 exploratory prototypes (XP-01..XP-08)**. Together they cover the six open questions named by the user. Each one is CPU-only, own-code, no-download and no-install. Each has a peak disk under 0.2 GB, and the set totals about 5 CPU-h (ESTIMATE).
2. Recommended first three: **XP-01** (predicate width witnesses), **XP-02** (grade-separation identifiability census) and **XP-04** (cost-model ranking-flip map). They are cheap and decisive, and they touch three different decision axes (DEDUCED).
3. None of the eight evaluates a candidate against hidden truth. They all **can start without EX-0** under E0. XP-08 carries the caveat in §8.
4. Excluded: anything that needs downloads, third-party libraries, a GPU, ARM, a remote machine or private data, and anything blocked by T-010 or R-003b-review (formal family comparisons, R-003b §8). See §5.

## 2. Requirements and problem IDs
- Open questions targeted (from the task): Q1 representation and ownership (A2 seam, R-001a F2, R-001e-M2); Q2 exact-predicate widths and determinism (C-08, DN-C/DN-D, R-016c §5.2); Q3 storage object-size and packing economics (R-024 rec. (b), R-017 X6); Q4 grade-separation identifiability (R-003b §5.2, A3/A6/D2); Q5 streaming corridor arithmetic (R-028 SV3, W1/W2); Q6 cost-model sensitivity (R-024 cost_model.py); plus release/update atomicity (R-024 rec. (d), R-016c class 5).
- Ranking heuristic (DEDUCED, not a measured score): (decision relevance × chance of falsifying a plausible assumption) ÷ CPU-h, with a bonus for zero external inputs and a penalty for bias risk flagged by reviews.

## 3. Existing inputs re-used (repo only; nothing fetched)
- Host capability, LOCAL-MEASURED by read-only check 2026-12-03: Python 3.14.10 with numpy 2.5.4 and stdlib `compression.zstd`; gcc, clang, rustc, node; zstd/xz/gzip CLIs. Load average about 2.7–2.9. `/home` showed 395 GB free (90%), not the 68 GB in AGENTS.md. The coordinator may want to update that; I did not edit it.
- Existing code: `research/reports/R-024/cost_model.py` and `prices.json` (projection model, unit audit at load).
- Public request sizes, DEDUCED from `datasets/bne_workload/REPORT_public_v0.md` (24 h aggregates; units assumed MB = megabytes as in that report):

| host | 24 h volume / requests | mean bytes/request |
|---|---|---|
| all 112 hosts | 3,340,357 MB / 40.4 M | 82.7 KB decimal. The report's "84.6 KB" equals MiB→KiB, so unit ambiguity is about 5% (DEDUCED). |
| tiles.mapterhorn.com | 1,030 GB / 17.2 M | about 60 KB |
| basemap.nationalmap.gov | 140 GB / 7.2 M | about 19 KB |
| tiles.maps.eox.at | 46 GB / 5.1 M | about 9 KB |
| tiles.tgforever.net (BNE-run) | 540 GB / 0.52 M | about 1.04 MB |

Caveats (from the BNE report, binding): only means are available (no percentiles), the content is third-party 2D map, DEM and imagery tiles, and the figures must **not** be used as a compiled 3D platform's bandwidth.

## 4. Candidate prototypes (ranked)
Common protocol for every XP:
- Location: `experiments/XP-NN/` (own empty dir; assigned at authorisation). Python runs as `python3 -I`, under `nice -n 19`.
- Record seed, tool versions, sha256 of every input file, wall time and peak RSS (via the `resource` module).
- Results headed `EXPLORATORY: not comparative evidence`.
- Fail-first: each prototype has a deliberately invalid fixture or baseline. If that fixture is not detected, the result is BLOCKED.
- Run one at a time. None is timing-sensitive, because counts are measured, not speed.

### XP-01 · Exact-predicate width witnesses (from R-016c Z1 + XR-01, corrected per R-016c-review F1) [Q2]
- **Question:** Do the reviewer's sufficient signed widths at q = 2^-17 m, inclusive endpoint (orient2d 85, orient3d 127, origin-side 124, incircle 169, insphere 213; strict endpoint 84/127/124/169/213), match real witnesses?
  - Does w-bit two's-complement evaluation recover the **exact value** (not just the sign) wherever the bound fits?
  - Does it **fail** where the review predicts? The predicted failures are orient3d inclusive at 2^-18 (+2^127) and incircle at w = 128.
- **Decision it changes:** It narrows the DN-C dyadic-quantum window (it does not select a quantum).
  - If witnesses need more bits than claimed, a 128-bit integer path for orient3d requires a coarser q or wider arithmetic.
  - If the bounds hold, that path stays admissible, but only for the predicates that fit.
- **Bounded implementation:**
  - Oracle: a homogeneous big-integer determinant in Python, in a separate module from the candidate code (independent formulation, F1).
  - Candidate: translated sum-of-terms with per-operation wrap emulated by masking to w ∈ {64, 128, 192, 256}, plus an overflow-detect variant.
  - Optional cross-check: own C `__int128` code compiled with the existing gcc (no install).
  - Cases:
    - review witnesses: alternating cube corners, origin-query rows (K,0),(0,K),(−K,0), 1 µm and 1 mm witnesses;
    - vertex-swap sign reversal;
    - repeated points and degeneracies;
    - 1e5 random extremal cases per cell, and 1e7 for the two decisive cells (orient3d w = 128 at 2^-17 and 2^-18).
- **Command shape:** `nice -n 19 python3 -I xp01_widths.py --preds o2,o3,os,ic,is --q-exp -13:-18 --endpoints strict,inclusive --widths 64,128,192,256 --n-cell 1e5 --deep o3:128:1e7 --seed 1 --out out/`
- **Inputs:** none (generated). **Peak disk:** < 50 MB. **CPU:** about 0.5–1 CPU-h (ESTIMATE).
- **Limitations:** Sampling cannot prove a bound; the analytic bound is the proof. XP-01 checks that the witnesses attain it and that the code matches. Single x86-64 host.
- **Must NOT conclude:** a quantum choice, int128-versus-multiprecision speed, behaviour of sign-only or adaptive algorithms, or cross-platform/GPU behaviour (R-016c-review F5).
- **Respects:**
  - R-016c-review F1: corrected endpoint table, exact-value versus sign separated, independent oracle, predeclared fail-first, degeneracies.
  - K-02, K-03, K-10: per-predicate bounds, with the strict 2^-18 result kept separate.

### XP-02 · Grade-separation identifiability census, forward model only (from R-026 X-W3, R-003b §5.2) [Q4]
- **Question:** For which (DSM pitch 1/2/30 m, noise σ, correlated-noise range, lidar density 0/0.5/2/10 pts/m², span, deck depth, passing element present or absent) are paired hidden worlds distinguishable from observations at all, **by any algorithm**? The paired worlds are:
  - bridge vs solid embankment vs embankment-with-culvert;
  - at-grade non-connecting crossing;
  - cut-and-cover / lower tunnel.
- **Decision it changes:**
  - If bridge vs embankment is indistinguishable (Bayes error ≥ 0.4, ESTIMATE threshold for "indistinguishable") across realistic σ without lidar or a passing element, then the reconstruction and authority layers must carry "prior-determined / unknown" class status as a first-class output that downstream physics must handle (DEDUCED consequence).
  - It also fixes attainable ceilings before any Track-2 gate is locked (T-010-02, R-003b-review F3).
- **Bounded implementation:**
  - Own numpy renderer of small 2.5D scenes (200 × 200 m).
  - DSM = first surface, using area-mean and max variants.
  - Lidar visibility is computed geometrically from scan angles, with **no class-conditioned masking**.
  - Noise: iid Gaussian plus a stationary Gaussian random field (FFT whitening on a torus), with an optional one-sided vegetation offset.
  - Per pair: Mahalanobis d² = Δμᵀ Σ⁻¹ Δμ and Bayes error Φ(−d/2) for two simple hypotheses. A worst case is taken over a nuisance grid: deck depth, side slope, ±σ_pos planimetric offset.
  - Validation fixtures:
    - identical worlds must give d = 0 exactly;
    - worlds that differ only under an occluded deck with zero lidar must give d = 0 (a renderer-leak test, the forward-model analogue of T-010-01);
    - a large visible difference must give d → ∞ as σ → 0.
- **Command shape:** `nice -n 19 python3 -I xp02_ident.py --pairs all --pitch 1,2,30 --sigma 0.1,0.5,2,5 --grf-range 0,30,300 --lidar 0,0.5,2,10 --span 10,30,60 --nuisance-grid 20 --seed 1 --out out/`
- **Inputs:** none. **Peak disk:** < 100 MB. **CPU:** ≤ 0.5 CPU-h (ESTIMATE).
- **Limitations:** The Bayes bound assumes known hypotheses, Gaussian noise and no model mismatch. A "distinguishable" result is therefore optimistic. Only "indistinguishable" findings are robust (an asymmetric result). Real DSM error is vegetation-biased, temporally mismatched and non-Gaussian.
- **Must NOT conclude:** the accuracy of any reconstruction method, real-world detection rates, or Track-2 gates and thresholds.
- **Respects:**
  - T-010-01: no candidate exists. The census *is* the "paired indistinguishable observations, different hidden class" control.
  - T-010-02: observability is defined per profile.
  - R-003b-review F1: geometry-driven visibility.
  - R-003b-review F2: culvert-fill, at-grade non-connecting and lower-tunnel cases included; opening and fill may coexist.
  - R-003b-review F3: metric ceilings bounded before gates.

### XP-03 · Range-read packing and request-count simulator calibrated to public BNE request sizes (from R-017 X6, R-028 X2, local part of R-024 X-C2) [Q3]
- **Question:** How much do pack size S and spatial order change requests per session, byte amplification, PUT count and index overhead? The sweep covers:
  - S: 1 object, 256 KB, 1, 4, 16 or 64 MB, or one archive with a directory;
  - order: row-major, Morton/Hilbert, random (adversarial);
  - coalescing gap g ∈ {0, 16 KB, 256 KB};
  - mean object sizes 9 / 19 / 60 / 83 / 1040 KB from §3.
- **Decision it changes:** It shows whether R-024 rec. (b) ("pack ≥ 256 KB–1 MB regardless of vendor") survives once the billed unit is a range GET, and whether large-archive range access keeps amplification low enough to stay a candidate packaging family. It narrows the tile/pack granularity question but selects no format.
- **Bounded implementation:**
  - Offsets only; no bytes are materialised.
  - Lognormal object-size distributions with σ ∈ {0.5, 1, 1.5}, each preserving the observed mean (the shape is an assumption).
  - Multi-LOD tile pyramid over 100 × 100 km.
  - At least 100 traces from the XP-06 trace generator: corridor, teleport, loiter.
  - Fail-first: random order must show higher amplification than the space-filling order, otherwise the harness is broken.
- **Command shape:** `nice -n 19 python3 -I xp03_pack.py --mean-kb 9,19,60,83,1040 --sigma 0.5,1,1.5 --pack 0,256K,1M,4M,16M,64M,archive --order row,morton,hilbert,random --gap 0,16K,256K --traces 100 --seed 1 --out out/`
- **Inputs:** the §3 table, copied into the run config with the sha256 of REPORT_public_v0.md. **Peak disk:** < 100 MB. **CPU:** ≤ 1 CPU-h (ESTIMATE).
- **Limitations:** no CDN range-caching semantics, latency or real traces. BNE sizes come from 2D third-party tiles. The mean is the only moment observed.
- **Must NOT conclude:** an archive or tile format (PMTiles/COG-like are candidates only), CDN hit ratios, or real bandwidth.
- **Respects:**
  - BNE report caveats: not platform bandwidth; units assumed.
  - T-010-04: no equal-fidelity byte comparison is made or implied.
  - T-010-09: workspace bound.

### XP-04 · Cost-model ranking-flip map / value-of-information (re-uses R-024 cost_model.py) [Q6]
- **Question:**
  - Which input, if measured, most often changes the cheapest stack and the top-3 ordering? The candidate inputs are get_kb, obj_kb, request hit, byte hit, delivery multiple and stored TB.
  - Where are the reversal boundaries?
- **Decision it changes:** It orders the M-001 measurement priorities (for example hit ratio vs object size vs delivery multiple) and tests whether the R-024 packing recommendation is robust across the grid.
- **Bounded implementation:**
  - A wrapper loads `cost_model.py` by path. The script is read fully before use and treated as local project code.
  - Grid:
    - get_kb ∈ {9, 19, 60, 83, 256, 1040, 4096};
    - obj_kb ∈ {= get, 256, 1024, 4096, 16384};
    - req-hit and byte-hit ∈ {0, .5, .8, .9, .95, .99};
    - multiples ∈ {0.1, 1, 3, 10, 30};
    - TB ∈ {1, 10, 25, 100, 500, 1000}.
  - Metric: the share of cells where sweeping one parameter over its plausible range changes the cheapest stack (a VOI proxy).
  - Fail-first: a deliberately unit-corrupted copy of prices.json must trip the existing audit (exit 2), and a swapped req/byte-hit fixture must change output.
- **Command shape:** `nice -n 19 python3 -I xp04_flip.py --model ../../research/reports/R-024/cost_model.py --prices ../../research/reports/R-024/prices.json --grid grid.json --out out/`
- **Inputs:** prices.json (2026-12-03 snapshot, hash recorded) and the §3 sizes. **Peak disk:** < 20 MB. **CPU:** < 0.1 CPU-h (ESTIMATE).
- **Limitations:**
  - Prices are list snapshots, and some figures are UNVERIFIED.
  - `[Nb]` capacity flags are documented defaults, not capacity. They are carried into every output row and never dropped.
  - List, multipart and Workers CPU charges are not modelled.
- **Must NOT conclude:** a provider or vendor choice, actual monthly costs, or contractual viability.
- **Respects:**
  - R-024-challenge F2: capacity flags preserved.
  - R-024-challenge F3: separate request and byte hits, minimum billable sizes.
  - PROJECT_STATE: no provider contact.

### XP-05 · Manifest/update protocol exhaustive model check (from R-028 X3, with R-016c class-5 trust cases) [release/update atomicity]
- **Question:** Under crash points, CDN staleness, client restart and one origin blackholed, does "immutable content-addressed packs + signed monotonic manifest + multi-origin plain HTTP" ever let a client do any of the following?
  - activate a mixed set;
  - accept an older manifest after a newer one (replay or rollback);
  - accept a self-consistent substituted manifest-plus-blobs set.
  - It also asks what minimal client state is required, for example a persisted highest version.
- **Decision it changes:**
  - It shows whether that release design (R-024 rec. (d), R-028) holds its invariants or needs extra mechanism: a persisted monotonic counter, expiry, or an atomic pointer at origin.
  - It feeds the class-5 contract.
- **Bounded implementation:**
  - Own Python BFS explicit-state model.
  - Actors: publisher, 2 origins, a CDN with stale entries, and a client with persistent state.
  - Bounds: ≤ 6 artifacts, ≤ 3 versions, a crash at every publisher step, restart at any client step.
  - The visited set is capped at 1 GB RAM. If the cap is hit, the run reports "bound reached".
  - Injected defects, each of which must yield a counterexample: non-atomic switch, mutable URL, non-monotonic manifest, unsigned manifest substitution, no persisted version.
- **Command shape:** `nice -n 19 python3 -I xp05_mc.py --artifacts 6 --versions 3 --origins 2 --defects none,nonatomic,mutable,nonmono,unsigned,nopersist --max-states 2e7 --out out/`
- **Inputs:** none. **Peak disk:** < 50 MB (RAM ≤ 1 GB). **CPU:** ≤ 0.5 CPU-h (ESTIMATE).
- **Limitations:** A model is not an implementation. Cryptography is abstracted as an ideal signature. There is no timing or real CDN semantics, and the bounds are small.
- **Must NOT conclude:** a CDN or hosting choice, security proof of real code, or performance.
- **Respects:**
  - R-016c-review F3 class 5: trusted manifest reference, substituted self-consistent manifest, expired or replayed metadata across restart.
  - AGENTS failure list: partial writes, crashes, restarts, races, stale versions.

### XP-06 · Corridor readiness discrete-event simulation (from R-028 X1) [Q5]
- **Question:** Find the required lookahead H for miss rate ≤ 1% / 0.1% versus the closed form v·T_ready, with:
  - heavy-tailed latency (p99 ∈ {0.5, 2, 5} s);
  - tile edge L ∈ {125, 250, 500, 1000} m and corridor w ∈ {0.5, 1, 2} km;
  - v ∈ {30, 82.3, 134.1, 223.5} m/s;
  - a concurrency cap k and a bandwidth cap B.
  - Outputs also include in-flight requests, prefetch RAM, and bytes/s and requests/s per client.
- **Decision it changes:**
  - It shows whether the request granularity needed for readiness at 223.5 m/s is compatible with request-priced economics (per-client req/s × clients vs the per-bucket defaults of 750–900 GET/s in R-024) and with XP-03 pack sizes.
  - It shows whether readiness must be decoupled from visual LOD (SV3).
  - Sanity check: modelled MB per player-hour against BNE's about 505 MB per player-hour ESTIMATE, order of magnitude only.
- **Bounded implementation:**
  - Own Python event simulation.
  - Byte density from the R-028 W1/W2 range of 1.5–7.6 MB/km² (ESTIMATE inputs).
  - Fail-first: the deterministic-latency case must equal the closed form within one tile, and a starved fixture (T_ready > H/v) must be flagged.
- **Command shape:** `nice -n 19 python3 -I xp06_corridor.py --v 30,82.3,134.1,223.5 --tile 125,250,500,1000 --w 0.5,1,2 --lat fixed,lognorm --p99 0.5,2,5 --k 4,16,64 --density 1.5,7.6 --seeds 20 --out out/`
- **Inputs:** none, plus the BNE player-hour figure for the sanity row. **Peak disk:** < 50 MB. **CPU:** ≤ 0.5 CPU-h (ESTIMATE).
- **Limitations:** These are sensitivity curves, not predictions. The density and latency models are assumptions, client decode cost is not modelled, and BNE content differs.
- **Must NOT conclude:** a streaming protocol, tile scheme or real client performance.
- **Respects:** the R-028 §8 caveat and the BNE caveats.

### XP-07 · Float near-tie flip census + certified-filter fallback rate (from R-016c Z3, XR-02 without third-party code, R-016b Y6) [Q2]
- **Questions:**
  - On this host, how often do binary64 orient2d and orient3d at ECEF magnitudes disagree with the exact sign, across builds?
    - Builds: gcc and clang at -O0/-O2/-O3, -ffp-contract=off/fast, -march=x86-64 or native.
    - Inputs: near-ties on the quantum lattice, plus a float32 local-offset variant.
  - Does a static error-bound filter with exact integer fallback (widths from XP-01) give 0 disagreements?
  - What is the **fallback fraction** (the cost of exactness)?
  - Side output: a tolerance-chain non-transitivity demo (0, 0.75T, 1.5T).
- **Decision it changes:** It quantifies whether exact discrete decisions are cheap enough to be the default for authoritative stages (determinism-contract level, DN-D), and confirms on this host that tolerance comparisons cannot serve as identity.
- **Bounded implementation:**
  - Own C code compiled with the existing compilers, and a Python oracle.
  - The filter bound is derived and written down before running. If the derivation is unreviewed, results are labelled "empirical filter".
  - Fail-first: the naive path must flip at least once on the near-tie fixture, otherwise BLOCKED (XR-02).
- **Command shape:** `nice -n 19 ./build.sh && nice -n 19 python3 -I xp07_flips.py --bins bin/ --mag 6.4e6 --q-exp -13:-17 --n 1e7 --seed 1 --out out/`
- **Inputs:** none. **Peak disk:** < 100 MB (binaries and logs). **CPU:** ≤ 1 CPU-h (ESTIMATE).
- **Limitations:** single x86-64 host and two compilers; no ARM, AMD/NVIDIA GPU or other libm.
- **Must NOT conclude:** cross-platform identity, GPU behaviour, a speed ranking, or a fleet difference (R-016c-review F5, K-14).
- **Respects:**
  - R-016c-review F1: fallback uses validated widths.
  - R-016c-review F5: scope.
  - K-14: the full execution model (flags and compiler versions) is recorded.

### XP-08 · Seam-band single-writer mechanism between a sampled ground and an exact interface curve (from R-001e-review M2, R-001a F2/E2) [Q1]
- **Question:** Is there a single-writer ownership rule for the band between a bilinear heightfield and an exact oblique deck-end interface curve that meets the given targets? The setup:
  - Targets: ≤ 5 mm step and ≤ 0.5 pp grade jump (proposed R-001a/R-001e trial tolerances).
  - Pitch p ∈ {0.25, 1, 2} m; angles 0/7/22.5/45°.
  - Ground: irregular non-polyhedral (band-limited analytic).
  - Rules:
    - R0 naive: no band owner (expected to fail);
    - R1 the interface owner writes the band samples, and the heightfield owner is forbidden to write them;
    - R2 an owned transition patch with its own ID and evaluator.
  - Also measured: record and byte overhead, and tile-cut invariance at 3 offsets through the band.
- **Decision it changes:** It narrows the A2 seam-ownership question that HF+E-with-exact-trims and interface-led layouts share. It shows whether a single-writer rule is feasible at practical pitches and at what record cost. It also shows whether two writers are unavoidable (R-001e-M2's dichotomy).
- **Bounded implementation:**
  - Own Python and numpy.
  - Fixture coordinates lie on a dyadic grid, giving an exact coordinate contract (T-010-06).
  - The oracle (analytic surface plus exact line) lives in a separate module and is evaluated on resolved query answers (heights and slopes along the seam).
  - The writer-count audit flags a "both owners write the band" invalid fixture.
- **Command shape:** `nice -n 19 python3 -I xp08_band.py --pitch 0.25,1,2 --angle 0,7,22.5,45 --rules R0,R1,R2 --tile-offsets 3 --ground bandlimited --seed 1 --out out/`
- **Inputs:** none. **Peak disk:** < 100 MB. **CPU:** ≤ 0.5 CPU-h (ESTIMATE).
- **Limitations:**
  - one fixture type (deck end);
  - no volumes, tunnels or multi-way junctions;
  - the rule's cost is counted in records and bytes only, with no edit or migration cost.
- **Must NOT conclude:** any ranking of HF+E vs hybrid vs volumetric families, or a family-level claim (T-010-05). Results are reported under the configuration as run and never relabelled (R-001e-H1).
- **Respects:**
  - R-001e-review H1: configurations defined by observable variables.
  - R-001e-review H2: physical-outcome gate; interface IDs and incidence are report-only diagnostics.
  - R-001e-review H3: irregular truth class.
  - R-001e-review M2: the identical rule is applied to both layouts.
  - T-010-03: independent oracle.

## 5. Comparative evaluation (ranking)

| Rank | ID | Question | CPU-h (EST) | Peak disk (EST) | External input | Falsifiable assumption | Start without EX-0 |
|---|---|---|---|---|---|---|---|
| 1 | XP-01 | Q2 widths | 0.5–1 | < 50 MB | none | "orient3d fits signed 128 at 2^-17 inclusive" (130 vs 127 dispute) | YES |
| 2 | XP-02 | Q4 identifiability | ≤ 0.5 | < 100 MB | none | "joint inference can tell bridge from embankment from DSM" | YES |
| 3 | XP-04 | Q6 cost sensitivity | < 0.1 | < 20 MB | repo code + BNE means | "object size dominates cost rankings" (R-024r) | YES |
| 4 | XP-03 | Q3 packing | ≤ 1 | < 100 MB | BNE means | "packing ≥ 256 KB–1 MB cuts request costs regardless of access pattern" | YES (uses XP-06 trace generator) |
| 5 | XP-05 | release atomicity | ≤ 0.5 | < 50 MB (≤ 1 GB RAM) | none | "CA packs + signed manifest + multi-origin is sufficient" | YES |
| 6 | XP-06 | Q5 corridor | ≤ 0.5 | < 50 MB | R-028 ranges | "H = v·T_ready suffices under heavy tails" | YES |
| 7 | XP-07 | Q2 determinism | ≤ 1 | < 100 MB | none | "exactness is cheap (low fallback)" | YES (after XP-01 for widths) |
| 8 | XP-08 | Q1 ownership | ≤ 0.5 | < 100 MB | none | "a single-writer seam band meets 5 mm without two writers" | YES, exploratory only. Results do not enter any comparison until the EX-0 oracle rules are frozen, and must be re-run if EX-0 changes the band oracle. |

Aggregate, all retained: about 0.6 GB disk and about 5 CPU-h (ESTIMATE). This is within the 2 GB budget when the prototypes run sequentially.

Considered but not selected, with reasons (DEDUCED):
- XR-05 own quadtree boundary-atom census: a good runner-up (rank 9), but closer to index selection.
- R-025 E2 synthetic dedup: it measures the project's own generator.
- R-016c Z8: the arithmetic is already settled (K-04/K-05).
- Z4 kill test: lower architectural information than XP-05.
- R-027 X1/X7: fail-first by construction, so tautological.
- R-025 E1: parameter ranges are not signed off.
- R-028 X5, R-003 lane fixtures and R-001a/b/c/e family trials: these need EX-0, candidates and LC criteria.
- R-003b §8: not usable per review.
- Excluded for downloads, third-party code, GPU, ARM or remote access: XR-07/10/16/20/22, X-C1..C7 and R-017 X1–X5/X7.

## 6. Failure modes and limitations (of this selection)
- The ranking is a judgement, not a measured value of information (HYPOTHESIS).
- XP-03, XP-04 and XP-06 share the BNE means. Their agreement is not independent evidence (AGENTS rule 4).
- The CPU-h and disk figures are ESTIMATEs. Each prototype should abort at 2× its estimate.
- Author-family bias: the same model family wrote the R-016c and R-001e findings these prototypes respect. Independent review of any result is preferable.

## 7. Cross-system dependencies
- XP-03 consumes the XP-06 trace generator, and XP-04 can consume XP-03 request counts.
- XP-07 uses XP-01 widths.
- XP-02 outputs inform future Track-2 gate ceilings (T-010-02). XP-08 informs the A2 band oracle in EX-0 and later freezes.
- None edits shared authoritative documents.

## 8. Recommended first three (each individually authorisable)
1. **XP-01**: it settles the open 127-vs-130-bit dispute and the DN-C quantum window with zero inputs in under 1 CPU-h.
2. **XP-02**: it is the only cheap way to bound what any reconstruction can know, and to set ceilings before Track-2 gates are locked, with no leakage surface.
3. **XP-04**: it is almost free, re-uses existing code, and tells M-001 which measurement would most change storage decisions.

All three can start immediately without EX-0 under E0.

## 9. Recommendations supported by evidence
- Authorise prototypes individually in the §8 order. Treat outputs as EXPLORATORY only (user decision 2026-12-03).
- Insufficient evidence exists to rank representation families. XP-08 deliberately avoids doing so.

## 10. Unresolved questions
- BNE units: is MB megabytes or MiB? Are hourly points means or peaks? Both affect XP-03, XP-04 and XP-06 inputs by about 5% and an unknown amount respectively.
- Acceptable "indistinguishable" threshold for XP-02 (proposed Bayes error ≥ 0.4) needs coordinator sign-off before the run.
- Whether XP-07's filter derivation needs a non-Claude check before its results are cited.

## 11. Primary-source references
None fetched. Inputs are repo files only:
- research/reports/R-016c-reproducibility-contracts.md §5.2, §8
- reviews/R-016c-review.md F1–F5
- reviews/R-001e-review.md H1–H3, M2
- reviews/T-010-methodology-review.md T-010-01..09
- reviews/R-003b-review.md
- research/reports/R-003b-joint-reconstruction.md §5.2
- research/reports/R-023-wave1-synthesis.md XR-01..23
- research/reports/R-024/ (cost_model.py, prices.json, architecture-and-risk.md X-C1..C8, R-024-report.md)
- research/reports/R-025 §8, R-026 §8, R-027 §8, R-028 §8, R-017 §8, R-001a §8, R-001b §8, R-001e §8
- datasets/bne_workload/REPORT_public_v0.md
