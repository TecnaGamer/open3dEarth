# M-001 BNE workload report v0: PUBLIC collector endpoints only (tag OBSERVED-BNE)
Snapshot: collector time 2026-12-03T07:18Z. Source: user-named public endpoints https://earth.tgforever.net/stats/{now,advanced,range?from=,performance} (no token). Raw JSON kept OUTSIDE the repo (session scratchpad). Aggregates only; no install IDs, coordinates or per-player series exist in what was read.

## Coverage limits (read first)
- Collector data starts 2026-11-11 (range points from 2026-11-11T00Z; 'since' of unique counts same). Only ~22.3 days exist: the 7d window is full; "30d" and "90d" are NOT available and equal "all 22 days". 
- Client telemetry only (apps report every 5 min). It sees client-side requests to third-party and BNE-run sources. It does NOT contain CDN bandwidth, origin bandwidth, cache-hit rates, object-store operations, storage by dataset, object-size percentiles or monthly costs. Those M-001 items remain UNOBTAINED (need a private/authenticated source, not yet approved).
- Not all clients report (opt-out BNE_TELEMETRY=off, privacy text on the pages): counts are LOWER BOUNDS of the player population (HYPOTHESIS on magnitude).
- Hourly range points: whether each is a mean or a peak within the hour is UNKNOWN (user text says hourly peaks are kept); player-hours below are therefore an UPPER-BIAS ESTIMATE if peaks.
- `mb` in sources24h is assumed to mean megabytes received by clients per host over the last 24 h (unit not documented): ASSUMPTION.

## Concurrency and players (OBSERVED-BNE, public collector)
| window | hours | online mean / p50 / p95 / max-hourly | playing mean / max-hourly | player-hours (sum of hourly playing) |
|---|---|---|---|---|
| 7d | 168 | 340 / 351 / 496 / 539 | 323 / 507 | 54,229 |
| all (22.3 d; stands in for 30d/90d) | 536 | 440 / 414 / 738 / 1056 | 418 / 1017 | 224,047 |
Now: 180 online, 173 playing; 24h peak 375; all-time peak 1060 (2026-11-15T21Z). Unique installs: 1,243 day; 16,291 week; 57,189 all (month=all). Peak-to-mean (all window) 2.4.
Country snapshot (of 180 online; groups with <5 shown as "other"): US 48.9%, AU 15.0%, RU 5.6%, CA 4.4%, NZ 4.4%, GB 2.2%, DE 1.7%, MX 1.7%. Versions: 1.10.1-beta dominates (138 of 180). Systems: windows 175, linux 5.

## Client-side data volume by source, last 24 h (OBSERVED-BNE, client-reported)
112 hosts; total 3,340,357 MB (about 3.3 TB, ASSUMPTION on units) and 40.4 M requests; mean 84.6 KB per request. Per player-hour over the same 24 h (6,611 player-hours from hourly 'playing'): about 505 MB per player-hour (ESTIMATE; low or high by the mean-vs-peak issue and by non-reporting players).
Top hosts by MB (24h): tiles.mapterhorn.com 1,030 GB (17.2 M req); tiles.tgforever.net 540 GB (0.52 M req, about 1.04 MB per request: BNE-run host); s3-us-west-2.amazonaws.com 346 GB; dataforgood-fb-data (S3) 186 GB; data.source.coop 150 GB; basemap.nationalmap.gov 140 GB (7.2 M req); data.openstreetmap.us 138 GB; overturemaps S3 137 GB; Azure blob 134 GB; apps.geo.fpac.usda.gov 82 GB; tiles.overturemaps.org 70 GB; tiles.maps.eox.at 46 GB (5.1 M req).
7-day request counts (hourly records, 169 h): 311 M total; mapterhorn 97 M, nationalmap 73.5 M, eox 45.4 M.
Reading: BNE players mostly pull from third-party public sources directly; only tiles.tgforever.net is BNE-run among the top hosts (about 16% of 24h client MB). This is UNLIKE a platform serving its own compiled world, so it must NOT be used as that platform's bandwidth. It is evidence about per-session demand for map data, request sizes and source error/throttle behaviour.
Errors: 429 counts were 0 for the top hosts shown; api.adsb.lol had 266 (of 24k); error and 404 counters exist per host and per DEM source/zoom (1003 keys).

## Not measured / still needed (M-001 open)
CDN and origin bandwidth, hit rates, storage ops, object sizes p50/p90/p99, requests/sec at the edge, cost lines, geographic cells (unique cells, revisit, discovery, 50/80/90/95/99% shares), cold vs cached and first vs repeat traffic by byte. Only country-level shares exist publicly. /stats/performance holds FPS/hitch groups with kAnon=5; not used here.
