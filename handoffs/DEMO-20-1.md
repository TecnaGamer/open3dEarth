# DEMO-20 checkpoint 1: design note (facade generator expresses more of what street photos show)

Role designer+implementer (opus). Inputs read: facade.py, facade_tex.py, adapter DESIGN.md 15 / 15.1,
test_demo10/12/19, handoffs/DEMO-19-final.md, the demo19 layout record and build report, 3 photos.

## Root invariants (what is wrong, not the symptoms)
1. **One plan per building.** The plan has one wall material and one window rule for every storey. This blocks
   podiums, glazed top floors and white top floors (02679, 02469, 02551, 02363).
2. **Openings are made per bay.** A window is always one bay wide at most (`ribbon` = bay - 0.36 m), so a ribbon
   still reads as a grid.
3. **The awning is placed at a fixed height.** The ground storey top -1.30 m to -0.80 m, under the fascia. LOCAL-MEASURED
   from `out/demo19/facade_layouts.json` and build_report:
   - 02614 has ground_m 3.68 (z0 3.123), so its shop openings are [3.573, 5.954], 2.38 m tall.
   - `_layout_shop_trims` skips any shop opening below 2.5 m (`h1 - h0 < 2.5`) before anything else.
   - Even past that skip, the clearance rule (valance bottom = storey top - 1.5 >= ground + 2.3) needs a ground storey of
     at least about 3.8 m.
   - The drop is silent: neither skip is counted in `facades.skipped`.
   - The observed `floors` = 7 is fitted to the 19.64 m eave with the drawn ground storey. The awning fact cannot change
     where the awning sits.
4. **Balconies apply to all bays.** A balcony fact applies to every storey from the first floor up and to every (or every
   other) bay. There is no way to say "only floor 1, only the corner" (02585, seen in mapillary 189789869654505),
   or "not on the podium" (02679).

## One mechanism (unchanged): observed facts -> plan values -> layout record -> builder
New facts and fields are additive and opt-in. A file without them goes down exactly the DEMO-19 code path, with no
new rng draws, so demo17 and demo19 builds must stay byte-identical (to be measured with an A/B build).
- **A. `windows: "band"`** (new value; `ribbon` keeps its DEMO-19 meaning).
  - Upper-floor glazing is laid out per storey as continuous runs.
  - Each bay cell is checked as before: F3 region, F4 mass probes, and the clipped side margins at the run ends.
  - Neighbouring accepted cells merge into one opening.
  - The record window gets an optional `frame.mullions: [u ...]`. The builder then draws one glass panel per mullion
    interval and a bar at each mullion; without the field, the builder code is untouched.
  - With balconies on, a band floor gets continuous slab runs, built from the same per-cell balcony checks: F3, F4,
    2.5 m clearance and the lane guard.
- **B. `zones` fact** `{lower?: Z, upper?: Z}`.
  - `Z = {floors: int >= 1, wall?: {material, rgb?}, windows?: punched|ribbon|band|none, win_frac?, frame?:
    light|dark, balconies?: <balconies value>}`.
  - `lower` covers storeys k < floors. `upper` covers storeys whose bottom is at or above
    z0 + g + (n_up - floors) * s, so tower storeys above the eave are included; lower wins if they overlap.
  - Plan: per storey, the building plan is overridden by its zone. The rng is used only where the old code used it.
  - Record: optional top-level `wall_zones: [{v: [lo, hi], material}]`. The builder splits wall pieces at the zone
    edges and takes the material per band, and takes reveal material from the element's centre.
  - `check_layout` fails closed on an unknown material or an empty interval.
  - One owner: `_zone_plan` (plan) and `_zone_mat` (builder).
- **C. `awning` dict form** `{kind?: stripe_green|stripe_red|black|burgundy|white, run?: bool}`.
  - It means "observed awning": mounted under the ground storey top (top - 0.15 m, sloping 0.5 m over 1.2 m, 0.2 m
    valance).
  - Its lowest point must be at least 2.5 m above the ground outside. That is the documented F5 value, stricter than
    the bool path's 2.3 m.
  - Lane guard and F4 are as before. `run` gives one awning over each contiguous shop run instead of one per window.
  - `white` uses the existing atlas cell `solid_stone_light`, so the atlas bytes are unchanged.
  - Drops are counted (`skipped.awning_low`, `lane_guard`). The bool form is unchanged, so demo19 stays byte-identical.
- **D. `balconies` gains `floors: [k ...]`** (storeys allowed) **and `bays: all|ends`** (ends = first and last
  bay of each wall). Old keys are unchanged.
- **E. Palette:** observed-only `concrete_black` (44, 44, 46), for black stone or panel podiums. It is never in a family
  table.

## Failure cases considered
- Zone floors larger than the storey count: clamp; the lower zone wins and the upper zone starts after it.
- A zone covering everything: the whole wall gets the zone material.
- A band interrupted by a party wall or a roof step: the run splits.
- A long glass quad stretched: one panel per mullion interval.
- A balcony run reaching the lane: the cell is dropped, and the run splits there.
- A supplied record with an unknown zone material, or a mullion outside the opening: refused.
- Rounding: the zone lo/hi are padded by 1 m beyond the wall extent.
- Material count: each zone material is a shared `o3e_v_gen_wall_*`, so the count stays at most 2 + |WALL_TYPES|.
- rng drift: new paths draw nothing new, and old paths keep the same call order (tested: other buildings unchanged).

## Acceptance (measurable)
1. Byte identity: an A/B `diff -rq` is empty for the demo17 flags with the demo12 file, and for the demo19 flags with the
   demo19 file.
2. test_demo20 fails on HEAD, which refuses the new facts (fail-first). test_demo10/12/19/20 pass.
3. Invariants with the new facts: `edge_violations` is empty, wall + openings area equals the released area, rejected = 0,
   and the lane guard holds.
4. Band: on the fixture street wall, each upper storey has at most as many windows as runs, covering at least 70% of the
   wall length.
5. Zones: wall triangles below the boundary carry the zone material and those above carry the main one; the area is
   conserved.
6. Awning: on a fixture forced to a low ground storey, the bool form gives 0 awnings (reproduces the root cause) and the
   dict form gives more than 0, all with the lowest point at least 2.5 m above the ground.
7. Balconies `floors` / `bays` restrict as stated.
8. Demo20 build: the package check passes and facade lane clearance has 0 hits.
