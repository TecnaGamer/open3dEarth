# EDIT-6 FINAL: SHELVED (after review round 4)
Footprint ops are shelved (REVIEW4 CHANGES-REQUIRED; owner-approved plan: no more patching). Saved in research/places/edit6/deferred/ (README: status, reviews, open findings, why, future design). Live tree: HEAD schema/bind/merge/test_ops plus the licence-set normalisation in merge.py; certify/exact/cli_footprint/test_footprint removed; UI notice says shelved (deferred); cli.py and api.py (UI-1) unchanged. Nothing committed.
Verification: Fells pier1 release (diff -rq of releases) and Rotterdam demo35 BeamNG build (diff -rq of output trees) are byte-identical to a clean HEAD archive plus the live files (diffs empty, exit 0); test_ops, test_ui1, test_editor3d 111 pass.
Older rounds follow below for the record.

# EDIT-6 final (after review round 4)

Round 4 (REVIEW3.md, CHANGES-REQUIRED: 4 P1, 1 P2) answered by an INDEX-FREE comparator (DESIGN_ADDENDUM.md section 5d): triangles by dereferenced coordinates plus per-triangle wedge flag, first-appearance sharing labels, ordered far vertices and segments, any relation change is C4, explicit tree and building target identities from the producer side, exact rational area in as_x.
Evidence: tests 194 pass; mutants R01-R12 (R02 killed after an added test; R04 and R06 survive, argued redundant, not proven); P0 41 builds 38 at R=0, 1 at R=1, 2 never, relations equal in all 41, no C5. Identity result in the final report. Nothing committed.

# EDIT-6 final (after review round 3)

Round 3 (REVIEW2.md, CHANGES-REQUIRED: 2 P1, 3 P2, 1 P3) answered by ONE comparator redesign (DESIGN_ADDENDUM.md section 5c): certify.py compares records under
full release identity (source_id, key): duplicates refused before indexing (C0-identity), targets and relation endpoints resolved by identity, class a compared field;
C5-order pins the far vertex and triangle SEQUENCE outside C (local rows may interleave: a real tile re-mesh does); C0-domain for non-finite vertices. exact.py: stated numeric
domain (finite, <= 1e8 m, DomainError), repeated vertices dropped and zero-length edges skipped, every decision rational, GEOS only selects envelopes. merge.py: raw feature
lists into certify, full target identities, DomainError -> OPS_BAD_GEOMETRY, building-input source id (plan-only stubs without inputs keep working).
Evidence: tests 188 pass (86 footprint, 73 ops, 29 ui1); mutants 68: 67 killed, 1 equivalent survivor N62 (grid tolerance; argued, SCORES.md); P0 41 builds recounted from the log:
R=0 38, R=1 1, never 2 (37 was a miscount), no C5 in real builds; identity: Fells pier1 release and demo35 trees byte-identical to a clean HEAD archive.
Residual: a far row's absolute index shifts when local rows change in number; attrs of K/T features may differ freely (wedge ranges live there); toy-sized fixtures; small P0 sample.
Owner decisions unchanged from round 2 (snap or `allow`; combine_prov fix in compiler/real is the coordinator's call). Nothing committed.
