# GROUND-11 scores against the GROUND-9 bars (BARS.md, hash in BARS.sha256; no threshold moved)

Builds: level 25 = ramp-only (`compiler/real/regions/fellspoint_place3_ground11r.json`, corners OFF) in `out/ground11/`; level 26 = corners-on
(`fellspoint_place3_ground11.json`) in `out/ground11c/`. Private zone (40 m, list8.py filter) excluded from every statistic and image. Labels per AGENTS.md.
Raw numbers: `build/tmp/ground11/score11{r,c,cap}.json`, `score11r2.json`, `probe11.py`; budget `tiles11.py`.

## AMENDMENT 4 (identity label, written before scoring; no threshold changed)
Owner decision: ramps use the walk's materials. Level 25 differs from level 24 ONLY in the material attribute of the 171 ramp returned-wall features
(`kerb_stone` -> `paved`, drawn with the walk material in the build). LOCAL-MEASURED: 2923 features in both releases, 0 geometry differences, 171 attribute
differences, all `kerb` ramp returns; visual triangle counts identical per tile (`tiles11.py`: +0 vs level 24). The 52 mm lip is kept.

## Corner fix (root cause and result)
Cause (LOCAL-MEASURED): a rounded fillet leg lies on another way's kerb line (kerb heights 0.114 vs 0.064 m); `KerbField.offset` took the nearest segment, decided by
lattice noise, so wall top and walk vertex of the same point differed by 50 mm (one steep footway sliver vs kerb wall). Fix (one rule, corners only): within 3 mm of several
kerb segments the height is their maximum (`TIE_M`). Result: corners-on compile passes the unchanged exact ownership gate, build, `check --obstruction` (pass), `check --zip` (no
problems), two builds `diff -rq` identical. Fail-first test: `test_ground9.KerbTieRule` fails with the rule disabled, passes with it.
Cost: 2 more trees vanished from the corners release (removed from the tree evidence, own derived dir), 40 corners stay sharp (see CB3).

## Corners (level 26)
- CB1 fidelity: **NOT CONFIRMED (weak measure)**: 84.8 % of 210 fitted circle radii are within 0.15 m of one of the intended radii (set membership, not per corner; bar 95 %).
  Per-corner pairing was not available without changing the release report.
- CB2 distribution: **PASS**: 230 rounded; median 3.0 m (bar 2.5-4.0); p10 1.69, p90 3.0 (inside 1.2-6.5); min 1.27, max 6.5.
- CB3 sharpness: **MISS (accepted by the owner)**: 40 of 270 corners stay sharp (14.8 %, bar <= 10 %): 40 no fit; of the rounded ones 31 clamped by legs, 10 by buildings.
  The extra sharp corners of the fail-closed rule: none (the field fix kept all corners).
- CB4 clamps: **PARTIAL / MISS as written**: no fillet overlaps a building (road-building overlap area 0.054 m2 in both builds, identical); but 8 of 230 added fillet pieces are closer than
  0.45 m to a release building footprint, 5 touch it (min distance 0.0 m), against the 0.5 m clearance rule. Hypothesis (not verified): `round_corners` checks the raw OSM footprints,
  the release uses cleaned footprints. Ramps are planned on the rounded outline by construction (rounding precedes `plan_ramps`). Crossing-end 3 m rule and slivers: smallest piece 0.053 m2 (>= 0.05);
  3 m rule not measured.
- CB5 area: **PASS**: added carriageway area 419.2 m2 vs 407.6 m2 ideal for 90 degree corners (+2.8 %, bar 5 %; ideal ignores non-90 degree corners, so this is approximate).
- CB6 report only: not done (no aerial read in this task).

