# EDIT-6-REREVIEW3 (Codex; written by the coordinator from the reviewer's hand-back, read-only sandbox)

**Verdict: CHANGES-REQUIRED** (fourth review of the footprint locality gate).
Verified fixed (LOCAL-MEASURED): explicit tree/building targets, ordered geometry, wedge assignment with shifted rows, near-endpoint relation masking, exact area.
P1 new: (1) feature-wide base-material change reaches far triangles and certifies (certify.py ~539; products_real.py ~96/140). (2) vertex sharing between a local face and a retained face changes a far triangle's crease normal and certifies (certify.py ~460; normals.py ~66).
P1 mutants: R04 (far wedge flags missing from order token) and R06 (segment order token dropped) are EXPLOITABLE, not redundant.
P2: false refusal when a far subsequence is empty (token shape differs). P3: relations compared as a multiset (order change passes).
Coordinator note: the gate tries to prove "nothing outside C changed" from a hand-written model of how the compiler encodes output; every round exposes another encoded dependency (indices, wedges, normals, materials). Per the owner-approved plan, footprint ops are shelved after this fourth failed review, not patched again.
