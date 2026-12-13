# EDIT-27/29 final notes
EDIT-29 repaired EDIT-28 findings 2, 3, 5, 6, 7 (fail-first tests in compiler/tests/test_edit29.py); findings 1 and 4 are accepted residuals under the
threat model in GUARANTEE.md (a cheap literal byte scan of the GLB binary chunk was added for 1). Weak tests of the review (external-key test without
observation ids/GLB metadata; stage swap before the final inode check; road-name test mutating a building row) are noted, not rewritten here.
Labels: LOCAL-MEASURED for the test results; DEDUCED for the residual conditions.
