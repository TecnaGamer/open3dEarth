# RESEARCH REPORT: Navigation and dynamic infrastructure (WS13); streaming and client installation (WS18)

- Task: R-028   Workstream: WS13, WS18   Author model: Sonnet 5.5 (claude-sonnet-5-5)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. Workloads additionally carry **PROJECTED** (no observed data; see 0.2).
- Inputs read: AGENTS, TASKS (R-028 row), REQUIREMENTS (R-NET, R-OFF, R-DYN, R-ECO), requirements/traceability headings, requirements/source/worldgen-hard-list-1202.md (A11, B7, C4, C5, E1, E3, E5, E6, F1), R-003 (sections 3.2, 7, X3, X7), R-003b section 8.4, R-016 and R-016b (headline sections, I1-I5, C-02), R-017, R-019b (streaming families, Q1, Q6, capability table), R-021 section 3.3, R-021b section 3.6, R-023 (coverage map, W2-F, W2-G, W2-M), R-024 report and workload-assumptions.md, R-025 streaming notes, datasets/bne_workload/REQUEST.md section 7.
- **No new web sources were fetched in this task.** Every PUBLISHED label below is inherited from the cited in-repo report and is only as strong as that report (R-023 section 0 item 8: many rest on small-model summaries). Nothing was installed, downloaded or run. Nothing here selects a format, DB, protocol, renderer, CRS or language (AGENTS rule 5).

## 0. Scope notes

0.1 **Two workstreams, one shared invariant.** WS13 (what may move where, and what changes over time) and WS18 (how bytes reach a client and become usable) meet at one point: *a dynamic or navigational fact must reference stable canonical geometry/feature IDs, and a delivered artifact must be identifiable and verifiable independent of when or from where it was fetched.* Section 7 develops the dependencies.

0.2 **Workload evidence status.** No observed BeamNG.Earth (BNE) statistics are available. datasets/bne_workload/REQUEST.md section 7 records only that the public stats pages are JS shells with placeholder values and that no bandwidth, cache-hit, object-size or player-hour data was obtained; M-001 is pending. Therefore every number in section 4 is **PROJECTED**: derived from stated physical parameters and R-017/R-024 ESTIMATE anchors, not from any measured use of this or any other platform. The new platform is not assumed to behave like BNE. BNE items cited from the hard list (e.g. "480+ m ahead at 184 mph", "goal 500 mph", "NYC cold 7.5 min vs 7 s goal") are user-supplied requirement context in requirements/source, not published or measured evidence available to this report; they are used only as *scenario parameters*.

## 1. Executive summary

1. **Insufficient evidence to choose any navigation representation, streaming family or update granularity.** The repo has structural findings and ESTIMATE-grade sizes only; no run has measured request counts, coalescing, update churn or client cache behaviour. Eight CPU-only experiments are proposed (section 8); none has run and each needs methodology review first.
2. **Navigation is a derived but identity-bearing layer, not a second truth.** R-003 (l.280) already requires the lane/road graph to reference geometry IDs. R-003b section 8.4 replaces "strongly connected across tile boundaries" with *legal directed movement preservation* (LC1-LC5). Signals, signs, restrictions and closures are further attributes keyed to the same IDs (DEDUCED).
3. **Dynamic layers must not enter the hash of persistent artifacts.** R-016 I1/I4/I5 and R-016b C-02 imply cache keys must be exact content identities. If closures, signal state or snow were baked into base tiles, each condition change would invalidate base content and defeat caching. R-DYN points the same way. The only dynamic-export evidence is R-019b Q6 (options A/B/C); none is evidenced as best (DEDUCED).
4. **Streaming is at least six workload classes with different binding constraints** (section 4): readiness for driving and flight; request count and range coalescing for browsers; throughput and resumability for regional and bulk download; compiler-side acquisition is not a client workload and must not share a cost model with the others (R-024 separates P1/P2 from P5).
5. **Readiness at speed is a physical invariant, not a visual-LOD property.** R-019b notes 3D Tiles geometric-error LOD is visual, not physical. Required horizon H >= v x T_ready (DEDUCED): at 500 mph (223.5 m/s) a 5 s p99 ready time needs about 1.1 km; at 184 mph (82.3 m/s) about 0.41 km.
6. **Failure handling is the weakest area.** Partial updates, base/overlay version skew, stale manifests, cache poisoning and reused IDs are listed with detection criteria (sections 6, 8). R-023 W2-M (store failure behaviour) is still unassigned; X3/X4/X6 cover the delivery side only.
7. **Largest unknowns:** real bytes/km2 per class (R-017), requests per session and coalescing (R-017 X6, unrun), update churn (R-017 X7, unrun), client working set and cold-load time (WS18 had no prior research), data availability for signal timing and closures (no source catalogued).

