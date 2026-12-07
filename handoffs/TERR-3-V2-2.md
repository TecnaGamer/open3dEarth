# TERR-3-V2 checkpoint 2 (~50 tool calls). Not committed.
Scope addition (coordinator): fix R-TERR3V1 blockers first. Done in compiler/real/corridor_v1.py + scene_no.py:
1. CoreMap: continuous (s,t) via vertex angle bisectors (replaces nearest-point projection); zone/platform = mitred
   buffers (contour |t| = r); strip_fold reject; cores keep hw+rwmax+1 m from the region box (region_edge), never clipped.
2. Final recheck loop: final footprints recomputed after every restore, fresh STRtree, repeat until stable.
3. scene_no._corridor_receiving: terrain tiles and untreated roads/footways whose vertices lie in a zone get
   z_rule dtm_field+corridor_v1_ring, attr corridor_v1, corridor steps, width inputs when an OBSERVED stretch is involved.
+ width_record_ids in stretch report. Fail-first: 4 new tests failed on old code (bend 12.4 mm/mm, restored road 300 m2
overlap, clipped edge 0.18 m, touching missing); now test_terr3v1 23 OK, test_terr3v2 8 OK. Random multi-bend check:
max |dz|/d 1.24 (bank slope), boundary residual <= 6e-5 m.
Running: out/terr3v2/chain.sh (frozen = git archive HEAD 4066811 + my files): ber_v1f, ber_base, ber_v2_{w40,w50,lanes},
each compile+validate (flock 1800 s, timeout 1500 s, chain timeout 9000 s). Log chain.log.
Remaining: DESIGN_TERR3_V1.md note (fitted a,b INFERRED; fixes), tools/eval/terr3v2_compare.py (treated + city-wide +
clusters from reg4 15 m cells + receiving-surface provenance audit), product compare base vs reg4 and v1f vs ber_v1,
final handoff TERR-3-V2-final.md.

## update (~62 calls)
- DESIGN_TERR3_V1.md updated (fitted a,b INFERRED; CoreMap; region_edge; recheck loop; receiving provenance).
- Planning-only sweep (out/terr3v2/sweep/sweep.json, sweep_ring2.json): INFERRED treated m at dg 0.30: lanes 316,
  w50 554, w40 681 (of 16 414 m K/P parts); junction trim removes ~12 km, building ~2.7-3.2 km, structure 1.2-1.4 km
  BEFORE D_g is evaluated (only 0.86-1.42 km of cores reach the check). ring_max 2 m (planning only): w40 1482 m.
- tools/eval/terr3v2_compare.py + out/terr3v2/eval.sh ready; chain queued behind other agents on the heavy lock.
