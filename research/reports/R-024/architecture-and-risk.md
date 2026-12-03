# R-024 architecture alternatives, risk, benchmarks, migration, dependencies

Task R-024, Sonnet 5.5, 2026-12-03. No architecture is decided; these are candidates. Prices: see `provider-comparison.md` / `prices.json`. A Codex agent will challenge these assumptions.

## 1. Shortlists per purpose (candidates, not decisions; ranked by evidence in this report, ties unordered)
| Purpose | Shortlist | Why (label) | Disqualifiers / cautions |
|---|---|---|---|
| P1 raw source | local disk first; OVH One Zone or Hetzner Object Storage or B2 or IDrive e2 if offsite mirror is needed | $6-8/TB-mo, low delivery (PUBLISHED prices; DEDUCED fit) | Storj/Wasabi/IA classes have 30-90 day minimum retention; raw data with churn is penalised. Most raw data is re-downloadable: may need no mirror at all. Licence may bar redistribution (R-014) |
| P2 compiler working | local NVMe / same-site disk; rented dedicated server (Hetzner SX class, free in-zone traffic) for burst | object storage latency and per-request cost unsuited (DEDUCED) | none measured; needs X-C5 |
| P3 canonical (2+ independent copies) | copy A: OVH Multi-Zone or Hetzner OS or B2; copy B: different provider + different jurisdiction, cheapest cold class (Hetzner Storage Box BX41 EUR 2.03/TB as filesystem-level backup, OVH Cold Archive $1.97/TB with 180-day min and retrieval fee, Scaleway Glacier EUR 2.46/TB, S3 Deep Archive UNVERIFIED) | lowest $/TB-month with independent failure domains; restore fees are one-off (DEDUCED) | One Zone classes = single failure domain (use only as one copy); Storage Box not S3 and 10 connections (restore speed unmeasured); cold classes: restore time and fee (X-C7); STRG unverified |
| P4 compiled products | same as P3 copy A (immutable, rebuildable): can hold fewer copies | rebuildable from P3 so 1 copy + P3 is acceptable (HYPOTHESIS, depends on rebuild cost, R-016) | rebuild time may be weeks at planetary scale: then it is not "rebuildable" in practice |
| P5 public distribution | (a) R2 + Cloudflare custom domain (no Worker); (b) S3 + CloudFront flat-rate plan (moderate delivery, up to 600 TB/6B requests per month at published steps; S3-to-CloudFront transfer waived); (c) B2 + Bunny CDN (B2 free partner egress, Bunny $5-10/TB); (d) OVH Standard behind a cache or CDN, or direct with key distribution across buckets; (e) Tigris; (f) Hetzner OS + Bunny CDN; (g) multiple origins behind one hostname with failover; (h) self-host origin + Bunny Volume (no longer excluded: see section 2 H5) | (a),(d),(e) price egress at zero on list pages (PUBLISHED) so cost tracks storage + requests (R2 only); (c) is the most predictable fully metered route; (b) was wrongly excluded in the earlier draft: at 25 TB stored / 25 TB delivered it is about $737/mo vs $377 (R2 + CF) and $424 (B2 + Bunny Standard) (LOCAL-MEASURED by cost_model.py) | (a) lock-in of CDN+storage terms with one vendor; large-file CDN clause; request billing; a Worker gateway adds ~$15/TB at 20 KB GETs; (b) sustained usage above the allowance for 2-3+ months may get delivery adjusted; beyond 600 TB or 6B requests custom pricing (UNVERIFIED price); (d),(e) AUP and sustained-load terms UNVERIFIED, OVH publishes 1 Gbps per connection (shared, not guaranteed) and a 900 GET/s soft default per bucket, Tigris 'extraordinary bandwidth: contact us' with no threshold, Hetzner 750 req/s and 10 Gbit/s per bucket; Wasabi (ratio, may limit request-heavy apps), Storj (egress $7/TB), Scaleway/IDrive/B2 direct (egress metered above ratio) and S3 direct (egress $47-84/TB) are not P5 candidates at >3x delivery WITHOUT a CDN route (S3 behind CloudFront is covered by (b)) |
Different providers for different purposes: YES, supported by cost structure: P3 wants lowest $/TB and independent failure domains; P5 wants low egress and request pricing and can be a small subset (hot LODs/regions). Splitting also limits blast radius of a terms change (R2/B2 policy risk in R-017 section 6).

