# VERIFY-1..3 acceptance scores (self-assessed by the implementer; independent review pending)
A1 byte-flip sweep: MET (structured, 0 survivors on toy products+manifest, pier1 sampled; method and limits in IMPLEMENTATION_V3V4.md).
A5 mutants: PARTIAL (six layered mutants plus the V2 set; list of unfinished mutants in section 3 R1).
A6/V4 admission, record, recheck, cache, report, CLI: MET on the toy and tests; real wiring is V5/V6.
Speed (10 s): MET for slice1 and pier1 cold, MISSED cold on the 10-product Rotterdam (11.3 s under load), MET with cache (3.3 s).
