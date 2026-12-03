# R-024 provider comparison: storage and distribution of planetary world data

Task R-024, Sonnet 5.5, 2026-12-03. Extends R-017 section 5.1 (does not repeat its density/size work). Research only: no purchases, accounts, contact, uploads or benchmarks were done. All prices fetched 2026-12-03 from provider pages (URL per figure in `prices.json`). Labels: PUBLISHED (provider page) | DEDUCED | ESTIMATE | HYPOTHESIS | UNVERIFIED. Prices are list prices, ex-tax, may change without notice; discounts that need sales contact are noted but not priced.

Method (revised R-024r): the figures that the challenge review flagged (B2, IDrive, Wasabi, Bunny, OVH, Hetzner, Tigris, CloudFront, AWS S3/Data Transfer/Glacier) were re-fetched in R-024r as RAW HTML or raw AWS price-file JSON with plain `curl` and parsed locally; no summarising tool was used for them. `verified` in prices.json: `primary-raw` = re-fetched raw in R-024r; `primary-earlier` = vendor page read in R-024, not re-fetched (R2, Scaleway, Storj, some AWS request prices; the reviewer independently confirmed R2/Scaleway/Storj on 2026-12-03); `unverified`; `estimate`. Not independent evidence of provider behaviour: all of this is the providers' own statements. UNITS: OVH, AWS S3 and CloudFront bill in binary units (GiB/TiB); every price in prices.json is stored per DECIMAL TB with the native price and unit beside it, and `cost_model.py` aborts if the two disagree.

## 1. R-017 UNVERIFIED items: status
| R-017 item | Status now |
|---|---|
| S3 Standard storage/egress/Deep Archive "third-party only" | S3 Standard $0.023/0.022/0.021 per GiB-month (first 50 TiB / next 450 / over 500; = $21.42/$20.50/$19.57 per decimal TB), PUT $0.005/1k, GET $0.0004/1k, internet egress $0.09/0.085/0.07/0.05 per GiB tiers at 10/50/150 TiB, first 100 GiB free: PUBLISHED, AWS Price List bulk files (us-east-1, S3 version 20261129213300, sha256 prefix 4bd6b382, re-read in R-024r; Data Transfer file re-read). Glacier Instant Retrieval $0.004/GiB-mo with $0.03/GiB retrieval and 128 KB minimum billable object (the earlier zero retrieval placeholder was wrong). Deep Archive storage $0.00099 per GB-month: PUBLISHED on aws.amazon.com/s3/storage-classes/glacier/ (the bulk file has no Deep Archive storage line); 40 KB metadata per archived object; Deep Archive RETRIEVAL rates: UNVERIFIED (bulk-file rows could not be attributed to the class). |
| R2/B2 fair-use limits for multi-hundred-TB public datasets | R2 pricing page states no fair-use clause; R2 limits page: 100 Gbps default bandwidth per account (throttles, request raise available), r2.dev not for production; Cloudflare billing policy NOT read (UNVERIFIED). B2 states egress free to 3x average monthly stored, $0.01/GB above; Overdrive (multi-PB commitment, from $15/TB) unlimited free egress. |
| 5 TB-ish object limits | R2: 5 TiB per object, multipart max 4.995 TiB, 10,000 parts, unlimited objects/bucket (limits page, updated 2026-12-01). Hetzner OS: 5 TB per object, 5 GB per PUT, 50 M objects/bucket (docs). Others UNVERIFIED. |
| CDN range-cache behaviour | Cloudflare max cacheable file: 512 MB (Free/Pro/Business), 5 GB default Enterprise (cache docs). Behaviour of range requests on >512 MB objects through the cache NOT verified: must be benchmarked (X-C2). |
| Hetzner egress "EUR 1.00/TB" | confirmed: EUR 1/TB (page text reads "per hour per TB", appears to be a typo; billing text for storage is per TB-hour). |

