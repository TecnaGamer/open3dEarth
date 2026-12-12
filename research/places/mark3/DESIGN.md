# MARK-3 design note: material-based suppression of US road markings (written before any code or run)

Task MARK-3, 2026-12-11, implementer. Owner decision 2026-12-11: material-based suppression, no imagery-derived facts.
Evidence: research/places/acc4/REPORT.md (aerial test of level 28b; MEASUREMENT only), handoffs/ACC-4-final.md,
research/places/acc1/REPORT.md. Labels as in AGENTS.md. Sections 1-6 are the pre-registration.

## 1. Root invariant
A US road marking is drawn only on a carriageway whose surface class is one where paint is expected (asphalt,
concrete, unknown/other). It is not drawn on a carriageway whose surface class is a paver class (sett, cobblestone,
brick, paving stones) unless an OSM tag on the marking's own source says it is marked. Unknown surface keeps today's
behaviour. The class comes only from the generator's own surface decisions; aerial imagery is never an input.

## 2. Audit (DEDUCED from code and data)
| Owner | What |
|---|---|
| us_markings.plan | the ONE producer of every US marking record (crosswalk, stop_line, centreline, lane_line, stall_*); pure function of OSM ways/nodes and kerb offsets |
| us_markings.USMarkings.build | drapes the planned strips on the released `road` surface and adds one visual primitive per colour (added_visual); no collision, no ownership, no feature |
| road.feature_surface / RoadLook.surf | ONE surface decision per released carriageway feature (OSM surface=sett/cobblestone/bricks -> look "sett"/"brick"; waterfront and plaza-paving overrides apply first) |
| scene_osm SURFACE_MATERIAL | the release records sett/cobble/paving_stones/bricks as palette "paved", asphalt "asphalt", concrete "concrete"; the release attribute `osm_surface` keeps the tag |
Readers of the markings: build.added_visual (the build's own lane check), the README lines, the report. Nothing else.

## 3. Mechanism: ONE decision point
- `us_markings.surface_gate(marks, paver_ways, ntags, count)`: called once at the END of `plan` only when the caller
  passes `paver_ways` (a set of OSM way ids); `None` (default) skips it, so default output is byte-identical.
- It REPLACES nothing: no producer branch is edited. It sets `suppressed = "paver_surface"` on the record and empties
  its strips. Records stay in the report (type + `:suppressed` count) so the change is auditable.
- Rule per record whose source way is in `paver_ways`: suppressed, EXCEPT a crosswalk whose crossing node carries an
  explicit OSM marked tag (`crossing:markings` in lines/ladder/ladder:skewed/zebra/yes, or `crossing` in marked/zebra);
  stop lines of such a crosswalk stay too (they follow it). `crossing=traffic_signals` alone does NOT say marked.
- Class table (`PAVER_*` constants, data in us_markings.py, one table):
  1. surface look decided by the road look (`RoadLook.surface_look`): sett, brick -> PAVER (overrides included).
  2. else released material o3e.mat.paving_block / paving_brick_red / open_paving -> PAVER.
  3. else release attribute `osm_surface` in {sett, cobblestone, unhewn_cobblestone, bricks, brick, paving_stones} -> PAVER.
  4. else (asphalt, concrete, `paved`, other, missing) -> keep (unknown keeps today).
- Mixed surfaces: a way is paver only if EVERY released road feature of that OSM way is paver; any non-paver or unknown
  feature keeps the whole way's markings (counted `mixed_kept`). Whole-way granularity because the planner works per OSM
  way and a half-painted street is worse than a missing one.
- Opt-in: build flag `--us-markings-surface-gate` (needs `--us-markings`; refused otherwise). Deviation from the task text
  ("new region param"): markings are a build option of the adapter, never a release property; a region param would change
  the release for no reader. Consequence: the release is untouched, so Fells release identity is stronger (no manifest diff).

## 4. Ownership and identity effects
Markings are `o3e_v_marking_white|yellow` visual primitives added after every feature; they have no feature id, no
collision and no ownership row. Removing strips cannot create an ownership gap or a duplicate. The exact ownership gate
is still run on level 30. Lane check (route obstruction) sees only fewer triangles.

## 5. Failure cases
- Way with no paver evidence but real brick (OSM tagged asphalt): NOT reachable by this rule (see 6, expectation).
- `paved` tag is ambiguous: kept. Partial writes/crashes: build writes the same files as before. Reused ids: the way id is
  the OSM id read from the same OSM file whose sha is already checked. Cross-platform: no new floating point.
- Footway crossing way tagged paving_stones under an asphalt street: the CARRIAGEWAY class decides, not the crossing way.
- Rule fires on a way that has no released surface: not in `offsets`, never planned, so nothing to gate.

## 6. PRE-REGISTERED acceptance (fixed before any build of level 30)
Sets from research/places/acc4/result_v2.json (private zone excluded at 45 m by ACC-4; skipped tiles excluded):
crosswalk unsupported U_cw=11, supported S_cw=9; centreline unsupported U_cl=23, supported S_cl=3, indeterminate 5 (not scored);
stop_line supported S_sl=6, unsupported 5. The per-record "5 observed-paint crosswalks" are not stored per id; the 9 automated
"supported" crosswalks (a superset by the ACC-4 reading) are the keep-set.
- C1 crosswalk: >= 0.50 of U_cw suppressed. Pre-run expectation (DEDUCED from OSM tags only, 2026-12-11): at most 3 of 11
  (their crossing footway is paving_stones with explicit markings=lines, so rule 3 keeps them; the carriageways are tagged
  asphalt/concrete), i.e. C1 is expected to MISS. Registered anyway; not weakened.
- C2 centreline: >= 0.40 of U_cl suppressed. Expectation from tags: 11 of 23 (0.48) on sett/cobblestone ways.
- C3 no false suppression (hard): all 9 S_cw, all 3 S_cl and all 6 S_sl are still drawn.
- C4 stop lines: every suppressed stop line is on a paver way and has its crosswalk suppressed or absent; supported stop
  lines unaffected (part of C3).
- C5 change set 29b -> 30: (a) the compile release is identical (diff -rq empty); (b) the build report differs only in the
  us_markings block; (c) collision files, ownership.json-equivalents and every non-marking visual primitive are identical
  (compared per file/primitive); (d) the removed triangle count equals the sum over suppressed records; records not
  suppressed are byte-identical.
- C6 default-off identity: Rotterdam demo35 build `diff -rq` empty vs the stored base; Fells release diff -rq empty
  (flag is build-only); Fells level 29b rebuilt without the new flag equals stored 29b markings block.
- C7 full chain on level 30: compile, remap, pav, roof, build, check --obstruction, check --zip, second build diff -rq
  identical, exact ownership gate pass.
- C8 tests: fail-first, mutation-checked (each mutation of the gate/table/exceptions makes at least one test fail).
Reporting (no bar): number of suppressed records per type, triangles removed, which ways, the 4 renders.
Out of scope: parking-lot stalls off OSM ways, lane dashes/arrows, ladder style from observation (ACC-4 D3/D4).
