# COLOR-2 pre-registration (S1 brick tint bounds), written after P8/P1/P2 and before any code

Labels as in AGENTS.md. `<data>` = the data root. Design: research/places/color1/DESIGN.md section 4 (sha256 c2cefed1...cbb58).

## Measured first (LOCAL-MEASURED, reading the written PNGs of `<data>/out/combo1` = level 19, script `<data>/build/tmp/color2/p8.py`, table `p8_before.json`)
- P1/P2: levels 12 (out/tex1) and 13 (out/gen4), and 19 (combo1), all carry `waterfront.surface_colours` (asphalt, brick, kerb, sett,
  sidewalk) in build_report.json. The file in use holds the RECALIBRATED values (sett lin 0.2408, brick 0.3361/0.1732/0.1277), not the
  first FELLS-5 values (sett 0.0756). So the ground colours of 12/13 were measured values already; the pale-salmon ground brick is
  that measured lin 0.336/0.173/0.128 (about sRGB 155/115/99). The ground is NOT part of S1 and is not changed here.
- P8 facade brick (1185 walls: 24 observed, 1161 prior). Unpainted brick prior targets (800 walls): L* percentiles p0/10/50/90/100 =
  21.0 / 31.9 / 37.9 / 52.0 / 73.1; C* = 3.8 / 25.0 / 33.7 / 39.5 / 41.0 (maxima by class: red 39.5, orange 41.0, redbrown 32.0,
  salmon 33.8, tan 28, yellow 32). Outside [28, 62] in L*: brick_dark (3 walls, L* 21 and 24) and tan/yellow (about 15 walls, 60.9-73.1).
  Above C* 38: red (about 190 walls, 39.5) and orange (about 47 walls, 41).
  Clipped pixel share in colour maps: median 0, worst yellow_p0 15.5 %, tan_p0 5.1 %, salmon_p0 3.5 %, yellow_00 8.9 %.
  Per-pixel C* p95 (map variation, not target): 40-55 for unpainted brick.
  Painted prior: red C* 48.6 (L* 30.7-36.6), yellow C* 47.4, vermilion (observed only) 59.0.
- So the target-level numbers do not show many too-dark or too-saturated targets: the darkest prior target is 21 (3 walls), most are
  30-52. The GAME-12 dark close shot is then not explained by the target (HYPOTHESIS: engine exposure or AO); per-pixel chroma is higher
  than the targets (map variation). Stated before choosing the values.

## Chosen values (ESTIMATE; the design defaults are kept because P8 does not contradict them)
- Unpainted brick envelope E: L* in [28, 62], C* <= 38. Painted brick envelope: L* >= 30, C* <= 45 (L* upper unbounded).
  Clamp in CIELAB on the final target after the tint step: L* clipped, then (a*, b*) scaled to C*max preserving hue.
  Applied to PRIOR walls only (tint from the building id). OBSERVED walls (their snapped target) are never clamped.
- Under the flag also: weights variant of `_ROW_WALLS` (all doubled, brick_salmon 6 -> 3, brick_orange 2 -> 1: salmon share 12.5 % -> 6.8 %,
  orange 4.2 % -> 2.3 %) and the prior value step widened to 5 steps (-2..+2) x 2.0 L* (was 3 steps x sL 2.98 L*).
- Expected effect (DEDUCED): few targets move (dark 3 walls, tan/yellow about 15, red/orange chroma by 1.5-3); the larger effect is the
  weights (fewer salmon/orange facades).

## Bars (ESTIMATE, from the design, as run by `<data>/build/tmp/color2/p8.py` on the flag-ON level)
- G0: default output identical to HEAD: `diff -rq` empty for Fells (inputs of level 19 without the flag, vs the level 19 build) and
  Rotterdam demo35.
- B1: 100 % of prior-derived unpainted brick targets satisfy E; every painted prior satisfies its envelope; observed materials identical
  by file hash to the flag-OFF build.
- B2: the 95th percentile of C* over unpainted brick prior targets <= 38; clipped pixels (any channel 255 or 0) in each unpainted brick
  colour map <= 0.5 %. (Expected to FAIL for tan/yellow/salmon_p0: the clamp is on targets, not on the map highlights; reported as is.)
- B3: mean L* of every unpainted brick colour map >= 28 (the envelope floor). Clarification made now, before any result: the design
  text says Lmin + 2, but the gain mode makes the map mean equal the target, so a target clamp at Lmin gives exactly Lmin; the +2 margin
  cannot be met by a clamp at Lmin. A bar at 30 would need a different floor; not the design intent.
- Tests (compiler/tests/test_color2.py, fail on HEAD): clamp function; priors outside clamped and inside byte-identical; observed
  unchanged; default (no flag) names/targets identical to HEAD values; invalid fixture (envelope with Lmin > Lmax, negative Cmax) refused;
  determinism across PYTHONHASHSEED; weights variant only under the flag.