## 2. Requirements and problem IDs

| ID | Item | Where covered |
|---|---|---|
| A11 | Road AI graph and traffic: U-turns at loaded-graph edge, no tunnel graph, AI lost at interchanges (hard list; MITIGATED/OPEN) | section 3 |
| B7 | Snow/weather only from observation | 3.4 (layer rules; no source research) |
| C4 | Lights, signs, furniture | 3.3 |
| C5 | Parked cars, traffic | 3.4 (runtime state vs persistent) |
| E1 | Cold-load cost (hard list: 7.5 min vs 7 s goal in BNE context) | sections 4, 5 |
| E3 | Cache keys and staleness | section 6 |
| E5 | Hitches and high-speed streaming; collision ready 480+ m ahead | sections 4, 5 |
| E6 | RAM/CPU totals | section 4 inputs (budgets are model inputs, unmeasured) |
| F1 | Engine terrain-collision radius (about +-512 m per hard list) | 5.3 (adapter limit, not canonical) |
| R-NET, R-DYN, R-OFF, R-ECO, R-ENG, R-DET, R-LIC | Invariants | 0.1, section 7 |

Invariants proposed for approval (not adopted):
- **NV1** The routing graph has no geometry of its own; every edge/lane/turn references canonical geometry IDs (R-003 l.280).
- **NV2** Legal directed movement set preserved exactly (R-003b LC1); reachability equality (LC2); terminals carry reasons (LC3); partition invariance (LC4).
- **NV3** Any dynamic fact (closure, signal state, condition) is an overlay keyed to stable IDs with a validity interval and base-version binding; it never mutates base content.
- **SV1** Delivered artifact identity is the exact content hash (R-016b C-02: tolerance-equality is not a key).
- **SV2** A client mounts only a consistent set named by one verified manifest (R-016 I4 atomic releases).
- **SV3** Readiness at horizon H is independent of visual LOD (E5).
- **SV4** Each workload class has its own model; no class inherits another's parameters.

## 3. Navigation and dynamic infrastructure (WS13)

### 3.1 Existing research (in-repo, with inherited labels)
- OpenDRIVE (ASAM 1.9.0): roads, lane sections, lane links, junction types, signals/objects, bridges/tunnels as objects; static; dynamics delegated to OpenSCENARIO (not verified) - PUBLISHED via R-019b. Licence: R-019b section 3 "unlimited license to use" (R-023 C-09), non-advice.
- Lanelet2: C++/Python, BSD-3-Clause, 2D/3D, routing-graph module (R-003 l.99-103; Poggenhans et al., ITSC 2018) - PUBLISHED. R-003 l.110: converting parametric data into a traffic graph loses geometry; a canonical lane graph must keep the reference - DEDUCED.
- OSM `lanes`: consumers "can mostly treat the lanes tag as a minimum"; ways must be split where lanes change; transition location not addressed (R-003 l.119-120) - PUBLISHED.
- SUMO (EPL-2.0) generates junction surfaces itself; OpenDRIVE does not encode them (R-003 l.198, l.212). netconvert capabilities otherwise UNVERIFIED (R-021 l.80).
- CityGML 3.0: Transportation Section/Intersection, TrafficSpace, predecessor/successor relations; Dynamizer (time series, sensors) and Versioning modules (R-003 l.89-91; R-019b l.111, l.124) - PUBLISHED via secondary reports.
- Dynamic mechanisms: native in CityGML Dynamizer, USD time samples, I3S 1.10 `timeInfo`; absent in 3D Tiles 1.1 and OpenDRIVE (R-019b l.124) - PUBLISHED via R-019b.
- Hard list A11/C5: "U-turns at the edge of the loaded graph, no tunnel graph, AI drives off bridges and gets lost at interchanges"; adaptive/distant traffic - user-supplied BNE context; mechanism details unavailable.
- **Not covered by any in-repo report** (INSUFFICIENT EVIDENCE; background knowledge only, HYPOTHESIS, uncited): routing-algorithm literature (including how speed-up structures cope with changing edge costs), OSM conditional-restriction tagging, signal-phase data availability, schedule feeds, Lanelet2 regulatory-element semantics beyond the routing module.

