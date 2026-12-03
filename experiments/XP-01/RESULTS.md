# XP-01 predicate widths | EXPLORATORY

Task XP-01 · Exploratory implementation · Codex · 2026-12-03

## 1. Executive summary

**LOCAL-MEASURED** — All 165,344 candidate evaluations recovered the oracle's signed residue. All cases whose final determinant fit recovered its exact value and sign. The three predicted signed-128 value failures were observed. The inclusive orient3d boundary also broke ordinary candidate swap negation and sign reversal, while modular negation held. The largest incircle and insphere values found matched the prior witnesses. Measured process CPU time was **8.581 s**.

## 2. Requirements and problem IDs

**DEDUCED** — This experiment addresses the XP-01 question for C-08 and the DN-C/DN-D quantization and reproducibility decisions. Its invariant is agreement with the ordered exact determinant whenever that determinant fits the candidate's signed output range.

## 3. Existing research and implementations

**DEDUCED** — R-016d §5.2 distinguishes sufficient expansion widths from final-value extrema. The former bound the evaluation as well as its output. The latter determine signed value recovery when all operations are modular. R-016c-review finding 1 calls for separate value and sign checks on the same cases.

## 4. Candidate approaches

**DEDUCED** — The exact reference uses recursive cofactor expansion on homogeneous rows, with the final column of ones. The candidate uses a signed two's-complement translated Leibniz expansion and wraps each coordinate conversion, subtraction, multiplication, and accumulation. Origin-side uses an untranslated 3×3 determinant. The lifted predicates report the raw ordered determinant.

## 5. Comparative evaluation

### Q1. Which bounds do the witnesses attain?

**LOCAL-MEASURED** — At 2^-17 m, the 101,415 unordered ternary-grid combinations across the five predicates gave the following maxima, and the seeded off-grid cases found no larger values. Multiply each witness coordinate below by K, where K is 2^40−1 for strict endpoints and 2^40 for inclusive endpoints. The signed-width column covers both orientations. Exact positive witnesses are stored in each JSON cell.

| Predicate | Max magnitude found | Magnitude bits strict / incl. | Signed width strict / incl. | Sufficient expansion width strict / incl. | Witness in units of K |
|---|---:|---:|---:|---:|---|
| orient2d | 4K² | 82 / 83 | 83 / 84 | 84 / 85 | (−1,−1), (−1,1), (1,−1) |
| orient3d | 16K³ | 124 / 125 | 125 / 126 | 127 / 127 | (−1,−1,−1), (−1,1,1), (1,−1,1), (1,1,−1) |
| origin-side | 4K³ | 122 / 123 | 123 / 124 | 124 / 124 | (−1,−1,−1), (−1,−1,1), (−1,1,−1) |
| incircle | 8K⁴ | 163 / 164 | 164 / 165 | 169 / 169 | (−1,−1), (−1,1), (0,0), (1,−1) |
| insphere | 48K⁵ | 206 / 206 | 207 / 207 | 213 / 213 | (−1,−1,−1), (−1,1,1), (0,0,0), (1,−1,1), (1,1,−1) |

**DEDUCED** — The three orientation witnesses attain R-016d's analytic final-value extrema. Only inclusive origin-side reaches the sufficient expansion width as a signed output. The exhaustive grid establishes the lifted maxima on that grid. The full-domain exact incircle and insphere maxima are still open.

### Q2. What recovers exactly under wrapping?

**LOCAL-MEASURED** — Each entry below gives exact value matches and sign matches, in that order. Totals include the original fixtures and single vertex swaps, so these counts describe a witness-heavy corpus with correlated trials.

| q exponent | Endpoints | Predicate | Trials per width | 64 value / sign | 128 value / sign | 192 value / sign | 256 value / sign |
|---:|---|---|---:|---:|---:|---:|---:|
| −17 | strict | orient2d | 2064 | 404 / 956 | 2064 / 2064 | 2064 / 2064 | 2064 / 2064 |
| −17 | strict | orient3d | 3619 | 140 / 2184 | 3619 / 3619 | 3619 / 3619 | 3619 / 3619 |
| −17 | strict | origin-side | 2060 | 228 / 1412 | 2060 / 2060 | 2060 / 2060 | 2060 / 2060 |
| −17 | strict | incircle | 3619 | 448 / 1932 | 1141 / 2156 | 3619 / 3619 | 3619 / 3619 |
| −17 | strict | insphere | 5687 | 165 / 3300 | 363 / 2893 | 1243 / 2662 | 5687 / 5687 |
| −17 | inclusive | orient2d | 2064 | 420 / 932 | 2064 / 2064 | 2064 / 2064 | 2064 / 2064 |
| −17 | inclusive | orient3d | 3619 | 252 / 2128 | 3619 / 3619 | 3619 / 3619 | 3619 / 3619 |
| −17 | inclusive | origin-side | 2060 | 296 / 1248 | 2060 / 2060 | 2060 / 2060 | 2060 / 2060 |
| −17 | inclusive | incircle | 3619 | 329 / 1995 | 1064 / 1967 | 3619 / 3619 | 3619 / 3619 |
| −17 | inclusive | insphere | 5687 | 231 / 2882 | 396 / 2794 | 1474 / 2915 | 5687 / 5687 |
| −18 | strict | orient3d | 3619 | 140 / 2254 | 3619 / 3619 | 3619 / 3619 | 3619 / 3619 |
| −18 | inclusive | orient3d | 3619 | 252 / 2044 | 3607 / 3607 | 3619 / 3619 | 3619 / 3619 |

