# AERIAL-1 plan: compare generated sidewalks and streets with high-resolution aerial/satellite imagery

Status: PLAN ONLY (no browser, CPU or GPU use yet). Owner request 2026-12-10. Earth main allows one niced, single
browser session of a few CPU-minutes after about 12:30 PM, announced at start and end. GPU window stays closed.

## Rules
- Imagery is for looking and measuring only. No texture, tile or image is copied into the repo or a build; only words
  and numbers are written (project rule: photos are measurement-only).
- Allowed viewers: Google Earth / Google Maps satellite in a browser (owner permission 2026-12-10, used as a general
  comparison); other legally viewable aerial/satellite viewers. Not used: 2023 Maryland iMAP orthophoto (terms
  excluded); no downloads of imagery; no accounts; nobody contacted.
- Excluded area: the owner's private exclusion zone (kept in the coordinator's local memory, not in this repo) is never
  viewed, searched or mentioned. Only the views listed below are visited; stop at any frame that drifts toward the
  exclusion zone.
- Our side: software-rendered plan and oblique views of the generated level (tools/beamng/web_view.py, `--screens`
  `--shots`), built from the current release, one render pass, niced.

## Views (queue; each gets a top-down and, if the viewer allows, a 45-degree oblique)
1. Broadway Square and pavilion (plaza brick extent, pavilion footprint, crosswalks, kerb line).
2. Thames St block with the benchmark hotel (frontage walk width, kerb, parking lane, crosswalks).
3. Fleet St, one block (sidewalk width, kerb extents, driveway aprons, ramps at corners).
4. Broadway south to the water (street width, crosswalk pairs, brick vs asphalt).
5. Bond St block (cobble/sett street edge, narrow walks).
6. The waterfront promenade and one pier (promenade extent, paving edge).
7. A mid-block with trees (tree pit spacing vs OSM nodes).
Name no house numbers in any output.

## Per view, record (words and numbers only)
Sidewalk width at 3 stations (aerial px-to-metre from a known building width), kerb alignment offset in m, crosswalk
count/position vs ours, stop-line presence, lane/parking-lane edges, ramp count at the corner, surface class
(asphalt / sett / brick / concrete) and visible colour class, plaza paving extent, obvious objects we miss.
Label each OBSERVED (read from the image) or MEASURED-APPROX (scaled); never copy imagery.

## Output
research/places/aerial1/REPORT.md: table of gaps per view ranked by visual impact and fixability, mapped to
GROUND-3 (P1 shape, P2 height, P3 ramps, P4 tactile), MARK-2, COLOR-1 and PAV-1, plus an overall verdict.

## Execution (after Earth main's go)
One agent, one browser session, niced; tell the coordinator at start and end. Stop at the first sign of load trouble.
