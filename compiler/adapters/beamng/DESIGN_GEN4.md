# GEN-4 design note: a civic order vocabulary (opt-in `--facade-order`, needs `--facade-scale`)

Task GEN-4 (designer+implementer, Claude Opus), 2026-12-09. Written before the code; sections 1-6 are the
pre-registration (hashed before any render; hash in handoffs/GEN-4-1.md). Labels as in AGENTS.md. Every number not
marked LOCAL-MEASURED is an ESTIMATE prior fixed here. Context: BENCH-1 section 6 item 5 ("arches are only heads on
window-sized openings; pilasters are 4 cm bands; no columns, entablature, aedicule") and the 2026-12-09 owner
reference addendum (portal arch with radiating voussoirs and glazed infill over the central bays; free-standing
full-height columns with capitals between tall round-arched first-floor windows; an iron balconette at each window
sill on a continuous stone band; aedicule surrounds on the end pavilions; a corner console; keystones; symmetric
front). DESIGN_GEN3.md section 6: bay-width estimation is NOT attempted again; the bay grid stays GEN-1's
`_bay_grid` (the order only assigns roles to the bays it is given).

## 1. Root invariants
- O1 One owner: `Facades._order_plan(fid, segs, B)` decides, once per building, whether it carries an order, which
  wall is the order front, which walls are pavilions and composition ends, the composition axis, and the element
  set (portal, columns, balconettes, surrounds, consoles) with the source of each (OBSERVED fact or INFERRED class
  prior). Every later step reads only that plan (`B["order"]` and per-wall `order_role`).
- O2 Opt-in and identity: without `--facade-order` no new code path is entered (every branch is behind
  `self.order` or a plan key only the order plan writes), so the output is byte-identical (Rotterdam demo35
  `diff -rq`). With the flag, a `domestic` building never gets an order plan (byte-identical layouts), and a
  non-domestic building without an order prior or fact (commercial without a fact) is unchanged too.
- O3 No new randomness: the order plan makes no random draw (rng sequence unchanged); all values come from the
  class, the wall plan (storey profile, bay grid), the released geometry and optional observed facts.
- O4 Every F1-F6 invariant holds: new visual parts are layout-record elements; protruding ones (columns,
  entablature and stylobate bands, balconettes, consoles) go through `Facades._admit` (headroom, occupancy, F4
  probe, lane guard); the portal is an opening (region-tested, F4 probes, ground check) whose proud ring and
  keystone are lane-guarded; collision is untouched (visual only); the package obstruction check covers all of it.
- O5 No floating relief: columns are all-or-nothing per wall: they are kept only when their stylobate band and
  entablature are admitted whole over the column span; a balconette is kept only on an admitted sill band piece
  that covers it; a console only under an admitted cornice piece at its wall end.
- O6 Observed beats prior: an optional fact `order` (schema below) replaces the prior per element; labelled
  OBSERVED and credited like every fact; the prior is labelled INFERRED with its class and inputs. No fact is added
  to any observation file by this task (the benchmark gets priors only).

## 2. Mechanism
### 2.1 Fact (optional, checked on load, fail closed)
`order`: `{portal?: false | {bays?: odd 1-9, kind?: round|segmental}, columns?: false | {depth_m?: 0.05-1.0
(clear gap wall face to column face), diameter_m?: 0.25-1.2}, balconettes?: bool, surrounds?: aedicule|none,
consoles?: bool}`. Applies to civic and commercial buildings only (on a domestic building it is not applied and not
credited).
### 2.2 Class priors (INFERRED; ESTIMATE)
- civic: portal, columns, balconettes, aedicule surrounds, consoles, mirrored composition. commercial: nothing by
  prior (GEN-1's per-wall mirrored doors stay); a fact can enable any element. domestic: never.
### 2.3 Composition (from released walls; no bay estimation)
- Order front O: the longest street-facing wall (else the plan front) with length >= 12 m and >= 3 bays (ties:
  nearer road, then index). Chain C: walls parallel to O within 10 deg, plane within 3 m of O's plane, joined to O
  along O's direction with gaps <= 1.5 m. Axis = O's centre. Pavilions: chain walls (not O) >= 1.6 m long whose
  plane stands >= 0.3 m in front of O's. Without pavilion walls and with >= 7 bays on O, O's first and last bays are
  the pavilion bays. Composition ends: the two outermost chain walls.
- Mirrored composition (civic, or a fact): each chain wall right of the axis is paired with the chain wall whose
  centre is nearest its mirror image (within half the shorter length, planes within 0.6 m); both take the smaller of
  their two GEN-1 bay counts, the left wall's GEN-1 centres, mirrored onto the right wall (widths cut to fit).
### 2.4 Elements (record types; builder draws only from the record)
- `portal` (an opening, cut from the wall like a window; spandrels refilled): one arch over N central bays of O on
  the ground storey. N0 = odd count nearest nb/2 (ties up), at most nb - 2 when nb >= 5; the arch springs at >= 2.6 m
  above the floor, its ring top stays 0.1 m under the storey-1 band; rise = min(span / 2, room); N drops by 2 while
  rise < 0.25 x span. Ring of radiating voussoirs (odd count, about one per 0.55 m of arc, depth alternating
  0.06 / 0.085 m proud, width 0.06 x span within 0.35-0.7 m, wall-brick cell), stone keystone, reveal 0.45 m, glazed
  infill with mullions about every 1.3 m, a transom at 2.6 m and at the spring. Refused (counted) when the region
  test, F4 probes, ground check or the lane guard on the ring fail; the ground bays then stay as GEN-1 drew them. With
  a portal, O gets no other door (the portal is the entrance).
- `column` (free-standing, round, 12-sided shaft, square plinth, torus, echinus, abacus): at the bay lines of O's
  order bays (pavilion bays excluded), outer lines moved in to fit F3; from the top of the storey-1 band to the
  entablature; diameter D = clip(H / 9, 0.35, 0.9) and <= 0.6 x the clear width between order windows; clear gap
  from the wall = fact depth_m else 0.3 D. Only when storey 1 exists, its height >= 4.0 m and column height <= 14 m.
- Entablature: three bands over the column span (architrave, frieze, cornice; total E = clip(0.12 H, 0.45, 1.0) m),
  the cornice member 0.12 m deeper than the column front; top at the building cornice's bottom (else TOP_MARGIN
  under the wall top). Stylobate: a band at the storey-1 line over the column span, as deep as the column front +
  0.05 m.
- Order windows (O's order bays, storey 1): tall: from 0.1 m above the band top to 0.25 m under the entablature,
  round-arched (an observed arch kind wins), archivolt and keystone. `balconette` at each (rail + balusters about
  every 0.12 m, top rail 1.0 m above the band, 0.28 m deep, black iron cell), standing on the sill band / stylobate.
- Sill band: on chain walls the storey-1 string course becomes a stone band 0.30 m high, 0.25 m deep.
- `surround` (window field, aedicule): two pilasters, a head band and a low triangular pediment, on the storey-1
  windows of pavilion walls / pavilion bays (stone cell).
- `console`: a two-step stone bracket under the building cornice at the outer end of each composition end wall.
### 2.5 Record and report
New element types `portal`, `column`, `balconette`, `console`; window field `surround`; arch field `key`. All
checked by `check_layout` (same schema for generated and supplied records; supplied protruding ones go through
`_admit`). Report per building `order {value, source}` and counts `portals, columns, balconettes, consoles,
surrounds` (only when present).

## 3. Failure cases
Short or non-street fronts (no order); facet jogs (chain rule; facets keep their own grids); a ground storey too low
for an arch (portal refused, GEN-1 bays stay); upper storey too low (no columns); a refused stylobate or entablature
piece (no columns on that wall: O5); lane or headroom refusals (counted, element dropped); supplied records with the
new types (same schema and `_admit`); stale or malformed facts (fail closed at load).

## 4. Pre-registered bars (fixed before any render; not lowered afterwards)
Benchmark building f-o3e-default-0000000043, level o3e_fellspoint_13 built with the TEX-1 flag set plus
`--facade-order`; measured from facade_layouts.json and build_report.json, and by eye (one reader) on the north-front
render against the BENCH-1 compare image and the owner-reference description.
- P1 portal arch: one `portal` element on the north front, spanning >= 2 of its wall's bays, centred on that wall
  within 0.05 m, ring >= 9 voussoirs, glazed infill; visible in the north render.
- P2 giant columns: >= 4 `column` elements on the north front, clear gap > 0, each >= 80 % of storey 1's height,
  under an entablature; visible as free-standing columns in the render.
- P3 round-arched main-floor windows: every storey-1 window of the order wall arched and taller than GEN-1's.
- P4 string courses: at least one course / sill band on every north-front wall >= 4 m long.
- P5 balconettes: one per storey-1 order window; visible in the render.
- (secondary) aedicule surrounds >= 2 on the pavilions; consoles 2; BENCH-1 M12 north symmetry (mirror error of
  storey-1 window centres about the axis) <= 0.3 m.
- T1 triangles: benchmark building visual triangles rise <= 6,000 (TEX-1 build: 31,850 LOCAL-MEASURED); no other
  building rises more than 6,000; no tile rises more than 2 %; level total rises <= 0.5 % (TEX-1: 2,197,337).
- T2 collision: collision triangles equal per tile to the TEX-1 build (read through dae.read_dae).
- I1 domestic identity: Fells 1,168 domestic layouts (and the 4 commercial ones, no prior) identical to the TEX-1
  build's records. I2 Rotterdam demo35 flag set without the flag: `diff -rq` empty, HEAD tree vs working tree.
- C1 `check --obstruction` exit 0, pass (route obstruction 0 hits); `check --zip` ok.
- F1 fail-first: the new tests fail on HEAD and pass on the new code; regression modules gen1, tex1, demo29, demo10,
  fells6, roof1 OK.
- N1 no floating relief (O5) measured on every Fells building that gets an order; anything that looks absurd on the
  other civic buildings (ornament on a back wall, a portal crossing a jog, columns hanging) is reported as worse.
Stop rule: one build-look-fix round decided by these bars; no calibration loops.

## 5. Results
(added after scoring; sections 1-4 unchanged since the hash. LOCAL-MEASURED unless labelled. Build
`<data>/out/gen4` o3e_fellspoint_13; scores `<data>/build/tmp/gen4/eval2.json`, round 1 in `.../round1/`.)

One build-look-fix round. Round 1 (first build) looked and scored; fix round changes, decided by the bars and the
look: (a) end columns: an end column now fits between the wall end (or the window beyond it) and the first order
window, all columns taking the smaller diameter when that keeps both ends (>= 0.8 D), else both ends go (round 1
dropped both ends on the benchmark: 4 columns framed only the 3 middle bays, the outer order windows stood outside
the colonnade); (b) triangle cost: balusters front face only, order-window frames 3 cm proud without inner sides
(T1 total was 0.63 %). No threshold of the composition, portal or class rules was changed.

| Bar | Round 1 | Final | Result |
|---|---|---|---|
| P1 portal | 1 portal, 9.73 m (2.56 bays of 3.80 m), centred 0.00 m, 25 voussoirs, glazed (6 mullions) | same | met |
| P2 columns | 4, gap 0.16 m, 0.84 x storey 1, entablature 3 bands | 6 (framing all 5 bays), gap 0.15 m, D 0.515 m, 0.84 x storey 1 | met |
| P3 arched main floor | 5 of 5 arched, 4.47 m tall (GEN-1 3.68 m) | same | met |
| P4 courses | every north wall >= 4 m | same; on the centre facet the band is the stylobate (continuous stone band at the storey-1 line, role `stylobate`, not `course`) | met (counted with the stylobate) |
| P5 balconettes | 5 of 5 | 5 of 5 | met |
| aedicules / consoles (secondary) | 2 / 2 | 2 / 2 | met |
| M12 symmetry <= 0.3 m (secondary) | 0.73 m | 0.73 m | NOT met: pavilions pair (0.07 m), the outer facets do not (planes 0.78 m apart > ORDER_PAIR_D_M 0.6); GEN-3 reported 7.10 m for its metric (all openings) |
| T1 benchmark <= +6,000 | +1,543 | +1,225 (31,850 -> 33,075) | met |
| T1 any building <= +6,000 | max +3,866 | max +3,052 | met |
| T1 tile <= +2 % | max 3.80 % | max 2.83 % (t_m1_1), 2.55 % (t_0_2) | NOT met |
| T1 level <= +0.5 % | +0.63 % | +0.49 % (2,197,337 -> 2,208,156) | met (after the fix round) |
| T2 collision | equal (dae.read_dae, 25 tiles, 438,320) | equal | met |
| I1 domestic identity | 1,168/1,168 + 4/4 commercial | same | met |
| I2 Rotterdam demo35 `diff -rq` | empty | empty (re-run on the final tree) | met |
| C1 obstruction / zip | pass, 0 hits of 6,488, 3 lines 0 gaps 0 steps; zip ok | same | met |
| F1 fail-first, regressions | HEAD: 4 setUpClass errors; gen4 16 OK; gen1, tex1, demo29, demo10, fells6, roof1, demo12, fells4 OK | same | met |
| N1 floating relief | 0 | 0 | met |

Seven civic buildings changed (Fells has no observed `order` fact; all INFERRED from the civic prior): the benchmark
(portal, 6 columns, 5 balconettes, 2 aedicules, 2 consoles), 0044 and 1232 (portal, 8 columns, giant order over two
storeys), 1246 (portal, 10 balconettes; columns refused), 0253 (balconettes, aedicule, consoles; no portal: ground
storey low), 0543 (portal, consoles), 0599 (consoles only).

Looked at (textured software renders, NOT the game; `<data>/build/tmp/gen4/final/pair_*.png`, before on top; one
reader). Better: the north front now reads as a composed civic front: one wide glazed portal arch with a brick ring
and keystone under the stone band, six free-standing columns with an entablature between tall round-arched windows,
an iron balconette at each, aedicules on both pavilions, symmetric about the arch, instead of a two-storey hall with
three small doors. Worse or still wrong: the portal is about 9.7 m wide (the hand read is 14-17 m; the 13.3 m
released wall, G6 unchanged, leaves a 7.2 m ground storey, so a wider arch would be too flat); the entablature runs
the full centre facet and reads heavy; in this flat-shaded renderer the columns read nearly as square piers (only the
oblique view shows them free-standing); no cartouches, no mezzanine row, no attic or pediment of the generator's own
(the ROOF-1 prior pediment stands); the outer facets are not mirrored (M12); in order buildings fewer windows are
drawn (portal bays), so later per-window glass draws shift: glass variants change on other walls of those 7 buildings
(the rng sequence of a building changes although no draw is added; deviation from O3 as written, domestic unaffected).
The other civic fronts: camera positions of five of the six extra views were blocked by neighbours (not evaluable);
1232 reads as a two-storey giant order over a shop ground floor, plausible for a 1900s block but INFERRED only.
Build wall time (compile step, `<data>/out/gen4.build_timing.json`): 247.2 s final, 263.4 s round 1 (TEX-1 390.8 s,
machine load differs).
