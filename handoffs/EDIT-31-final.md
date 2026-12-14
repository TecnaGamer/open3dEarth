# EDIT-31 final
Done: reproduced both refusals; z_rule gate fixed (privacy.zrule_ok); fresh Fells window built at open3dearth-data/edit31fells and served; browser drive passed (select building, height 18 m, save, auto-compile, Final).
Details: research/places/edit31/NOTES.md. Tests: 210 passed (the 10 required files + test_edit31). Nothing committed.
Files: compiler/ops/ui/privacy.py, compiler/tests/test_edit31.py, compiler/tests/fixtures_edit31/real_node_strings.json, research/places/edit31/{NOTES.md,drive.mjs,shots/}.
Residual: building values outside ZRULE_PARAM refuse a compile (fail closed). The old ui1fells/out CURRENT is an ops-pinned release and stays unservable with the unpinned window region (by design).
