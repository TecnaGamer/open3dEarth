# EDIT-6 round 4 checkpoint
Done: certify.py index-free comparator (canonical_far, wedge_flags, strict C4 relations, exact as_x area, C0-wedge); merge.py explicit target identities (Ctx.vsrc, Ctx.tree_new); fixtures per REVIEW3 case; mutants R01-R12 (R04 R06 argued redundant, not proven); tests 194 pass; P0 41 builds 38/1/2, relations equal, no C5.
Failed attempts: first tree-target identity used the veg source only; fp16 failed because a layer-created tree has the ops input as source (fixed with tree_new).
Remaining: identity checks result (build/tmp/edit6/ident4.log, ident_compile.txt, ident_rot.txt), check_public_text.py.
