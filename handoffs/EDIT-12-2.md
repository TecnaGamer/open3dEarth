# EDIT-12 checkpoint 2
Done: DESIGN.md; M3-B extension (orientation, roof:angle, lidar ridge, roof_shapes tags|ops) in compiler/real/buildings_detail.py + scene_no.py;
roof_check.py (shell invariants); ops: schema set.roof (v2), merge roof_tags + OPS_NOT_ENABLED, api version rule; ops/roof_preview.py + /api/roof-preview + session.roof;
editor3d.js roof UI (roofshape entry field, select/pitch/rise/turn, server preview); tests compiler/tests/test_edit12.py (22 pass incl. mutants);
toy flag-off byte-identity vs git archive HEAD: same (features.arrow, visual.glb, collision, ownership, provenance, materials).
Fells window evidence: 385/424 (90.8%) area/box >= 0.80; only 3 have roof:shape tag.
Running: regression (test_ops, ui1, editor3d, edit9-11, m3b*) -> /tmp/e12/regress.log.
Next: fells_measure.py prep/compile (w0 clean-archive vs new byte identity; shapes gable/hip/pyramidal/shed; timing), report, screenshots (toy + Fells), SCORES.md, EDIT-12-final.md, fix DESIGN orientation text (roof:direction = ridge-90 mod 360).
