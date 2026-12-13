# EDIT-6 round 3 checkpoint (implementation agent)

Done (code, local, uncommitted): certify.py comparator redesign (full release identity (source_id, key): indexing, duplicate refusal C0-identity,
exact target identities, relation endpoints by identity, class as a compared field C0-class; encoded far-order check C5-order; non-finite check
C0-domain), exact.py (numeric domain DOMAIN_M, DomainError, dedup of repeated vertices, zero-length-edge guard, all decisions rational, GEOS only
for diagnostics), merge.py (bsrc, target identities, raw feature lists into certify, DomainError -> OPS_BAD_GEOMETRY), cli_footprint.py preview.
Tests: TestRound3 + 3 planted tests in compiler/tests/test_footprint.py. Mutants: 68 in <data>/build/tmp/edit6/mut_list.py (mut2.py = head+list+tail).
Evidence so far: test_footprint passes; the first order check (local runs collapsed) failed on a real tile re-mesh (local triangles interleave with far
rows), so only the far SUBSEQUENCE is pinned (LOCAL-MEASURED on the toy fixture).
Remaining: P0 gate re-run (p0run3.py -> p0_gate3.jsonl, started under the heavy lock), 68 mutants, identity (ident.sh prep, compile, rot), full suites,
docs (DESIGN_ADDENDUM 5c, SCORES, EDIT-6-final), check_public_text, 8-line report. No commit.