## 2. Price and terms table (USD unless EUR; per decimal TB-month = per-GB x 1000)
| Provider / class | Storage /TB-mo | Egress | Requests | Minimums | Verification |
|---|---|---|---|---|---|
| Cloudflare R2 Standard | $15 | free (listed) | A $4.50/M, B $0.36/M | none; free tier 10 GB, 1M A, 10M B | PUBLISHED (pricing page dateModified 2026-10-30) |
| Cloudflare R2 IA | $10 | free; retrieval $10/TB | A $9/M, B $0.90/M | 30 days | PUBLISHED |
| Backblaze B2 | $6.95 per TB per 30 days, 'starts at' (annual 1-5 yr commitments lock rate; Overdrive from $15) | 3x avg stored free, then $0.01/GB; free via named partners; Overdrive unlimited w/ multi-PB commit | Classes A/B/C free, D $0.004/10k after 2,500/day | no min size/duration | PUBLISHED (raw, R-024r; transaction page still shows a legacy $0.005/GB note, main page used) |
| OVHcloud Standard Multi-Zone (3-AZ) | $14.63 / $13.06 / $11.49 per decimal TB (= $0.0157096 / $0.0140233 / $0.012337 per GiB-month, first 50 TiB / next 450 TiB / over 500 TiB; 1 TiB = 1024 GiB; the earlier draft multiplied the per-GiB figure by 1000 and overstated OVH by 7.4%) | free in/out external, internal | free | 1 hour | PUBLISHED (raw HTML) |
| OVHcloud Standard One Zone | $7.55 per decimal TB ($0.0081103/GiB) | free | free | 1 hour | PUBLISHED |
| OVHcloud One Zone IA / MZ IA / Active Archive / Cold Archive | $4.06 / $9.64 / $4.96 / $1.84 per decimal TB ($0.0043581 / 0.0103514 / 0.0053217 / 0.001971 per GiB) | free; retrieval $4.06 / $4.06 / $19.74 / $9.89 per decimal TB ($0.00436 / 0.00436 / 0.0212 / 0.01062 per GiB) | free | 30 / 30 / 90 / 180 days | PUBLISHED |
| Scaleway Multi-AZ Standard (Paris) | EUR 16.06 | 75 GB free/mo then EUR 10/TB (inter-region traffic footnote) | included | n/s | PUBLISHED (raw HTML) |
| Scaleway One Zone / Glacier | EUR 8.03 / EUR 2.46 (restore EUR 9/TB) | as above | included | n/s | PUBLISHED |
| Hetzner Object Storage | EUR 6.49 base (billed EUR 0.0104/h, capped at 6.49/mo) incl. 1 TB storage + 1 TB egress; extra storage EUR 0.0087 per TB-hour (= EUR 6.47/TB at 744 h, 6.26 at 720 h) | EUR 1/TB beyond the quota (quota accumulates hourly: 1.08 TB in a 30-day month) | free | 64 KB billable object; 750 req/s per bucket and per source IP; 10 Gbit/s per bucket; 100 TB and 50 M objects per bucket. Whether the overage storage/egress has its own monthly cap: UNVERIFIED (page and docs do not say) | PUBLISHED (raw); cap/overage UNVERIFIED |
| Hetzner Storage Box BX41 | EUR 40.60 per 20 TB (EUR 2.03/TB, DEDUCED) | "unlimited" | n/a (SFTP/SMB/WebDAV etc., not S3) | 10 concurrent connections | PUBLISHED; backup role only |
| Hetzner dedicated SX135 / SX295 | EUR 449 (8x22 TB) / EUR 879 (14x22 TB) per month (setup EUR 224 / 439); usable after RAID ~132 / ~264 TB (ESTIMATE) | traffic "unlimited and free", 1 Gbit uplink; policy excludes 10G addon | n/a | monthly | PUBLISHED |
| Wasabi PAYG | $7.99 (Wasabi defines 1 TB as 1024 GB; decimal-TB effective price may be ~$7.3-7.8: UNVERIFIED unit basis) | "free" if monthly egress <= active storage; regular excess may lead to limit/suspension; no overage price | free | 1 TB minimum, 90-day minimum retention | PUBLISHED; public-distribution use not addressed on page |
| Storj Standard | $7 | $7/TB | no segment fees on new tiers | 50 KB min object, 30-day retention, $5 monthly min | PUBLISHED |
| IDrive e2 | $6 (per TB billed; 1 TB min) | 3x active storage free; $0.01/GB beyond | none | no min duration | PUBLISHED (raw, R-024r; $6/TB with 1 TB minimum billed) |
| Tigris Standard (global) | $20 | free ("Zero egress fees"; page also says 'Extraordinary bandwidth: contact us', no numeric threshold; linked terms unreadable: sustained-load terms UNVERIFIED) | A $5/M, B $0.50/M | none (IA 30 d, Archive 90 d) | PUBLISHED (raw HTML) |
| STRG | $6.80 | "included" per secondary listings | included | none | UNVERIFIED: vendor page not found (strg.at is an unrelated Vienna software firm; strg.cloud fetch returned no content) |
| Amazon S3 Standard | $21.42 / $20.50 / $19.57 per decimal TB ($0.023/0.022/0.021 per GiB-mo) | $83.8 / 79.2 / 65.2 / 46.6 per decimal TB ($0.09/0.085/0.07/0.05 per GiB), 100 GiB free | PUT $5/M, GET $0.40/M | none | PUBLISHED (price file) |
| S3 Glacier Instant Retrieval | $3.73 ($0.004/GiB) | metered as S3; retrieval $27.9/decimal TB ($0.03/GiB) | PUT $20/M (earlier read) | 90 days; 128 KB minimum billable object | PUBLISHED (raw) |
| S3 Deep Archive | $0.92 per decimal TB ($0.00099/GB-mo, GB read as GiB) + 40 KB metadata per object | retrieval UNVERIFIED | restore request counts UNVERIFIED | 180 days | storage PUBLISHED (marketing page), retrieval UNVERIFIED |
| Bunny Edge Storage HDD | $10 (1 region), $20 (2), $25 (3), +$5 per extra region; SSD $20/region | to Bunny CDN free; CDN billed separately | free | $1 min month; >50 TB storage: contact sales | PUBLISHED (raw, R-024r) |
| Bunny CDN | Standard EU/NA $10/TB, APAC/Oceania $30, S. America $45, MEA $60; Volume network (10 PoPs) $5 / $4 / $2 per TB at 0-500 / 500-1000 / 1000-2000 TB, above 2 PB contact sales | - | - | $1/mo | PUBLISHED |
| Amazon CloudFront flat-rate plans | Pro $15 (50 TB, 10M requests); Business $200 (50 TB, 125M requests); Premium $1,000 (50 TB/500M) rising by published steps to $10,000 (600 TB/6B); no overage charges; sustained excess over 2-3+ months may get delivery adjusted; AWS-origin fetches waived; S3 storage credit included (not applied) | see plans | requests counted against allowance | beyond 600 TB or 6B: custom pricing | PUBLISHED (raw) |
| Amazon CloudFront pay-as-you-go (US/MX/CA) | n/a | first 1 TB free; $0.085 / 0.08 / 0.06 / 0.04 / 0.03 / 0.025 / 0.02 per GiB at 10/50/150/500/1024/5120 TiB; AWS-origin fetches free | HTTPS $1.00 per million ($1.20 EU), first 10M free | - | PUBLISHED (raw) |
| Akamai Object Storage | $20 (reviewer-reported $0.02/GB) | $5/TB beyond 1 pooled TB (reviewer-reported) | API requests free; per-request charges for E3 endpoints not before 2027-10-01 | - | rates UNVERIFIED: the page text I could read has no price figures; request-free statement PUBLISHED |
| Fastly | pricing page shows $0.12 / $0.08 per GB regional rows after 100 GB free and viewer requests per 10k; region columns not mapped | - | - | - | Not priced in the model (does not undercut Bunny on the overlap per the reviewer; column mapping UNVERIFIED) |
| Vultr, DigitalOcean, Cloudflare Images/Stream, CoreWeave, CacheFly | not fetched | | | | NOT EVALUATED (B2 names several as egress partners) |
Colocation / owned hardware / community mirrors / academic hosting / P2P: no list prices exist; see section 7.