### 3.2 Routing graph versus physical geometry
- **Separate concerns (DEDUCED from R-003, R-003b).** Geometry answers "where is the surface". The graph answers "which movements are legal, in which direction, at which cost, under which conditions". They change at different rates (geometry: survey/edit; legality: regulation; conditions: minutes to days).
- **N1 - graph as a derived, ID-referencing artifact compiled with the world.** Pros: determinism and partition invariance testable (LC4, R-016 I1); content-addressable. Cons: recompile on regulation change; tiled graphs need boundary stubs with reasons (LC3). Compatible with R-OFF.
- **N2 - graph derived at the consumer (adapter) from geometry plus attribute layers.** Pros: engine limits (A11 is an engine-graph problem) live in the adapter, consistent with R-ENG. Cons: several implementations may differ; LC1/LC2 become adapter tests; cold-load cost (E1) moves to the client.
- **N3 - canonical movement relation (turn-level facts) plus optional per-consumer acceleration structures.** Canonical store keeps only the legal movement relation and provenance; acceleration structures are disposable caches keyed to graph version, with no authority. Literature on such structures was not read (INSUFFICIENT EVIDENCE).
- **Comparison:** accuracy, resources, planetary scalability: INSUFFICIENT EVIDENCE to rank. DEDUCED only: N3 minimises the authoritative surface and keeps it independent of consumer runtime limits; whether it costs more at compile time or on the client is unmeasured.

### 3.3 Legal directed connectivity, signs, signals
- Criteria LC1-LC5 (R-003b section 8.4) supersede R-003 X3/X7 strong-connectivity: strong connectivity is wrong for one-ways, dead ends, ramps and region edges (DEDUCED, R-003b).
- **Extension (PROPOSED):**
  - **Regulatory facts as first-class features** referencing a lane/edge/node ID and, where relevant, a geometry position: speed limit, stop/yield, no-turn, vehicle-class restriction, priority, signal-controlled node. Each carries provenance class (measured/corroborated/inferred, R-003 INV-T7) and licence ID.
  - **Signs and signals have two aspects:** (a) regulatory semantics (what is legal): canonical, graph-relevant; (b) physical object (post, head, position, appearance): C4 furniture. They may share one ID. Semantics must not be recoverable only from a rendered mesh (DEDUCED).
  - **Signal state** (phase, timing plan) is time-varying runtime data. No source for phase/timing was found in any catalogue (R-019, R-021, R-021b): INSUFFICIENT EVIDENCE that open data exists at scale. Without data only signal presence and control relations (which approach is controlled, which movements conflict) can be canonical; phase is simulation-owned (HYPOTHESIS).
  - **Conditional/time-bounded restrictions** (hours, seasons, vehicle class): availability in source data not verified in-repo (HYPOTHESIS). The model must carry a validity predicate, not a boolean.

### 3.4 Time-varying and dynamic layers
- R-DYN: persistent geometry separate from weather/snow/water conditions/traffic/season; snow only from observation (B7; user rule 2026-11-27 per hard list). No snow observation source is catalogued (R-023 section 5.1 B7).
- R-019b Q6 options: (A) no dynamic export in v1; (B) condition layers as separate time-indexed datasets keyed to stable IDs, format-neutral; (C) native time mechanisms per target. DEDUCED: B protects identity (I5) but needs key stability; A leaves each adapter to invent its own; C fragments semantics and some targets have none. **No recommendation beyond: NV3 must hold under any option.**
- **Layer classes (PROPOSED taxonomy):**

| Class | Examples | Validity | Authority | Cache/identity treatment |
|---|---|---|---|---|
| D0 persistent | geometry, lane topology, fixed signs | release-bound | canonical | content-hashed, immutable per release |
| D1 scheduled/recurring | hours-restricted access, seasonal closure, tidal water | interval/recurrence rule | canonical rule + provenance | rule is persistent; evaluated against a clock by consumer |
| D2 observed/event | construction closure, snow depth, flood, incident | observed-at + expiry | external observation feed | separate versioned overlay; never merged into D0 bytes |
| D3 simulated/runtime | signal phase, traffic, parked cars (C5) | runtime only | engine/simulation | not distributed as world data |

