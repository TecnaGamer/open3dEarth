# R1-stream checkpoint 1 (2026-12-15, about 7:20 PM EST). Nothing committed.
Done: research/places/r1/DESIGN.md (written first); compiler/web/static/reader.js (R1: FIX_ON=[1,2], ?fix=off, ring, sms
budget, fade, texture-ready gate, S.r1 counters, flyPopFade); fly.js (analyse extended: lateEpisodes, r1, pass84);
research/places/r1/tools/sim.cjs (real reader.js + three r147 in node, virtual clock, fake GPU/network/workers).
Evidence so far: sim, street 30 m/s 8 s, default flags: 0 late frames, in-frame streaming work p99 1.51 ms, no errors.
Assumptions: sim costs are ESTIMATES; fade default OFF until a GPU run; ring/sms default ON.
Open: pair runs old vs new (fail-first), scenarios backforth/teleport/jitter, fade invariants, tests
compiler/tests/test_reader1_stream.py, RUN_PLAN.md, test_reader0_fly + test_instr5 regression.
Failed attempts: none.
Continuation: node research/places/r1/tools/sim.cjs '{"pair":true,"q":"fly=street&speed=30"}'; old reader for fail-first:
git show 0031753:compiler/web/static/reader.js > tmp and pass {"reader": tmp, "q": "...&fix=all"}.