## 3. Egress classification (what "free" actually means)
| Class | Providers | Notes |
|---|---|---|
| Listed unlimited free egress, no ratio on pricing page | R2, OVH (all classes), Tigris, STRG (UNVERIFIED), Bunny storage to Bunny CDN | Terms/AUP/billing policy NOT read for any of them (UNVERIFIED): "free" may carry fair-use or acceptable-use clauses. Cloudflare terms (read): serving video or "a disproportionate percentage of pictures, audio files, or other large files" through the Cloudflare CDN requires Paid Services (Developer Platform, Images, Stream) unless Enterprise; R2 is a Developer Platform product, so R2 behind a custom domain is the documented route (DEDUCED, non-advice, confirm with Cloudflare in writing before commitment). Putting a Free-plan Cloudflare proxy in front of a non-R2 origin to serve large binaries is NOT supported by that clause: do not do it. |
| Ratio-capped | B2 (3x average stored, then $10/TB), IDrive e2 (3x), Wasabi (1x; exceeding regularly risks suspension, no price) | The ratio uses stored bytes: a small hot P5 set with heavy delivery breaks it; a large canonical set with light delivery never does. |
| Partner-only free | B2 to Fastly, Cloudflare, bunny.net, CacheFly, CoreWeave, Equinix Metal, Vultr, phoenixNAP (pricing-page FAQ) | Free origin egress != free end-user delivery: the CDN still bills (Bunny $5-60/TB) and CDN terms apply. |
| Metered, cheap | Hetzner OS (EUR 1/TB over 1 TB), Scaleway (EUR 10/TB), Storj ($7/TB) | Predictable. Hetzner is 5-10x cheaper than B2 overage. |
| Metered, expensive | S3 ($50-90/TB) | Only viable behind a CDN that does not itself buy from S3 at list price (negotiated/private pricing not public). |
| Unmetered with bandwidth cap | Hetzner dedicated (1 Gbit ~ 324 TB/mo theoretical; ~160 TB/mo at 50%) | Traffic cheap but port-limited; 10G addon changes policy. |
Capacity conditions (R-024r): zero-priced origin traffic is not demonstrated delivery capacity. OVH: 1 Gbps per connection, shared and not guaranteed; 900 GET/s per bucket soft default (PUBLISHED). Hetzner: 750 req/s per bucket and per source IP, 10 Gbit/s per bucket (PUBLISHED). Tigris: 'Extraordinary bandwidth: contact us', no threshold (PUBLISHED); linked terms UNVERIFIED. Wasabi: may limit or suspend inefficient request-heavy applications (PUBLISHED). Bunny: raw storage/CDN pages say 'Free API egress: free egress for managing your data and only pay for public distribution' and 'Free traffic to Bunny CDN' (PUBLISHED), i.e. public distribution is the paid CDN route. Cloudflare: Pages is limited to 25 MiB per asset and 20,000 files on Free (reviewer-cited, not re-fetched), so it suits a site/manifest role, not bulk packs; Workers requests are billed per request (checked: $0.30/M beyond 10M).
Continuous high-volume public geographic binary streaming: explicitly permitted/forbidden text was found for NONE of the providers beyond (a) Cloudflare CDN large-file clause above, (b) Wasabi's "reasonable rate / unreasonable burden" language, (c) Storj "disproportionate load" language for its Object Mount free tier. All others: UNVERIFIED (AUP not read). This is a required follow-up (written clarification from shortlisted providers is outward contact: needs authorisation).

