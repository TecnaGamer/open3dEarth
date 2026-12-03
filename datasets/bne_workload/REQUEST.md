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
