# DESIGN_VERIFY: exact corridor verification (TERR-3-S1a-2 addendum to DESIGN_TERR3 rev 2; Opus 5.5, 2026-12-06)

> **TERR-3-S1a-3:** the numerical parts below (EPS 1e-9, 1 mm / 0.1 mm snaps, float predicates, the half-plane / platform
> polygon stand-in, the Boolean legacy-mask ownership) are SUPERSEDED by DESIGN_KERNEL.md (one exact lattice kernel,
> explicit incidence records, footprint-closed fallback components). The check inventory below still applies.

## Root cause (third review round on the same area)
R-TERR3c's findings share one cause. fe325ba checked daylight, pair conflicts, displacement and cap continuity by sampling,
ternary search or analytic formulas on idealised geometry, so it missed extrema between samples and at segment endpoints. It
also never defined, per delivered face, which contributor owns a region or a fallback. The fix is not tighter sampling. Every
surface a check reads is now piecewise-linear (PL) or a closed-form cone, and every check enumerates its candidate extrema.
No routine takes a sampling density, ternary depth or Lipschitz margin. `test_no_sampling_parameters` enforces this.

## Surfaces
| surface | representation | owner |
|---|---|---|
| baseline B / B_obs | `plgeom.PLField`: node grid with every cell split SW-NE (DESIGN_TERR3 3.5.2 (b)); NaN node = no observation; all triangles touching it are unsupported | field sampler |
| platform | `RefLine.platform_triangles`: rows at run ends and at every reference vertex, mitred corners, crossfall, quad split C_a-E_b | xsec (the TIN L0C must emit) |
| envelope | cones F_i/C_i on the half-stadium A_i; caps U_k = min_{q in D_k}(z_u(q) - gap + m_u abs(p - q)) on the reach polygon K_k | envelope |

## Checks: what is exact and what is conservative (and by how much)
"Exact" means exact in real arithmetic, evaluated in IEEE double. The only tolerance is EPS = 1e-9 m. The REF-2 z_tol of 2 mm
is no longer accepted at seams.

| check | method | status |
|---|---|---|
| pair conflict F_i > C_j | max of z(q_i) - z(q_j) - m abs(q_i - q_j) over [0,1]^2: 4 corners, closed-form 1-D maxima on 4 box edges, interior kink (`max_affine_minus_norm`) | EXACT. Gated by "domains may meet": SAT on the outer rectangles of the half-stadia, CONSERVATIVE (the rectangle exceeds the stadium by at most (sqrt 2 - 1) d_max at its corners) |
| pair prefilter | uniform 2 d_max grid on the outer rectangles | exact superset (test: equals brute force) |
| segment seam, d_max offset line | cone vs PL B at every triangle-edge crossing | EXACT vs B; CONSERVATIVE: other contributors that might cover the seam are ignored |
| segment seam, outward quarter arcs | `arc_minmax`: ends, circle/grid/diagonal crossings, and per triangle the two tangent-orthogonal-to-gradient angles | EXACT vs B; conservative as above; arcs are never exempted inside platforms |
| segment seam, edge-line extension rays (the half-plane boundary beyond each endpoint; R-TERR3c 0.665 m) | point accepted if (a) B daylights the cone, (b) it lies inside a platform polygon, or (c) a retained neighbour sharing the vertex dominates (F_i <= F_j, or C_i >= C_j for cut). Breakpoints: B crossings, platform crossings, neighbour regime ends and roots; decided at breakpoints and midpoints | EXACT for the rule; CONSERVATIVE: coverage counts only vertex neighbours in their linear regimes (foot at the shared vertex or interior), not the far-endpoint regime or non-adjacent contributors |
| cap reach (U >= H0 where the cap drops out) | strengthened to U >= max(B, F_i) on every edge of K_k. U vs B: per B-linear piece x outline edge, `max_affine_minus_norm`. U vs F_i where i's foot is interior: F_i is affine, so the same solver applies | EXACT for those two parts; CONSERVATIVE in F_i's endpoint regimes (F_i bounded by z_e - m_f dist(e, piece), error <= m_f x the piece length within d_max of e, <= 2 m_f d_max) and by not using C_R (U >= H0 would suffice) |
| cap contact (BRG-3 input) | max of z_edge - U along each retained edge: per outline edge the box solver, plus the affine inside term on the edge-in-outline intervals | EXACT (R-TERR3c long-edge case: 2.5 m) |
| D_g (width blocker) | delivered platform triangles clipped by every supported B triangle (Sutherland-Hodgman); abs(z_T - z_B) is linear on each overlap polygon, so its max is at a polygon vertex | EXACT; invariant under run partition and row insertion on planar quads (max over a union) |
| observed support | exact area fraction, per side, of platform triangles overlapping supported B triangles; every gated side needs >= 0.5 [E] | EXACT |

Coverage, exemption and B-only daylight err in one direction only. They may escalate a slope or declare a valid case. They
never accept a seam that has a jump.