## 4. Technical comparison
Known (PUBLISHED): R2 per-object 5 TiB, unlimited objects, 100 Gbps default account bandwidth, 1 write/s per same key, key 1,024 B, custom domains required for production, Class B request price. Hetzner OS: 50 M objects/bucket x 100 buckets = 5 B objects per account maximum, 64 KB min billable object. Storj 50 KB min billable; Cloudflare cache 512 MB cap (non-Enterprise).
NOT verified for any provider this session: S3 API completeness (conditional writes, versioning, object lock, multipart ETag semantics), per-prefix request-rate limits, sustained single-client throughput, TTFB/tail latency, regional geography beyond what pages list, CORS details, checksum APIs (SHA-256/CRC), cross-region replication offerings, durability numbers (OVH states 11 nines; others not captured). These are benchmark items in architecture-and-risk.md.

Deduced design consequences:
1. Request cost vs object size (DEDUCED from list prices): R2 Class B at $0.36/M gives $0.36 per TB delivered at 1 MB/object, $3.6 at 100 KB, $18 at 20 KB. With 20 KB tile objects R2's "free egress" costs as much as Hetzner or Storj egress, and 30-50x more than 1 MB packed chunks. Providers with free requests (B2, OVH, Hetzner, Wasabi, Storj, Scaleway) are insensitive to tile size on cost but not on latency/throttling. Packing into >=256 KB-1 MB chunks or range-readable archives is cost-neutral to beneficial on request-priced providers.
2. Billions of immutable objects: Hetzner caps at 50 M per bucket, 100 buckets; OVH/R2/S3 document no such cap (R2 unlimited). Listing/GC cost and Class A write cost (R2 $4.50/M = $4.5k per billion PUTs, from list price) argue for packing. Billions of tiny objects also hit min-billable-size rounding (Hetzner 64 KB, Storj 50 KB): a 10 KB tile billed as 64 KB = 6.4x.
3. Range archives (PMTiles/COG-like): one GET per read needs coalesced ranges; each CDN edge may cache 512 MB-capped whole objects only, so a 100 GB archive behind Cloudflare cache is HYPOTHESIS-unsafe: either split archives into <=512 MB shards (each cacheable) or accept origin hits per range. With range_amplification r the origin bytes and request counts scale ~r; with R2-style per-request billing amplification of requests (not bytes) is what costs. Needs benchmark X-C2 before any archive format decision (R-017 X6 supplies request traces).
4. Atomic publication: immutable content-addressed objects + a single small mutable "release pointer" object is cheap everywhere; R2 limits 1 write/s per key (ok). Provider-side atomic multi-object commit does not exist on S3-style APIs: atomicity must come from the manifest (see strategy).
5. Compute-to-storage network: OVH and Hetzner list free internal traffic; this makes "storage + rented compile servers at the same provider" cheap for P1-P3, while public delivery can come from elsewhere (hybrid).

