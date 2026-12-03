# XP-01 narrowed scope (EXPLORATORY; documented before execution, 2026-12-03)
Status: authorized by user as an exploratory prototype. Not formal comparative evidence. CPU-only, no download/install/remote; own Python only (`python -I`, `nice -n 19`); about 1 CPU-h; <50 MB disk.

## Why narrowed
Two model families (Opus R-016d recompute, Codex R-016c-review) already agree on the 2^-17 m width table (inclusive/strict orient2d 85/84, orient3d 127, origin-side 124, incircle 169, insphere 213). The width question is largely answered by arithmetic, so XP-01 does NOT re-derive widths. It tests only what arithmetic has not settled.

## Questions (each answerable by a small computation)
Q1. Do extremal witnesses attain the claimed per-predicate bounds (orient2d, orient3d, origin-side, incircle, insphere) at q=2^-17 m, range +-2^23 m? Report the ACTUAL maximum bit length found per predicate (the open item in R-016d: exact incircle/insphere maxima), and the witness that attains it.
Q2. With w-bit two's-complement wrap (w in {64,128,192,256}), does the translated sum-of-terms evaluation recover the exact signed VALUE wherever the bound fits, and does it FAIL (value differs from oracle) where predicted: orient3d inclusive at q=2^-18 (+2^127) and incircle/insphere at w=128? Report value-recovery and sign-agreement SEPARATELY (R-016c-review F1).
Q3. Behaviour on repeated points, degeneracies and vertex-swap sign reversal (sign must flip, value must negate).
Oracle: homogeneous big-integer determinant (Python int), separate module from the candidate, independent formulation.
Dropped from the original XP-01: optional C `__int128` cross-check; random sweep beyond what fits ~1 CPU-h.

## Pre-stated expectations (so results can be wrong): value recovery exact in all cells where bound <= w; failure witnesses found at the predicted cells; actual maxima <= claimed bounds. Any violation is reported as a finding, not tuned away.

## Must NOT conclude: a quantum choice; int128 vs multiprecision speed; behaviour of sign-only/adaptive predicates (Shewchuk); cross-platform or GPU behaviour. Sampling cannot prove a bound; the analytic bound plus attaining witnesses is the evidence.

## Outputs: experiments/XP-01/ (code, exact command, seed, results.json, RESULTS.md with limitations). Label: EXPLORATORY.
