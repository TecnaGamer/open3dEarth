# KERB-2 final (2026-12-07, opus): kerb regressions root cause; default decision

Recommendation: kerbs stay OPT-IN. Do NOT make them the default (coordinator decision; nothing flipped).
Design note: compiler/real/DESIGN_M3T3.md section "KERB-2". Checkpoints: handoffs/KERB-2-1.md, KERB-2-2.md.

## Setup (LOCAL-MEASURED unless labelled)
- Work dir (not in repo): /home/tecnagamer/open3dearth-data/out/kerb2/ (frozen* = git archive HEAD 7351bc1 [+ patch],
  regions/rotterdam_slice1_int3_kerbs.json = committed rotterdam_slice1_int3.json + kerbs "dtm", kerb_blend_mm 750,
  kerb_band_mm 250, i.e. like-for-like with the current integrated default; chain.sh, raw/*.json reports, scripts
  valcmp.py table.py probe.py field_diag.py zdiff.py inst_clear.py rings.py cl_diag.py gate_diag.py).
- Earlier comparisons (M3-K k3, INT-1) used a kerb config WITHOUT refline/instances/roofs: not like-for-like.
- Base = REG-3 Rotterdam release 4bdb5d50 + its validate report. Each run below: one compile, 2 threads, nice 19, flock,
  load 1-2 (quiet).

| metric (Rotterdam) | base | flush | kfix | kvoid | kvoid2 |
|---|---|---|---|---|---|
| exact gate | OK | OK | OK (HEAD: ERROR 3) | OK | OK |
| failing subchecks | 22 | 22 | 22 | 22 | 23 |
| landing_steps failing ends / max mm | 0 / 47 | 1 / 67 | 1 / 67 | 1 / 67 | 1 / 67 |
| ground_under_elevated m2 | 29.6 | 53.7 | 53.7 | 51.6 | 51.7 |
| centreline lines failing | 54 | 61 | 65 | 73 | 76 |
| elevated_internal grade breaks | 17 | 20 | 20 | 18 | 18 |
| bridge_end grade breaks | 50 | 48 | 48 | 37 | 39 |
| drivable_slope features / m2 | 142 / 662 | 49 / 192 | 49 / 192 | 148 / 333 | 128 / 307 |
| road_road grade breaks | 4 | 1 | 1 | 3 | 6 |
| nonmanifold edges | 5 | 7 | 7 | 8 | 5 |
| sunk buildings | 4 | 5 | 5 | 1 | 1 |
| step_edge_closure / void_edges | 11 / 1 | 7 / 2 | 14 / 2 | 16 / 1 | 17 / 1 |
| ground holes / below floor | 499 / 273 | 497 / 245 | 523 / 6906 | 531 / 6553 | 527 / 7258 |
flush = all kerb groups forced flush (two-domain ground only, no walls); kfix = kerbs + instance fix (the code kept);
kvoid / kvoid2 = kfix + shared void fill (ungraded / default-graded) - REVERTED. Full table: out/kerb2 table.py.
Kerb build kfix: 241 kerb features, 7.88 km (5.31 km observed support), 39 observed kerb groups, h p50 108 mm.
Cost: kerb compile 935 s wall / 916 s CPU / 2.64 GB vs default 803 s / 747 s / 2.73 GB (+23% CPU; single runs).

## Root causes
1. RC1, gate blocker on the integrated config (FIXED). HEAD int3 + kerbs: OwnershipError, 3 DOUBLE_OWNERSHIP steep
   (tree|kerb x2, streetlight|kerb) on kerb G0599.170ade24...#kerb, RD (92321, 436323); gate_diag gives same-facing
   faces 17 mm apart. instances._site excludes sites by plan point-in-triangle; vertical kerb walls have no plan area
   (BGT lamp post 3 cm from the kerb line). Fix (compiler/real/assets/instances.py): Ground.kerb_tree / near_kerb
   (exact segment distance), _site reason "near_kerb" when the trunk is closer than KERB_CLEAR_MM (= PROXY_GAP_MM
   100 mm > gate T) to a kerb wall, PHYSICAL proxies only (sign / bench untouched), relocated like on_carriageway in the
   tree and registry paths (drop reason f"{cls}_{why}_no_site", same string as before for on_carriageway).
   Effect in kfix: gate OK, +4 relocated, 2 trees dropped (tree_near_kerb_no_site); streetlights unchanged (622).
   Default identity: rot_basefix (HEAD + this file, rotterdam_slice1_int3.json) vs REG-3: all 11 product files
   byte-identical (assets, bridges, collision, features, instances, ledger, markings, materials, ownership, provenance,
   visual); manifest.json differs only in code/config digests.
2. RC2, most "kerb regressions" are NOT caused by kerbs (NOT fixed; redesign needed). The flush build (no kerb wall,
   no kerb height) already has the landing FAIL, ground_under_elevated +24 m2, centreline +7, elevated_internal +3,
   nonmanifold +2 (building 1225), sunk +1; the drivable_slope / road_road "improvements" come from the same place.
   KerbTinField replaces the ground by two global TINs (a second terrain model):
   a. per-domain void fill: NW bridge carriageway node (-69.5, 360.5), both domains DTM void: G_C 3.12 m, G_R 5.38 m,
      default 5.45 m; synthetic fixture: |G_C - G_R| = 3.0 m at void nodes (test_kerb2 xfail);
   b. per-domain grading: landing point (-35.6, 388.3): default 6.70 m, G_R 6.11 m (observed node; that this causes
      the 67 mm landing step is DEDUCED, not traced);
   c. ground_z = G_C by membership in the carriageway SOURCE union, not by the emitted owner (probe.py at compose):
      111 rest/unowned vertices inside it disagree with their drape by > 1 mm (max 1.1 m, slice edge y = 436400 RD);
      snapped carriageway vertices just outside it read the band (max 112 mm).
   Two repairs of (a) were compiled and measured (kvoid, kvoid2): mixed, so REVERTED (table). This is the third repair
   round on this mechanism (M3-T3, M3-K, KERB-2) -> root-cause reassessment per AGENTS.md, no further patching.
3. RC3, holes_below_floor 273 -> 6906: validator plan-union artefact. 6387 of 6891 below-floor rings lie within 1 mm
   of a kerb wall, median width 1.6 um (kerb edge sides differ in z, so local-frame plan coordinates differ by um;
   mechanism DEDUCED). Counted below the floor, never FAIL. Validator owner may weld plan vertices; not changed.
4. RC4, centreline +4 beyond flush: 26 lines with new grade breaks; at every worst break a footway or verge lies within
   0.6 m (NWB line z sampled across kerb / band edges; no crossing data). Same as M3-K note.

## Recommendation for the coordinator
- Keep kerbs opt-in. Commit the instance fix (needed by any design with kerb walls; default byte-identical).
- Redesign before default: kerbs as a LOCAL edit of the ONE default ground (observed kerb groups only, inside their
  band; ground_z / every reader follows the emitted owner), not two global TINs. Acceptance: flush build byte- or
  validator-identical to default; then kerb build not-worse per subcheck except declared kerb effects. Fits decision W
  (one authoritative road/terrain mechanism) - schedule with TERR-3 when it resumes.
- Latent residual (default, not fixed, would change default bytes): instance exclusion uses 8 ring probes; 3 default
  proxies sit 2-21 mm inside the 0.3 m building clearance (inst_clear.py on REG-3). 0 near bank/abutment/portal walls.

## Files (uncommitted; coordinator commits)
- compiler/real/assets/instances.py (RC1 fix)
- compiler/tests/test_kerb2.py (11 tests: 10 pass + 1 expected failure documenting RC2a). Fail-first on HEAD code:
  near_kerb / boundary / gate-admissible / visual-only / no-kerb tests error or fail; void test 3.0 m > 0.02 m.
  Also OK: test_m3k, test_m3t3, test_m3t2, test_m3t, test_m3v, test_m3v2. Full suite NOT run (other agents have
  uncommitted edits in build.py / pipeline_real.py / native_bridge.py / native/).
- compiler/real/DESIGN_M3T3.md (KERB-2 section appended); handoffs/KERB-2-{1,2,final}.md.
- terrain_adaptive.py: changed for kvoid/kvoid2 and reverted (git diff empty).
- Not touched: ownership_exact.py, validate/policy.py, corridor/, tests/terr3/, markings/, default region configs.