- **Closure semantics:** an overlay record `(target ID set, effect, valid-from, valid-to, observed-at, source, base-version binding)`. Routing effect: edge/movement removed or cost-modified. Geometry effect: none unless a separate physical-object layer says so (barriers). Expiry must not require a base re-release (DEDUCED).
- **Reused-ID hazard:** if an ID is retired and later reassigned, an old overlay silently applies to the wrong feature. Candidate mitigations: IDs never reused (lineage-stable, R-016 I5), or overlay carries `(ID, fingerprint or base version)` and consumers refuse mismatches. Which is adequate is unevidenced; X6 tests detection.
- **Stale overlays:** need consumer-enforced `expires`, and "no information" distinct from "no closure" (missing is not zero; cf. R-019b noData).

### 3.5 Tunnel/bridge/stacked graph
Hard-list A11 reports "no tunnel graph". R-003 l.214: tunnels and bridges must be in the graph, derived from canonical network IDs, not per tile. DEDUCED: edges on stacked structures must be assigned by structure/layer ID, not xy proximity, or interchange errors reappear. Grade-separation inference accuracy is outside this report (W2-C).

## 4. Workload classes (all PROJECTED; none observed)

The model needs the inputs listed. Illustrations are arithmetic from stated parameters. Density anchor: R-017 class table, 1.5-7.6 MB/km2 of land average (DEDUCED in R-017; ESTIMATE). Urban density is probably higher; no measured value (HYPOTHESIS). Bandwidth is raw payload only, excluding protocol overhead and cache misses.

| # | Class | Binding constraint | Inputs the model needs (all unknown unless marked) | Projected illustration (arithmetic only) |
|---|---|---|---|---|
| W1 | Interactive ground streaming (driving) | p99 time-to-ready at lookahead horizon; hitch time | speed distribution v; corridor width w; continuous vs teleport; client RAM/CPU/disk budget; decode throughput; object granularity; origin RTT/bandwidth; cache-hit fraction | v=82.3 m/s (184 mph), w=1 km: 0.0823 km2/s x 1.5-7.6 MB/km2 = 0.12-0.63 MB/s (about 1-5 Mbit/s); horizon at T_ready 5 s = 0.41 km |
| W2 | High-speed ground | same; horizon scales with v | as W1, v up to scenario cap (hard list: ladder to 300+ mph, goal 500 mph) | v=223.5 m/s, w=2 km: 0.447 km2/s x 1.5-7.6 = 0.67-3.4 MB/s (about 5-27 Mbit/s); horizon at T_ready 5 s = 1.1 km |
| W3 | Flight / aerial | far-field LOD breadth and bytes, not collision | altitude, speed, view distance, LOD schedule, far-field representation | corridor of tens of km at altitude; bytes/s depend on far-field density, unmeasured: INSUFFICIENT EVIDENCE |
| W4 | Browser visualisation | request count, time-to-first-pixel, memory cap | request-size distribution, coalescing factor, objects per view, JS/WASM decode cost, connection limits, mobile bandwidth | R-017 example: 10,000 MAU x 4 sessions x 500 MB = 20 TB/mo (ESTIMATE; session volume unevidenced) |
| W5 | Regional download / offline region (also teleport cold start) | total bytes, resumability, time-to-usable, device storage | region area, tiers, compression, install = copy or decode, partial-region usability | 1,000 km2 x 1.5-7.6 MB/km2 = 1.5-7.6 GB (DEDUCED; textured tiers higher per R-017 anchors) |
| W6 | Bulk export (other engines/GIS) | throughput, completeness, licence record travel, adapter cost | selection polygon, adapter, layer set, licence aggregation (R-014, non-advice) | unquantified; per-target adapter research deferred (R-019b Q7/Q8) |
| W7 | Compiler-side acquisition (raw sources) | upstream rate limits, frozen-manifest determinism (R-016), disk | per-source size (R-021 catalogue, many UNVERIFIED), upstream terms, retry/resume, checksum availability | **Not a client workload.** Separate model (R-024 P1/P2); do not reuse W1-W6 parameters |
| W8 | Update/refresh (all classes) | update bytes vs bytes actually changed; version-skew window | churn u (R-024 default 3 %/month is a placeholder ESTIMATE), re-publish granularity, retained versions | R-017 section 5.3 formula; no churn evidence |

Cross-class notes:
- **Teleport vs continuous** (hard list E1): cold start is a W5 behaviour, not a W1 rate problem; modelling teleport as streaming rate is an error (DEDUCED).
- **Egress cost is class-dependent:** R-024 shows request fees dominate on free-egress providers for small objects ($0.36/TB delivered at 1 MB objects vs $18/TB at 20 KB on R2, DEDUCED within R-024). This couples object size to class (W4 vs W6); no measured request distribution exists.
- Peak-to-mean and release-day spikes (R-024 workload-assumptions section 5 item 6): unknown.

