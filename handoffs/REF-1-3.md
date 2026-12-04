# REF-1 hand-off 3 (final) | prototyper Claude Opus 5.5 | 2026-12-03 | nothing committed/staged

Verdict: ADOPT-PARTIAL. Proceed with the reference-line redesign for decks + carried/approach carriageways.
Evidence, the integration plan and the gates are in compiler/real/DESIGN_REF1.md. Earlier: REF-1-1.md, REF-1-2.md.

## Files
New:
- compiler/real/refline/{__init__,core,build,sites}.py
- compiler/tests/test_ref1.py (6 tests, OK, 1.2 s)
- compiler/real/DESIGN_REF1.md
- docs/screens/ref1/*.png (4 files, 31-122 KB)
- research/BNE_REUSE.md
- handoffs/REF-1-{1,2,3}.md

Not touched: scene.py, scene_no.py, meshing.py, continuity.py, ownership_exact.py, compiler/validate/.
Scratch runners and raw JSON: /home/tecnagamer/open3dearth-data/build/tmp/ref1. Renders:
/home/tecnagamer/open3dearth-data/out/ref1.

## INCIDENT (must be relayed)
REF-1 overwrote research/BNE_REUSE.md, which TASK M3-T had created at about 21:28 (untracked; no copy exists).
- Cause: the file was absent at REF-1's 21:11 check, and I wrote it without re-checking.
- The M3-T section is lost. A notice at the top of the file asks M3-T to re-add it. I did not reconstruct it, so as
  not to fabricate content.

## Key results (LOCAL-MEASURED; M2-c side = out/m2c/rot_a5, ber_a5)
- Deck/approach joint (validate.landing.deck_road_samples on the prototype features): 0.0 mm on 5 roads.
  - Negative control (independent deck and ground profiles on the same nodes): 159-5604 mm. The validator detects
    it.
- Deck vs observations, p95:
  - Rotterdam PC-1: 6.8 / 5.9 mm (M2-c 57 / 21.5 mm, max 616 mm).
  - Bergen NVDB Z: 28-69 mm (M2-c 64-5622 mm).
- Grade breaks, max per 0.5 m:
  - Rotterdam: 0.3-0.8 % (M2-c 1.9-9.7 %).
  - Bergen: 1.6-4.1 % (M2-c 228-1426 %).
- Triangles: similar or fewer than M2-c. Cost: fit 0.2 s, mesh < 0.4 s per road.
- Exact gate on window claims:
  - Rotterdam: OK on both carriageways.
  - Bergen: ERROR. Causes: approach vs terrain overlaps (no re-partition), a deck-deck overlap at Nygardstangen,
    and NVDB Z below the DTM at a partial-landing end.

## Residuals (honest)
1. Road-first terrain conformance and junctions/ramps are not prototyped. Complex ramps are UNTESTED. Bergen NVDB Z
   vs DTM conflicts reach metres.
2. NWB junction kinks: plan deviation 0.17-0.18 m > 0.10 m tolerance; kappa up to 0.18 1/m.
3. The other BGT pieces of a deck (cycle paths, verges) are not rebuilt (holes of 7.4-7.9k m2 per Rotterdam window).
4. No full compiled release. landing_crosscheck and coverage are NOT run on a release.
5. The compiler/validate files were being edited concurrently by EDGE-1:
   - deck_road_samples now returns 5 values; sites.py uses the first 2.
   - Digests used: landing.py 9cfaa812c445, continuity.py d87934f9f370.
6. Licences of libOpenDRIVE, esmini, SUMO and RoadRunner are UNVERIFIED (recalled; no web access). OpenDRIVE concepts
   are recalled, not re-read.

## Continuation
Integration per DESIGN_REF1 section 5. The first design gate is road-first terrain conformance plus noding the
refline edges into level 0. Then lanes for the remaining BGT pieces, then junctions.
