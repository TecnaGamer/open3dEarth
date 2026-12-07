# DESIGN_KERNEL: one shared exact corridor kernel (TERR-3-S1a-3; Opus 5.5, 2026-12-07)

Supersedes the numerical parts of DESIGN_VERIFY.md (fixed EPS, 1 mm / 0.1 mm snaps, float predicates, half-plane barrier
stand-in, Boolean legacy mask). The check inventory of DESIGN_VERIFY.md still applies, but each check is now decided as
described here.

## 1. Root cause (fourth review round on the same area)
R-TERR3d's findings share one cause. Corridor geometry was float, and each module had its own tolerance:
- EPS 1e-9 and 1e-12 crossing drops;
- a 1 mm / 0.1 mm envelope snap that the platform did not use;
- float clipping that lost about 1e-12 m at a 10 km offset;
- signed areas of 0 at UTM coordinates.

Incidence (which edge bounds which face, which vertex continues which edge) was inferred from geometry with tolerances
instead of being declared. Each patch moved the failure somewhere else. The repair is one mechanism, not more patches.

**ONE mechanism:** `kernel.py`.
- Every corridor coordinate and height is snapped once to the project lattice (`compiler.coordinates.Q_EXP` = -17, so 1
  unit = 2^-17 m), round-half-even on the exact binary value. From then on these lattice ints are the geometry.
- The platform (`platform.Platform`), the envelope (`envelope.solve` / `verify`) and the displacement gate
  (`displacement.decide`) all read the same ints:
  - `Platform.edge_segments()` and `Platform.face_record()` are built from the snapped ring;
  - `decide` reads `Platform.tris`;
  - `solve` re-snaps idempotently.
- Every decision is the sign of an exact expression. There is no epsilon anywhere in kernel / platform / displacement /
  envelope decisions.
- **What it replaces:**
  - `plgeom.EPS`, `envelope.Q_XY` / `Q_Z` / `_q` (1 mm), `_on_ring` (1e-9) and `segment_poly_params` (1e-12) as
    decision inputs;
  - `xsec.RefLine.platform_triangles` / `platform_polygons` / `edge_segments` / `end_segments`, which are removed.

## 2. What is exact (LOCAL-MEASURED by tests; DEDUCED for the arguments)
| decision | how | test |
|---|---|---|
| orientation, point-in-polygon (in/on/out), proper crossing, collinear overlap, ring simplicity, convex overlap (SAT), triangle-interior overlap | integer or Fraction arithmetic on lattice ints | kernel tests, d1, d10, overlap |
| canonical ring (CCW, smallest vertex first) | exact integer signed area; zero area is rejected | d5 |
| "linear - m \|affine\| > 0" on a segment or a box (pair conflict, cap reach vs B and vs F bounds, cap contact) | `exists_pos_1d`: ends, then the roots of h = g^2 - m^2 \|.\|^2 (vertex test); box: 4 edges plus the rational interior kink | test_exists_pos_matches_dense_maximum, 1 km join |
| seams on the d_max offset line and the extension rays | points in Q(sqrt s), s = \|b - a\|^2; neighbour cover in Q(sqrt s, sqrt t); signs by repeated squaring (`sign2` / `sign4`); no inverse of an irrational is ever formed | d1, d2, ridge, daylight +-1 mm |
| seams on the quarter arcs | candidate points (grid / diagonal crossings, per-triangle tangent points, arc ends) each in its own Q(sqrt t); quarter membership with unnormalised rational directions | end-arc ridge |
| baseline B | `ExactField`: lattice origin and spacing (enforced), node heights = exact binary value of the float (B itself is NOT snapped: preservation contract (b)) | d3 |
| D_g | max \|z_T - z_B\| over the candidate vertices of every overlap piece: T vertices, B nodes in T, T-edge x B-edge crossings (rational); exact Fraction vs 30/100 | d3, d4 |
| support | exact rational area: area(T n field) - sum of area(T n unsupported tri); vs 1/2 exactly | d11, m2, d17 |
| footprint validity | every platform triangle stored CCW: orientation <= 0 is FOLD; pairwise interior overlap is OVERLAP; face ring simple and CCW | d10, hairpin |

## 3. Snapping error bound vs the 50 mm policy (DEDUCED)
- One snap moves a coordinate or height by at most 2^-18 m (3.81 um).
- Corridor quantities derived from snapped vertices change by at most
  2^-18 x (1 + sqrt2 x (|grad z_T| + |grad B|)) m.
- With the slope domain checked in the fixtures (<= 10, the wall batter), that bound is <= 2^-18 x 29 = 1.1e-4 m.
- For carriageway grades <= 1 it is <= 1.5e-5 m.
- So the bound is >= 450x below the 50 mm ownership coincidence policy (`Policy.coincide_mm`) and >= 2700x below
  dg_max = 0.30 m.