## 2. Hybrid alternatives (illustrative; cost via the calculator)
| ID | Composition | Idea | Cost note (100 TB stored, 10x, 90% hit; from sample grid) |
|---|---|---|---|
| H1 | P3 on OVH One Zone + Hetzner Storage Box backup; P5 = 30% hot subset on R2 + CF cache | cheap canonical, premium delivery on a small set | see "Hybrid" row in provider-comparison.md section 5 (~$1.5k/mo) |
| H2 | P3 on B2 (ratio never reached); P5 on R2 mirror of hot set; B2 holds full set | exploits B2 low storage and R2 no egress | B2 egress free while < 3x stored |
| H3 | P5 = B2 origin + Bunny Volume CDN, second origin on Hetzner OS | partner-free origin egress, two origins | CDN cost $4-10/TB delivered; delivered 1 PB/mo = $4-5k |
| H4 | All content-addressed packs published to 2 object origins (e.g. R2 + OVH) plus offline regional packages and torrent web-seeds | no single provider dependency; failover by manifest | storage doubled for P5 subset only; engineering cost of multi-origin client logic |
| H5 | Self-hosted Hetzner dedicated servers (x2 copies plus a spare for degraded mode) as origin behind Bunny Volume/Standard (Enterprise or paid route for Cloudflare) | at 100 TB / 10x delivery: SX135 x2 + Bunny Volume projected $7,502/mo vs B2 + Bunny Volume $5,195 and B2 + Bunny Standard $10,695 (LOCAL-MEASURED; direct-only self-host $11,515); not ruled out | labor (ESTIMATE $1.5k+/mo), 1 Gbit ports, single-site risk; failover throughput not measured |
Interpretation: there is no price evidence for a single winner; H1/H2 minimise cost in storage-heavy regimes, H4 maximises independence. Choice depends on measured delivery multiple, tile/pack size and CDN hit ratio (X-C2/C3).

## 3. Provider risk assessment
Labels: facts from fetched pages are PUBLISHED; ownership/financial statements below that were NOT fetched this session are GENERAL KNOWLEDGE (UNVERIFIED here) and must be re-checked before decisions.
| Provider | Policy/terms risk | Lock-in | Maturity / financial | Notes |
|---|---|---|---|---|
| Cloudflare R2 | free egress is a commercial policy; CDN large-file clause; request pricing can dominate | medium (CDN+Workers couple); S3 API makes data portable, egress free to leave | large public company (general knowledge, UNVERIFIED) | account-level 100 Gbps default |
| Backblaze B2 | 3x ratio; partner list may change; Overdrive negotiable | low (S3 API) | public company; page shows CoreWeave multi-exabyte agreement (PUBLISHED headline, content unread); financial health UNVERIFIED | cheapest storage among major S3 vendors |
| OVHcloud | "no hidden fees" claim; AUP unread; USD/EUR pricing display may be IP-dependent | low (S3 API) | large European provider; 2021 Strasbourg datacentre fire is public knowledge (general, UNVERIFIED here), a reason to never rely on One Zone alone | One Zone cheapest listed durable-ish tier |
| Hetzner OS / dedicated | traffic quotas; 1 Gbit; object-count limits | low | private German provider; object storage newer than hosting (general knowledge) | EUR pricing, VAT note |
| Scaleway | metered egress | low | subsidiary of Iliad group (general, UNVERIFIED) | 75 GB free only |
| Wasabi | ratio + "regular excess -> limit/suspend"; 90-day retention | low | private (general) | not for P5 |
| Storj | decentralised; per-GB egress; "disproportionate load" language on free tiers | low | operational history UNVERIFIED here; performance variability HYPOTHESIS | CDN origin use case exists but unpriced |
| IDrive e2 | 3x ratio | low | parent company long-lived (general) | little published on limits |
| Tigris | young company; AUP unread | low (S3 API) | startup: financial stability UNVERIFIED, continuity risk HIGHER (HYPOTHESIS) | global replication convenient |
| Bunny | CDN price tiers change; contact sales >2 PB | none for storage if only CDN | private; stability UNVERIFIED | low CDN prices |
| STRG | no primary source | - | unverifiable | exclude until a vendor page is found |
| S3/AWS | direct internet egress $47-84/TB; CloudFront flat plans cap that for moderate traffic but excess over several months may be adjusted | high at scale (egress to leave $47-84/TB) | very mature | archive tier, or origin behind CloudFront (candidate (b)) |
| Community/academic/P2P | availability, takedown, licence propagation | none | n/a | complement only |
Provider failure model: assume price or terms change on 6-12 months notice, account suspension at any time without notice on free-egress tiers (HYPOTHESIS, a risk not evidence), and single-provider outages. Design so loss of any ONE provider costs time, not data.

