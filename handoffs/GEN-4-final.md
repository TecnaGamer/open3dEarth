# GEN-4 final: civic order vocabulary (opt-in `--facade-order`, needs `--facade-scale`), 2026-12-09

Role: designer+implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU; nothing copied to ~/bnge-tests.
`<data>` = the data root. Labels as in AGENTS.md. Design note and pre-registration: compiler/adapters/beamng/
DESIGN_GEN4.md (sections 1-4 hashed before any code or render: sha256 fbdb7392e25e99a3...93f6c, re-verified
unchanged at the end; results in section 5). Pointer DESIGN.md 25. Checkpoints GEN-4-1, GEN-4-2. G6,
ownership_exact.py, validate/policy.py, attribution/terms untouched. Private local build (FELLS-6 PRIVATE photo facts
in the level, as TEX-1); no observation fact was added; owner reference views used only as a description.

## 1. Mechanism (DESIGN_GEN4.md 2)
- ONE owner `Facades._order_plan` (non-domestic only): element set = observed `order` fact over the class prior
  (civic: portal, columns, balconettes, aedicules, consoles; commercial: nothing by prior); order front = longest
  street-facing wall >= 12 m with >= 3 GEN-1 bays; chain of parallel facets, pavilions (planes >= 0.3 m proud),
  ends, axis; mirrored bays for paired facets from their own GEN-1 grids (no bay estimation).
- New record types `portal` (multi-bay arch opening: voussoir ring, keystone, glazed infill, 0.45 m reveal),
  `column` (free-standing, plinth/torus/shaft/echinus/abacus), `balconette`, `console`; window fields `surround`
  (aedicule), arch `key`. check_layout validates all; protruding parts go through `_admit`; columns are all-or-nothing
  with their stylobate and entablature; balconettes only on an admitted band. Visual only.
- Optional fact `order` (checked on load, fail closed; OBSERVED and credited when applied; prior labelled INFERRED).
- roof_elements.py `_front` (ROOF-1 pediment front) also counts a portal as an entrance (one line).

## 2. Results (LOCAL-MEASURED; full table DESIGN_GEN4.md 5; one build-look-fix round)
- Benchmark f-o3e-default-0000000043, north front: P1 portal 9.73 m over 2.56 bays, centred, 25 voussoirs, glazed;
  P2 6 columns (fix round; round 1 had 4), gap 0.15 m, 0.84 x storey 1, entablature; P3 5/5 storey-1 windows arched,
  4.47 m (GEN-1 3.68 m); P4 met (centre facet band is the stylobate); P5 5/5 balconettes; aedicules 2, consoles 2.
  M12 symmetry 0.73 m: NOT met (outer facets unpaired, planes 0.78 m apart > 0.6 m rule; pavilions 0.07 m).
- Triangles: benchmark 31,850 -> 33,075 (+1,225); max building +3,052; level 2,197,337 -> 2,208,156 (+0.49 %, met
  only after the fix round; round 1 +0.63 %); max tile +2.83 %: NOT met (bar 2 %).
- Collision per tile equal (dae.read_dae, 25 tiles, 438,320); Fells 1,168 domestic + 4 commercial layouts identical to
  TEX-1; Rotterdam demo35 without the flag `diff -rq` empty (HEAD tree vs final tree); `check --obstruction` exit 0,
  pass, 0 hits of 6,488, 3 wheel lines 0 gaps 0 steps; `check --zip` ok; no floating relief on any building.
- Tests: test_gen4 16 OK; fail-first on HEAD: 4 setUpClass errors (no `order` argument); gen1, tex1, demo29, demo10,
  fells6, roof1, demo12, fells4 OK (`<data>/build/tmp/gen4/tests_final.txt`). Full suite not run.
- Level: `<data>/out/gen4/o3e_fellspoint_13.zip` sha256 d146094e0308585b922adf76679e762a1567465e893bbb2e273d4390348827a2
  (167 MB). Build wall time (compile step, `<data>/out/gen4.build_timing.json`): 247.2 s (round 1 263.4 s).
- Got worse / still wrong: portal narrower than the hand read (13.3 m massing); entablature heavy; columns read as
  piers in flat shading (renderer); glass variants reshuffle on other walls of the 7 order buildings (fewer window
  draws; domestic unaffected); no cartouches, mezzanine, attic; 6 of 7 other civic fronts not evaluable from my views
  (cameras blocked); all 7 civic orders are INFERRED priors (Fells has no observed order facts).

## 3. Commands (repository root; D=<data>; script `$D/build/tmp/gen4/run_gen4.sh`, heavy steps under
`flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads, `python -I -B`)
```
$D/build/tmp/gen4/run_gen4.sh snap failfirst                  # HEAD vs working-tree snapshots; fail-first on HEAD
$D/build/tmp/gen4/run_gen4.sh snap build check zipcheck       # Fells o3e_fellspoint_13 (TEX-1 flags + --facade-order)
$D/build/tmp/gen4/run_gen4.sh ident_rot                       # Rotterdam demo35, no flag: HEAD vs working tree, diff -rq
$D/build/tmp/gen4/run_gen4.sh ident_rot_new                   # re-check the working tree against the kept HEAD build
$D/envs/py/bin/python -I -B $D/build/tmp/gen4/eval_gen4.py $D/out/tex1 $D/out/gen4 $D/build/tmp/gen4/eval2.json
$D/envs/py/bin/python -I -B $D/build/tmp/gen4/collision_check.py $D/out/tex1 $D/out/gen4      # (repo root)
$D/envs/py/bin/python -I -B $D/build/tmp/gen4/tri_breakdown.py $D/out/tex1/facade_layouts.json <fid> $D/out/gen4/facade_layouts.json
$D/build/tmp/gen4/render_gen4.sh $D/out/gen4 $D/build/tmp/gen4/render_gen4b $D/build/tmp/gen4/final   # renders + pairs
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_gen4.py
```
Outputs `$D/out/gen4_ident/` are deletable.

## 4. Files (uncommitted)
New: compiler/adapters/beamng/DESIGN_GEN4.md, compiler/tests/test_gen4.py, handoffs/GEN-4-{1,2,final}.md.
Modified: compiler/adapters/beamng/facade.py, build.py, run.py, roof_elements.py (one line), DESIGN.md (section 25).

## 5. Next (not done)
Tile budget (2.83 % vs 2 %): cheaper arched-window emission or an LOD for order relief; pairing of facets whose planes
differ by more than 0.6 m (a decision, not a tuning: needs a held-out case); wider portal needs the head-house massing
(G6); cartouches, mezzanine row; observed `order` facts from street photos for held-out civic buildings; in-game look.
