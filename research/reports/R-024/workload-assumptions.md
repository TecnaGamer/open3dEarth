# R-024 workload assumptions (all PROJECTIONS; none measured)

Task R-024, Sonnet 5.5, 2026-12-03. Inputs to `cost_model.py` live in `prices.json` ("assumptions" and "stacks"). Labels: PUBLISHED | DEDUCED | ESTIMATE | HYPOTHESIS.

## 1. Purpose separation (DATA_POLICY classes mapped to storage purposes)
| Purpose | DATA_POLICY class | Read pattern | Write pattern | Durability need | Egress pattern | Notes |
|---|---|---|---|---|---|---|
| P1 Raw source mirror | raw | compiler reads, rarely, whole files | bulk ingest, rarely | LOW (re-downloadable from upstream if source is versioned and still online; HYPOTHESIS that upstreams stay available) | to compiler only | do not mirror publicly unless licence allows (R-014); evict-first candidate |
| P2 Compiler working set | temp/scratch | heavy random R/W | heavy | none (reproducible) | local | belongs on local NVMe/same-site disk, NOT object storage; cloud only for burst compute (then compute-to-storage traffic matters, see 4) |
| P3 Canonical world | canonical | read by compiler, occasionally | append-only, content-addressed | HIGHEST ("never evicted without user approval") | rare, but a restore must be affordable | needs 2+ independent copies; cold-class candidate; retrieval/egress fee at restore matters more than steady cost |
| P4 Compiled products | products | read by publisher | immutable, per release | medium (rebuildable from P3) | to origin/CDN | versions retained k_ver; dedup across releases only if bytes are identical (R-016 determinism) |
| P5 Public distribution | published releases/regional packages | millions of small/range GETs | per release, atomic publish | medium (rebuildable) | THE egress driver | the only purpose where egress terms/CDN matter; usually a SUBSET of P4 (hot regions/LODs) |

DEDUCED: only P5 needs a free-egress/CDN-friendly provider. P3 should optimise for $/TB-month, durability and restore cost. P1/P2 should optimise for compiler locality. One provider for everything is not required by any evidence found.

## 2. Storage sizes
Grid in the calculator: 1, 10, 25, 50, 100, 250, 500 TB, 1 PB, 5 PB (decimal TB; 1 PB = 1000 TB). Anchors from R-017 (ESTIMATE there): 30 m terrain 0.1-0.5 TB; T2 untextured buildings 5-37 TB; T1 1 m terrain 200-790 TB where it exists; T3 textured 218-1132 TB. Therefore: <=1 TB = terrain-only prototype; 10-50 TB = building/road tiers for large regions; 100-500 TB = textured/1 m tiers; 1-5 PB = planetary incl. all versions/replicas of everything (only reached by T3 + retained versions + canonical copies).

## 3. Scenarios (PROJECTIONS with explicit assumptions)
Delivered volume is modelled as multiples of STORED volume (task grid: 0.1x, 1x, 3x, 10x, 30x, 100x per month). Because real delivery depends on users, not archive size, convert with: monthly_delivered_TB = MAU x sessions/MAU/month x MB/session / 1e6 (R-017 example: 10,000 MAU x 4 x 500 MB = 20 TB/mo; 1 M MAU = 2,000 TB = 2 PB/mo).
| Scenario | P5 public bytes stored | Delivered / month | Multiple of P5 stored | CDN cache-hit (assumed) | Basis |
|---|---|---|---|---|---|
| S1 small dev | 1-10 TB | 0.1-2 TB (internal team, CI) | 0.1-0.5x | 0-50% | HYPOTHESIS: <20 users |
| S2 public beta | 25-100 TB | 20-300 TB (10k-150k MAU at R-017 sizes) | 1-3x | 70-90% | MAU is a pure assumption; no BeamNG.Earth data used |
| S3 sustained growth | 250-500 TB | 2,000-5,000 TB (1M-2.5M MAU) | 10x | 90-99% | optimistic hit ratio needs benchmark X-C3 |
| S4 planetary | 1-5 PB | 10-50 PB (5M-25M MAU) | 10-30x | 95-99% | extreme; at these volumes public list prices stop being the relevant number: negotiation, direct peering, or P2P dominate |
The calculator's 100x column is a stress test (hot-set small, delivery huge), not a scenario.

