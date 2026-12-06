# BRG4-S2b-1 checkpoint (Sonnet 5.5, 2026-12-06). Labels LM/D/H. Nothing committed.
## Done
- Attribution scripts in out/brg4s2b: feat.py (feature index of a release), attrib.py (diff validator findings by feature key), run1.py/run2.py (harness on base.pkl, 12 s), a1-a5 probes.
- ROOT CAUSE (LM): unit line s=0 end starts ~7 m INSIDE the Floeyfjellstunnelen Sor plan (vegnett continuation passes the portal; tunnel bore/road/portal0 plan). NVDB Z there = 7.1-7.6, DTM samples (25 vs 6 NVDB per 5 m) = 13.9-14.6 (hill over tunnel/portal headwall) -> fit z(0)=14.36, z(10)=9.5, z(20)=8.0 (30% grade); approach surface crosses the bore roof (12.1 m) -> tunnel_cover -0.29, portal_steps 2.4 m, portal_cut_closure. Other 6 nvdb/dtm bins s>=20: residual <=0.02 (fit OK).
- Mechanism (generic): trim the outward continuation where it enters a tunnel plan (bore/road/portal). Code: scene_sites.tunnel_plan_union + trim_at_tunnels, switch spec.trim_at_tunnels (default off => default path unchanged); new region bergen_slice1_brg4b.json (brg4 untouched = preserved failed artifact).
- Harness (LM): start z 7.52 (was 14.36), approach top z 10.48 (was 15.19), carve cells gone, window gate OK, stale_crossings 1 (was 3).
- Full compile running: out/brg4s2b/chain.sh -> out/brg4s2b/ber (log chain_ber.log, pid in chain.pid).
## Remaining
- validators diff vs reg3 and vs brg4s2 (use out/reg3/valcmp2.py, brg4s2b/attrib.py with new release path), attribution table, tests (chain_units/stale_crossings red-first + trim_at_tunnels), DESIGN note, final handoff.
- Open: road_road_steps/void_edges/kerb_steps at unit approach ends and the 804742 node: neighbour roads conformed onto the unit surface where NVDB Z (9.1) and DTM drape (7.3) disagree -> cliffs (grade break 4.1 = vertical sliver). Separate mechanism (conform taper); not touched.