## Ramps (RB; level 25 ramp-only, corners-on in brackets)
- RB1 running slope: **MISS (measured)**: 17.3 % of central area over 0.0853 (10.73 of 61.9 m2; 143 of 161 ramps) [17.3 %, 146 of 154 ramps].
- RB2 flare slope: **MISS (measured)**: 9.6 % of flare area over 0.105 (2.43 of 25.4 m2; 68 of 161 ramps) [1.91 of 21.3 m2 = 9.0 %, 64 of 154].
- RB3 flush: **PASS** (gate and fail-closed checks; 52 mm lip at flare start is a reported limitation). RB4: **PASS** (obstruction 0 gaps/0 steps, max dz 0.0213 m; zip; exact gate; both builds).
- RB5: **PASS** (width 1.5 m, flare length hs/0.1, max abs diff 0.0). RB6: **PASS** (max ramp vertex above walk 0.0 mm).
- RB7 coverage: **MISS (ramp-only)**: 2 sites dropped by the cluster cap, 171 clusters; [corners-on: 0 dropped, 164 clusters from 271 sites]. Diagnostic: cap 40 -> 80 m2 gives 0 drops, 171 clusters,
  RB1 143 ramps over (unchanged), RB2 70 over (+2), over-limit central area 10.82 vs 10.73 m2: recovers the 2 sites without a bar regression (bars already missed).
- RB8 budget: ramp-only **PASS**: total tris vs level 23 +22,667 of 2,678,111 = +0.85 % (<= 2 %); worst tile vs level 21 +3.22 % (<= 5.59 %); zip -0.86 % vs 21.
  Corners-on **MISS**: total +2.25 % vs level 23 (visual +34,213, collision +26,141); worst tile vs level 21 +5.93 % (bar 5.59 %); zip -0.19 % vs 21.
- RB9: not done.

## Global
- G1 default identity: **PASS**: Rotterdam demo35 `diff -rq` empty; Fells combo build empty; Fells release differs only in `manifest.json` (as GROUND-10, registry/terms change).
  Ramp-only vs level 24: geometry identical, ramp-return wall material only (AMENDMENT 4).
- G2 determinism: **PASS** both builds (second build `diff -rq` empty).
- G3: `tools/check_public_text.py` on added files: see handoffs/GROUND-11-final.md. G4: no bar relaxed; the misses are misses.
- Unit tests: test_ground4/5/6/9, test_kerb1/2 pass (test_ground9 has the new KerbTieRule tests).

## RB1/RB2 diagnosis (LOCAL-MEASURED, probe11.py on the level-25 compile; diag in score11r.json/score11r2.json)
Over-limit central area 10.73 m2: in merged clusters 7.16 m2, at the walk cap (z = o) 2.0 m2, slivers (< 5 mm2) 0.8 m2, far from the kerb (d >= 1.7 m) 3.7 m2 (categories overlap);
clean single-frame core (d < 1.7, not capped, >= 5 mm2): 2.47 m2, median slope 0.106.
Vertex probe of the 8 largest over-limit single-frame triangles: the planned plane is exact (vertex at d = 0.327 m has z = 0.0272 = 0.083 d), but the plane is capped by the walk offset field o
(`min(o, plane)`), and o itself is irregular on the ramp footprint: o = 0.149 at d = 0.33 m, o = 0 at a vertex 1.5 m away on the same face, o = 0.145 at the next vertex; also the nearest kerb line
changes between vertices (d 1.14 vs u 1.81). So the measured steepness is real mesh geometry produced by the deficit-mode walk height field (o = max(0, z_ref + h w - ground), zref from the nearest kerb point),
not slivers or a measurement artefact, and not the planned plane. RB2 flare: the same cap plus the 52 mm lip slivers (slopes up to 52 on 7-65 mm2 triangles).
Proposed fix (NOT implemented, larger than a small change): inside every ramp feature (central + flare + the margin it meets) replace `o` by a smooth offset (e.g. `hs * w(d)` from the ramp frame, "add" mode), and make the
margin/walk blend to the surrounding field over 1-2 m; it touches the walk height contract (GROUND-4 deficit mode) so it needs an owner decision.
