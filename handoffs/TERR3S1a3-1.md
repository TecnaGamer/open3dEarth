# TERR-3-S1a-3 checkpoint 1 (Opus 5.5, 2026-12-07). Not committed.

## Done
- Red harness on 3120e3b (scratch `red_3120e3b.py`, run inside `git archive 3120e3b` export): LOCAL-MEASURED reds
  d1 overlap-ray jump 0.665 with verify()==[]; d2 near-end crossing dropped (bad=False, expect True); d5 2 cm L-ring at UTM
  coords: area 0.00195 vs 0.0 reversed, canonical rings differ; d7 contact depth 23.7 m reported while inside-reach
  clearance >= 9.7 m; d8 deep-notch hull cap H=20.1 under B=100 accepted; d9 overlapping failed caps -> NC:a and NC:b;
  d10 1 m bend fold SUPPORTED (signed areas -3.656); d12 platform 0.123449 vs envelope 0.1234; d13 id conflict over 0-10;
  d14 half width -0.0005; d15 '0.0' vs '-0.0'; d16 width-neutral split changes TIN (2 vs 4 tris); d17 60 % support split
  -> SUPPORTED + UNSUPPORTED; d18 symmetric split OBSERVED, 0.5 m SUPPORTED. d3/d11 inexact values (0.30000000000063665;
  0.499999999627471) -> exactness assertions.
- New `compiler/real/corridor/kernel.py` (lattice snap 2^-17 via compiler.coordinates.Q_EXP, surd field N with exact
  sign2/sign4, exact 1-D/box "linear - m|affine| > 0" deciders, exact predicates, ExactField view of PLField).
- New `compiler/real/corridor/platform.py` (rows at ref vertices + real width changes, conforming transition rows, CCW
  triangles, face ring, problems(): FOLD/OVERLAP/RING, edge_segments() sharing the snapped vertices).
- `width.py` patched (lattice widths, negative derived side rejected, symmetric split INFERRED, id conflicts per record
  interval, disagreement on source class). `displacement.py` rewritten (exact D_g/support on Platform units).
- Smoke: S0 strip edge D_g 0.4750023 (2.3 m snapped: +3.05e-6 m), fold -> FOOTPRINT_INVALID, per-side support exact.

## Remaining
1. envelope.py rewrite on the kernel (Face records + explicit incidence, exact seams in Q(sqrt s, sqrt t), exact caps with
   lattice octagon reach, convex outline unless reach='hull', contact on active reach, footprint-overlap component union).
2. xsec.py: drop platform_triangles/platform_polygons/end_segments/edge_segments (single geometry in Platform).
3. Tests: new test_s1a3_kernel.py (all d* + mutation survivors), convert old tests to Face/Platform API, tolerance
   notes where non-dyadic fixture values are snapped.
4. Benchmark 1 km / 200 rows / 10k-face baseline. 5. DESIGN_KERNEL.md + handoffs/TERR-3-S1a-3-final.md.
