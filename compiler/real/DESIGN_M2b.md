# DESIGN M2-b: exact landings, Bergen port, supports (TASK M2-b, 2026-12-03)

Builds on DESIGN_M2a.md. Labels are DEDUCED unless marked. compiler/ownership_exact.py is not edited and no
tolerance is added to it; the 50 mm landing tolerance (TOL_MM = T) is unchanged.

## Root invariants
I2' (continuity, exact form): at every outline STATION classified as a landing, the emitted deck top equals the
   emitted approach-road mesh (both piecewise linear between the same nodes). M2-a met I2 only at sparse 2 m samples.
I5 (supports): a support exists only where observed evidence implies one: a BGT pier polygon (any level), or the NVDB
   longest-span bound (a bridge longer than its longest span has intermediate supports).
I6 (no lost surface): the at-grade zone removes a level-0 face only if it conflicts with the deck (the deck replaces
   it); a surface the deck clears exists and is kept.

## ONE mechanism for landing heights (replaces the M2-a inverse-distance blend)
1. Stations (scene._outline_stations): per outline ring, every ring vertex, every field-grid crossing, every level-0
   mesh node on the outline, and points every `deck_station_mm` (500). The road height at a station is ground_z at
   the level-0 nodes, linear in arc length between them (what the level-0 road mesh carries).
2. Landing classification per station as M2-a (functie continuity; PC-1: an observed edge > 1 m from the road is an
   elevated end). Consecutive landing stations form runs (scene.landing_runs).
3. Correction (scene.run_correction): per run, arc-length linear interpolation of dz; runs combined by 1/d^2 (a
   point ON a run takes that run's value to 1e-12); faded over L_corr. Exact at every station.
4. The deck mesh gets a node at every station inside the at-grade zone: Rotterdam via 2 cm "ticks" noded into the
   level-L arrangement (extra_lines, own nothing); Bergen via collinear vertices inserted into the drawn deck
   outline (scene_no._insert_vertices) before the grid split, then snap-rounded to the 1 mm weld lattice.
Measured cause of the M2-a residuals (handoffs/M2-b-2.md): the linear deck mesh between non-station nodes missed
the IDW field by up to 0.18 m, and between 2 m samples the field missed the road by up to 0.34 m.

## Measurement population (continuity.bridge_end_steps)
With 0.5 m stations, a 1 m measurement sample within 0.6 m of a landing station can lie ON a station the scene
classified as an elevated end. Optional `elevated_points` (report.elevated_end_points_mm): such samples are
landing_run_end samples. They are reported with their steps (landing_run_end_max_abs_step_mm), not counted as "at a
landing", never dropped. This changes the population, not the tolerance. Flagged for review.

## Other rules
- Orphan rule: a walkable (TRANSPORT) deck component with no fit and no landing takes its contacts with level-0
  transport surfaces that end at its edge as landings (report.orphan_deck_landings). Before, such a component sat at
  the rule plateau: an 8.2 m^2 paved level-1 piece was 2.74 m above the Erasmusbrug SE landing road.
- BGT overbruggingsdeel type `pijler` at relatieveHoogteligging >= 1 becomes a level-0 pier with precedence over
  pand (PRECEDENCE "bgt_overbruggingsdeel:pier_ge1" = -1). M2-a modelled them as floating 2 m^2 deck plates.
- A pier whose ring touches water is founded at the water level or below (base = min(level0 ring min, water level)).
- At-grade drop (I6): water faces and draped faces are dropped only if their highest vertex is within
  min_gap + 50 mm of the lowest deck height at their vertices. Buildings and piers keep the M2-a area-majority trim:
  deck_ceiling governs them.
- Lower-deck push (item 4): zinfo.z_ground (before the lower-deck clamp). report.deck_stack_push lists every push,
  with evidence_inversion = an observed deck raised by a rule-height deck; feature attribute
  deck_lower_deck_push_max_mm.

## Bergen port (scene_no)
Footprint fp = flat buffer of the NVDB centreline. Landing stations = stations on an end cap where an NVDB road
segment lies within 3 m outside fp; per-station PC-1 rule (|ground - NVDB Z| <= 1 m). Structures whose NVDB
Byggverkstype is "Tunnelportal" have no landings (lids over tunnel mouths; the road passes under them). Cells: CLEAR
(corrected top clears the cell-local level-0 bound by gap + 50 mm) or AT-GRADE (non-clear, 4-connected to a landing
cell); deck = fp restricted to CLEAR + A. The clamp reference is the cell-local bound over the touched non-A deck
cells. Joint 5 mm (flat caps, mitre joins: round arcs fold under the 1 mm weld). Deck outlines are noded into the
level-0 arrangement; refine_landings re-reads landing heights from the level-0 mesh nodes after the partition.
Abutment walls are separate bridge_abutment features. Height is OBSERVED only if no top vertex was edited.

## Bergen supports (scene_no.build_piers)
n = ceil(Lc / S), S = NVDB 'Lengste spenn', Lc = NVDB centreline length; n - 1 supports at spacing Lc / n (<= S).
Count bound and span limit are OBSERVED; positions are INFERRED. Placed only on elevated (non-A) deck with >= 1 m
below the slab; a position blocked by a road, building or tunnel cut moves by <= (S - Lc / n) / 2 in 0.5 m steps,
else it is skipped and reported (report.piers). Footprint pier_len_mm x pier_width_permille of the deck width
(ESTIMATE). Emitted through scene._plan_pier (deck_ceiling top, step lattice).
The "over-merged deck" hypothesis is rejected: each Bergen deck is one NVDB record, and the modelled lengths equal
NVDB Lengde (e.g. 477 / 486 m viaducts).

## Failure cases considered
Run crossing the ring start (closed); single-station runs (point); stations coincident within 1 mm (deduplicated
on the arc-length lattice); landing next to an elevated end (transition reported as run-end samples); a mixed
quay/water cell (water kept unless the deck is within gap of it); tunnel portal lids; snapped slivers (set_precision
before CDT); overlapping Bergen decks (mitre trim); piers blocked by roads (shift or skip, reported); no declared
span (no piers, reported).