## 5. Streaming and client installation (WS18)

### 5.1 Existing research (in-repo)
- 3D Tiles 1.1: OGC Community Standard 22-025r4; tileset hierarchy plus implicit tiling; geometric-error LOD; no time-dynamic content; 2.0 in development (R-019b l.46-50) - PUBLISHED via R-019b. cesium-native/CesiumJS Apache-2.0 (R-021 section 3.3).
- I3S (spec CC BY-ND 4.0, implementation unrestricted; has `timeInfo`), OGC API - Tiles (service interface), PMTiles/COPC/COG/FlatGeobuf (static range-read single files) (R-019b Q1; R-017 section 2).
- Geometry clipmaps (Losasso and Hoppe 2004; project page read; 40 GB height map compressed about 100x, 60 fps) and chunked LOD (Ulrich 2002; SEARCH-ONLY) are height-per-xy and say nothing on true-3D or underground (R-021b section 3.6, DEDUCED).
- Flight-sim precedent: MSFS source data 2-3 PB, claims vary, streamed on demand (R-017 [9]; PUBLISHED claim, no primary read). Google Photorealistic 3D Tiles: no published size (R-017 [10]). No latency data from either.
- KTX2 mips stored smallest-first "for streaming" (R-019b l.43). Appearance only.
- Hosting (R-024, R-017): single-file range archives need only static hosting but rewrite whole file on update; content-addressed chunk stores give cross-release dedup at indirection/GC cost; Cloudflare 512 MB cache cap and R2 5 TiB object limit found; no provider AUP for continuous public geospatial streaming read; CDN range-cache behaviour untested. R-024 rec (d) multi-origin manifest/base URL from day one is a project-internal recommendation, not a decision.
- Determinism of published artifacts (R-016, R-016b): same frozen manifest + same compiler identity gives same bytes only at declared levels L0/L1; tolerance-equal results are not transitive and cannot be keys (C-02); releases are atomic immutable sets (I4); cache identity includes full dependency identity (I2).

### 5.2 Candidate approaches (no selection)

| ID | Approach | Update granularity | Range reads | Notes |
|---|---|---|---|---|
| S1 | Hierarchical tileset, per-tile objects (3D Tiles/I3S family) | per tile | per object, often no ranges | many small objects multiply request cost (R-024); LOD is visual |
| S2 | Packed range-read archives per region/layer | whole-archive rewrite (log-structured appends unevidenced) | native | whole-file corruption blast radius; CDN range caching untested |
| S3 | Content-addressed chunk store + Merkle-style per-release manifest | per chunk | via pack/index (unevidenced) | dedup only if bytes identical (R-016); GC/indirection cost |
| S4 | Offline regional packages installed as units | per package (deltas unevidenced) | n/a | coarser update; simple region atomicity |
| S5 | Compile-on-request / server-side adaptive generation | per request | n/a | BNE-style on-demand worldgen (hard-list E1); moves cost from egress to compute; conflicts with R-OFF unless measured to pay off |
| S6 | Hybrid per layer (meshes, networks, fields, points, overlays differ) | mixed | mixed | R-019b Q1 option (B); duplicates tooling |

Comparison (accuracy, complexity, resources, planetary scalability, licensing): **INSUFFICIENT EVIDENCE to rank.** DEDUCED only: S2 and S3 are not exclusive (chunks packed into archives); S5 shifts the dominant cost to compute and breaks offline-first unless limited; share-alike obligations travel with copies (R-017 section 4E, R-014 non-advice), so mirrors and offline bundles must carry per-source licence records (R-LIC).

### 5.3 Requirements regardless of approach
- **Manifest** as the only root of trust: lists artifact IDs (content hashes), sizes, version, schema version (I3), licence records, and dependency relations including base-to-overlay binding. Signing and transport undecided.
- **Install granularity and update granularity are separate parameters:** a client may install regions but update tiles or chunks; their ratio sets update bytes (X7).
- **Offline regions:** need an explicit region definition including halo (R-016 X7; the hard list E4 cites 64 m halo in BNE context), pin vs evict policy, and a completeness check (every artifact in the region closure present and hash-correct).
- **Cache behaviour:** a client cache keyed by content hash is safe against stale-URL problems; URL-keyed caches (including CDNs) are not (X4). Immutable naming is one mechanism; short-TTL manifest plus immutable payloads is another. No choice made.
- **Engine-limit decoupling:** F1 (about +-512 m collision radius in one engine) is an adapter constraint (R-ENG). SV3 is stated in canonical terms (metres ahead, seconds ready) and each adapter maps it.
- **Client resource totals (E6):** RAM/CPU/GPU/disk budgets are model inputs, unevidenced for target hardware; R-025 flags per-material draw-call/state cost as unmeasured.

