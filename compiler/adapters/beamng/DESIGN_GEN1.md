# GEN-1 design note: building scale class, bay module and storey profiles (opt-in `--facade-scale`)

Task GEN-1 (designer+implementer, Claude Opus), 2026-12-09. Written before the code. Context: BENCH-1 ranked
"bay rhythm and opening module by class and wall size" (rank 2) and "unequal storey profiles" (rank 3) as the top
general mechanisms that need no gate change (research/places/bench1/BENCH1.md sections 6 and 9). Labels as in
AGENTS.md. Every number below that is not marked LOCAL-MEASURED is an ESTIMATE prior, fixed here before scoring.

## 1. Problem (from the record, LOCAL-MEASURED)
- One bay module for every wall of every building: bay = a draw in the family range (rowhouse style 1.8-2.3 m,
  `masonry_old` 2.2-2.9 m), window = `win_frac` x bay, window height = `win_h` x storey. A 46 m civic front and a
  5 m rowhouse front get the same 0.85 x 2 m window every 1.8 m (BENCH-1 M7 3.7-6.2x too many openings, M8 bay
  1.8 m vs 5.2-6 m).
- One storey rule for every building: ground storey drawn (3.4-4.2 m), equal upper storeys of 2.6-4.2 m filled to the
  eave (`fit_floors`). An observed storey count whose storey falls outside 2.6-4.2 m is refused and not credited:
  the benchmark building has an observed `floors` 2 (FELLS-3 photo reading) on a 13.3 m released wall, refused, so it
  gets 4 equal rows (M6 4 vs 3). Ground windows are 2.0 m tall whatever the ground storey height.

## 2. Root invariants
- I1 (class): every building has exactly one scale class, decided once per building from released size, use and
  era evidence (observed facts first), with its source and label in the report. Class `domestic` is the old path.
- I2 (storeys): the storey lines of a wall come from one plan value only: the storey profile (heights per storey)
  of the wall's plan. Every consumer (storey loop, houses, string courses, zones, shutters, window heights, band
  windows, oriels) reads the lines through one function, `storey_z` / `storey_h`. Without a profile these return
  exactly the old expressions (z0 + g + (k - 1) s), so the old path is bit-identical.
- I3 (bays): the bay grid of a wall (count, centres, widths) is decided in one place, `_bay_grid(seg, B, E)`, from
  the wall length, the wall plan's storey height and the class module, unless an observed fact fixes it
  (`wall_layout` bays/at, `bay_m`): observed wins.
- I4 (no new randomness): the class path makes no new random draw; it reuses the plan's existing draws (bay and
  storey draws mapped into the class ranges), so the rng sequence and every later draw are unchanged.
- I5 (every F1-F6 invariant holds): only plan values change; the builder, region tests, probes, headroom and lane
  guard are untouched.

## 3. Owners and what they replace
- `scale_class(area, height, fam, use, osm_building, houses)` (pure function): the class. Inputs: projected area
  of the released building mass's up-facing triangles (read in `Facades.__init__` from the release, not in
  `take()`: with `--ortho` the drape takes the roofs first and `take()` sees walls only; found on the Rotterdam
  held-out run, fixed and tested), eave height above z0, family (after the
  construction-year fact), use (observed `use` fact, else release `usage` words, else the release `osm_building`
  tag value), observed `houses` fact.
  - `domestic`: residential evidence (use main residential, usage words, osm_building house/terrace/apartments/
    residential/detached/semidetached_house/dormitory), a `houses` fact, or footprint < LARGE_M2 = 800 m2
    (ESTIMATE: about eight rowhouse lots; Fells p99 footprint 1,212 m2, Rotterdam p90 953 m2, LOCAL-MEASURED).
  - `civic`: footprint >= LARGE_M2 and family `masonry_old` (pre-1940 by year or by the era draw), no residential
    evidence: civic, commercial, industrial masonry (halls, warehouses, schools, hotels in old buildings).
  - `commercial`: footprint >= LARGE_M2, family postwar/modern, and a known non-residential use (office, retail,
    commercial, industrial, assembly, lodging, education, healthcare, sport; osm_building of those kinds). Large
    modern buildings of unknown use stay `domestic` (apartment slabs are common; no evidence either way).
  Replaces: nothing (new); `domestic` keeps every old value.
