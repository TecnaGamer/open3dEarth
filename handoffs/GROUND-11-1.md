# GROUND-11 checkpoint 1 (paused by coordinator, PC pause protocol; no process of mine running, no pids to stop)
Labels per AGENTS.md. Private zone not touched. No repo file changed yet. Scratch scripts: session scratchpad g11/ (g11a.py, dump_k.py).

## Step A1: the single corner conflict traced (LOCAL-MEASURED, from out/ground10c failure dump own10.pkl and an in-process KerbField dump)
- Pair: footway way/1387509596 (owner ...289) vs kerb wall way/192573104#kerb (owner ...499), steep/steep, local (228.4..230.4, 210.7).
- Footway triangle is xy-degenerate: three vertices collinear on the kerb line at local x 228.363, 230.175, 230.362 (z 6.054, 6.186, 6.145), i.e. a vertical sliver of the footway
  lying in the plane of the kerb wall (wall: 6.081/5.990 bottom, 6.104/6.145 top). The wall top at x=228.363 is ground+114 mm, the footway vertex is ground+64 mm.
- Cause: with corner rounding on, the fillet piece is given to side-street way/292816567 (kerb h 0.114) and adds a straight kerb segment (k index 15189, 1.8 m) that is
  COLLINEAR and OVERLAPPING with the main-street way/192573104 kerb segment (h 0.064, 15190, 2.0 m). Two kerb segments of different owners and different h share the
  same line. KerbField.offset() takes the nearest segment (query_nearest all_matches=False); at points within about 0.5 mm of both (lattice noise) the winner flips, so
  rest_z(x,y) is NOT a function of the point on that line (0.114 for the wall end, 0.064 for the footway vertex). Wall tops and footway vertices then differ by 50 mm:
  the seam rule's "one height per seam vertex" is violated. In the ramp-only build this segment does not exist (corner not rounded).
- Invariant violated: I-SEAM one-height rule (surface vertices and wall endpoints use ONE function of the point); precondition: kerb segments of different h must not overlap.

## Proposed ONE targeted fix (not yet implemented; needs compute to validate)
Fail closed in round_corners (kerb_osm.py): after forming fillet F for a corner, accept it only if its boundary does not run collinear-and-overlapping (>= 0.2 m within 5 mm)
with the boundary of ANY OTHER car way's carriageway (the fillet leg lies on the main kerb line, which is another way's boundary). Otherwise the corner stays sharp and is counted
`sharp_seam` (extra sharp corners recorded against CB3, already accepted as missed). Alternative if too many corners drop: fillet owner = the way whose kerb line the closing edge lies on.
Default off identity untouched (code only inside round_corners, gated by corners_enabled).

## Remaining steps (blocked until coordinator sends 'resume')
1 implement fix + test (compiler/tests/test_ground9.py: invalid fixture with overlapping segments), 2 new region fellspoint_place3_ground11.json (copy of ground10.json), out/ground11/
   chain: compile, remap, pav, roof, build, check --obstruction, check --zip, det, identity (Fells release, Rotterdam demo35, ramp-only == level 24), budget (build/tmp/ground10/tiles10.py),
   score CB1-CB5 + RB in research/places/ground11/SCORES.md, renders (2-3 corner sites, top-down + 4 street angles, list8.py filter) to out/ground11/render/.
   Scripts to copy: build/tmp/ground10/run_ground10.sh (change OUT/region), ident10.sh, score10.py, tiles10.py.
3 Part B diagnosis (RB1/RB2 steepness, RB7 cluster cap diagnostic) after A.

## Addendum (coordinator request): dark seams in the level-24 game test (read-only mesh analysis of out/ground10/compile release, light, niced)
Sites map to ramp features by local xy = game xy (0.6-2.4 m): ramp01 = way/1451448531#ramp0~4, ramp02 = way/1451448543#ramp0~2, ramp04 = way/1234274303#ramp5~2, ramp07 = way/1164771306#ramp1.
ramp03/05/06/08 are plaza paving (not ramps; same finding as the tester).
LOCAL-MEASURED results over the whole release:
- No gap at vertex level: 0 of 7509 returned-wall (ramp #kerb) vertices fail to coincide exactly (ECEF quantum) with a vertex of their ramp feature (both top and bottom);
  50507 of 50535 kerb-wall vertices coincide with a road/footway/terrain vertex, the 28 exceptions are on 22 ordinary way kerb walls, none on ramps.
- No inverted walls: 1235 of 1271 ramp returned-wall triangles face the lower surface (probe +-2 cm along the normal), 33 probe outside, 3 face the higher side (3 triangles, on 3 ramps, not the dark lines).
- Walls are thin: returned-wall triangles at a single-site ramp (way/1164771306#ramp1) are 0-10 mm at the crease far end, 52 mm lip at the road end, 150 mm where the central group meets the margin.
Cause (DEDUCED from the above plus the images): the dark seams are NOT holes. They are the vertical wall faces of the opt-in flare design (C|Fl crease returned walls, the 52 mm lip wedge, C|margin 150 mm returns),
rendered with the dark kerb_step granite material and seen at a grazing angle (the 07b black bands run exactly along the crease lines from the kerb to the walk). Faces are present and watertight at vertex level.
Proposed small fix (not applied; needs compute to re-verify): give the ramp-owned returned walls (features `<ramp key>#kerb`) the walk material (sidewalk/paving of the ramp surface) instead of kerb_stone,
or stop emitting returned walls shorter than 60 mm at a crease; only the opt-in ramp path (scene_osm._kerb_emit, key contains '#ramp'); changes the ramp-only output (material only), so it needs an amended identity label
("ramp-only identical to level 24 except material of ramp returned walls"). Residual real defect, unfixable under I-SEAM: the 52 mm lip (a true flare has none).
RB1/RB2: not yet isolated (needs in-process triangle attribution by group C/Fl/margin/cap, ground reference = carriageway plane; script to write after 'resume'). Existing numbers (SCORES.md): 7.2 of 10.7 m2 over-limit area is in merged clusters
(max-over-frames creases), 2.0 m2 at the walk cap, 0.8 m2 slivers. RB7 cap diagnostic (ramp_cluster_max_m2 raised, 2 sites): needs a compile, pending.

## Code edits made while paused (text only, NOT compiled or tested; no compute run)
1. compiler/real/kerb_osm.py: TIE_M = 3 mm; KerbField.offset(): only when corners_enabled(P), a point within TIE_M of several kerb segments takes the MAX kerb height among them
   (root cause of the corner conflict: nearest-segment tie decided by lattice noise). Replaces the proposed "stay sharp" fix with a field fix (deterministic; one height per point).
   Fallback if the gate still fails: keep corners sharp (stop rule, report; no second round).
2. compiler/real/scene_osm.py::_kerb_emit: returned walls of a FLARED ramp get material "paved" (walk), not "kerb_stone" (owner decision: ramps use the sidewalk materials).
3. compiler/adapters/beamng/build.py::_add_feature_visual: class-kerb features whose material id is o3e.mat.paving_block skip the stepped-kerb wall look (so ramp returned walls draw with the walk material).
   Note: they get the registered paving_block material, not the road-look sidewalk decision (surf is keyed by footway feature id); check visually after resume.
Identity label amended (before scoring): ramp-only output vs level 24 is intentionally different in the material of ramp returned walls ONLY (geometry, collision, ownership identical); to be verified by diff of positions/triangles.
New deliverable on resume: level 25 = ramp-only + wall material; corners-on (fellspoint_place3_ground11.json) as second build only if clean.
