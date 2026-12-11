# GROUND-9 pre-registered bars (written before any level-24 build; amendments are appended, labelled AMENDMENT)

Scope: (i) kerb-corner rounding and (ii) a redesigned lowered-kerb ramp, both opt-in region parameters (default output byte-identical).
Population: Fells place3 region, level 23 geometry as the baseline. The owner's private zone (40 m around the priority building, same
filter as `list8.py`) is excluded from every count below and from every image. Labels per AGENTS.md. Evidence base for the numbers:
lidar corner measurement (`corner_measure`, LOCAL-MEASURED, small sample, see DESIGN.md), accessibility limits recalled from the
US ADA 2010 standard section 406 (PUBLISHED, recalled not re-fetched: running slope <= 1:12, ramp side-flare slope <= 1:10, cross slope
<= 1:48, ramp width >= 0.915 m).

## Corners (CB = corner bar)
- CB1 fidelity: for every compiled corner the radius of a circle fitted to the compiled carriageway outline over the arc equals the
  intended radius (measured where a measurement is pinned, else the default) within 0.15 m, for >= 95 % of corners not clamped.
- CB2 distribution: the compiled radius distribution has median in [2.5, 4.0] m and its 10th-90th percentile range lies inside
  [1.2, 6.5] m (the lidar-measured 5th-95th range, GROUND-9 measurement).
- CB3 sharpness: block corners (interior angle 40-140 deg) with compiled radius < 0.5 m: level 23 = all (measured), level 24 <= 10 %
  of corners (the rest are clamped corners, each counted with its clamp reason).
- CB4 clamps: 0 fillets intersect a building footprint (clearance 0.5 m); 0 fillet pieces overlap a ramp zone of another feature
  without the ramp planner seeing the final outline (ramp sites are planned on the rounded outline); every crossing way end that was
  within 3 m of the sharp outline is still within 3 m of the rounded outline (100 %); no sliver (fillet piece area < 0.05 m2) is emitted.
- CB5 area: added carriageway area per corner equals (1 - pi/4)*r^2 (90 deg) within 5 %; total added area reported.
- CB6 (report only, not a bar): radius read by eye on the 3-inch aerial at 4 corners vs the compiled value.

## Ramps (RB = ramp bar). Measured on the compiled ramp surface of the release (triangles of kerb_ramp features + their wall faces)
- RB1 running slope: the maximum slope along the descent direction over the central ramp plane <= 1:12 + 0.002 (0.0853) for 100 % of ramps.
- RB2 flare slope: the maximum slope of any flare triangle <= 0.10 + 0.005 for 100 % of ramps.
- RB3 flush: every vertex of a ramp on the carriageway edge inside the central width is exactly at the carriageway height
  (0 mm, lattice-exact); 0 violations. No vertical face inside the central width (0 wall area there).
- RB4 no steps or gaps: `check --obstruction` passes (0 gaps, 0 steps, route dz bound as level 23: <= 0.0213 m) and `check --zip` passes;
  the exact ownership gate passes (it is part of the build). Collision and visual meshes of the ramp are the same triangles (physical class).
- RB5 geometry: central width = `ramp_width_mm` (+-5 %), flare length = `ramp_flare_mm` per side for every ramp whose zone is not clipped by
  a building, another ramp or the box edge; clipped share reported.
- RB6 monotone: for every ramp, height above the carriageway is non-decreasing with distance from the kerb along the central axis (100 %),
  and every ramp vertex height <= the raised-walk height at that vertex (no bump above the walk).
- RB7 coverage: all 184 level-23 ramp sites remain (0 sites dropped for cluster cap or overlap more than level 23's 0).
- RB8 budget: total triangles (visual + collision, 25 tiles) change vs level 23 <= +2.0 %; worst tile <= +5.59 % vs level 21 (the accepted level-19 allowance).
- RB9 (report only): ramp surface distinguishable from the walk by material (tactile paving) -- only if an existing library material is used.

## Global
- G1 default identity: with the new parameters absent, Fells release and Rotterdam demo35 outputs are `diff -rq` identical to the stored baselines.
- G2 determinism: a second level-24 build is `diff -rq` identical.
- G3 `python3 tools/check_public_text.py` clean on added files; no addresses; private zone absent from images.
- G4 no bar is relaxed after seeing results; a miss is reported as a miss. A second substantive repair round stops the work.

## AMENDMENT 1 (before any level-24 build; definition only, no threshold relaxed)
RB5 "flare length = ramp_flare_mm per side" is replaced by: flare length = hs / ramp_flare_slope (hs = nominal kerb height of the site; 1.2-1.5 m for 0.12-0.15 m), run = hs / ramp_run_slope. The design makes both kerb-height dependent so slopes stay within the limits for any kerb height. Check: each ramp's flare length equals hs/0.100 and central width 1.5 m within 5 %.

## AMENDMENT 2 (owner decision, before scoring; no threshold changed)
Default corner radius check per owner rule: mean of the 26 measured radii = 3.35 m (median 3.06 m), within 0.5 m of 3.0 m, so the 3.0 m default is kept. CB3 miss (short-leg corners left sharp) is accepted by the owner and stays on record. Ramp width 1.5 m accepted; the 1:10 flare slope stays labelled UNVERIFIED. No new ramp material.
