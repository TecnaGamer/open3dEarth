# MARK-2 design note: US road markings from OSM tags (opt-in `--us-markings <overpass.json>`)

Task MARK-2 (US), implementer, Claude Opus, 2026-12-10. Written before the code. Sections 1-5 are the
pre-registration (hashed before any build or render; hash in handoffs/MARK-2-2.md). Labels as in AGENTS.md. Every
number not marked PUBLISHED or LOCAL-MEASURED is an ESTIMATE fixed here, before any result. Inputs: research/places/
mark1/REPORT.md (rule table, "MARK-1 5" below), research/places/ground1/AUDIT.md (G5), DESIGN.md 16/21, DESIGN_GEN4.md
(process). Not to be confused with the earlier NO/NL MARK-2 (compiler/real/markings, 2026-12-04).

## 1. Audit: where road surface, materials and paint come from today (DEDUCED from code)

| Owner | What | Fells today |
|---|---|---|
| compiler/real/scene_osm.py `build_roads`, `_road` | carriageway triangles (class `road`, car ways only) = OSM centreline buffered by the width ladder: lidar kerb offsets `lidar_kerb(l,r)` (left = left of the OSM way direction, kerb_osm.lidar_buffer), else `osm_lanes(n)x3000mm+parking(k)x2400mm`, else class default; trimmed by buildings | 122 road features |
| scene_osm `_osm_centrelines` | `road_centerline` line features (OSM way key `way/<id>#cl`) with the same width_rule | 164 |
| kerb_osm ramps | kerb ramps, class `footway` (not `road`) | 167 ramps |
| compiler/real/markings/* (release product `markings.json`) | NO/NL marking runs and symbols; adapter draws runs at +0.02 m (build.py `_ribbon`, `MARKING_LIFT_M`) | none (no US profile, no region declaration) |
| adapters/beamng/furniture.py `_zebras` (`--furniture`) | zebra stripes only for `crossing:markings=zebra`/`crossing=zebra`, draped on the collision floor at +0.02 m | none (no zebra tag; flag not used for Fells) |
| adapters/beamng/road.py (`--road-look`) | kerb top +0.012, gutter +0.008, surface looks, released arrow symbols | used; no paint |

So no owner draws US markings. Paint convention (reused): visual-only flat strips, `o3e_v_marking_white|yellow`
materials (level.MARKING_COLOURS), lift 0.02 m above the delivered surface (above gutter 0.008 and kerb top 0.012, so
no coplanar faces), normals up, no collision.

## 2. Mechanism: ONE owner, `compiler/adapters/beamng/us_markings.py` (`USMarkings`)

- Opt-in `--us-markings <osm overpass json>`; without it nothing changes (build output byte-identical). It REPLACES
  nothing; release markings (`markings.json`) and furniture zebras stay their own owners (a release with both is
  refused: `markings.json` present -> error, so two owners never paint the same street).
- Identity (fail closed): the OSM file's sha256 must appear as `sha256:<hex>` in a release provenance record of source
  `org.osm.overpass`; georeference = furniture.georef (the release's own coordinate record).
- Rules are DATA: `compiler/adapters/beamng/us_markings_rules.json` (each value: value, unit, label, MARK-1 5 row and
  MUTCD section, validator range). Its sha256 goes into the report. A validator (`validate_rules`, `validate_marking`)
  checks the table and every generated marking against the PUBLISHED ranges (fails the build if violated).
- Per OSM car way W (highway in primary, secondary, tertiary, *_link, unclassified, residential, living_street,
  service) that has a released road surface: lateral frame from the OSM way polyline (georef), kerb offsets l (left)
  and r (right) parsed from the released road feature's width_rule (lidar kerb, else width/2 each side). Arc length s
  from W's first node (dash phase is per OSM way, never per tile).
- Geometry: every marking is a centre polyline + width, resampled at <= 1.0 m, each vertex draped on the released
  `road`-class visual triangles (CK.Ground heights; hit nearest the centreline z), +0.02 m. A vertex with no road hit
  splits the strip (paint never leaves the carriageway: not on walks, ramps, plazas or under buildings, which trim the
  carriageway). A vertical jump > 0.15 m between neighbours splits too. Pieces < 0.3 m are dropped.
- Every marking record: `fact: INFERRED` (OSM tag + rule; no observation input exists, so never OBSERVED),
  `source` (OSM element key + the tags used), `rule` (MUTCD section or ESTIMATE id from the table), dimensions.
- Hooks: build.py (import, one keyword, one block after the release marking runs, `changes_geometry`, README lines);
  run.py (flag). Output geometry is added to `added_visual` so the build's own lane check sees it.

### 2.1 Rules (summary; values in the JSON)
- Direction: oneway yes/1/true or junction=roundabout -> forward only; -1 -> backward only; else two-way.
- Parking per side (left/right of the way direction, `both` applies to both): `parking:<side>` or `parking:lane:<side>`
  in {lane, street_side, yes, parallel, diagonal, perpendicular, half_on_kerb excluded}; orientation from
  `parking:<side>:orientation`, else the `parking:lane:<side>` value, else parallel (ESTIMATE). no/no_parking/
  no_stopping/separate/absent -> none. Zone depth: parallel 2.44 m; angled = stall line length x sin(angle).
- Travel band = [-r + Pr, l - Pl] (P = parking depth of that side). Forward lanes lie right of backward lanes.
- Centreline (yellow, double solid, two normal lines with a 0.10 m gap): two-way AND lane_markings != no AND
  (class in primary/secondary/tertiary/*_link/unclassified AND (lanes >= 2 tagged OR travel width >= 6.10 m)) OR
  (class residential AND lanes >= 2 tagged AND travel width >= 4.88 m). Service and living_street: none. Double solid
  for lanes >= 4 is PUBLISHED (3B.01); for 2-3 lanes it is the urban no-passing ESTIMATE (passing on 25 mph streets
  with frequent crosswalks is not assumed). Position: split of the travel band by lanes:forward/backward, else even;
  odd untagged -> middle (flag `lane_split_unknown`).
- Lane lines (white broken 3.05/9.14, 3A.04/3B.06): between same-direction lanes when that direction has >= 2 lanes,
  equal lane widths within the direction's band. Edge lines: none (kerbed streets; 3B.10 para 5, DEDUCED for Fells,
  every carriageway here has kerbs).
- Widths: 0.15 m on primary/secondary(+links), 0.10 m otherwise (3A.04 range 0.10-0.15; split ESTIMATE).
- Crosswalk at a `highway=crossing` node lying on exactly one car way (not a junction node): style by
  crossing:markings: lines -> transverse; ladder, ladder:skewed -> ladder (skew not drawn); zebra -> continental;
  yes -> transverse if the crossing is signalised/controlled, else continental (MARK-1 style default); unset with
  crossing=traffic_signals -> transverse (presence INFERRED from the signal, flag `presence_from_signal`); unset with
  crossing=marked/zebra -> continental; no, unmarked, other values, unset otherwise -> none. Placement: centred on the
  node, perpendicular to W, width along W 3.05 m (ESTIMATE; >= 1.83 PUBLISHED 3C.03), across from kerb line to kerb
  line inset 0.15 m. Transverse lines 0.30 m (3C.04 range 0.15-0.61); continental bars 0.46 m, gap 0.46 m, parallel to
  traffic, >= 3 bars (3C.05/3C.06); ladder = two 0.30 m transverse lines + 0.46/0.46 bars between (3C.07). Two nodes
  on W closer than 3.05 m: the lower id wins (`duplicate`).
- Stop line (white solid 0.46 m, 3B.19 range 0.30-0.61): only before a drawn crosswalk, only for a travel direction d
  that has a control: the crossing node is signalised (crossing=traffic_signals or highway=traffic_signals), or a node
  K on W with highway=traffic_signals, or highway=stop (stop=all, or direction matching d, or no direction) lies
  downstream within 30 m: 0 <= (s_K - s_C) d <= 30 m. Gap to the crosswalk 1.52 m (ESTIMATE; >= 1.22 PUBLISHED).
  Across the approach half: two-way -> from the right kerb (inset 0.15) to the centreline position; one-way -> kerb to
  kerb. No control -> no stop line (also no stop line where no crosswalk is drawn).
- Parking stall marks (white 0.10 m): angled (diagonal 60 deg, perpendicular 90 deg; stall width 2.74 m across the
  stall axis, stall line length 5.49 m; ESTIMATE, MARK-1 5 "Angled stall") always; lines lean so cars enter in the
  travel direction of that side's lane. Parallel (T ticks: 2.44 m tick from the kerb + 0.61 m T bar, stall 6.71 m,
  3B.27/Fig 3B-23, tick/T ESTIMATE) only if `parking:<side>:markings=yes`, or markings unset and
  `parking:condition:<side|both>=ticket` (metered: ESTIMATE proxy for MARK-1's "commercial street"). Not within 6.10 m
  of a crosswalk edge or of a junction zone, nor within 3.0 m of a service way joining on that side (ESTIMATE).
- Junction zones (where longitudinal lines and stalls stop): at each node of W shared with another non-service car way
  X: R = max over X of max(l_X, r_X) / max(sin(angle), 0.5) + 1.0 m (ESTIMATE). Longitudinal lines also stop over
  each crosswalk (+0.3 m) and over the stop-line setback.

## 3. Failure cases and what the mechanism does
| Case | Handling |
|---|---|
| short way / pieces after cuts | pieces < 0.3 m dropped; broken lines keep the global s phase, clipped dashes counted |
| intersections | junction zones cut lines and stalls; crossings on a junction node skipped (`on_junction`) |
| curves | offset by per-vertex miter normals, miter clamped at 2x; resampled <= 1.0 m |
| one-way | no centreline; lane lines if lanes >= 2; stop line kerb to kerb |
| missing lanes tag | one-way -> 1 lane (no lane line); two-way -> centreline only by the width rule, residential none |
| parked-car lanes | parking depth narrows the travel band before centreline/lane placement |
| kerb ramps | ramps are class footway: paint only on class road; crosswalk 3.05 m covers the 2.0 m ramp at the same node |
| crossing tagged, no control | crosswalk only, no stop line |
| tile borders | Collector splits per tile; geometry and dash phase do not depend on tiles |
| OSM way split mid-street | phase restarts at the OSM way boundary (documented, accepted) |
| kerb jump / off-surface | vertex without road hit or jump > 0.15 m splits the strip |
| wrong OSM file / release with markings.json | refused (fail closed) |
| determinism | elements sorted by OSM id; no randomness; report has no times |
| centreline over an angled parking zone | travel band excludes the zone; band < 2.0 m -> no centreline (`no_room`) |
| stalls with no room | stall zone depth + 3.0 m travel lane > kerb-to-kerb -> no stalls on that side (`no_room`) |

## 4. What it does not do (scope of this round)
No yield lines, arrows, legends, bike lanes, sharrows, TWLTL, crosswalk skew, curb paint, wear; no advance stop lines;
no observation (imagery) of presence. Values per MARK-1 6: Revision 1 and Maryland supplements unread.

## 5. Pre-registered bars (measured on o3e_fellspoint_16 = GEN-4 Fells flags + `--us-markings`, level `<data>/out/
mark2/fells16`; baseline = same flags without it)
- M1 crosswalk recall: every crossing node with crossing:markings in {lines, ladder, ladder:skewed, zebra, yes} on a
  car way with released surface yields a drawn crosswalk of the tabled style: 32 / 32 for Fells.
- M2 crosswalk dimensions: along-road width >= 1.83 m (drawn 3.05); transverse lines in [0.15, 0.61]; bars in
  [0.30, 0.61], gaps in [0.30, 1.52] and <= 2.5 x bar; continental >= 3 bars. 100 % of drawn crosswalks.
- M3 stop lines: each one's downstream edge >= 1.22 m upstream of its crosswalk's upstream edge (measured along W);
  width in [0.30, 0.61]; every stop line has a control node by the rule; 0 stop lines without a crosswalk.
- M4 none where the table says none: 0 centrelines on one-way, service, living_street, lane_markings=no, or
  residential ways failing the rule; 0 edge lines; 0 stalls on sides without a tagged parking orientation rule; 0
  crosswalks at markings=no/unmarked nodes.
- M5 widths and patterns: longitudinal widths exactly 0.10/0.15 by class; double gap 0.10; every complete dash
  3.05 +- 0.005 m and every gap between dashes in one piece 9.14 +- 0.005 m.
- M6 paint height: at every paint vertex and triangle centroid, paint z - road visual z in [0.010, 0.030] m; 0 paint
  centroids outside the released road surface; 0 inside a building footprint; 0 on footway-class-only ground.
- M7 growth: added visual triangles <= 2.0 % of the baseline level; max per-tile visual growth <= 5.0 %; zip growth
  <= 3.0 %.
- M8 collision: per-tile collision triangles of all tiles identical to the baseline (dae.read_dae, count and bytes).
- M9 `check --obstruction` exit 0 and `check --zip` ok on the flagged build.
- M10 Rotterdam demo35 without the flag: HEAD tree vs working tree `diff -rq` empty; Fells without the flag: HEAD tree
  vs working tree `diff -rq` empty.
- M11 two flagged Fells runs `diff -rq` empty.
- M12 tests: test_mark2_us.py fails on HEAD (module missing) and passes on the working tree; the rule validator rejects
  invalid fixtures: bar gap > 2.5 x bar width, stop-line gap < 1.22 m, crosswalk width < 1.83 m, double gap > 2 x
  line width, broken pattern other than 3.05/9.14, line width outside 0.10-0.15.
- M13 every marking record has fact INFERRED, an OSM source key and a rule id; 0 OBSERVED.
- M14 compile wall time with the flag <= baseline + 30 s (same machine, sequential runs).
- M15 (look, judged and reported, not numeric): renders of one signalised intersection and the Broadway Square
  streets show the tagged crosswalk styles, stop lines on controlled approaches, double yellow where the rule says,
  perpendicular stalls on the square's carriageways. One build-look-fix round; no threshold changes after results.

## 6. Results (written after the pre-registration; sections 1-5 unchanged, sha256 55a5f6d8...8c05a)
LOCAL-MEASURED unless marked. Level `<data>/out/mark2/fells16/o3e_fellspoint_16.zip` (round 2), sha256
344e905cf9bd7f466a1f75a2717893a02d33825d14dc59f72a3fe646c09d2060. Evaluation `<data>/build/tmp/mark2us/eval2.json`
(round 1: `eval_round1.json`). Baseline = same flags without `--us-markings` (`fells16_base`).

| Bar | Round 1 | Round 2 (final) |
|---|---|---|
| M1 crosswalk recall | 32/32 | 32/32 (plus 20 transverse crosswalks INFERRED from crossing=traffic_signals) |
| M2 crosswalk dimensions | 52 in range | 52 in range (38 transverse, 8 continental, 6 ladder) |
| M3 stop lines | 32, min gap 1.52 m, all controlled | same |
| M4 none where the table says none | 0 violations, 0 edge lines | same |
| M5 widths/patterns (record parameters; dash geometry by unit test) | met | met |
| M6 paint height | MISSED: vertices 0.0199-0.0201 m, 456/18,460 centroids outside (0.0026-0.0791) | met: 0.0146-0.0283 m; 0 off road, 0 in buildings, 0 on footway |
| M7 growth | +18,460 tris (0.836 %), max tile 2.09 %, zip 0.32 % | +20,662 (0.936 %), max tile 2.24 % (t_m2_0), zip 0.355 % |
| M8 collision per tile | equal (25 tiles, 438,320) | equal |
| M9 check --obstruction / --zip | exit 0 / ok | --zip ok; --obstruction rerun pending (first attempt hit the 1800 s lock wait, empty log); the build's own check reported references_ok and route pass |
| M10 identity without the flag | - | Fells HEAD vs working tree `diff -rq` empty; Rotterdam demo35 pending (HEAD build hit the lock wait; rerun queued) |
| M11 two flagged runs | - | `diff -rq` empty |
| M12 tests | 18 OK; HEAD: import error | 20 OK; the 2 fix-round tests fail on the round-1 module |
| M13 labels | 172 records INFERRED | 171 records INFERRED, 0 OBSERVED |
| M14 time | 240.5 s vs base 256.1 s | 252.5 s (run 2: 246.4 s); markings step about 2.6 s in-process |
| M15 look | see below | renders pending at hand-back |

One build-look-fix round:
- `refine_strip` (adaptive midpoint subdivision where the surface departs more than 4 mm from a chord; new table
  values `drape_tol_m`, `drape_min_seg_m`, ESTIMATE). It fixes M6.
- Centre and lane-line runs shorter than one dash (3.05 m, `min_line_run_m`) are dropped. Round-1 renders showed
  stray yellow and white fragments inside a large dual-carriageway intersection.

Round-1 look (software renders, NOT the game; `render_r1b`):
- Plausible: double yellow, transverse crosswalks and stop lines at the Aliceanna intersection; perpendicular stalls
  along the east carriageway of Broadway Square.

Deviations and residuals:
- The drape takes the topmost road hit, not the hit nearest the centreline z (section 2). The two are the same where
  only one road layer exists; Fells has no road bridges.
- Broadway Square west carriageway (way 86092298, `street_side`): no stalls. Kerb to kerb is 6.9 m, less than the
  5.49 m stall plus 3.0 m travel lane, so the rule returns no_room. The bays lie in the plaza polygon outside the
  kerb; drawing them needs a parking-polygon rule.
- 26 parallel stall rows rest on the metered-street proxy (ESTIMATE).
- All presence is INFERRED, not observed.
- Phase restarts at OSM way splits.
