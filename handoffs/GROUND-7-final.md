# GROUND-7 final (2026-12-10): redefined ramp recall, offline scoring of HEAD / ramp_merge / E1 (`ramp_end_reach_mm`)
Measurement agent, CPU only (flock/nice, 2 threads), no build, no repo code change, nothing committed. Script: `<data>/build/tmp/ground7/score7.py` (run from `ground6/` dir, reads `ctx2.pkl`).
Bars: research/places/ground7/BARS.md, sha256 c0a5d83723e202b1033d4491d9d58f176c2f6575c512081b2ca1186d6b26f25b (hashed before scoring; unchanged). Private zone applied first: 14 of 241 removed, population 227 = 156 KP (kerb position) + 71 CL (centreline crossing); location not recorded.
Stated before scoring: GROUND-6 had already seen 0.904 (E1, 3 m, barrier=kerb) and 0.842 precision, so the decisive bar is the odd/even held-out one (G7-B1).

## Results (LOCAL-MEASURED; recall radius 1.5 m, CL = ramp within 6 m of node and within 1.5 m of the crossing way through it)
| configuration | KP all | KP odd | KP even | CL strict | ALL | new sites | P-B2b all / odd / even | P-B2a |
|---|---|---|---|---|---|---|---|---|
| HEAD default (greedy overlap drop) | 118/156 .756 | 56/78 | 62/78 | 57/71 .803 | .771 | 0 | - | - |
| ramp_merge | 125/156 .801 | 59/78 | 66/78 | 69/71 .972 | .855 | 0 | - | - |
| E1 2.0 m, no merge | 134/156 .859 | 66/78 | 68/78 | 57/71 .803 | .841 | 18 | 15/18 .833 / 8/10 / 7/8 | 18/18 |
| E1 2.0 m + merge | 141/156 .904 | 69/78 .885 | 72/78 .923 | 69/71 .972 | .925 | 18 | same | 18/18 |
| E1 2.5 m, no merge | 133/156 .853 | 66/78 | 67/78 | 57/71 .803 | .837 | 19 | 16/19 .842 / 8/10 / 8/9 | 19/19 |
| E1 2.5 m + merge | 141/156 .904 | 69/78 | 72/78 .923 | 69/71 .972 | .925 | 19 | same | 19/19 |
| E1 3.0 m (+/- merge) | 133 (no merge) / 141 (merge) | same as 2.5 | same | 57 / 69 | .837 / .925 | 19 | same as 2.5 | 19/19 |
Sites 236 -> 254 / 255 / 255 (B5 cost <= 378, met). 2.5 m and 3.0 m give identical sites. Reading of the "KP all" column: HEAD 0.756 default is the greedy-drop figure; GROUND-6's 0.801 was the merge-style set.

## Bars
- G7-B1 (held-out): the ODD half has P-B2b 8/10 = 0.80 < 0.85 at all three reaches, so by the pre-registered rule NO reach is chosen: NOT MET (the even half would have passed: recall .923, precision 7/8 .875 at 2.0 m, 8/9 .889 at 2.5/3.0 m, but it may not be used to choose).
- G7-B1b (full population, seen data): E1 + merge 0.904 at every reach: met numerically, not blind.
- G7-B2 (CL >= 0.90): HEAD default 0.803 MISSED; ramp_merge 69/71 = 0.972 MET (E1 does not change CL; the 2 misses stay). Merge is what satisfies CL: without merge the greedy overlap drop removes ramps near centreline crossings.
- G7-B3 precision full set: P-B2a met 19/19; P-B2b 0.833 (2.0 m) / 0.842 (2.5, 3.0 m) vs 0.85: MISSED (by 1 site of 18-19). Reach 2.0/2.5 m does not fix it.
- G7-B4 verdict by the pre-registered rule: ADOPT-E1 not reached; HEAD and merge alone miss KP 0.90 (0.756 / 0.801): NEEDS-MORE (formally).

## Recommendation (DEDUCED from the numbers; sample is tiny: 18-19 new sites, 78 nodes per half)
Do not claim E1 passed. Two separable findings: (1) the redefined CL metric is met by `ramp_merge` alone (0.972, 2 misses), so adopting ramp_merge on its own settles CL; (2) E1 raises KP from 0.80 to 0.90 only with merge, at reach 2.5 or 3 m (2.5 m has one fewer implausible site than 2.0 m; 2.5 and 3.0 identical), but its precision (3 of 19 new sites implausible, 2 of them in the odd half) sits 1 site under the bar and was not independently validated. Recommended next step, owner's call: either accept a looser precision reading (e.g. the 3 implausible sites visually checked in the LIDAR/outline overlay, never the private zone) and then build level with ramp_merge + E1 reach 2.5 m, or keep E1 off and ship ramp_merge only (CL met, KP 0.80 on record as missed). A level build is NOT warranted by these pre-registered bars; a build would only be warranted after that owner decision.
Not scored: B4 determinism/overlap drops, default-OFF identity, tris (need a build).
