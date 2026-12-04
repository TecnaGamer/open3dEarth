# DESIGN M2-c: root-cause reassessment of road/deck continuity (TASK M2-c, 2026-12-03)

Third repair round on related findings (AGENTS.md: reassess, do not patch). Labels DEDUCED unless marked.
compiler/ownership_exact.py and compiler/validate/ are not edited. The validators are the only authority.

## What the delivered artifact shows (LOCAL-MEASURED)
Rotterdam, instrumented rebuild of the M2-b tree (build/tmp/m2c/probe2.out). At every failing landing end
(107 / 82 / 60 mm, VAL-2), one contiguous deck/road contact along one deck outline is split by the PC-1 rule
|road - z_free| <= 1 m into landing stations (deck forced to the road) and elevated-end stations (deck left at
z_free + faded correction). At (RD 93286.55, 435869.27): s = 1640.5 m is a landing (deck 3.941 = road); s = 1640.0 m
is "elevated" with dz = -1.002 m (just over 1 m), deck 3.976 vs road 3.761. The 0.5 m deck edge between them is
linear. The road vertex 0.25 m away sees 107 mm. Clamp and at-grade cells play no part here: every cell is at-grade.
The M2-b claim (<= 37 mm) sampled 1 m points away from these edges (compiler/real/continuity.py). The validator
judges every joint vertex.

## Root invariant
Adjacent drivable surfaces are continuous by construction. Along every deck outline, the deck/approach step is ONE
continuous function of arc length. It is 0 at every node of a declared landing. It grows away from a landing at no
more than a declared rate. It is evaluated at the shared node set: deck edge nodes = approach-road edge nodes (via
stations, ticks and the 5 mm joint). Every step above the closure tolerance is a free vertical edge, and walls must
close it. Every observed feature is either delivered or declared replaced with reason and area. No ground is
removed without an owned surface replacing it.

## Why per-sample corrections and tolerances cannot converge
The target height is discontinuous by construction. A threshold on a measured quantity (1 m PC-1 rule per station;
in M2-a, 2 m samples and at-grade cells) decides "follow the road" vs "follow the fit". At the class boundary the
target jumps by the local road/deck divergence (here 0.2-0.5 m per metre of outline). A linear mesh between two
stations of different classes then carries a step that is a fixed fraction of that jump. Denser stations (M2-b
0.5 m after M2-a 2 m) shrink the interval but never the jump. The validator's joint vertices land inside it. Moving
measurement populations (run-end samples) hides the jump; it does not remove it. Widening the tolerance or adding
wedges does the same. This is ADR-reassessment section 0 again: a threshold proxy in place of the invariant.

## ONE mechanism: bounded-rate landing taper on the shared station set (replaces the per-station hard switch)
1. Stations, runs and the 5 mm joint stay (M2-b). Station heights are taken from the level-0 mesh nodes, so road
   nodes are a subset of stations and deck ticks give the deck a node at every station.
2. NEW: at both ends of every landing run, the correction continues along the ring station by station
   (u = arc distance from the run end). The deck target there is road(u) + clip(z0(u) - road(u), -r u, +r u). Here
   z0 is the deck without the extension (z_free + the M2-b correction from the run). Inside the cone the target is
   z0 itself (no edit). The extension stops at another run, at a station with no transport surface just across the
   joint (0.1 m), or at L_taper. It does not stop at the first station inside the cone: the first real-data run did
   that, and a free deck that re-left the cone gave 52 mm. These
   stations join the run, so run_correction stays exact at them (arc-length linear). The step along the outline is
   therefore min(|free step|, r u): continuous, and 0 at the run. r = `deck_taper_permille` (60 = 6 %, a kerb or
   wall growing at ramp grade; 0.6 m from a station -> 36 mm < 50 mm by construction, not by tuning). The PC-1
   1 m rule still decides where the run stops (landing population unchanged). It no longer decides a jump.
   Taper stations are reported (report.landing_taper) and are NOT added to landing_points_mm (population unchanged).
3. Observed buildings are never silently dropped. A pand whose single flat top is not admissible under the
   emitted decks is split along its level-0 faces (deck outlines and the field grid are already noded into them):
   - faces under no deck keep the observed roof;
   - faces under decks are grouped by the admissible top (min(roof, ceiling) floored to a 1 m band, on the 2T
     lattice), one prism part per band (INFERRED, rule building_under_deck_band);
   - faces with no admissible top become draped ground (declared: report.building_faces_to_ground, area per key).
     The deck clamp already clears level0_cell_max there, so ground under a deck is valid by construction.
   One feature per pand, keyed by the BGT key; the trimmed area is declared (trimmed_mm2).
4. Not changed (out of budget, recorded in handoffs/M2-c-*.md): fascia/underside walls for thin level-1 BGT
   structures; joint walls on taper sides; Bergen supports; pier top gap.

## What it replaces
The hard landing/elevated switch at run ends (M2-b scene.landing_runs plus the 1/d^2 fade beyond the run). The
building drop `building_no_admissible_top`. compiler/real/continuity.py is no longer an acceptance authority: tests
use compiler/validate (landing_crosscheck, coverage, source_fidelity, wall_closure) on delivered releases.

## Alternatives considered
CDT of each landing neighbourhood (shapely 2.2 constrained_delaunay_triangles is available; triangle, mapbox-earcut
and CGAL are not installed, and installs are not authorized). It would give shared nodes, but not heights. The
discontinuity is in the height target, not the topology, and the existing arrangement already shares nodes.
OpenDRIVE-style reference-line extrusion (z = elevation(s) + superelevation(t)) is the right long-term model for
decks. It needs a reference line per deck (NWB for Rotterdam, NVDB for Bergen), and it would replace both scene
builders' deck code (> 2 days; a redesign proposal, not this task).

## Failure cases
A run end next to the ring start (closed ring: wrap the index). Two runs whose tapers meet (stop at the other run).
A taper over non-road outline (harmless: the deck shape stays continuous). Rule-only decks (code 0) are never
elevated ends, as before. Taper vs the at-grade clamp: the taper changes only z_pre. Cells are classified after
it, so the clamp sees the tapered deck. A building with zero admissible faces: all faces become ground (declared).

## Acceptance (delivered releases, compiler/validate)
landing_crosscheck: every declared landing end in both regions has max |dz| <= 50 mm within 0.6 m of a station. The
claim-consistency flag compares with M2-b's numbers: a validator semantics issue, reported, not edited.
source_fidelity.building (Rotterdam): no BGT pand missing. coverage: the 1214 m2 no-surface ring and the
ground_under_elevated area drop. Byte-identical double compile. Ownership gate OK. A fail-first synthetic test:
the M2-b switch produces a step > 50 mm on a diverging side, and the taper keeps it <= r u.
