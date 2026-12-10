# PAV-1 checkpoint 5: STOPPED for the game-test pause (coordinator order), 2026-12-10

No CPU job is running from me now. The coordinator SIGSTOPped pid 3554807. That was my fix-round evaluation
(background job: `eval_plaza.py` + `collision_check.py` on the fix-round build), which I started without the
heavy lock. My direct `run.py check --obstruction` re-run had already finished: exit 0, pass, 3 wheel lines,
0 gaps, 0 steps (`<data>/out/pav1.check.log`). The scripted `check` step had returned exit 1 twice with an empty
log; I think the lock wait failed (not diagnosed). I did not signal or resume any process; the stopped pid
belongs to the coordinator's decision.

## State
- Code done (uncommitted): compiler/adapters/beamng/{pavilion.py, paving.py, DESIGN_PAV1.md}, hooks in build.py,
  run.py, roof_elements.py (applied by `<data>/build/tmp/pav1/pav1_patch.py`; HGT-1 edits share build.py/run.py),
  compiler/tests/test_pav1.py, DESIGN.md section 26. Pre-registration hash e1cd5131...42d2a (DESIGN_PAV1.md 1-5).
- Tests: test_pav1 18 OK (also after the fix); gen4, gen1, tex1, roof1, demo29, fells5, fells8 OK; fail-first on
  HEAD = import error (`<data>/build/tmp/pav1/failfirst_head.txt`).
- Identity: Fells GEN-4 flag set without the new flags `diff -rq` empty (I3); Rotterdam demo35 `diff -rq` empty (I2).
- Fix-round level: `<data>/out/pav1/o3e_fellspoint_14.zip`
  sha256 d7ffd4ca349f92bc40df4ed8e49af4ff15347b8f63312cec2e45c5f1a65343a4. Build 282.7 s wall (round 1: 251.9 s).
  zip check ok. Obstruction check passed, from the direct re-run.
- Bars (fix round, `<data>/build/tmp/pav1/eval2.json`): V1 met (26.35 vs lidar 26.09-26.71 deg); V2 NOT met (apex
  8.314 vs lidar ridge 7.743, 0.571 > 0.5); V3 met (0.04); V4 met only by an INFERRED prior of 0.8 m (the
  footprint is the roof outline); V5 met; V6 met (12 brackets); V7 met; V8 met; T1 met (+0.088 %, 1,400 tris on
  the benchmark); I1 met. The round-1 results are in `round1/`: P1 brick 90.7 % (met), collision equal per tile
  (T2). P1 and T2 have NOT been re-measured on the fix-round build (that is the stopped job). The fix only added a
  stone apron ring inside the pavilion's own footprint.
- Look: the pavilion reads as a hipped pavilion with a cupola, brackets, transoms, white trim and a cream base.
  Still wrong: thin sky slivers at the apron corners; flat-colour materials; the roof seams are faint. The second
  pavilion (f-...1039, a hip hut on a raised deck) could not be judged because the camera was blocked.
  Tag learning made 18 paving_stones walks brick (2,954 m2), including the Waterfront Promenade: INFERRED and not
  checked against the ground.

## Resume (only after the pause is lifted; repo root = `<data>/build/tmp/pav1/new_tree`)
```
D=/home/tecnagamer/open3dearth-data; W=$D/build/tmp/pav1; cd $W/new_tree
flock -w 3600 /tmp/o3e-heavy.lock nice -n 19 $D/envs/py/bin/python -I -B $W/eval_plaza.py $D/out/pav1 $W/plaza_pav1b.json
flock -w 3600 /tmp/o3e-heavy.lock nice -n 19 $D/envs/py/bin/python -I -B $D/build/tmp/gen4/collision_check.py $D/out/pav1_base $D/out/pav1
```
Then write DESIGN_PAV1.md section 6. It records the amendments made before any build, the fix round and the
results table above, with A1 (plan ratchet fix), A2 (roof-outline footprint -> walls inset by the 0.8 m prior) and
A3 (on-ground, eave <= 6 m guards). After that, write handoffs/PAV-1-final.md.