## 6. Failure modes and limitations

| # | Failure | Mechanism | Invariant | Detection (see section 8) |
|---|---|---|---|---|
| F-1 | Partial update | crash/disconnect mid-install; some artifacts new, some old | SV2 | client always holds old complete set or new complete set; resume completes or rolls back (X3, X8) |
| F-2 | Base/overlay version skew | overlay v7 targets base v6 IDs | NV3 | overlay carries base binding; mismatch refused or explicitly degraded (X6) |
| F-3 | Cross-region release skew | neighbouring regions from different releases; seam mismatch (E4) | SV2, R-016 I4 | manifest declares a compatible release set; cross-release seams bit-identical or forbidden (X3) |
| F-4 | Stale manifest | CDN/ISP serves old manifest after publish; new payload names absent from old manifest, or the reverse | SV1, SV2 | monotonic manifest version; client detects regression; immutable payload naming (X3, X4) |
| F-5 | Cache poisoning / substitution | wrong bytes under an existing URL; truncated range cached as whole | SV1 | per-artifact hash verified before use, including range-assembled results (X4) |
| F-6 | Reused IDs | retired ID reassigned; overlays, bookmarks, saves bind to wrong feature | NV3, R-016 I5 | ID-lineage ledger; overlay fingerprint check (X6) |
| F-7 | Range-read anomalies | server ignores Range and returns 200 whole body; object changes between ranges | SV1 | assemble-and-verify; mid-sequence change fixture (X4) |
| F-8 | Non-deterministic published bytes | same manifest, different bytes on different workers (R-016b non-L0 fields) | R-016 I1 | hash mismatch; dual-run verification before publish (R-016b C-05) |
| F-9 | Overlay churn invalidates base caches | dynamic data baked into tiles | SV1, NV3 | base hash unchanged under overlay-only change (X6) |
| F-10 | Starved horizon | latency spike at speed | SV3 | miss rate vs H curve; defined degraded mode, not a hole (X1) |
| F-11 | Graph boundary dead-ends | graph ends at loaded-region edge (A11) | LC3 | every terminal has a reason; region-edge terminals marked "data boundary" (X5) |
| F-12 | Eviction removes pinned data | cache pressure | offline-region invariant | pinned never evicted; quota enforced (X8) |
| F-13 | Clock errors | wrong device clock evaluates schedules or expiries | NV3 | consumers use observed-at and manifest time, not only the local clock (HYPOTHESIS that this suffices) |
| F-14 | Licence record loss in mirrored bundles | share-alike/attribution not carried | R-LIC | bundle verification includes licence manifest (non-advice) |

Limitations: no real traces; no hardware measurements; no provider terms for sustained public streaming; cost figures are list-price snapshots; routing-algorithm literature and regulation/signal data availability not read.

## 7. Cross-system dependencies and ownership conflicts

- **WS03 / R-003, R-003b:** owns lane/graph criteria LC1-LC5. This report adds regulatory facts and overlays on top. Boundary between WS03 (topology, geometry references) and WS13 (regulatory semantics, overlay layer) unresolved (Q1).
- **WS04/05 structures:** stacked-graph correctness depends on structure/layer IDs (W2-C).
- **WS15 / R-015:** tile/region partition and halo; "partition is a frozen manifest input" (R-023 C-19).
- **WS16-17 / R-016, R-016b, R-017, R-024, R-025:** determinism levels, manifest identity, update granularity, hosting, tier sizes. Streaming parameters cannot be set until R-017 X5-X7 and R-024 X-C series produce measurements.
- **WS19 / R-019b:** format capability table; Q1 (streaming family) and Q6 (dynamic export) belong to the decision gate, not this report.
- **WS20 oracle:** fixture library should include closure, ID-reuse and version-skew fixtures (W2-A).
- **R-022 (BNE data sharing):** blocked on authorised inputs; would supply the only real workload numbers.
- **Ownership conflicts (unresolved):** sign/signal semantics vs physical object (WS13 vs WS10/C4); overlay validity/clock rules (WS13) vs release manifests (WS16); client cache policy (WS18) vs hosting terms (R-024).

## 8. Recommended experiments and acceptance criteria