## 4. Other parameters (prices.json "assumptions", ESTIMATE unless stated)
- get_kb = 1024 KB per client request and obj_kb = 4096 KB per stored object (R-024r split these; `avg_get_mb`/`avg_put_mb` removed). Origin request count = client requests x (1 - REQUEST hit); origin bytes = delivered bytes x (1 - BYTE hit). Original note: 1.0 MB per origin request (range reads of packed archives; tile-per-object designs with 20-100 KB objects multiply request count 10-50x: see provider-comparison section 4).
- range_amplification = 1.0 (bytes fetched / bytes needed; set >1 to model range-read inefficiency; raises both bytes and (for count) is applied to size).
- avg_put_mb = 4.0, monthly_churn = 3% of stored bytes rewritten/published monthly (Class A ops). R-017 X7 would measure the real value.
- Replication: calculator prices ONE primary copy (x `copies` for self-host rows) plus optional backup box; a 2-copy P3 policy roughly doubles P3 storage rows. Multi-zone products (OVH MZ, Scaleway MZ) include cross-zone redundancy in price; One-Zone do not (single failure domain, DEDUCED from product names/SLA 99.9% vs 99.99% on OVH page).
- Version retention k_ver and dedup are NOT in the calculator; multiply stored TB by (1 + churn x (k_ver-1) x (1-dedup)) as in R-017 5.3 before using.
- Migration/egress-to-leave: not recurring; estimate = stored TB x origin egress price of the source provider (R2/OVH/Hetzner traffic: ~0 to EUR1/TB; B2 above 3x: $10/TB; S3 $50-90/TB). Listed in migration section of architecture-and-risk.md.
- Taxes: all prices ex-VAT/ex-tax. EU providers bill VAT depending on customer status; US providers may collect sales tax; non-advice, not modelled.
- EUR/USD = 1.10 (ESTIMATE, not fetched).
- Self-host: labor_usd_month = 1500 (ESTIMATE; ~10 h/month at $150/h; no data; real ops cost for a multi-server storage/HTTP service with monitoring/restores is likely higher at planetary scale). 1 Gbit uplink per Hetzner dedicated server; peak_to_mean 3, bandwidth utilisation cap 50% -> servers added when bandwidth, not disk, binds. Self-host rows exist both direct (no CDN) and behind Bunny; with a CDN origin bandwidth shrinks by the BYTE hit ratio, one spare server is added for degraded mode, and the setup fee is amortised over 36 months (ESTIMATE).
- Compute-to-storage network: OVH and Hetzner object storage list internal/same-zone traffic as free (OVH page: "Ingoing / Outgoing internal traffic: Free"; Hetzner: "Internal traffic within the eu-central network zone" free), so compilers on same-provider rented compute avoid egress. For R2/B2/S3 the compiler egress is free (R2), within 3x (B2), or metered ($50-90/TB S3 to internet; same-region EC2 free, not verified). Not in the grid.

## 5. Statistics wanted from BeamNG.Earth (ask only; nothing has been read)
If sanitized aggregates are authorised, these would replace the guesses above (aggregate only, no user identifiers):
1. Monthly active users and sessions per user per month (mean and p95), last 12 months.
2. Bytes delivered per session (p50/p95) and total TB/month delivered, split by asset class (terrain, imagery, vectors, meshes) if available.
3. Requests per session; response-size distribution (histogram by 10 KB / 100 KB / 1 MB / 10 MB / 100 MB buckets); fraction of range requests and typical range length.
4. CDN/edge cache-hit ratio by byte and by request, and hot-set size (bytes touched by 90% / 99% of requests in a month).
5. Geographic split of delivered bytes by continent/country (to pick CDN price regions; Bunny prices differ 1x-6x by region).
6. Peak-to-mean ratio of bandwidth (hourly p99 / monthly mean) and burst events (release day spikes).
7. Update/publish cadence: bytes published per release, fraction of existing bytes changed (churn), number of retained versions.
8. Current hosting provider, plan, contract constraints, egress terms and monthly bill (to calibrate the model; only if it can be shared).