## 5. Cost model results (PROJECTIONS; `python -I cost_model.py prices.json`; USD/month, ex-tax, one primary copy, request-hit = byte-hit = 0.9, 4 MB stored objects, 1 MB client GETs unless stated)
Model changes in R-024r: request hit and byte hit are separate inputs (`--req-hit`, `--byte-hit`); stored object size (`--obj-kb`) and client GET size (`--get-kb`) are separate inputs and drive minimum-billable-object inflation (Hetzner 64 KB, Storj 50 KB, Glacier Instant 128 KB), Deep Archive per-object metadata, PUT counts and origin request counts; CDNs bill VIEWER bytes and VIEWER requests (CloudFront, Worker gateway); self-host rows can sit behind a CDN, need one spare server for degraded mode, and amortise the setup fee over 36 months (ESTIMATE); all tariff units are normalised to decimal TB and audited at load; a `[Nb]` suffix marks a direct or origin load that exceeds the provider's DOCUMENTED per-bucket default (OVH 900 GET/s soft; Hetzner 750 req/s and 10 Gbit/s per bucket), `[>acct]` an account bandwidth above R2's 100 Gbps default. The suffix qualifies the tariff projection: capacity is not demonstrated, and OVH's 900 GET/s is a soft default that OVH says can be overcome by distributing keys (PUBLISHED).
Scenario files: `sample_output_hit90.md`, `sample_output_hit0.md` (1 MB GETs, 4 MB objects); `sample_output_tiles20kb_hit90.md`, `sample_output_tiles20kb_hit0.md` (20 KB objects and GETs: the one-object-per-tile case); `sample_output_split_req95_byte60.md` (request hit 0.95 but byte hit 0.6); `sample_output_archive_4MB.md`, `sample_output_archive_20KB.md` (cold classes).