Constraints: CPU-only; no download, install or network; each under 2 GB disk and RAM; synthetic or locally generated data only; each **requires methodology review (preferably non-Claude, R-023 section 4.3) before running**; none has run. Thresholds are PROPOSED, have no empirical or design-code support, and must be approved BEFORE running. Each includes a fail-first check: a deliberately invalid fixture must be detected.

| ID | Purpose | Method | Acceptance (PROPOSED) | Cost |
|---|---|---|---|---|
| X1 | Horizon vs readiness | Discrete-event simulation over a synthetic tile grid; v in {30, 82.3, 134.1, 223.5} m/s, continuous and teleport; parameterised latency (fixed and heavy-tailed); no real network | (a) deterministic-latency case equals closed form H = v x T_ready within one tile; (b) starved fixture (T_ready > H/v) flagged; (c) miss rate vs H and tile size tabulated. Output is a sensitivity table, not a prediction | <1 CPU-hour, <100 MB |
| X2 | Range-read coalescing and request counts | Local synthetic archive (<=1 GB), tile index in (a) row-major (b) space-filling-curve order; replay >=100 synthetic view traces (cf. R-017 X6); count requests, bytes, amplification | report p50/p95 requests/session and amplification per ordering and object size 20 KB-1 MB; adversarial-order fixture must show higher amplification than the good order | <=2 GB, CPU |
| X3 | Manifest/update protocol model check | Exhaustive state enumeration (small Python script, no installs) of publisher, stale-able CDN and client with crash points; artifacts <=6, versions <=3 | SV2: no reachable state where the client uses an unsupported mixed set; each injected defect (non-atomic switch, mutable URL, non-monotonic manifest) yields a counterexample; zero counterexamples for the modelled protocol | minutes, <100 MB |
| X4 | Integrity and cache-poisoning fixtures | In-process byte-source simulator returning truncated, substituted, stale, whole-body-for-range and mid-sequence-changed objects | 100 % detection on every fixture class at the verification layer; 0 false positives on valid fixtures; report verification CPU cost per MB | <1 GB |
| X5 | Graph/geometry consistency | R-003/R-003b synthetic fixtures (2-3-2 lanes, roundabout, tunnel, bridge, ramps, one-way) with oracle movement set; compile unsplit vs tiled with shifted boundaries and varied worker counts | LC1 exact movement-set equality; LC2 reachability equality; LC3 every terminal has a reason and none at a tile boundary except "data boundary"; LC4 identical IDs/edges across partitions; 100 % of edge references resolve to geometry IDs; invalid fixtures (dropped movement, added illegal turn, orphan edge) detected | CPU, <500 MB |
| X6 | Overlay version skew and ID reuse | Synthetic base v1-v3 with edits, splits, merges, deletions and a deliberate ID-reuse case; overlays bound to v1/v2 | (a) base hash unchanged by overlay-only change; (b) overlay targeting a missing/changed ID refused or flagged 100 %; (c) ID-reuse fixture detected under the proposed binding rule and undetected under a positional-only rule (proves the test can fail); (d) expired overlays have zero effect | CPU, <200 MB |
| X7 | Update granularity model | Parametric model plus synthetic change events (single feature, regional, bulk) across per-tile, per-region-archive and per-chunk packaging; reuse R-017 X7 inputs if that is run | report bytes re-downloaded vs bytes changed per granularity; model validated on a fixture with known answer; no churn rate asserted without data | CPU, <1 GB |
| X8 | Offline region cache invariants | Simulation of quota, pin, eviction, partial install, resume, with synthetic region closures including halo | pinned bytes never evicted; partial install detected 100 %; completeness check passes only if every closure artifact is present and hash-correct; missing-halo fixture fails | CPU, <200 MB |

Caveat: X1/X2/X7 results are only as good as their input assumptions; they produce sensitivity curves, not predictions of any real platform. R-023 gates (approved thresholds, non-Claude review) apply.

**Measurement requests (need authorisation, not experiments):** observed aggregate BNE statistics per R-024 workload-assumptions section 5 (MAU, bytes/session, request-size histogram, cache-hit, hot set, geographic split, peak-to-mean, update cadence) and, if shareable, streaming traces. Nothing was requested or read.

## 9. Recommendations supported by evidence

