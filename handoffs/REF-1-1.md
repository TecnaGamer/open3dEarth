# REF-1 checkpoint 1 | prototyper Claude Opus 5.5 | 2026-12-03 | nothing committed/staged

Done: read DESIGN_M2a/2b/2c, handoffs/M2-c-3, VALIDATION_BASELINE, pointcloud.py (DeckFit: z(s,t)=a(s)+b(s)t+c(s)t^2 on
an axis = elevation + crossfall + lateral shape), validate/{landing,artifacts,run}, ownership_exact API (validate(claims,
crossings, frame) on int64 ECEF quanta; Claim(owner, class, positions_q, triangles)).
BNE read-only survey (Explore/Sonnet sub-agent) returned: MIT "Copyright (c) 2026 TecnaGamer"; Clarabel Apache-2.0
used by profile_qp.rs; NO superelevation/crossfall(s)/clothoid/OpenDRIVE model in BNE; QP vertical profile (prof.rs,
profile_qp.rs), lane width functions t_k(s)=anchor-cumsum(w) (net.rs/lanes.rs), shared-row strip meshing (part.rs),
deck end Hermite blend + skew (decks.rs, skew.rs), end correction linear in s (endmatch.rs). To be written to
research/BNE_REUSE.md.
Site survey (rot_a5): all Erasmusbrug deck pieces (main + ramps, 2423/2424 down to 3.5 m at the SE ramp) carry ONE fit
group deckgrp-710e805d5ce2 on ONE axis (NWB 601435887); ramps diverge from that axis (c t^2 over wide t).
Env: no scipy/matplotlib in venv (numpy, shapely 2.2, pillow, rasterio, trimesh, manifold3d).
Plan: compiler/real/refline/{__init__,core,mesh,evaluate}.py + compiler/real/DESIGN_REF1.md; work dir
/home/tecnagamer/open3dearth-data/build/tmp/ref1; outputs out/ref1.
Continuation: build refline per NWB wegvak / NVDB centreline; profile from PC-1 a(s) + level-0 road mesh pins; crossfall
b(s), shape c(s); strip mesh with shared joint row; evaluate with validate.continuity samples, gate on window claims.
