# BRG-2 hand-off 3 (final) | Claude Opus 5.5 | 2026-12-04 | nothing committed or staged

## Files
- New code and docs:
  - compiler/real/DESIGN_BRG2.md;
  - compiler/real/bridges/{__init__,params,facts,density,structure_type,supports,clearance,record,group,real}.py;
  - compiler/tests/test_brg2.py.
- Edited: research/BNE_REUSE.md (BRG-2 section appended).
- Checkpoints: handoffs/BRG-2-{1,2,3}.md.
- Data side (not in git):
  - /home/tecnagamer/open3dearth-data/out/brg2/brg2_bridges.json, sha256
    8bb8ec49cd53d76595c93281f66b6dfdaee2da10357628db636628d83970623b. Two runs were byte-identical; one run takes about
    20 s.
  - /home/tecnagamer/open3dearth-data/raw/rws-kunstwerken-brg2/: 4 bbox extracts, 0.59 MB, with provenance, plus
    probe/ and meta-weggeg/ metadata.
  - out/brg2/REPORT.md was NOT written: the harness refused report files from a sub-agent. The report content is
    below and in the hand-back.

## Evidence (LOCAL-MEASURED)
Tests:
- test_brg1 + test_brg2: 56 tests in 30.5 s, OK, 12 expected failures. All 12 are the BRG-1 ones; 0 unexpected
  successes.
- Command: `cd <repo> && O3E_TEST_TMP=/home/tecnagamer/open3dearth-data/build/tmp OMP_NUM_THREADS=1 nice -n 19
  <venv>/bin/python -I -B -m unittest discover -s compiler/tests -t . -p "test_brg[12].py"`

Inputs:
- Bergen release m3b2 64bbdf3551d334aa6ceb1810ec5e250a616ac145f1daed51cfb9406c201ff01b.
- REF-2 Bergen dea34006b2b29018719bc6ecd8b880954480d8296122aa9fedfa7de428e2047c.
- REF-2 Rotterdam 28a232547b3b9cb1d115de77fc54fc6c43ebc7eb309bf9fe4621d52017a13f94.
- NVDB sha256:ada0b2dd…; deck_fits sha256:2812dda4…; BGT sha256:bcd9fecf…; GAR sha256:eabaa5ef….

Bergen (17 NVDB objects):
- Types: 15 typed from NVDB, 2 unknown ("Kulvert, plassp (111)" does not match the exact code list).
- Solver K equals the release's derived count on 10/10 multi-span bridges (Σ 50 = 50).
- 0 of 50 supports are determined: interval widths 4.75-24.25 m, all `unknown`. All 33 release piers lie inside the
  intervals.
- Levels: 11 at L1, 6 at L0, none at L2.

Rotterdam (5 groups):
- All type unknown. Density is 38.45 pts/m2 on the Erasmusbrug.
- BGT piers give 9 inferred supports over 2 groups, both incomplete, so the groups stay at L1.
- The Erasmusbrug movable flag was promoted to `none` from BGT (97 % coverage). Review flag: general knowledge says
  it has a bascule span.

Fixtures:
- Types: 13-14 of 16 are unknown, depending on the synthetic density.
- The 3-span ambiguity gives unknown supports; with stable returns they are measured.
- Clearance requirements are rejected as clearance values.

## Open
1. NVDB code-list pin: should "Kulvert, plassp (111)" map to culvert?
2. Erasmusbrug movable: needs FIS / NDW corroboration.
3. Nonnekloppen: deck 58 m vs NVDB 79.5 m.
4. Real forbidden intervals need scene-level road/building footprints.
5. No signature extractor exists.
6. Count and inferred status are sensitive to ESTIMATE bands (DESIGN_BRG2 7b).