- **Measured (LOCAL-MEASURED):** the non-dyadic S0 width 2.3 m snaps by +3.05e-6 m and moves D_g by +2.3e-6 m. A crossfall
  edge height of -0.325 m snaps by <= 2^-18 m.
- **Decisions are not approximations.** They are exact for the snapped geometry. The bound only relates the snapped
  geometry to the unsnapped request, so it is never used as a tolerance.

## 4. Incidence: explicit records (replaces the half-plane / platform-polygon stand-in)
- **Face(id, ring, kind):** a barrier face (platform, junction, structure, water, building). The ring is snapped and
  canonical. While live, its closed region exempts seam pieces: a piece on a barrier edge has barrier on one side, so it
  is not an envelope-envelope seam.
- **Segment.face:** required. The edge must lie on a ring edge of that face, and its outward side must point out of the
  face. Any violation is a ValueError (malformed input).
- **Segment.end_a / end_b:** a declared end face, which must contain the vertex. It is needed only where the vertex has no
  same-face chain neighbour.
- **Vertex rule:**
  - exactly 1 same-face neighbour: chained;
  - 0 neighbours and no declared end: the contributor is rejected (`free_end`, so NO_CLOSURE and fallback);
  - >= 2 neighbours: ValueError (the ring is not simple).
- **Boundary rejection** (contributors removed, exact):
  - collinear overlapping edges of the same face, or facing the same way: `boundary_overlap` (R-TERR3d shared-ray
    0.665 m);
  - proper crossings: `boundary_crossing`.
- **Cover rule (rays):** only the chain neighbour can cover, and only where it is active on both sides of the ray, i.e.
  strictly outward (w . N_j > 0). A neighbour whose line contains the ray drops out on the same side (R-TERR3d).
- **Barrier liveness by incidence, localised:**
  - A face's barrier status is withdrawn only inside the footprint hulls of its removed edges (dead zones). The fallback
    area is the removed contributors' domains, so the face is legacy only there.
  - **Why:** the 3120e3b rule ("a platform with a fallback edge stops being a barrier") was global. On the 1 km benchmark
    one corner failure removed one edge, un-barriered the whole 1 km face, and cascaded to declaring all 402 edges
    (LOCAL-MEASURED, first benchmark run).
  - No ring-tolerance test remains.
- **Convex-corner seam (exact finding, DESIGN_VERIFY deviation 6):**
  - At a 90 degree corner between a sloped edge and an end row, the neighbour's grade enters the ray cover to first order.
    The cover fails by about grade x r for r below the daylight distance (about 1e-4 m on the benchmark).
  - It is detected and escalated, never accepted.
  - Over-escalation at corners is the known cost. Run closing and per-corner fan rules are open.
- **Region identity R stays global:** all contributors interact. This is conservative (more conflicts and escalations,
  never a missed seam). True per-region membership (3.5.3 "on the boundary of R") needs the junction partition and is
  open.

## 5. Platform, width transitions and partition invariance
- **Rows per side:** at reference vertices and at stations where that side's half width changes. Width-neutral run
  boundaries create no row, so the TIN, D_g, support and promotion are invariant (d16, d17).
- **Transition rows:** a transition row carries both edge points. The wider quad includes the narrower point on its row
  edge, so the mesh is conforming (no T-junction, tested). The jog between them is a ring edge and therefore an envelope
  contributor.
- **Decision unit:** per side, a maximal interval of constant half width (`Platform.units`). D_g is the maximum over the
  unit, a superset of the run, so it is conservative. Support is the exact area fraction over the unit (a rule, [E]).
- **Side evidence follows placement:**
  - explicit side: source class;
  - total minus explicit other side: source class (both observed);
  - symmetric split of a total: INFERRED (d18).
- **Width resolver:**
  - widths and stations are on the lattice, so sums are exact and there is no -0.0 (d15);
  - a derived side < 0 rejects the record (d14);
  - id conflicts are registered only over the conflicting records' own stations (d13);
  - observed disagreement uses the source class, not the placement class.

## 6. Caps
- **Reach:** K = conv(D) (+) a lattice octagon with vertices (+-D, 0), (0, +-D), (+-c, +-c), where c = round(D / sqrt2)
  computed with integers only (no libm), so it is cross-platform identical.
- **Non-convex outline:** D must be convex. A non-convex outline is a ValueError unless the cap declares `reach='hull'`
  (R-TERR3d deep notch). The default is one cap per convex face, which is the same convention as one cap per planar
  underside face.
- **Reach check:** U >= max(B, F_i) on every edge of K.
  - vs B: exact.
  - vs F_i: F_i is replaced by rational upper bounds, so the check is conservative by a relative 2^-40:
    - interior foot: d >= o / L_hi;
    - endpoint: |p - e| >= a rational lower bound of the distance to the sub-piece;
    - the active intervals are rational supersets.