- `fit_profile(height, cls, s_target, n_obs)`: the storey profile of a non-domestic class. Storey i has height
  w_i x s; weights (ESTIMATE): civic ground 1.25, top storey 0.8 when there are 4 or more storeys (attic), others 1;
  commercial ground 1.3, others 1. With an observed count n the profile is solved for n storeys and accepted when
  s lies inside the class bounds (civic 2.8-7.5 m, commercial 3.0-5.0 m); else the count is chosen whose s is
  nearest the target (release `facade_storey_mm` when present, else the class target civic 4.4 m, commercial 3.7 m,
  ESTIMATE) inside the bounds; else the old `fit_floors` result stands. Replaces `fit_floors` for non-domestic
  classes only (also per wall in `_wall_plan`, FELLS-6).
- `_bay_grid(seg, B, E)`: for non-domestic classes the bay target is k x s_ref, s_ref = the wall plan's typical
  upper storey height (the ground storey when there is none), k = 0.7-0.9 (ESTIMATE: constant window proportion,
  bay about 0.8 storey heights; the drawn bay's position in the family range picks k). Count = round(L / target),
  made odd when L >= 3 targets (a centre axis, symmetric composition; nearest odd count, ties to fewer), bays equal
  (so the openings are mirrored about the wall centre). An observed `bay_m` replaces the target; `wall_layout`
  bays/at win over everything. Doors of a non-domestic wall are placed symmetrically: the centre bay for an odd
  door count, mirrored pairs otherwise. Replaces the inline bay code of `_layout_wall` (moved, unchanged for
  `domestic`).
- Window heights in a profile: upper windows `win_h` x their own storey height; ground windows `win_h` x the ground
  storey (old path: a fixed 2.0 m).

## 4. Record and report
- Layout record (only with a profile): `floors.profile` = storey heights [h0, h1, ...] (above the last, storeys
  continue at the last standard height), `scale {class, bay_m, k}`; per-wall `floors.profile` when a wall has its
  own grid. `check_layout` validates them; the builder reads none (elements carry their extents).
- `build_report.json` `facades.buildings[fid].scale {value, source}` (INFERRED with the inputs named, or the
  observed facts used), `floors.profile`; `summary.by_scale` only with the flag. A floors count accepted only by
  the class bounds is credited like any applied fact.

## 5. Opt-in and identity
- `run.py build --facade-scale` (needs `--facades`); `Facades(scale=False)` default. Without it no new code path is
  entered (every branch is guarded by `B.get("scale")`), so Rotterdam demo35 must stay byte-identical (checked by a
  build diff). With it, `domestic` buildings are byte-identical too (no draw added).

## 6. Failure cases
- No roof triangles (area 0): domestic. Missing use and year: era draw decides the family as before; class follows.
- A wall shorter than one module: one bay (never below MIN_BAY_M; MIN_WALL_M rule unchanged).
- Observed floors count that fits neither bounds: old fit stands, not credited (as before).
- Profile taller segments (towers above the eave): storeys continue at the standard height, as the old loop did.
- Per-wall own eave: the profile is refitted to the wall eave with the same class and inputs; `grid_fits` is
  generalised to the profile's storey lines.
- Supplied layout records: unaffected (the class is a generator decision; the builder reads elements only).
- Houses (`houses` fact): always domestic, so the per-house path is never given a profile.

## 7. Acceptance (set before scoring; BENCH-1 metrics, scripts in `<data>/bench1/scripts`)
- Benchmark building (no new facts added for it): M7 openings per read side within 0.8-1.25 of the hand read on at
  least 2 of the 3 read sides; M8 median bay error <= 1.0 m on read sides (BENCH-1's 0.3 m bar is not expected to be
  met with a 13.3 m released wall; stated, not lowered); M6 rows: 2 or 3 on read sides (exact needs the massing).
- Held-out (not used to set the prior): Rotterdam large pre-1940 buildings with a measured `bay_m` fact (city
  texture, PRIVATE, not an input of the prior): bay error not worse than the old path in median; Fells Point large
  buildings hand-checked from street photos: openings per side ratio and rows, reported per class.
- No tier-0 regression: every `domestic` building byte-identical in its layout record with and without the flag;
  Rotterdam demo35 without the flag byte-identical; obstruction check passes honestly.
- Fail-first tests: the new tests fail on the old code.
