# EDIT-6 footprint ops: SHELVED (kept for the record, not part of the live tree)

Status: SHELVED after the fourth review (CHANGES-REQUIRED). Nothing here is imported by the compiler. Live ops are height, levels, roof colour,
tree and attribute ops plus review-mark and note; the schema answers OPS_FOOTPRINT_DEFERRED for building.add, building.replace, building.delete.

## What is here
- certify.py, exact.py, cli_footprint.py, test_footprint.py: the full footprint implementation (recompute-and-certify locality gate, rational exact kernel, preview CLI, 92 tests).
- footprint_and_related_hunks.patch: `git diff HEAD` of schema, merge, bind, cli and test_ops at shelving time (applies to the HEAD of that day; cli.py hunks are the UI-1 api.py migration, NOT footprint, and stay live).
- live_files_with_footprint/: complete copies of those files (and test_ui1.py) as they were with footprint enabled.
- Reviews: research/places/edit6/REVIEW.md, REVIEW2.md, REVIEW3.md, REVIEW4.md. Design: DESIGN_ADDENDUM.md (sections 5b, 5c, 5d), SCORES.md.

## Open findings at shelving (REVIEW4)
P1: a feature-wide base-material change reaches far triangles and certifies; vertex sharing between a local face and a retained face changes a far triangle's crease normal and certifies; mutants R04 and R06 (far wedge flags and segment order tokens) are exploitable, not redundant. P2: false refusal when a far subsequence is empty. P3: relations compared as a multiset.

## Why shelved
The gate tries to prove that nothing outside the influence set changed from a hand-written model of how the compiler encodes its output. Each review round found another encoded dependency (indices, wedge ranges, normals, materials). Four rounds, same root cause; further patching was ruled out by the owner-approved plan.

## What a future design must do
- Not model the encoding by hand. Either recompile both versions and diff the FINAL released artefacts canonically (per-primitive content from the released bytes, not scene objects), or make locality structural (an edit rebuilds only its tiles and the rest is byte-identical by construction, proven by content hashes).
- Treat any derived quantity (normals, creases, materials, wedge ranges, order) as part of the compared output, never as something to be reasoned about.
- Keep: exact integer geometry for the op itself (schema geometry checks, rational kernel), explicit full identities (source_id, key) for targets, fail closed on anything not provably equal, one fail-first fixture per reviewed case, the 41-case real P0 window set (38 at R=0, 1 at R=1, 2 never).
