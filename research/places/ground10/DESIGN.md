# GROUND-10: one authoritative seam rule for road, walk, ramp and kerb-wall heights (opt-in, redesign of GROUND-9 section 2)

Labels per AGENTS.md. Bars: research/places/ground9/BARS.md (hash in BARS.sha256, 31fa88bb...; amendments 1-2 stand; none relaxed here). Root cause:
handoffs/GROUND-10-1.md. Private zone: not viewed, rendered or described.

## 1. Root invariant (LOCAL-MEASURED cause, DEDUCED rule)
The exact gate is exact: two flat faces of different owners that share an edge overlap in a sliver of about 10 um (different z => different ECEF
quantum), and a positive-area piece whose dz range meets [-50, 50] mm is DOUBLE_OWNERSHIP. Therefore on every seam edge between two owners:
**I-SEAM: either dz == 0 at identical 3D end vertices (flush: no sliver), or |dz| >= 51 mm at BOTH ends (raised: dz is affine, so the whole edge).**
GROUND-9's flare lifted the ramp edge along the kerb line linearly from 0 to hs: 110 of 110 conflicting owner pairs are exactly that edge.

## 2. THE seam rule (replaces: the GROUND-9 continuous flare height at the kerb line, the `ramp_z` / `rest_z` split for walls)
The kerb line (carriageway/non-carriageway boundary, `KerbField.kA..kB`) is the only road-walk seam. Its height above the carriageway is a function
S(edge) with values in {0} U [FLOOR, hs], FLOOR = 52 mm (gate 50 mm + 2 mm), and ONE rule per edge class, used by BOTH the draped surface vertices
and the wall end points (the wall is built from the same function value, not recomputed):
  - central flush ramp group (|v| <= a): S = 0 exactly, carriageway-edge vertices of that group are lattice-exact 0 (as level 23);
  - flare group: S = min(o, FLOOR + (hs - FLOOR) * (|v| - a) / f)  >= FLOOR on the whole edge (a raised join; the wedge wall is a quad whose ends are >= FLOOR);
  - everything else (ordinary walk): S = o (kerb height, >= 60 mm, as before).
The ramp feature has three face groups, each with ONE height function: central C (flush, plane sr*d), flare Fl (lifted plane, slope (hs-FLOOR)/f = 0.06
at hs 0.15), margin (rest_z). Group boundaries are partition lines (creases are the C|Fl boundary). The C|Fl and C|margin height differences
live INSIDE one owner (ramp feature); they are emitted as returned walls (kerb class) that taper to exactly 0 at the far crease end (tip snap as GROUND-5).
Consequence (honest): the gate forces a lip of FLOOR = 52 mm at the start of each flare (P0), tapering to 0 along the crease; a real flare has no lip.
Level 23's side returns were up to 150 mm, so this is smaller, but it is not a flush flare. I-SEAM cannot represent the real one.
Fail closed: after the groups are formed every kerb-line edge of ramp faces is checked: C edges both ends 0, Fl edges both ends >= 51 mm, else AdapterError
(no silent repair). Flare wedge walls and returned walls obey the same 0.1 m building clearance as ordinary kerb walls (`kerb_wall_clear_mm`):
GROUND-9 let them bypass it (the 1 kerb/building steep error).

## 3. Failure cases and handling
cluster overlap (min over sites; Fl = union(T) minus C so a point belongs to exactly one group; flare function >= central function everywhere, so a returned wall is never inverted);
kerb line off the frame axis (central group kerb vertices are forced flush; flare group >= FLOOR); o lower than FLOOR at a flare vertex (kerb_min 60 mm > FLOOR, fails closed otherwise);
wall near a building (skipped, counted); tip of the crease wall (exactly 0, snapped); determinism (all sets sorted; no unordered iteration); default off (ramp_shape "rect" untouched path).
Corner rounding (GROUND-9 section 2.1) is re-enabled only after the ramp-only compile is clean, with the same I-SEAM check on every kerb-line edge (a rounded kerb line moves edges into the deficit field).

## 4. Acceptance (measurable; no gate change)
A1 ramp-only compile (corners off) clean through the exact gate; A2 then corners-on compile clean; A3 default Fells + Rotterdam identical (diff -rq, manifest/terms differences listed);
A4 level 24 build + check --obstruction + check --zip pass, two builds identical; A5 every GROUND-9 bar scored in research/places/ground10/SCORES.md, misses reported as misses.
Bar effects declared in advance (AMENDMENT 3, definitions only, no threshold moved): RB2 holds (flare slope 0.06 <= 0.105); RB3 holds (no wall inside the central width; the lip starts at |v| = a);
RB5 central width 1.5 m and flare length hs/0.1 hold geometrically; the 52 mm lip is reported as an extra RB finding, not hidden.
