# PROBE-1 final hand-off (spec writer, claude-opus-5-5, 2026-12-15)

## Done
- research/places/probes/PROBE_SPECS.txt (599 lines): run order + dependencies, shared conventions (env.json keys,
  hptimer wall-time frame capture, nearest-rank percentiles, warm-up, ABAB oracle/test interleave, file naming
  ~/bnge-tests/o3e-probes/<probe>/<run>.csv, FRAMES and EVENTS schemas, mandatory controls, rebuild detection from
  beamng.log lines, RSS, deviations), a closed-form geometry kit (winding rule F from BNE's ground rule, MESH-G grid,
  height formulas, LCG with check values, octagonal prism P8, box, 131k control mesh, heightmap), one section per probe
  (B-1, B-2, B-3, B-4, B-4x, B-5, B-6, B-7, B-8, B-9, C-1), a paragraph for conditional C-2..C-4, a NOTE.md template
  and the hard-to-build list.
- research/places/probes/read_results.py (stdlib): PASS/FAIL/INFO/INVALID/MISSING per probe; TH table mirrors the
  spec thresholds; --json, --strict.
- research/places/probes/make_fixtures.py + fixtures/pass and fixtures/fail (627 KB apparent; B-1 needs 1,000-frame
  windows). --all also writes B-1 special roots (the test writes them to a temp dir).
- compiler/tests/test_probes1.py: 10 tests, 0.5 s under nice: pass root all PASS (b9 INFO); fail-first root flags all
  11 (b9 INVALID); B-1 rebuild -> H2, paced rescue -> H1-PACED, noisy oracle / blind rebuild detector / too few ops /
  non-hitching DAE control / missing env key -> INVALID; fixtures reproducible; CLI exit codes.

## Design choices beyond the source reports (all mine; reviewer should check)
- B-1: a 1.04 M-triangle collidable base makes any accidental rebuild cost about 155 ms (DEDUCED from BNE's 0.15 ms per
  1 k), plus a positive rebuild control (ctrl_rebuild) proving the detector sees one. Scripted free camera instead of a
  driver so oracle and test paths are identical; a driven pair is optional information. Paced variant (10 ops/s) only
  after a frame-time failure; a rebuild is never rescued by pacing. Oracle p99 spread > 2 ms -> INVALID.
- Second mandatory control ctrl_busy (60 ms busy-wait must show >= 55 ms), so a game update that makes DAE import fast
  is distinguishable from a blind frame capture. ctrl_dae threshold >= 100 ms (BNE measured 415 ms).
- Budgets/granularity in B-2/B-3 are contiguous (S fits and every smaller S fits).
- B-8 adds a 5 k samples/frame variant: DEDUCED 20 k + updateGrid is about 4 ms/frame, likely to fail 2 ms.
- B-2 PASS = 16 blocks (16.6 M tris) fit: the city collision set size is an ESTIMATE.
- B-5 uses (D, D) offsets up to 16 km; jitter metrics are second differences per GE frame relative to D = 0 (ESTIMATE
  thresholds: x1.5 + 0.5 mm, creep <= 5 mm, z std +1 mm).
- B-6 kerb rule uses vertical acceleration and mounting as a proxy for "feel" (ESTIMATE).

## Hard to build from numbers (also spec section 17)
- B-1 cannot use our textures: 10 materials on BNE's own DDS files; tests count, not content.
- B-2 at 64 blocks: about 66 M tris / 2.7 GB of shapes (ESTIMATE); collision-only shapes depend on BNE's writer
  supporting a separate collision detail (HYPOTHESIS; fallback given).
- B-6 angled approaches and B-8's 240 crash runs need BNE's scripted driver; damage value source is BNE's choice.
- C-1 needs a vehicle-VM extension and a per-step timer (availability HYPOTHESIS).

## Assumptions / unverified (HYPOTHESIS)
- Setting collisionType before registerObject; wrapping be:reloadCollision from Lua; log markers; free-camera scripting;
  "etk800" as a stock model id (suggestion only); a 'Collision Mesh' detail in cdae.
- Log strings "Physics collision reloaded" / "Loaded Static Collision" come from BNE's records of game 0.39 logs.

## Not done
- Nothing run in game; nothing committed. C-2..C-4 have no CSV schema and no reader support (by design).
- Thresholds marked ESTIMATE were set before any data; they must not be relaxed after results (AGENTS.md).

## Continuation
- Coordinator: relay PROBE_SPECS.txt to the BNE session; after results land run
  `python3 -I research/places/probes/read_results.py ~/bnge-tests/o3e-probes`.
- Disk note: /home was 93 % used (288 GB free) on 2026-12-15, not the 83 % in AGENTS.md.
