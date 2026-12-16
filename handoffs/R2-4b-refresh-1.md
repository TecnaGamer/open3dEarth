# R2-4b-refresh checkpoint

LOCAL-MEASURED — DATA mkdir failed read-only. No old site changed.
Scratch /tmp/claude-1000/r24b-refresh.ePjmU1mz has data/instr{3,4,5}
with only the new directories. build, check, verify.py, tests.py, run.py
and logs there record the replay. See research/places/r2/R2-4b_NOTES.md
for build IDs, manifest hashes and the three SITE edits. INSTR-3 passed
18 with two Serve socket EPERM failures. INSTR-4 passed 30 and 12 subtests.

DEDUCED — Finish session 1618, check test5.log, record results and run
git diff --check. With DATA writable, copy only the three staged site
directories to same-named absent siblings in DATA/instr{3,4,5}. Compare
copied trees before using defaults. Until then set O3E_INSTR_SITE_ROOT
to scratch/data to prevent missing-site skips.

LOCAL-MEASURED — Session 1618 finished. INSTR-5 passed 29. Results
recorded in notes. Only installation under the read-only root remains.
