# DEMO-25 final: demo23 "bump at s 718-720" and "floating grey panels on poles" (investigator, opus)

Result: neither is a defect in the package. (1) The bump comes from the driver script: after the route end the car
rolled backwards at up to 12 m/s and spun. (2) The panels appear because the tester's cameras for bld_2479 and
bld_2615 stood inside other buildings (2476 and 2614). From inside, the single-sided walls are culled and only the
opening reveals, frames and awnings of those buildings stay visible. No code changed, no threshold changed, and no
patch is proposed.

Inputs (read only): the tester run report (Session 6 / 6b), `logs/drive_demo23.csv` (columns t, x, y, z, vx, vy, vz,
heading x, heading y; no header), `shots_demo23/bld_2479.jpg`, `bld_2615.jpg`;
`<data>/out/demo23/{package, route.json, build_report.json, facade_layouts.json, check_report.json}`, and
`<data>/derived/demo14b_shapes_2026-12-07/building_shapes.json` (sha256 matches build_report `building_shapes`).
Diagnostic scripts and renders: `<data>/out/demo25_diag/` (outside the repo, because it holds compiled geography).

## (1) Bump or drop at route s 718-720 (x -203, y 345)
- LOCAL-MEASURED (csv): the forward pass over s 705-745 (t 280.1-285.9) is smooth. The largest 0.1 s z change is
  +0.018 m, at s 718.5-719.2, where the floor rises 4.3 cm over about 1.4 m (asphalt, a gentle grade change). Lateral
  offset from the lane is 0.00-0.05 m.
- LOCAL-MEASURED (csv): the car stops at the lane end (t 287.1, s ~750). It stands still for about 1.2 s with its
  heading unchanged. It then moves BACKWARDS along the lane, accelerating from 0 to 12.0 m/s (t 288.3-293.0).
  Projected s falls from 750 to 720 while the heading still points forward. At t 292.9-293.6 it yaws about 70 deg in
  0.5 s, 4.4-4.7 m left of the lane, at x -203, y 345. That spin is where the reported 0.06-0.07 m z steps and
  vz +0.59 / -0.80 m/s occur. The tester's "s 718-720" and "speed rose to 9.4-12 m/s over s 719-738" come from
  mapping each sample to its nearest lane point, which hides the reversal.
- LOCAL-MEASURED (package collision): I took the delivered collision of all 64 TSStatics. Under a deliberately large
  6.4 m x 2.4 m car rectangle, centred on every csv sample of t 292.5-298.3 (30 444 points at 5 cm):
  - floor z 3.382-3.503 m on asphalt and cobblestone;
  - no step over 2 cm between 5 cm neighbours, so nothing over the 3 cm gate;
  - one point without floor. It lies at the rectangle's corner and only meets a building roof at z 7.58. The car
    did not reach it: its reference point was at least 3.4 m away.
  - The asphalt/cobblestone edge it drove across is flush.
- DEDUCED: the z steps are body motion (roll and pitch of the reference node) during a reverse spin at about 10 m/s,
  not the floor. HYPOTHESIS, not verified in game: the BeamNG arcade gearbox engages reverse when the brake is held
  at standstill. The driver's "brake above 8.5 m/s" rule then acted as reverse throttle, which would explain why the
  car accelerated.
- Why the offline check saw nothing: there is nothing to see. It samples the lane at -0.8/0/+0.8 m; the spin
  happened 4.4-4.7 m off the lane. I checked that area too, and it is smooth (above). No check change is needed.
- Suggestion for the tester's driver (their tool, not repo code): at the last lane point use the parking brake and
  neutral, or stop logging. Report s with the travel direction (the sign of velocity . lane tangent).

## (2) "Floating grey panels on poles" near 2479 and 2615
- LOCAL-MEASURED (facade_layouts + package visual mesh): every window/shop/door/balcony-door opening was tested.
  Probes 0.2 m left and right of the opening and 0.35 m above it look for a visual wall triangle that faces OUTWARD
  in the layout wall's plane.
  - Within 55 m of 2615: 1267 openings, 0 without an outward wall.
  - Within 55 m of 2479: 609 openings, 2 without one (building 2378, at the box edge, not in view).
  - No wall triangle in these planes is wound inward.
- LOCAL-MEASURED: no generated facade detail triangle (frames, sills, awnings, reveals) in either 60 m box lies
  farther than 1.6 m from a generated wall, except 10 small pieces far from both views. So nothing floats in world
  space.
- LOCAL-MEASURED (offline z-buffer render with back-face culling, scripts `render.py`, renders `r2479_*`, `r2615_*`):
  - Camera ~5 m inside building 2476 (brick_red, shop ground floor; its shop wall faces 2479 from 36 m), looking at
    2479. Result: brick reveal "posts" with lintel slabs and kick bars over an empty light floor, the same layout as
    bld_2479.jpg. The same pose without culling shows a solid shop front (`r2479_in5_noc.png`).
  - Camera ~8 m inside building 2614, next to the 2615 party wall, looking out through 2614's shop front. Result:
    a brick wall on the left (2615's blind wall, which faces into 2614), an empty light floor, and awning panels on
    thin frame posts over the street (`r2615_c.png`). Same composition as bld_2615.jpg. The exact tester pose is
    unknown, so the panel count differs.
- DEDUCED: the "panels" are opening reveals, frames and awnings of the building the camera stood in. The light-blue
  ground in both shots is the void inside a building footprint: no ground there, and the bottom cap faces down.
  Every generated wall is single-sided (normal for game geometry), so it disappears from inside. The tester placed
  the cameras from feature centroids plus an offset, without a footprint test. Not our error, so no fix.
- Residual: building views made by placing cameras by hand can land inside buildings. If repeatable building views
  are wanted, the adapter could write per-building CameraBookmarks with poses tested outside every released
  footprint. That would be a new opt-in feature, not a repair; I did not build it.

## Not done / caveats
- Not checked in game. The camera poses are reconstructed, not read from the run, because the tester did not log them.
- The 0.094 m step at s 83.3 (corner) was out of scope and not examined.
- No repo file changed except this handoff. No package or released product touched; no gate threshold changed.
