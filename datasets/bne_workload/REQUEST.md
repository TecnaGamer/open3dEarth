# M-001 BeamNG.Earth sanitized aggregate workload report: data request (DRAFT, awaiting user approval of sources)

Status: NO private source has been accessed. Nothing below may be collected until the user approves the exact sources (section 4).

## 1. Statistics requested (where available), windows 7d / 30d / 90d
CDN bandwidth; origin bandwidth; CDN byte cache-hit rate; CDN request cache-hit rate; object-storage read and write operation counts;
storage consumption by dataset; historical storage growth; object counts; object size distribution (p50, p90, p99);
request throughput and peak requests/sec (state aggregation interval); concurrent players (mean, peak); total player-hours;
download volume per player-hour; cold-load vs cached-load traffic; first-visit vs repeat-visit traffic; current infrastructure costs (monthly, by line item).
For each figure record: definition, source tool/dashboard, window, timezone, sampling/aggregation interval, known caveats.

## 2. Geographic demand (aggregate only, from existing authorized aggregate data)
Number of unique geographic cells visited; revisit frequency; discovery rate of new cells; % of cells accounting for 50/80/90/95/99% of activity; broad geographic distribution (continent/country or coarse cell histogram).
Cell scale must be stated; use coarse cells and suppress small counts (see 3).

## 3. Sanitization rules (mandatory)
- Output contains NO individual player coordinates, movement histories, account/device/IP identifiers, usernames, report text, or raw log lines.
- Cell-level counts: suppress or merge cells with fewer than k=20 distinct players (k is PROPOSED; user may change); no per-player series; no timestamps finer than 1 hour in released tables.
- No credentials, endpoints with embedded tokens, or private URLs in the report. Never read or print secrets; use existing authenticated tools only through their normal mechanism.
- Aggregation is performed locally. Only the sanitized report goes to research agents. Raw extracts stay local and are deleted or kept outside the repo and outside Git.
- No uploads, no external disclosure, no changes to BeamNG.Earth, Cloudflare, telemetry collection or production config.

## 4. Source approval list (TO BE FILLED BY USER; coordinator will not guess)
| Statistic group | Exact file / dashboard / existing tool (name only, no secrets) | Read-only? | Approved by user |
|---|---|---|---|
| CDN and origin bandwidth, hit rates | ? | ? | pending |
| Object storage ops, size, counts, growth, cost | ? | ? | pending |
| Concurrent players, player-hours | ? | ? | pending |
| Geographic cell aggregates | ? | ? | pending |

## 5. Report schema
See report_template.json (all values null until measured; each with definition, window, source label, and OBSERVED tag).

## 6. Research application
Observed BNE figures are labelled OBSERVED-BNE. New-platform workloads are PROJECTED and modelled separately per class: interactive streaming, high-speed driving, flight simulation, browser visualization, regional downloads, bulk exports, compiler-side data acquisition. Do not assume new platform bandwidth equals BNE bandwidth. Use geographic demand only to evaluate progressive offline compilation, storage tiering and CDN caching hypotheses.

## 7. User-named public sources (2026-12-03)
User named two PUBLIC pages as a source: https://earth.tgforever.net/players/ and https://earth.tgforever.net/players/advanced ("public beamng.earth stats").
Fetch result: pages are JS-rendered shells; every value is a placeholder, so NO numbers were obtained. No data endpoint is visible in the page text.
Nominal content (from labels only): online now, 24 h peak, all-time peak, unique players (today/7d/30d/all time), players-over-time chart (1 h to all time), countries with >=5 players (else "other"), versions, systems, per-map-source request counts last 24 h, requests per hour last 7 days; "updated every minute".
Gaps vs this request: no bandwidth, cache-hit, storage ops, object sizes, cost, player-hours or geographic cells. Telemetry carries a random install id (not exposed on the pages).
Status: sources named; values still unobtained. Decision pending from user on how to obtain them (see TASKS.md M-001).
