# GROUND-10 scores against the GROUND-9 bars (BARS.md, hash in BARS.sha256; no bar relaxed, no amendment added by GROUND-10)

Scored build: level 24, ramp-only (`compiler/real/regions/fellspoint_place3_ground10r.json`; corners OFF), output `out/ground10/`.
Private zone (40 m, list8.py filter) excluded from every statistic and image (10 of 171 ramps). Labels per AGENTS.md. Raw numbers:
`build/tmp/ground10/score10.json` (script `score10.py`, in-process compile hooks), tile budget `tiles10.py`.

## Corners (CB1-CB6): NOT SCORED
Corners-on compile (`fellspoint_place3_ground10.json`) fails the exact gate with 1 DOUBLE_OWNERSHIP, footway (way/1387509596) vs kerb wall (way/192573104#kerb),
steep/steep, near local (229, 210) m: a steep footway triangle with a 0.09 m rise over ~2 m in the rounded-corner neighbourhood against a wall triangle
(LOCAL-MEASURED, harness `dbg_own.py`). Per the stop rule no further patch was made; options in GROUND-10-final.md. CB3 miss stays accepted (AMENDMENT 2).

## Ramps (ramp-only build)
- RB1 running slope <= 0.0853 for 100 % of ramps: **MISS (measured)**. By construction the central plane is 0.083 (DEDUCED, parameter), but the compiled mesh,
  measured as slope of (z - ground) per triangle: central group 17 % of area (10.7 of 61.9 m2, 969 of 7836 triangles) above 0.0853, p95 0.130, p99 0.69;
  143 of 161 ramps have a triangle over the limit. Cause not isolated: 7.2 of the 10.7 m2 lie in merged multi-site clusters, 2.0 m2 at the walk cap
  (z = o); small slivers (< 5 mm2) only 0.8 m2. Hypothesis: the min(o, plane) cap and max-over-frames creases in merged clusters, plus the ground reference
  not being the carriageway plane. Not verified.
- RB2 flare slope <= 0.105 for 100 %: **MISS (measured)**: flare group 2.4 of 25.4 m2 over limit, 301 of 3929 triangles, 68 of 161 ramps; sliver triangles reach slope 52
  (areas 7-65 mm2, the lip edge). Designed slope (hs-52 mm)/f is about 0.06 to 0.10 (DEDUCED).
- RB3 flush: **PASS by construction and by gate**: flat/flat I-SEAM holds in every claim (exact gate OK, 0 conflicts); kerb_line_flush_ramp 478.8 m run length with no wall;
  fail-closed checks in walls() raise if any flush vertex is not exactly at ground or any flare vertex < 51 mm. Honest limitation: a 52 mm lip at the start of each flare
  (not in a real flare), tapering to 0 along the crease; RB finding.
- RB4 steps/gaps: **PASS**: `check --obstruction` pass (0 gaps, 0 steps, max |dz| 0.0213 m), `check --zip` problems [], exact ownership gate OK (inside the build), determinism identical.
- RB5 geometry: **PASS**: central width 1.5 m (all ramps), flare length = hs/0.100 (max abs diff 0.0 m); clipped share not separately reported.
- RB6 no bump above walk: **PASS**: max (ramp vertex - walk offset) = 0.0 mm, 0 ramps with a bump. Axis monotonicity not separately scored (the plane is monotone by construction; creases in clusters not checked).
- RB7 coverage: **MISS**: 171 ramp clusters (level 23: 184) from the same 255 crossing sites; 2 sites dropped for cluster cap (cap 40 m2 here; level 23: 0 drops), 156 merged sites (142). 0 overlap drops.
- RB8 budget: **PASS**. Total triangles (visual + collision, 25 tiles) vs level 23: +21,667 of 2,678,111 = +0.81 % (<= 2.0 %). Worst tile vs level 21: +3.22 % (<= 5.59 %).
  Visual 2,235,663 -> 2,244,429 (+0.39 %), collision 442,448 -> 455,349 (+2.92 %), zip +0.02 % vs level 23, -0.85 % vs level 21. Worst tile vs level 23: +4.52 % (t_m1_2).
- RB9: not done (no tactile material).

## Global
- G1 default identity: **PASS with expected differences**: Rotterdam demo35 `diff -rq` empty; Fells combo build `diff -rq` empty; Fells release differs only in `manifest.json`
  (release id 718156cf... vs 342b8ba8...: the terms registry/attribution changed by GROUND-9 work, expected).
- G2 determinism: **PASS**: second level-24 build `diff -rq` empty.
- G3 `check_public_text.py`: see handoffs/GROUND-10-final.md.
- G4: no bar relaxed. RB1, RB2, RB7 reported as misses.
