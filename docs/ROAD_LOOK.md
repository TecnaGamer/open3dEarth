# ROAD-1: road and ground look at driver height (design note)

Opt-in flag `run.py build ... --road-look [STYLE]`. Owner: `compiler/adapters/beamng/road.py`. It is section 21 of
`compiler/adapters/beamng/DESIGN.md`. Labels follow AGENTS.md.

## 1. What hurts realism most (DEMO-33 shots, release da5521ef)
The shots are `shots_demo33`, cameras 1-10 at 1.2 m eye height.

1. **No kerb anywhere.** Asphalt meets paving in one texture seam, with no kerb stone, no gutter and no edge line.
   - LOCAL-MEASURED: within 30 m of the route, 2545 m of road edge meets footway paving. The height change across it
     is median 2 mm (p10 -1, p90 5 mm).
   - Kerb-face area of all road and footway features together: 0.4 m2.
   - So the release is flat at every kerb, and nothing at the edge tells the eye "street".
2. **Paving runs on world axes.** `mesh.corner_uvs` is planar in world X/Y, so block rows run diagonally to any kerb
   that is not north-south or east-west. Visible in cam01 and cam07.
3. **Large plain asphalt.** No gutter grime, no edge dirt (cam02 and cam08). Wheel-track wear would help too, but needs
   soft blending. That would need a second UV set or a detail map, and both are unverified in game (DESIGN.md 18.3),
   so it is not done.
4. **Markings.**
   - Only 40 m of edge line lies within 15 m of the route. That is the release's own decision (boundary states
     "unknown-convention" or "none" for NL erftoegangsweg), so it is not changed here.
   - The adapter drops all 39 released arrow symbols: `Release.marking_runs` keeps lines only. That is an adapter gap.
   - Lane-arrow symbols are rendered under the flag.
5. Asphalt albedo is plausible and is left alone: linear luminance 0.172, against 0.331 for the paving.

## 2. One mechanism per concern
| Concern | Rule (one owner: road.py) |
|---|---|
| Where kerbs are | Boundary edges of the released carriageway surface: up-facing triangles of class `road`, inside `CORRIDOR_M` of the route. An edge used once is a boundary edge. It is dropped if carriageway is found 5 cm outward, which is a seam between road features. |
| What is beside the edge | A probe 0.10 m outward, then 0.30 m, finds the nearest released surface in height. Its class and material go through `NEIGHBOUR_RULES` (first match wins) to `kerb` or `none`. No surface (slice edge), road, water and buildings give `none`. Counted per label. |
| Kerb step | dz = neighbour minus edge height. Below `FACE_MIN_DZ_M`: flush, top band only. From there up to `FACE_MAX_DZ_M`: also a vertical kerb face, visual only, which fills the released step (the face follows the collision). Above that it is a wall or quay, so no kerb (counted). |
| Kerb band | Lies on the neighbour side of the edge, `top_w` wide, lifted `LIFT_KERB_M` above the delivered collision floor (sampled per vertex). |
| Gutter band | Lies on the carriageway side, `w` wide, lifted `LIFT_GUTTER_M`. Only on stochastic sets (asphalt family, concrete). On a patterned carriageway (setts, Belgian block) the joint pattern would break at the band edge, so there is no band there. |
| Style | One table, `STYLES`: kerb kind, top width, stone lengths, albedo, gutter kind and width. `COUNTRY_STYLE` picks it from the release's lane-table `country` (majority). `--road-look STYLE` overrides it. An unknown name refuses the build. |
| Paving direction | For a paving set (paving_block, paving_brick_red, open_paving), UVs are rotated per feature. The angle is the length-weighted direction of the kerb edges that the feature touches (doubled-angle mean). Otherwise it is the feature's own principal axis when it is elongated (eigenvalue ratio at least 3). Otherwise world axes, as before. |
| Arrows | `Release.marking_symbols` gives closed outlines. These are ear-clipped and draped like the line markings (run z + `MARKING_LIFT_M`). A non-simple or non-finite outline refuses the build. |

## 3. Invariants
- **R1 Collision is untouched.** Everything here is visual (kerb faces too). The route floor report does not change.
  The flag turns the lane check on, which covers all added triangles, so `run.py check --obstruction` must pass.
- **R2 Default output is byte-identical.** Without the flag, road.py is never called (the test makes it raise).
- **R3 Determinism.** Edges are sorted. Stone tints and grime come from seeds of the style and set names. PNGs are
  written with fixed settings.
