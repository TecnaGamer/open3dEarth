# DEMO-21 final: wheels on grass at route s 632-682 m (investigator+implementer, sonnet)

## Verdict
The route line was wrong; the grass is real. Released products and the compiler classification agree with BGT, so
neither was changed. Fix: route file only.

## Root cause
- NWB wegvak 600409704 (Gedempte Zalmhaven, one-way) runs about 10 m north of the carriageway, through planting
  beds. LOCAL-MEASURED (release centreline overlaid on source data).
- Current BGT versions (no `eind_registratie`) under s 634-675 are `begroeidterreindeel` groenvoorziening
  (heesters, gras), with no current `wegdeel`. The older carriageway polygons there are superseded, one with
  `termination_date` 2025-02-27. LOCAL-MEASURED.
- 2025 aerial photo (Beeldmateriaal.nl, CC BY 4.0): kerbed beds on that line; the street with parked cars and a
  painted "30" is the southern carriageway. LOCAL-MEASURED (visual reading; that area is in shadow).
- OSM `Gedempte Zalmhaven` follows the southern carriageway; no OSM highway follows the NWB line. LOCAL-MEASURED.
- Not a tram bed: no part of the cause involves rail. Street photos do not cover this stretch.

## Change
`compiler/adapters/beamng/routes/rotterdam_demo2.json`: `600409704` replaced by `601272346`, `601272345`
(description updated). No code, no flags, no gates, no products changed. This changes the default route, so every
new build differs from earlier ones: length 747.5 -> 750.85 m, and the ten cameras (arc-length fractions) move
slightly along the route, more on the replaced stretch.

## Check of the new route (LOCAL-MEASURED)
Build with the demo19 flags and demo19 observation file from HEAD plus the new route file only (DEMO-20 edits
excluded), `--no-zip`, in `<data>/build/demo21/pkg`; then `run.py check --obstruction`.
- References OK, errors none, check pass.
- Three wheel lines: gaps 0, steps > 3 cm 0, down-facing-only 0; max |dz| 11 mm.
- Lane clearance hits: 0.
- GRASS runs: none. One non-asphalt run remains: -0.8 m line, s 634.6-636.4 m, COBBLESTONE at the junction corner.
  Current BGT there is carriageway `open verharding` (brick), 4 cm from the footway edge: real paving.
- Lane centre from s 600 m to the end, sampled every 0.5 m, is inside a current BGT `rijbaan` polygon.
- `test_demo2.py`: 14 tests OK. No test added (data-only change); the old route's GRASS runs in
  `out/demo19/check_report.json` are the failing "before".

## Open points
- Legal direction is NOT confirmed. NWB marks 601272346 one-way eastbound (the route now drives it westbound) and
  600409704 one-way westbound (the line that no longer has a road). OSM has no `oneway` tag, and the painted "30"
  appears to be read by westbound traffic (DEDUCED from a low-resolution photo). HYPOTHESIS: NWB geometry or
  direction is out of date after the 2025 street change. If legality matters more than the shortest edit, the
  alternative is to reroute the last 125 m, which was not evaluated.
- NWB segment 600409704 is still in the release as a road centreline; other consumers of centrelines would follow
  it into the beds. Not addressed here.
- The turn from Zalmstraat is an unsmoothed corner, as the old one was.
- `out/demo19` was not rebuilt and no game run was done. Any build made from a tree without this route file still
  has the grass stretch (relevant to out/demo20).
