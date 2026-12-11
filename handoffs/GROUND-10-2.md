# GROUND-10 checkpoint 2 (after ~63 tool calls)
Done: Step 1 (handoffs/GROUND-10-1.md): root cause = the flare's kerb-line edge is a linear 0->hs taper between different owners; exact gate needs
dz==0 (identical vertices) or >=51 mm along a seam (I-SEAM). Step 2: research/places/ground10/DESIGN.md (seam rule, three face groups C/Fl/margin, lip FLOOR 52 mm).
Code (uncommitted, opt-in only): compiler/real/kerb_osm.py (flared_frame returns 5-tuple + flare triangles reaching 0.5 m behind the kerb line;
flare_groups(); KerbField: flare_mask, ret_f, ramp_z_for (central, flush), flare_z_for (lifted plane, floor 52 mm), walls() rewritten: shared
building clearance for flare wedge + returned walls (flared only), I-SEAM fail-closed checks), compiler/real/scene_osm.py::_kerb_ramp (3 groups),
compiler/tests/test_ground9.py adapted (9 OK).
Evidence: ramp-only compile (out dir in scratchpad c10r, harness dbg_own.py dumps claims): flat/flat conflicts 110 -> 0 (I-SEAM works).
CORRECTION (LOCAL-MEASURED): the 26 steep conflicts were from a stale pickle (written only on failure). The ramp-only compile passes the unchanged exact gate
(release 5f09118b...), CLI run included. Corners-on (ground10 region) fails with ONE footway/kerb steep DOUBLE_OWNERSHIP (see GROUND-10-final.md).
Next: Step 3 pipeline on ramp-only.