Excerpt, 100 TB then 1000 TB stored; delivered 1x / 10x / 100x of stored per month; hit 0.9:

| stack | 100 TB: 1x | 10x | 100x |
|---|---:|---:|---:|
| R2 + CF cache | 1,507 | 1,538 | 1,855 |
| R2 no cache | 1,538 | 1,855 | 5,019 |
| B2 direct | 695 | 7,695 | 97,695 |
| B2 + Bunny std | 1,695 | 10,695 | 100,695 |
| B2 + Bunny volume | 1,195 | 5,195 | n/a |
| OVH MZ no cache | 1,392 | 1,392 [2b] | 1,392 [13b] |
| OVH OneZone no cache | 755 | 755 [2b] | 755 [13b] |
| OVH OneZone + backup box | 979 | 979 [2b] | 979 [13b] |
| Scaleway MZ | 2,866 | 12,766 | 111,766 |
| Hetzner OS | 821 | 1,811 [2b] | 11,711 [16b] |
| Wasabi | 799 | n/a | n/a |
| Storj | 1,400 | 7,700 | 70,700 |
| IDrive e2 | 600 | 7,600 | 97,600 |
| Tigris | 2,052 | 2,492 | 6,886 |
| S3 direct | 9,474 | 52,947 | 475,557 |
| S3 + Bunny std | 3,937 | 19,474 | 152,947 |
| Bunny storage(1r)+Bunny std | 2,000 | 11,000 | 101,000 |
| Bunny storage(3r)+Bunny volume | 3,000 | 7,000 | n/a |
| Hetzner SX135 x2 self | 3,002 | 11,515 | 95,139 |
| Hetzner SX295 x2 self | 4,441 | 21,106 | 184,819 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 1,433 | 1,465 | 1,781 |
| S3 + CloudFront flat plan | 4,358 | n/a | n/a |
| S3 + CloudFront pay-as-you-go | 8,771 | 40,229 | 239,152 |
| R2 + CF + Worker gateway | 1,538 | 1,833 | 4,787 |
| Akamai OS direct (rates UNVERIFIED) | 2,495 | 6,995 | 51,995 |
| Hetzner SX135 x2 + Bunny volume | 3,001 | 7,502 | n/a |
| Hetzner SX135 x2 + Bunny std | 3,501 | 13,002 | 111,515 |
| Hetzner SX295 x2 + Bunny volume | 3,961 | 8,941 | n/a |

| stack | 1000 TB: 1x | 10x | 100x |
|---|---:|---:|---:|
| R2 + CF cache | 15,068 | 15,385 | 18,549 |
| R2 no cache | 15,385 | 18,549 | 50,189 [>acct] |
| B2 direct | 6,950 | 76,950 | 976,950 |
| B2 + Bunny std | 16,950 | 106,950 | 1,006,950 |
| B2 + Bunny volume | 11,450 | n/a | n/a |
| OVH MZ no cache | 12,439 [2b] | 12,439 [13b] | 12,439 [126b] |
| OVH OneZone no cache | 7,553 [2b] | 7,553 [13b] | 7,553 [126b] |
| OVH OneZone + backup box | 9,786 [2b] | 9,786 [13b] | 9,786 [126b] |
| Scaleway MZ | 28,665 | 127,665 | 1,117,665 |
| Hetzner OS | 8,216 [2b] | 18,116 [16b] | 117,116 [>cap] |
| Wasabi | 7,990 | n/a | n/a |
| Storj | 14,000 | 77,000 | 707,000 |
| IDrive e2 | 6,000 | 76,000 | 976,000 |
| Tigris | 20,525 | 24,919 | 68,865 |
| S3 direct | 71,001 | 493,611 | 4,719,716 |
| S3 + Bunny std | 37,528 | 171,001 | 1,493,611 |
| Bunny storage(1r)+Bunny std | 20,000 | 110,000 | 1,010,000 |
| Bunny storage(3r)+Bunny volume | 29,500 | n/a | n/a |
| Hetzner SX135 x2 self | 11,515 | 95,139 | 929,379 |
| Hetzner SX295 x2 self | 21,106 | 184,819 | 1,818,022 |
| Hybrid: OVH OneZone canonical + R2 public + Hetzner box backup | 14,331 | 14,648 | 17,812 |
| S3 + CloudFront flat plan | n/a | n/a | n/a |
| S3 + CloudFront pay-as-you-go | 58,283 | 257,206 | 2,024,997 |
| R2 + CF + Worker gateway | 15,363 | 18,316 | 47,847 |
| Akamai OS direct (rates UNVERIFIED) | 24,995 | 69,995 | 519,995 |
| Hetzner SX135 x2 + Bunny volume | 14,012 | n/a | n/a |
| Hetzner SX135 x2 + Bunny std | 19,512 | 111,515 | 1,095,139 |
| Hetzner SX295 x2 + Bunny volume | 13,843 | n/a | n/a |

