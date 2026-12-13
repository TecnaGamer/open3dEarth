# EDIT-27 SCORES

Parent d0214fd. New tests: compiler/tests/test_edit27.py (25 tests). Updated expectations in compiler/tests/test_edit25.py (arrow no longer byte-equal to the
source: it is the public projection; sub-ULP source now REGENERATED to the honest bytes; the id/attribute tests use allowlisted attributes; the old test
that accepted an attribute naming a packaged way/N now refuses it). LOCAL-MEASURED.

## Fail-first (test_edit27.py run against `git archive d0214fd` + the new test file)
21 failed, 4 passed in 30 s. The 4 that pass on the parent are regressions that must keep holding (blocked cleanup fails the job, done after cleanup,
non-empty destination refused untouched, export publishes). Failing on the parent: GLB normal-buffer mutant, unused accessor, GLB string rule (6 findings
map: 1), Norway identifier attributes / road-name typing / denied-id spellings / typed external keys / unknown class (2), manifest pinning / input digest /
observation ids / loader->scene->export with only an out-of-window way varied (3, 5), the five publication-race tests (4), scratch ordering / private
inode clone / output tree containing the denylist / `skip_inodes` (6), CLI help (docs).

## Full run after the change
see handoffs/EDIT-27-final.md (test_edit15, 19, 21, 25, 27, test_ui1, test_rules_coverage).

## Corpus sweep (LOCAL-MEASURED)
Every features.arrow under ~/open3dearth-data/**/releases (802,063 features, 23 classes, 29 sources, Bergen, Fells Point, Rotterdam, toys): 0 unknown
classes, 0 external keys outside the registry, 0 allowlisted attribute values failing their typed rule (after two rounds of widening the character
classes: Unicode letters, '@', '+', '#rrggbb', numeric range lists).

## Byte identity of default compile output
compiler/real/{sources_no,scene_no}.py were NOT edited in this task (the sea list / NVDB projection were not needed, see GUARANTEE N2/N5), so the
default compile output of Fells pier1, rotterdam_slice1 and bergen_slice1 is unchanged by EDIT-27 by construction. The other uncommitted changes in
compiler/real (pipeline_real.py: TERRAIN-3) are not mine and were not compared.