1. **Do not select** a streaming family, packaging granularity, protocol or routing structure: INSUFFICIENT EVIDENCE. Keep S1-S6 and N1-N3 open.
2. **Put NV1-NV3 and SV1-SV4 forward for approval as candidate invariants**; they follow from R-003, R-003b, R-016, R-016b, R-019b and R-DYN (DEDUCED) and choose no mechanism.
3. **Model the classes in section 4 separately.** Never reuse BNE-derived numbers across classes. Keep compiler-side acquisition (W7) out of client cost models.
4. **Keep dynamic overlays out of persistent artifact bytes** (NV3, F-9) whichever R-019b Q6 option is chosen.
5. **State readiness as horizon and time (SV3), independent of visual LOD**; do not inherit an engine's collision radius into canonical delivery.
6. **Wording supersession:** where reports say "strongly connected graph" or treat tolerance-equal artifacts as identity, apply R-003b section 8.4 and R-016b C-02 (filed corrections; source reports not amended).
7. **Run X3, X4, X5, X6 first** (no calibration data needed; they test invariants directly), then X1, X2, X7 as sensitivity studies.

## 10. Unresolved questions

- Q1 Who owns the regulatory-semantics layer (signs, signals, restrictions): WS03, WS13 or WS10/C4? Is one shared ID for semantic and physical aspects acceptable?
- Q2 Are open sources for signal presence/timing, conditional restrictions, closures and construction available at useful coverage and licence? (No catalogue entry; needs a source survey; licence readings are non-advice.)
- Q3 Which routing structures tolerate frequent edge-cost or closure changes at planetary scale? (Literature not read.)
- Q4 What are the real client constraints (RAM, CPU, disk, bandwidth, engine collision radius) for target platforms? E6 totals unmeasured.
- Q5 Does the overlay need cryptographic provenance, and who signs observation-derived layers (snow, closures)? Trust model undecided.
- Q6 Real update churn, request-size distribution, coalescing factor, CDN range-cache behaviour and provider AUP for sustained streaming: unmeasured/UNVERIFIED (R-017, R-024).
- Q7 Is compile-on-request (S5) in scope at all, given R-OFF?
- Q8 Delta/patch install for large regional packages: no evidence either way.
- Q9 Is teleport an in-scope interactive feature (hard list E1) or an installed-region precondition?
- Q10 Time source and clock-trust model for schedules and expiries (F-13).

## 11. Primary-source references

No new primary sources were opened in this task. Everything below is inherited; verify against the original report before reuse. Access dates are those of the cited reports (2026-12-03 for all wave-1 reports).

- R-003 `research/reports/R-003-transportation.md` (Lanelet2 https://github.com/fzi-forschungszentrum-informatik/Lanelet2, BSD-3-Clause; Poggenhans et al., ITSC 2018; OSM Key:lanes https://wiki.openstreetmap.org/wiki/Key:lanes; CityGML Transportation; SUMO https://github.com/eclipse-sumo/sumo, EPL-2.0), as cited there.
- R-003b `research/reports/R-003b-joint-reconstruction.md` section 8.4 (LC1-LC5).
- R-016, R-016b `research/reports/R-016-compilation.md`, `R-016b-determinism-review.md` (I1-I5; corrections C-01..C-08 in R-023 section 1.1).
- R-017 `research/reports/R-017-storage-economics.md` (PMTiles docs, COPC, MSFS claim [9], Google 3D Tiles [10], pricing; UNVERIFIED items flagged there).
- R-019b `research/reports/R-019b-interop-review.md` (3D Tiles 1.1 OGC 22-025r4; I3S; CityGML 3.0; OpenDRIVE 1.9.0; KTX 2.0 rev 2.0.4; Q1, Q6).
- R-021, R-021b `research/reports/R-021-existing-systems.md` section 3.3; `R-021b-academic-followup.md` section 3.6 (Losasso and Hoppe 2004 project page; Ulrich 2002 SEARCH-ONLY).
- R-023 `research/reports/R-023-wave1-synthesis.md` (coverage map 5.1; W2-F, W2-G, W2-M).
- R-024, R-025 `research/reports/R-024/R-024-report.md`, `R-024/workload-assumptions.md`; `R-025-t25-tier.md` (provider prices and limits as cited there).
- User-supplied context, not external sources: `requirements/source/worldgen-hard-list-1202.md` (A11, B7, C4, C5, E1, E3-E6, F1); `datasets/bne_workload/REQUEST.md` section 7 (public stats pages gave no numbers).
- Not cited because not read (background knowledge only, HYPOTHESIS): routing-algorithm literature, OSM conditional restrictions, schedule feeds, Lanelet2 regulatory elements, OpenSCENARIO, OGC API - Tiles details.