Reading the grid (DEDUCED from the model; every row inherits its price caveats; changed from the earlier draft where noted):
- Storage-only comparison corrected: OVH Multi-Zone at 25 TB is $366/mo versus R2 $375 (storage only) after the GiB/decimal fix (earlier draft: $393, which wrongly put OVH above R2). OVH One Zone is $7.55/TB, close to B2 $6.95 and IDrive $6. R2 is still not the cheapest storage ($15/TB-mo, about 2x B2/OVH One Zone), but the first-tier gap to OVH Multi-Zone is now only about 2.4% at 25 TB and 7% at 100 TB list prices (first-tier storage only; the first OVH tier ends at 50 TiB = 55 TB), and OVH includes three-zone redundancy.
- Storage-dominated regime (delivery <= ~3x stored): cheapest are IDrive e2, B2, Wasabi (while egress <= stored), OVH One Zone and Hetzner OS ($6-8/TB-mo); B2/IDrive/Wasabi keep their price only inside the ratio; Wasabi can limit or suspend inefficient request-heavy applications even inside the guideline.
- Delivery-dominated regime (10x-100x): ratio providers (B2, IDrive) lose to metered ones past 3x; Wasabi becomes policy-unavailable. Flat-free rows (OVH, R2, Tigris, Hetzner egress at EUR 1/TB) stay near storage cost but carry conditions: OVH shows zero egress and request charges at any scale, yet publishes 1 Gbps per connection (shared, not guaranteed) and a 900 GET/s soft default per bucket: at 100 TB stored, 10x delivery and 20 KB GETs the load needs about 65 buckets at the documented default (see tiles20kb files). These rows are TARIFF projections, not demonstrated capacity, and sustained public-delivery terms for OVH and Tigris are UNVERIFIED. Hetzner object storage publishes 750 req/s per bucket and per source IP and 10 Gbit/s per bucket: a CDN or gateway concentrating origin traffic on few IPs hits this first. R2 saturating the 100 Gbps account default can return 429 (reviewer-cited limits page, not re-fetched).
- S3 is NOT categorically excluded from public delivery (reversal of the earlier P5 exclusion): CloudFront flat-rate plans waive S3-to-CloudFront transfer and publish no-overage allowances. At 25 TB stored / 25 TB delivered (1x, 1 MB GETs, 25M viewer requests) S3 + CloudFront Business is about $737/mo (storage $535 + $200 plan, before the unapplied storage credit), versus S3 direct $2,568, S3 + Bunny Standard $988, B2 + Bunny Standard $424, R2 + CF $377: still about 2x R2 and 1.7x B2 + Bunny Standard at that point (S3 direct is 7x), i.e. a competitive moderate-traffic route rather than an excluded one. At 100 TB x 10x = 1,000 TB/mo delivered the flat plan tops out (600 TB, 6B requests: custom pricing beyond) and CloudFront pay-as-you-go is $40,229 (10x) vs R2 + CF $1,538; at 20 KB GETs the 25 TB 1x flat plan still fits ($3,023: 1.25B viewer requests/month exceeds Business so Premium 1.25B at $2,250 is selected). Flat-plan allowances apply per distribution and sustained excess may degrade delivery (PUBLISHED); the allowance unit basis (TB) is UNVERIFIED.
- CDN-in-front rows: Bunny bills all delivered bytes (hit saves origin cost, not CDN cost): B2 + Bunny costs $5-10/TB delivered. R2 request cost depends on REQUEST hit, not byte hit (see the split scenario).
- 20 KB objects (tiles20kb files): R2 no cache costs $1,855 -> $20,175 at 100 TB / 10x versus $1,855 at 1 MB objects; R2 + CF cache at 90% request hit is $3,975; B2 + Bunny Volume stays $5,195 (no request fees), so at 20 KB objects and no cache B2 + Bunny Volume $5,195 beats R2 $20,175 (the reviewer's ranking reversal, reproduced); with the cache, R2 + CF $3,975 beats it again. The Hetzner and Storj storage rows inflate by minimum-billable-size rounding at 20 KB (Hetzner 64 KB: 3.2x; Storj 50 KB: 2.5x).
- Worker gateway: adding a Worker on every viewer request (`R2 + CF + Worker gateway`) adds about $15/TB at 20 KB GETs; CPU time is not modelled (understated). The straight custom-domain route has no such charge and is kept separately.
- Self-host rows now include degraded-mode capacity (one spare server), setup amortisation and an optional CDN. Direct-only self-host at 100 TB / 10x is $11,515 versus $7,502 for SX135 x2 + Bunny Volume (3 servers incl. spare, $4,500 CDN, $1,500 labor ESTIMATE), below B2 + Bunny Standard ($10,695) and above B2 + Bunny Volume ($5,195). So self-hosting is no longer ruled out by a direct-only calculation, but is still dominated by managed stacks below ~1 PB/mo delivered unless labor is far below the $1,500 ESTIMATE. Failover throughput was not measured.
- Akamai Object Storage: $2,495 at 100 TB / 1x and $6,995 at 10x using UNVERIFIED reviewer-reported rates ($20/TB-mo, $5/TB after 1 TB pooled): a sensitivity only.
- Not modelled: durability copies beyond the stack definition, version retention, minimum retention fees (R2 IA 30d, Wasabi 90d, S3 GIR 90d), multipart/list/Class D counts, migration, taxes, negotiated discounts, free allowances (R2 10 GB, B2 10 GB, CloudFront storage credit), CDN large-file terms, throttling.
Cold classes (`sample_output_archive_*.md`): at 4 MB objects S3 Deep Archive stores at $0.9/TB-mo and Glacier Instant at $3.7 with $28/TB retrieval; at 20 KB objects Glacier Instant bills 128 KB per object ($23.8/TB-mo) and Deep Archive adds 40 KB metadata per object ($2.8/TB-mo). The Deep Archive restore column is UNVERIFIED: do not budget a restore from this report.
Colocation/owned hardware: Hetzner SX295 is EUR 879 for ~264 TB usable (~EUR 3.3/TB-mo) including hardware, power and traffic (DEDUCED); no verified quote exists here (HDD $/TB, colo $/U, transit $/Mbps = ESTIMATE-only). Owned hardware is not justified before ~1 PB of cold P3/P1 data (HYPOTHESIS, no cost curve built), and never as sole P5 origin.

## 6. Shortlists per purpose, hybrids, and risks
See `architecture-and-risk.md`.

## 7. Approaches without a price list
| Approach | What is known | Constraint |
|---|---|---|
| Community mirrors / academic or nonprofit hosting | R-017 notes AWS Open Data sponsors some public datasets; no program terms verified; none contacted | Eligibility (public datasets, licence), no SLA, takedown risk; requires outreach = needs authorisation |
| P2P / BitTorrent / IPFS with HTTP web-seed | no verified price; protocol is provider-independent | availability depends on seeders; hash verification mandatory; attribution/ODbL obligations travel with copies (R-014); good for whole regional packages, poor for random tile access |
| Offline regional packages | zero marginal egress after download; fit R-OFF | bandwidth for initial download still P5 egress |
