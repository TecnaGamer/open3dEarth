# VERIFY-1..3 acceptance scores (self-assessed by the implementer; independent review pending)
A1 byte-flip sweep: MET (structured, 0 survivors on toy products+manifest, pier1 sampled; method and limits in IMPLEMENTATION_V3V4.md).
A5 mutants: PARTIAL (six layered mutants plus the V2 set; list of unfinished mutants in section 3 R1).
A6/V4 admission, record, recheck, cache, report, CLI: MET on the toy and tests; real wiring is V5/V6.
Speed (10 s): MET for slice1 and pier1 cold, MISSED cold on the 10-product Rotterdam (11.3 s under load), MET with cache (3.3 s).

## VERIFY-5 update (fixes of REVIEW1; details in FIX_NOTES1.md; all uncommitted)
H1 provenance observation fields: FIXED (only digests/positions/declared attr are free; licence, attribution, material, terms, processing are compared).
H2 law ceilings from the producer's causal inputs: FIXED (tolerance, region, attrs ceilings; region recomputed from the layer ops; real producer without layer ops is REFUSED; rules ceiling excludes L-OWNGEOM-Z).
H3 baseline bound to recipe: FIXED (layer digest in every form, recipe digest, producer closure digest, baseline_ops, experimental-switch refusal; build_baseline keyed by digest and checked).
M1 sidecar list order: FIXED against the writer sort rules; lists without a rule are order-digested. M2: PARTIAL (see R5). M3: FIXED (law tightened, positive and negative unit tests). M4: FIXED.
L1-L10: fixed or justified, one line each in FIX_NOTES1.md (L9 is documentation).
A1 sweep (sampled cap 16 / min 16, nice, single process, LOCAL-MEASURED 2026-12-14): toy and pier1 all products: 0 survivors, 0 crashes, 0 uncovered (sweep_results_v5.txt). Speed: pier1 cold 6.7 s MET; Rotterdam 10-product cold 13.6 s MISSED (budget 10 s, load 8), cache hit 3.6 s.
A5 mutants: PARTIAL, the probe set P1-P7 and the M2/M3/L tests are now committed-form tests (compiler/tests/test_verify_v5.py).
Limitations R1-R6 (R6 defined as the kerb consistent-fabrication-inside-the-cap residual, DESIGN 12.1) plus new R7 (provenance supporting-observation reorder is a conservative change) and R8 (500 um ceiling is chosen, not measured): FIX_NOTES1.md.