## Ownership and fallback (one rule each)
- Slopes (set functions, order-free):
  1. Initial pair conflicts escalate the upper fill slope and the lower cut slope to m_w.
  2. Conflicts that remain at m_w remove both contributors.
  3. Rounds follow. In each, a failing seam escalates its failing slope, or removes the contributor if that slope is already
     m_w. A failing cap escalates m_u, or is removed if m_u is already m_w.
  4. A removed cap also removes every segment whose domain may meet K_k. Those segments would otherwise grade under a deck with
     no clearance rule.
  5. Rounds repeat to a fixpoint. They terminate because slopes only rise and the set only shrinks. Escalation and removal
     never create a pair conflict.
- NO_CLOSURE component: removed contributors joined by conflict links, cap links and shared vertices (fixes the singleton
  split). Each record carries `owner` = "NC:<first id>", which owns the corridor/legacy seam traces. `seam_with` lists the
  retained segments that share a vertex with the component, which is where those traces run.
- Fallback area: points where some removed contributor was active and no retained contributor (segment domain or cap reach)
  is active. `evaluate` returns exactly B there and flags it `legacy`. Elsewhere the retained envelope applies, with no
  legacy flag. This fixes the H = 101 over B = 100 case.
- WIDTH_UNSUPPORTED intervals contribute no segments. Adjacent corridor segments therefore lose that coverage at the shared
  vertex and are verified against B by the same rule (DEDUCED; no fixture yet).

## Cap transition (continuous by construction)
U_k is the inf-convolution of the planar underside over the closed footprint D_k. That makes U_k m_u-Lipschitz everywhere,
independent of ring orientation, start vertex and nearest-point ties, and continuous across notches. Rings are also
canonicalised (CCW, lexicographically smallest vertex first), so the results are bit-identical. Where the underside grade
exceeds m_u, U_k inside D_k lies below z_u - gap. That is safe because U_k is a ceiling. A PL deck underside is passed as one
cap per planar face, and U = min over caps is unchanged.

The reach is the convex polygon K_k = conv(D_k) (+) regular octagon of circumradius d_max (a deviation; see below), so every
reach seam is a straight piece and is checked exactly.

## Width resolver (one rule each)
1. Identical duplicates collapse.
2. Same id with different content: every record of that id is dropped, and WIDTH_RECORD_ID_CONFLICT is registered over its
   stations.
3. `reversed=True` swaps the sides first.
4. Side values come from the explicit side, else the total minus the other side, else total / 2 ('symmetric_split'). A
   partial record leaves its missing side to the next rank. Records where left + right != total are rejected.
5. Resolution is per side: the first rank with a value wins; within a rank, the best accuracy wins, then the id. The rank-4
   bound is the per-side minimum.
6. Only OBSERVED evidence is exempt from D_g. DERIVED (nvdb_bredde_bru, Dekkebredde, osm_width) and INFERRED need it.
7. A disagreement is registered when |d side| > 0.5 or |d total| > 0.5. Each register entry carries its own s0/s1, so it is
   station-scoped and merged only over contiguous stations.
8. With no grid left, D_g is partition-invariant.

## Deviations from DESIGN_TERR3 rev 2 (the design needs these edits; not edited here)
1. 3.3: "a width source of rank <= 5 lifts the blocker", and P-Bergen's "rank <= 5 width source", let DERIVED widths bypass
   D_g. The resolver exempts OBSERVED only. This is stricter, so no criterion is weakened.
2. 3.3: "D_g over field nodes that are OBSERVED" is replaced by the delivered TIN over supported PL triangles, with per-side
   support >= 0.5.
3. 3.5.4 item 4: daylight "sampled at every field-cell crossing and station", with z_tol accepted, is replaced by exact strict
   seam checks. The seams include the edge-line extension rays of the activation half-plane.
4. 3.5.4 item 5: "both intervals stay legacy" is replaced by the component/fallback-area rule above.
5. 3.5.5: "U = z_underside(p) - gap, +inf where none" is replaced by the inf-convolution with m_u, the polygonal reach K_k,
   strict cap daylight, escalation to m_w, and otherwise NO_CLOSURE for the cap plus its segments.
6. 3.5.5: "a wall-run end ... continuous" is false under the half-plane stand-in at convex corners where adjacent slopes
   differ. The ray seam check detects it and escalates the neighbour. Escalation can propagate along a run; it is safe but can
   over-escalate.

## Not implemented (open)
- **L0C region membership (3.5.3, "active iff on the boundary of R").** A stand-in is used instead: the outward half-plane plus
  platform polygons, with exact seams.
  - Cones still reach across platforms. A ray that crosses a road narrower than d_max can make a high embankment fail. This is
    conservative.
  - A free edge end without an eligible end row is verified against B, so it is normally declared. `RefLine.end_segments`
    provides the end rows.
  - STRUCTURE, JUNCTION and WATER ends need their own emitters or barrier polygons.
- **Run closing (L_run = 5 m).** Escalation is per segment. Over-escalation is safe; flicker is still possible.
- **Envelope mesh emission, switching lines and face classes (3.5.5).** The checks here certify the analytic law. L0C must
  emit the TIN of xsec.platform_triangles and node the seams.
- **Shore rule, junction partition, F_I, G-gates, pipeline wiring.**
- **Real-data run and timing.** The kernels are pure Python loops. The cap reach check costs O(B pieces on dK x outline edges),
  and D_g clips per (platform triangle x field triangle). Regional use needs vectorisation and a benchmark.
- **Inner-bend platform folding (mitred rows crossing when w exceeds the bend radius).** Not detected.