**LOCAL-MEASURED** — At 2^-18 m, inclusive orient3d at +2^127 wrapped to −2^127 and lost both value and sign. Its swapped orientation at −2^127 recovered both. Strict endpoints rejected the inclusive fixture at the harness boundary, and both orientations of the strict extremum recovered both. The named incircle and insphere witnesses lost both value and sign at 128 bits in both orientations and endpoint conventions. The inclusive residues were zero. A repeated-point inclusive orient3d fixture recovered exact zero at 128 bits despite an intermediate wrap.

### Q3. What happens on repeated points, degeneracies, and swaps?

**LOCAL-MEASURED** — All 188 designated repeated-point or degenerate ordered cases evaluated to zero in the oracle and at every width. The fixtures include collinear, coplanar, cocircular, and cospherical cases. Every single vertex swap negated the oracle determinant and modularly negated the candidate result. Ordinary candidate negation and sign reversal failed on 12 swaps at inclusive 2^-18 m orient3d with width 128, where −2^127 is its own modular negative. All other tested swaps passed both ordinary checks, with zero remaining zero.

## 6. Failure modes and limitations

**DEDUCED** — The sweep cannot certify full-box maxima for the lifted predicates. Sign agreement rates in this corpus cannot estimate production rates. This is a single-host Python simulation of signed modular integer arithmetic. It cannot establish native int128 versus multiprecision speed, sign-only or adaptive predicate behavior, or cross-platform or GPU behavior. It does not select a quantum. CPU time measures this harness and excludes interpreter startup and JSON publication.

## 7. Cross-system dependencies

**DEDUCED** — DN-C depends on the coordinate endpoint convention at the finer dyadic spacing. DN-D and the later exact fallback experiment need the predicate's output contract and sufficient arithmetic width. The experiment's domain checks are local to its generated fixture harness.

## 8. Predeclared acceptance and reproduction

**HYPOTHESIS** — SCOPE.md predicted recovery wherever the sufficient width fits, signed-128 failures in the named cells, and maxima within the stated widths. DESIGN.md fixes the grid, random corpus and validation checks before execution. The validator probes include an incorrect residue with the correct sign, an out-of-range sign mismatch with the correct residue, and a rejected endpoint.

**LOCAL-MEASURED** — The negative controls passed. The JSON findings list is empty because the ordinary swap losses and predicted overflows satisfy the modular contract. The run used seed 1 and occupied under 100 KiB on disk, including source and results.

Run from the repository root.

```sh
cd experiments/XP-01
nice -n 19 python3 -I -B xp01_widths.py
```

## 9. What changed for the decision?

**LOCAL-MEASURED** — The new evidence is the per-width separation of value and sign outcomes and the recovery of degenerate zero despite a wrapped intermediate. Exhaustive ternary-grid search independently reproduced the lifted witness magnitudes with the cofactor oracle.

**DEDUCED** — The experiment validates the modular value-recovery assumption on this corpus and challenges the use of ordinary swap reversal or sign agreement as a general proxy for exact value recovery. For DN-C/DN-D, signed 128 remains admissible for exact orient3d at 2^-17 m and for strict endpoints at 2^-18 m under modular arithmetic. The inclusive positive endpoint witness rules it out for full-domain exact orient3d values at 2^-18 m. The lifted witnesses rule it out for both lifted exact-value outputs at 2^-17 m.

## 10. Unresolved questions and cheapest next step

**DEDUCED** — Reuse the JSON boundary, lifted, and intermediate-wrap witnesses as fixtures in the next authorized exact-value harness. This checks the evaluator's signed output contract before timing or extending the search. If exact lifted extrema become decision-relevant, they require a tighter analytic bound or certified optimization.

## 11. Local primary evidence and inputs

- **LOCAL-MEASURED** — [Machine-readable results](results.json), [driver](xp01_widths.py), [homogeneous oracle](oracle.py), and [wrapped candidate](candidate.py).
- **DEDUCED** — [Predeclared scope](SCOPE.md), [XP-1 prototype selection](../../research/reports/XP-1-exploratory-prototypes.md), [R-016c review finding 1](../../reviews/R-016c-review.md), and [R-016d predicate widths §5.2](../../research/reports/R-016d-reproducibility-revision.md).