## 4. Provider independence and migration strategy (proposals; no abstraction layer before measurement)
Invariants: (1) objects are immutable and named by content hash (e.g. algorithm-prefixed digest); (2) a release is a small, provider-independent, signed manifest listing artifact ids, sizes, hashes, and a list of mirror base URLs per origin class; (3) bytes are fetched by plain HTTP(S) GET (+ Range) from any base URL; (4) clients verify hashes, so any mirror (including community, torrent web-seed, offline package) is untrusted-but-checkable; (5) the only mutable object is a "latest release pointer" with a short TTL, republished atomically (single-object PUT); (6) no provider-specific API (Workers, Lambda, Edge Storage native API, Tigris-specific features) may be required for correctness: only S3-style PUT/GET/HEAD/multipart and generic HTTP caching headers (Cache-Control immutable).
Mechanics: publish = upload artifacts under content-addressed keys, verify via HEAD/checksum, upload manifest last, then flip pointer. Failover = client tries next base URL on error/timeout/hash-failure. Local filesystem is a first-class origin (same layout, `file://` or HTTP on LAN) for offline packages and dev.
Migration cost (DEDUCED): copy = stored TB x source egress + dest PUT requests. Cheapest exits: R2, OVH, Hetzner (<= EUR 1/TB), Tigris listed free; B2 free within 3x ratio, else $10/TB; S3 $47-84/TB (per decimal TB from $0.05-0.09/GiB). Rule: avoid parking the only copy in a high-exit-cost provider. Cold classes add 30-180 day minimums when moving data out early. Dual-write during migration doubles storage for the overlap period only.
Avoid until measured: custom gateway, storage-abstraction library beyond a base-URL list, provider-specific CDN rules, per-tile objects, global dedup index.

## 5. Proposed future benchmarks (NOT RUN; need explicit approval, accounts, and budget cap; each pre-sets acceptance)
| ID | Question | Method (sketch) | Acceptance |
|---|---|---|---|
| X-C1 | Actual S3-API conformance for shortlisted providers (multipart, checksums, HEAD, range, CORS, conditional write) | scripted test suite against a free-tier/min-spend bucket per provider | pass/fail matrix; any failure of required subset excludes provider |
| X-C2 | Range + cache behaviour: PMTiles/COG-like 1 GB archive vs 4 MB packs vs 100 KB objects behind each CDN | replay R-017 X6 request traces from >=3 regions | origin hits per 1000 client requests, bytes amplification, p50/p95/p99 TTFB; archive format candidate only if origin-hit amplification < pre-set bound (set from X6) |
| X-C3 | Real cache-hit ratio for a hot-set model | trace replay with Zipf and measured working set | hit ratio at 1/10/100 GB edge cache |
| X-C4 | Sustained throughput and concurrency/throttling per origin | N parallel GET streams 10 min per origin region | MB/s vs concurrency curve; 429/503 counts |
| X-C5 | Compiler-to-storage network: read/write of 1 TB from rented compute in-zone vs cross-provider | timed copy | s/TB and $/TB incl. egress |
| X-C6 | Provider-written terms: written answers on public geospatial binary distribution volume (query list: AUP, fair-use, expected PB/mo) | outward contact, needs authorisation | written confirmation or restriction recorded |
| X-C7 | Restore drill from cold class and from backup box | restore 1 TB, time and fee | restore time/fee vs budget |
| X-C8 | Failover drill: client uses manifest with 2 origins, one origin blackholed | local simulation | seconds to recover; zero data corruption |
Spend cap and test sizes need coordinator/user approval (AGENTS rule 9).

## 6. Architecture-decision dependencies and coordination
- Blocks/blocked-by: unit of publication (pack/shard/chunk size) is R-016/R-018 output and decides request cost (R2) and cacheability (512 MB cap); representation (R-001 family) decides bytes (R-017 densities); licensing (R-014) decides whether P1 raw and P5 redistribution are allowed at all and where copies may live.
- R-016 (compilation): need deterministic byte-identical outputs for content addressing and cross-release dedup; need incremental-build granularity (determines churn u and Class A ops); need whether compile can run in the same site as storage.
- R-017 (economics): this report fills its S3/R2/B2 UNVERIFIED items (provider-comparison section 1); R-017 T-tier totals feed the "stored TB" axis; its X6/X7 experiments feed avg_get_mb, range_amplification, churn.
- R-018 (client/render streaming): needs to supply working set, request patterns, objects per session, client cache size, and whether HTTP/2-3 multiplexing and range coalescing are available; a client that only does single-tile GETs forces request-priced providers to be re-evaluated.
- DECISIONS.md "Undecided" is respected: no format, DB, CRS, index or renderer chosen here; archive-vs-tile choice explicitly depends on X-C2.
- Ownership: this report must not edit authoritative docs; recommended coordinator actions: (1) approve the BeamNG.Earth aggregate-statistics request in workload-assumptions.md section 5; (2) decide whether outward contact for X-C6 is allowed; (3) re-date prices before any commitment (prices are 2026-12-03 snapshots).
