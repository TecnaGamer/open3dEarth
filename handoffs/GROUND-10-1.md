# GROUND-10 checkpoint 1: root cause of the ramp-only ownership failure (STEP 1)
Labels per AGENTS.md. Private zone not viewed. Nothing committed.

## Method (LOCAL-MEASURED)
Re-ran `compile_region` for fellspoint_place3_ground9r.json (corners off, ramp_shape flared) with the exact gate wrapped so the claims
were dumped on failure (scratch scripts dbg_own.py / an_own.py / an3.py / an4.py in the session scratchpad; no repo change).
The gate's report has 111 errors (the CLI prints the first 50): 86 footway/road + 24 road/footway flat (110) and 1 kerb/building steep.
Every one of the 110 flat pairs is (a kerb_ramp feature `...#rampN` footway) x (a carriageway way, class road): 110 owner pairs, 0 others.

## What the conflicting faces are
Re-derived in the gate's own integer frame V (exact positions of the shipped quanta). 2139 positive-area overlap pieces between flat
triangles of those pairs; 180 of them are conflict pieces (dz range meets [-50, 50] mm), in all 110 pairs. In every conflict piece
dz = z_ramp - z_road runs from exactly 0 at one end to 50..176 mm (= the kerb height hs of that site) at the other (buckets (0,75) 51,
(0,50) 29, (0,150) 25, (0,100) 19, (0,125) 19, sign-flipped for the road/footway order). Overlap area per piece: median 2.5 mm2, max 13.8 mm2
(a sliver about 10-20 micrometre wide along the edge, 1-2 m long).
Worked example (ramp0 of a way/1017844034 cluster vs way/773568586): ramp triangle (201.6249, -211.4893, 1.8433) (201.2616, -210.2794, 1.8995)
(200.8777, -210.7464, 1.8999) m and road triangle (200.8777, -210.7463, 1.7499) (200.6210, -211.5071, 1.7498) (201.6249, -211.4893, 1.7582):
they share the kerb-line edge; the ramp edge ends are 85 mm and 150 mm above the road, i.e. the FLARE WEDGE edge along the kerb line.

## Why a sliver exists at all, and why 23 passes
The shipped quanta are ECEF integers; a point at the same local (x, y) but another z rounds to a different quantum, so two faces that "share"
a kerb-line edge but have different heights at its ends overlap by a ~10 um sliver. The gate is exact (no area floor): a sliver counts as a
positive-area overlap piece. Then the piece's dz range decides: dz >= 51 mm everywhere = stacked (the kerb-wall case, 60 mm kerb minimum);
dz == 0 at identical 3D end vertices = no sliver at all (flush share, level 23 central ramp). Any edge with 0 < dz < 51 anywhere = conflict.
Level 23 never has such an edge: kerb-line edge is either flush (both ends 0, same 3D vertices) or full kerb height (wall, both ends >= 60 mm); its
sides are vertical returns between OTHER-owner pieces (ramp vs walk, same owner for ramp+margin) ...
GROUND-9's flare makes the kerb-line edge of the flare triangle a LINEAR TAPER 0 -> hs between two lattice vertices: the interval of the edge where
dz < 51 mm (the first 51/hs of its length, 0.5 m of a 1.5 m flare at hs 0.15) has positive-area sliver overlap with the carriageway face.
GROUND-9's "snap a vertex under 51 mm to 0" cannot help: the problem is the interior of the edge, not its end vertices. (DEDUCED from the 110/110
pairs all having dz range [0, hs], plus the exactness of the gate.)

## Invariant violated (ONE root invariant)
I-SEAM: for every pair of flat faces of DIFFERENT owners that share an edge (a seam), along the whole shared edge either dz == 0 with identical
3D end vertices (flush), or |dz| >= 51 mm at both ends (raised, realised by a wall). Heights between 0 and 51 mm on a seam edge are not
representable. GROUND-9's flare height field gives the carriageway/ramp seam a continuous 0 -> hs taper, which violates I-SEAM along the whole
flare kerb line by construction. Hence also GROUND-9's round-2 failures (corner rounding moved kerb lines into the deficit field, same invariant).
This is not a quantisation bug and not a missing snap; "more patching" (snap, min rise) can only move the tear to another place.

## Other pair (ground9r): 1 kerb/building steep (owners 263 / 1530): see GROUND-10-2.md (treated after the seam).
## Exact continuation: STEP 2 design in research/places/ground10/DESIGN.md: lift the flare plane so its kerb-line edge starts at the 60 mm kerb minimum
(raised join) and realise the 60 -> 0 difference to the flush central plane as a returned wall on the crease (same-owner, tapering wedge).
