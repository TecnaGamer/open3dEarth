# TERR-3-S1a-2 checkpoint 1 (Opus 5.5, 2026-12-06). Not committed.
Done: red evidence (scratchpad red_fe325ba.py run on `git archive fe325ba` export; outputs reproduce CE1 0.665 m seam jump,
CE2 facing-away conflict, CE3 1 km join missed at 1:10 (margin -1.9e-5), CE4 1 mm cap jump, CE5 L-notch 0.40 m jump + ring
reversal 0.40 m, CE6 no contact (H 1.5), CE7 legacy=True with H 100.33 > B 100, CE8 singleton components, CE9 0.09 m segment and
cap jumps, CE10b V-underside 0.02 m jump (margin on/off), CE11 0.2945 SUPPORTED, CE12 outer mitre 0.0 SUPPORTED, CE13 support
0.508 SUPPORTED, CE18 0.29605 both pass, CE14 order-dependent width, CE15/16/17 register/partial defects, rank-3 bru OBSERVED).
New: compiler/real/corridor/plgeom.py (PL field, exact kernels), envelope.py rewritten (exact pair/seams/cap, rounds,
components, fallback area), displacement.py rewritten (exact TIN overlap, per-side support), width.py rewritten (per side),
xsec.py + platform_triangles/platform_polygons/end_segments. Tests: compiler/tests/terr3/test_s1a2_exact.py (written first;
red on fe325ba = ImportError + harness numbers).
Remaining: run tests, fix; convert S1a-1 tests (callable B -> PLField/ConstField; caps z_under plane; isolated-edge fixtures
-> closed rectangles; sampling-API tests -> exact equivalents); S0 flipped encroach test -> PLField; DESIGN_VERIFY.md;
final handoff. Continuation: run the suite command from the task, iterate.