- **Contact:** the exact "z_edge > U" test runs only on the part of the edge inside K (R-TERR3d 4.39 m maximiser outside
  the reach). The reported depth is the float maximum over that interval.

## 7. Fallback ownership (one owner per face and trace)
- **Components:** removed contributors are united over conflict links, cap links, shared vertices and overlapping
  footprints (segment hull = bbox(stadium) n outward half-plane; cap = K, exact SAT). Two removed contributors active at
  one point therefore share a component, so every fallback point has exactly one owner, "NC:" + the smallest id.
  `fallback_owner()` raises if this is ever violated.
- **seam_with:** the retained contributors whose footprints meet the component, which is where the corridor/legacy
  traces can run.
- **Mixed legacy joins:**
  - a WIDTH_UNSUPPORTED interval contributes no corridor geometry, so the same component rule applies at its end;
  - FOOTPRINT_INVALID marks every run of that platform legacy_path.

## 8. Floats that remain (none decides)
- `evaluate`, `bounds`, `cap_U`, `fallback_owner` probes: float evaluation for reporting and tests. L0C must evaluate at
  lattice vertices; an exact evaluator is open.
- `pair_margin` (reported value) and the contact depth value.
- The RefLine mitre and normal computation before the single snap (one rounding, then ints).
- Slopes: `ratio()` takes the Fraction of the float's shortest decimal repr (0.67 -> 67/100), which is deterministic.

## 9. Rule changes this needs in DESIGN_TERR3 (named; no criterion weakened)
1. **3.5.3:** "snapped mm coordinates and 0.1 mm quantised heights" becomes the 2^-17 m lattice for xy and z, the same as
   compiler/coordinates.
2. **3.5.3:** "active iff on the boundary of R" becomes explicit Face/Segment incidence plus the vertex and boundary rules
   in section 4. R itself stays global (conservative) until the junction partition exists.
3. **3.3:** "D_g on every station side" becomes per side per constant-width unit, with support >= 1/2 over the unit. For
   D_g this is stricter (superset). Support over the unit is the partition-invariance rule R-TERR3d asked for. It can
   promote a sub-run that has less than 1/2 support on its own, which is the price of invariance; recorded as [E].
4. **3.3 width table:** the evidence of a side placed by a symmetric split is INFERRED.
5. **3.5.5:** the cap footprint must be convex unless reach='hull' is declared, and the reach is conv(D) (+) a lattice
   octagon.
6. **New outcome FOOTPRINT_INVALID** (fold / overlap / non-simple ring), which blocks promotion and falls back to legacy.
7. **3.5.4 item 5 / DESIGN_VERIFY:** fallback components are closed under footprint overlap, with exactly one owner.

## 10. What remains (open; blocking for slice 2 unless noted)
- Per-region membership R, the junction partition, and STRUCTURE / JUNCTION / WATER emitters. Their faces can already be
  passed as barrier Face records with declared end faces.
- Run closing (L_run); an exact evaluator at L0C lattice vertices; switching lines and face classes.
- **Performance:** pure Python Fractions; see section 11. A float filter with a rigorous error bound (as in
  ownership_exact's FE class) is the next step. Exact fallback must stay.
- **S0 expected-fails:** the honest current-path and rule-text reds are unchanged.

## 11. Performance (LOCAL-MEASURED; see handoffs/TERR-3-S1a-3-final.md for the run conditions)
Synthetic 1 km corridor (200 reference rows, half widths 3.25 m, crossfall -0.025) over a 10 080-triangle PL baseline
(2.5 m grid), ground 0.05-0.2 m below the platform. Pure Python, nice 19, machine load average 14-30 from other
processes (not mine).

| step | run 1 (global face liveness) | run 2 (localised dead zones, final code) |
|---|---|---|
| Platform build | 0.01 s | n/a |
| Platform.problems() (796 tris, exact overlap) | 0.35 s | n/a |
| D_g + support decide (exact) | 4.15 s, SUPPORTED, D_g 0.1069 m | n/a |
| envelope solve (402 edges) | 528 s; one corner seam escalated, one edge removed, the whole face un-barriered, ALL 402 edges escalated and then declared | no result: the process printed nothing (buffered stdout) and ended after 5 h 42 min CPU; outcome unknown |
| one verification round (402 edges, before any escalation) | 134 s (separate probe) | |

**Conclusion (LOCAL-MEASURED / DEDUCED):**
- The exact kernel is correct on the test fixtures. It is NOT usable at corridor scale yet.
- About 0.33 s per edge per round in Fractions.
- Escalation rounds cascade from genuine first-order corner seams.
- Slice 2 is blocked on:
  - (a) a float filter with a rigorous error bound and an exact fallback;
  - (b) a corner and run-closing rule so that exact corner seams do not cascade;
  - (c) caching walks across rounds.
