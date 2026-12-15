# READER-2 final hand-off (2026-12-15): independent review of the READER-1 reader design, revised plan

Full report with labels and sources: research/places/reader2/REVIEW.md. Read-only review: nothing built, benchmarked,
committed, downloaded or installed. Load 8 to 13, so only reads, greps and two sub-second count scripts were run.
Verdict on READER-1: **CHANGES-REQUIRED** (direction accepted; BeamNG section, several budgets and three acceptance
tests must change first).

## Done
- Re-derived READER-1's budget table: the steady-state arithmetic holds (REVIEW 3.1).
- Found 16 errors, unlabelled estimates or unmeasured claims (REVIEW 3.2).
- Read the owner's BeamNG.Earth checkout (docs only) and used its in-game probe results (REVIEW 4.2).
- Listed 10 hitch sources in compiler/web/static/reader.js with fixes (REVIEW 5).
- Wrote a micro-benchmark spec, a rectangle-count experiment and six BeamNG experiments (REVIEW 8).
- Wrote a revised plan R0 to R8 with acceptance tests and model routing (REVIEW 9).

## Main findings
1. BeamNG collision: BeamNG.Earth measured one global collision tree, rebuilt only by a blocking call, about 0.15 ms per
   1,000 triangles. READER-1's rule gives about 390 k collidable triangles and about 58 ms per rebuild (DEDUCED). Its
   acceptance cannot pass. Proposed: all collision built before the level loads, streamed tiles render-only.
2. BeamNG.Earth docs already answer READER-1 experiments E-4, E-6, E-7 and most of E-2: DAE too slow (131 k triangles,
   415 ms), cdae needed from the start, `ffi.load` denied, ProceduralMesh not viable for render tiles.
3. Browser: textures (7.52 of 13.78 MB; about 0.5 GB of video memory if all resident, ESTIMATE) are in no budget. Cold
   first pixels <= 500 ms and P0 street view <= 400 ms contradict the repo's measurements.
4. `wasm32-unknown-unknown` is installed on stable 1.98.0 today; READER-1 owner question 2 is moot.
5. Rust in WASM is probably not the decisive browser win (HYPOTHESIS). Direct packed output and instanced quads/boxes
   are. Build the core in Rust for one-implementation reasons; ship WASM if it is at least 0.9x the JS speed.
6. READER-1's range packs reverse the owner's "one object per tile, native brotli" decision. Keep the decision; carry
   child digests in the parent tile.
7. Codec v2 moves last: INSTR-5 removes most of the bytes it would shrink (0.3 to 0.5 MB gain left, against 0.9 to 1.6).

## Assumptions and limits
- BeamNG.Earth numbers are its own measurements on its shapes and on game versions of 2026-10/11, not ours on 0.40.6.
- No new browser or game measurement. Web facts come from search summaries; four are stated from memory and marked.
- City density is still assumed 0.3 to 0.6 of Fells.

## Open questions for the owner (defaults first)
1. BeamNG first target: (a) static Baltimore level, collision built before load, own thin helper reusing BeamNG.Earth
   code (default, subject to experiment B-1); (b) core inside BeamNG.Earth now; (c) pure-Lua mod (not viable).
2. Delivery: (a) keep one object per tile with native brotli (default); (b) READER-1's range packs.
3. Textures: (a) allow GPU-compressed re-encoding after a measured Fells trial (default); (b) keep WebP, decode
   off-thread only.

## Remaining steps and exact continuation
1. Coordinator: ask the three questions; record the READER-1 corrections.
2. R0, no owner input needed: harness, experiment 8.1 (node script over the 24 facade objects), benchmark 8.2 (Codex).
3. Hand experiments B-1 to B-6 (REVIEW 8.3) to the BeamNG.Earth session; they do not wait on browser work.
4. Opus or Fable: invariant notes for L1/L0 parametric classes and for the BeamNG collision design before R2 and R6.

## Failed attempts
- The data root is not next to the repo; it was found by search. No other failures.
