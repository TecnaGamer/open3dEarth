# EDIT-25 SCORES

Evidence labels: LOCAL-MEASURED unless stated.

## Fail-first (old behaviour measured, then the new code)
| property | old code | EDIT-25 |
|---|---|---|
| release with ONLY an extra Arrow schema-metadata key naming a denied id | `Seal.check_release` ACCEPTS; `pf.read_features_arrow` reads it | `build_package` refuses; `scan_package` refuses a package carrying it (also: approved key with denied value, field metadata, batch custom metadata) |
| `straße-9` denied vs text `strasse-9` | `privacy.Denylist.text_denied` False | `FoldedDenylist` True both directions (zero-width, full-width spellings too; `strasse-90` not matched) |
| declared accessor max off by 1e-10 relative (float32-equal) | `Seal.check_release` ACCEPTS | `exact_bounds_problem` refuses (float64 equality) |
| coastline id of an out-of-window way, on no denylist | reached the sea feature attribute (EDIT-23 finding 1, measured by the reviewer) | `sea_polygon_ways` contributors only; `coastline_ways` dropped from the package; the id is in no package byte; scanner refuses it under any attribute name unless it is a package external key |
| scope file location during a UI compile | `<out>/_ui_compile/<job>/snapshot.ops.jsonl.scope.json` (test fails on a git-archive HEAD copy) | `<data-root>/.o3e-scope-<rand>/` mode 0700, outside `<out>`, removed + verified before the terminal status; fails the job if not removable |
Run on a `git archive HEAD` copy with the new test file: test_f2_scope..., test_a_scratch_that_cannot_be_removed..., sea provenance FAIL (3 of 4 selected; the "child dies" case passes there too because the old job dir was dropped whole).

## Byte identity of ordinary compiles (clean `git archive HEAD` vs working tree, same data root, `compile-region`)
| region | profile code path | product files |
|---|---|---|
| fellspoint_place3_pier1 | generic | assets.glb collision.o3col features.arrow instances.arrow ledger materials ownership provenance visual.glb: IDENTICAL |
| rotterdam_slice1 | NL | collision features ledger ownership provenance visual.glb: IDENTICAL |
| bergen_slice1 | no (uses the changed sources_no/scene_no) | same set: IDENTICAL |
manifest.json differs ONLY at /adapter/version/code (the digest of the compiler sources, which changed) in all three. (No region of these has an out-of-window coastline; their `coastline_ways` is unchanged.)

## Tests
test_edit25.py: 13 tests. Required set (test_edit15, 19, 21, 25, test_ui1, test_rules_coverage): 128 passed (198 s).
Adversarial self-review: the scanner trusts `privacy.check_glb` for GLB structure (frozen file); `scan_package` does not verify that inputs' digests match any
data on disk (identity of the window is the claim, not re-derived); the DROP_ATTRS list is a closed enumeration of KNOWN id-bearing attributes (residual in DESIGN.md).