- **R4 Licence-clean.** Textures are derived only from the CC0 sets under `raw/materials` (kerb_stone = Concrete046,
  asphalt, concrete) and their manifest sha256 is checked. If a set is missing, a procedural fallback is used and
  recorded. Nothing is downloaded.
- **R5 Generic.** Nothing names a city. Country comes from released data, the style from one table, and the neighbour
  kinds from release classes. Fells Point (US) would use `concrete_curb_gutter` by country, or `granite_curb` by flag.

## 4. Failure cases
- Non-conforming road features (T-junctions, overlapping primitives) are dropped by the 5 cm seam probe.
- A branching or non-manifold boundary: the walk stops at a branch, and the next chain starts there.
- A chain shorter than `MIN_CHAIN_M` is dropped (counted).
- A vertex with no collision floor below it splits the strip.
- At a sharp corner the mitre is clamped to 2x.
- A self-overlapping offset at a concave corner is the same material at the same lift. That is acceptable: the
  bands are narrow (0.15-0.5 m) and corner radii are metres.
- A missing texture set gives a procedural fallback (reported). An unknown style or a bad symbol refuses the build.
- Z-fighting: the lifts are 0.8 cm (gutter) and 1.2 cm (kerb). Markings and paint (2 cm), covers (1.5 cm) and rails
  (2.5 cm) stay above them.
- At the inner edge of the gutter band, the band's grain is not the road's grain. The grime profile reaches 1.0
  there, but the road's macro brightness field (daylight, plus or minus 10 %) is not in the band. A faint line can
  show where that field is far from 0. This is a residual; a second UV set would remove it.

## 5. Labels
- Kerb top widths, stone lengths, gutter widths, albedos and the face thresholds are ESTIMATES (typical NL
  trottoirband 13/15 and 1 m stones; typical US curb and 0.45-0.6 m gutter pan).
- Grime, stone tint and granite speckle are INVENTED.
- Where a kerb is: DEDUCED from released surfaces.
- That Rotterdam streets have a raised kerb that the release flattened is OBSERVED in street photos generally, but not
  measured here. Real kerb steps need the compiler to model kerb heights in collision (follow-up, not the adapter).

## 6. Acceptance
- Tests: `compiler/tests/test_road1.py`, synthetic. They check:
  - kerb and gutter on the correct sides, lifted on the floor;
  - a kerb face only where the release has a step;
  - no kerb at a seam between road features, nor at the slice edge;
  - an unknown style refuses;
  - the paving angle follows a 30 degree kerb;
  - an arrow is triangulated with the same area, and a bad outline refuses;
  - the build without the flag is byte-identical with road.py made to raise;
  - the build with the flag passes the package check including obstruction;
  - output is deterministic.
- Real build: `out/road1`, the demo33 flag set plus `--road-look`. The package check passes, including obstruction.
  Generated textures were rendered to PNG and inspected.

## 7. Results (LOCAL-MEASURED, `out/road1`, 2026-12-08)
- Style `concrete_kerb`, chosen from the release lane tables (country NL).
- Edges and strips:
  - 9429 m of kerb band and 9429 m of gutter band in 67 chains (19 chains under 1 m dropped).
  - 8.9 m of kerb face: the release is flush almost everywhere.
  - Edge lengths per neighbour are in `build_report.json` `road_look.edges_m`: footway paving 6373 m, grass 1388 m,
    verge soil 965 m, red cycle track 435 m, no surface 463 m, seams between road features 40 m.
- Paving: 279 features turned (192 by their kerb, 87 by their long axis).
- Arrows: all 39 released arrow symbols are drawn; none was refused.
- Package check:
  - References OK. Route floor lines are identical to demo33: 0 gaps, 0 steps, max dz 4.5 / 7.5 / 11.1 mm.
  - Obstruction passes with 0 hits.
- Geometry inspected in top-down renders of the package DAEs around cam01 and cam07: kerb outside, gutter inside,
  following curves and corners.
- Textures inspected as PNG next to the packaged asphalt and paving maps:
  - the kerb shows 1 m stones with joints and a darker arris;
  - gutter brightness falls from 113 (inner edge) to 99 (at the kerb); the packaged asphalt mean is 115.
- Not yet seen in game. See the README "Road look" section for what to check.
