# DESIGN REF-1: reference-line (OpenDRIVE-style) deck/road builder: prototype and comparison with M2-c (2026-12-03)

Prototype only. Code: compiler/real/refline/{core,build,sites}.py and compiler/tests/test_ref1.py (6 synthetic tests,
OK). Not wired into the compiler. scene*.py, meshing.py, continuity.py, ownership_exact.py and compiler/validate/ are
not edited. Every number is LOCAL-MEASURED unless labelled. Raw results:
/home/tecnagamer/open3dearth-data/build/tmp/ref1/{rot_results,ber_results}.json. Renders: docs/screens/ref1/.

## 1. Concepts (focused look; DEDUCED from the OpenDRIVE 1.6 model as recalled, not re-read in this task)
- planView: one reference line per road, made of line, arc, spiral (clothoid) and paramPoly3 primitives,
  parametrised by arc length s.
- elevationProfile: z0(s), cubic per s-interval.
- lateralProfile: superelevation(s), a roll angle, and shape(s, t), a cross-section polynomial in t.
- lanes: laneOffset(s) plus per-lane width(s) polynomials. A lane boundary is t_k(s) = laneOffset + sum of the widths.
  Lane types include driving, sidewalk, biking and border.
- Road links: predecessor/successor and junctions (connecting roads). A bridge is an object over an s-range of the
  same road.
- PC-1 already fits z(s, t) = a(s) + b(s) t + c(s) t^2, which is exactly elevation + crossfall + lateral shape.
  M2-a..c sample that fit onto BGT polygon meshes and then edit the heights (landing runs, taper, clamp).
- Open implementations, as recalled. None was inspected locally, no download or web access was used, and every
  licence below is UNVERIFIED:
  - libOpenDRIVE (C++ parser and mesher)
  - esmini (player)
  - SUMO netconvert (OpenDRIVE import/export)
  - RoadRunner (proprietary, MathWorks)
  - Verify each licence before any reuse. None is needed for this prototype (pure numpy/shapely).
- BNE (local checkout, read-only): see research/BNE_REUSE.md. MIT, "Copyright (c) 2026 TecnaGamer". BNE has:
  - a QP vertical profile;
  - lane width functions;
  - shared-row strip meshing;
  - deck-end Hermite/skew rules.
  BNE has no superelevation/crossfall(s), no clothoid and no z(s, t) deck fit.

## 2. Mechanism (ONE owner: the road; replaces per-station landing classification for the prototyped roads)
1. Plan: a carriageway centreline chained through its junctions into the approaches.
   - Rotterdam: NWB wegvak; Bergen: NVDB Bru line plus vegnett continuations.
   - The line is turned into a C2 smoothing B-spline (3rd-derivative penalty, bisection to a max deviation of
     0.10 m) and re-parametrised by s. It exports as paramPoly3 pieces (1 mm tolerance: 96 and 107 pieces).
2. Height: ONE joint robust fit of a(s), b(s), c(s) (5 m knots, curvature penalties, 8 Tukey IRLS rounds) to every
   observation on this road's (s, t).
   - Observations: PC-1 deck fit codes 1/4 (OBSERVED); AHN4 / Hoydedata DTM off every elevated footprint; NVDB 3D Z.
   - Contradictory observations get weight 0 and are counted, not averaged away.
3. Cross-section:
   - widths wl(s), wr(s): BGT rijbaan ray-cast, capped at half the distance to the opposite carriageway (INFERRED);
     NVDB Bredde (OBSERVED).
   - lanes: from the NVDB feltoversikt count. NWB/BGT carry no lane data.
4. Mesh: ONE station set for the whole road.
   - Chord error is bounded in plan (curvature) and in height (z'', b'' w, c'' w^2). Every section bound is a
     station. Lateral nodes sit at fixed width fractions.
   - The deck section [s_a, s_b] and the approach sections are strips over the SAME rows. The joint row is
     bit-identical, so the joint step is 0 by construction.
   - Slab: underside and fascias are built on the same nodes, with thickness(s) = clip(clearance - 0.20 m, 0, 1.0 m)
     (Bergen 1.2 m). No slab where the deck is at grade (road on fill / abutment).

## 3. Side-by-side (prototype features vs M2-c releases out/m2c/rot_a5, ber_a5; same points, same observations)
Rotterdam: the two Erasmusbrug carriageways (NWB 600892247 / 600728317). They cover a curved deck, a 16 m crest,
the N approach and the SE taper ends. Bergen: Nonnekloppen / Nygardstangen II Venstre / Nygardstangen viad V.

| metric | Rotterdam refline | Rotterdam M2-c | Bergen refline | Bergen M2-c |
|---|---|---|---|---|
| deck/approach joint step (validator joint samples on the joints) | 0.0 / 0.0 mm (120 / 96 samples) | release joints in footprint + 1 m: p95 33 / 8986 mm, 3 / 24 samples > 50 mm (includes non-landing deck edges); landing ends max 40.8 mm (VALIDATION_BASELINE) | 0.0 mm on all 3 | samples > 50 mm: 7 / 11 / 29; p95 641 / 2439 / 7209 mm |
| negative control: independent deck and ground profiles on the same nodes | 159 / 195 mm (detected) | - | 5604 / 3463 / 1012 mm | - |
| deck vs its observations, p95 (max) | PC-1: 6.8 (62) / 5.9 (169) mm | 57 (616) / 21.5 (200) mm | NVDB Z: 27.5 (230) / 68.9 (204) / 28 (207) mm | 64 (94) / 4105 (6737) / 5622 (6635) mm |
| approaches vs DTM, p95 | 53 / 45 mm | 40 / 40 mm (draped) | 224 / 271 / 433 mm | 122 / 55 / 168 mm |
| robust-rejected observations (src1 / DTM) | 0 / 0 | - | 24-41 / 44-185 | - |
| grade break per 0.5 m, centre, max (edges) | 0.31 / 0.34 % (0.6-0.8 %) | 3.0 / 1.9 % (3.8-9.7 %) | 2.8 / 1.6 / 4.1 % | 1089 / 228 / 1426 % |
| crossfall b(s) on the deck | -0.8..+3.4 % / -1.5..+2.6 % (OBSERVED) | implicit in the fit, edited | not observed (penalty-extrapolated) | flat by rule |
| approach edge vs release level-0 just outside, p95 | 40 / 31 mm | (one arrangement) | 2.2 / 11.1 / 10.3 m | - |
| up-facing triangles in the same footprint | 14,220 / 12,288 | 15,828 / 16,637 | 1288 / 2520 / 5004 | 1910 / 3249 / 9671 |
| build + mesh per road (excl. release footprint unions, 7 s) | fit 0.2 s, mesh 0.1-0.4 s | (region compile 194 s) | 0.4-11 s total | (41 s) |
| exact gate, window (replace deck group + level-0 road/verge cut by the footprint) | OK / OK (706 / 753 claims) | OK (release) | ERROR: 5 / 8 / 8 | OK |

Gate failures, all found and recorded:
1. Rotterdam, first runs: the slab underside sat against terrain at the at-grade ends (DOUBLE_OWNERSHIP). Fixed by
   the clearance-tapered slab, with clearance sampled over each cell.
2. Rotterdam, replacing the deck alone: fails, because the release keeps level-0 road under the refline deck at the
   SE end (the footprints differ).
3. Bergen: approach road vs terrain coincident overlaps. The terrain is not re-partitioned to the refline edges.
4. Bergen: viaduct slab vs a neighbouring Nygardstangen deck (deck-deck overlap). This needs a junction / road-link
   model.
5. Bergen: one INCONSISTENT_STACK_ORDER vs terrain at a partial-landing end. NVDB Z is below the DTM there.

## 4. Assessment (DEDUCED from section 3)
Substantially better where M2 kept failing:
- Joints are continuous by construction, not by tolerance. The same validator measures 159-5604 mm when the deck
  and the ground come from separate profiles.
- The deck follows its observations 3-10x more tightly, and much more than that in Bergen.
- Grade breaks fall by 1-2 orders of magnitude.
- Superelevation, crown, width, lanes, slab and fascias are first-class functions of s.
- Fewer or similar triangles; negligible compile cost.
- An interchange path exists (OpenDRIVE).

Not solved by the model itself:
- Terrain must conform to the road edges (road-first). Bergen NVDB Z vs DTM conflicts reach metres.
- Junctions and ramps (gores, deck-deck links at Nygardstangen) are not prototyped. Complex ramps remain UNTESTED.
- NWB junction kinks: kappa up to 0.18 1/m, plan deviation 0.17 m > 0.10 m tolerance.
- The other BGT pieces of a deck (cycle paths, verges) are not rebuilt. They leave 7.4-7.9k m2 of holes per
  Rotterdam window.
- Approach-vs-DTM is 5-13 mm worse at p95 than the draped mesh (the smoothing trade-off).
- The comparison uses validator code on prototype features, not a full compiled release. landing_crosscheck and
  coverage on a release are NOT run.

## 5. Recommendation: ADOPT-PARTIAL. Proceed with the redesign for decks + carried/approach carriageways now.
Integration plan:
1. compiler/real/refline becomes the ONE owner of every carriageway surface on a structure and of its approaches, up
   to the first at-grade station where the robust fit agrees with the DTM. It replaces in scene.py:
   - landing_runs, run_correction, taper, at-grade cells and the 5 mm joint strips at deck ends;
   - deck ticks.
   It replaces in scene_no.py:
   - the deck buffer, the landing blend and refine_landings.
   BGT/NVDB polygons become width and outline evidence.
2. One road per NWB wegvak chain / NVDB veglenke chain.
   - Cycle paths, footways and verges become lanes of that road (OpenDRIVE lane types), sharing its lateral nodes, or
     their own roads (NWB has fietspad lines).
   - Ramps and deck-deck joints become road links / junctions that share end rows.
3. Level-0: refline edge polylines (at the shared stations) are noded into the level-0 arrangement (extra_lines, as
   M2-a). Terrain and verge vertices on those edges take the road-edge height (road-first conformance).
   - Embankments or retaining walls are added where the edit exceeds a slope limit. This is a new mechanism and the
     next design gate.
4. Provenance per property:
   - plan: OBSERVED + smoothing INFERRED, max deviation recorded;
   - elevation: OBSERVED where accepted observations exist within the knot interval, else INFERRED;
   - crossfall: OBSERVED only with lateral observations;
   - width: INFERRED (BGT ray-cast) or OBSERVED (NVDB Bredde);
   - lane count: OBSERVED (NVDB).
   Robust rejections go to a per-road contradiction register. Content-class tags: refline_kind
   (deck / approach / slab / fascia), road id, s-range.
5. Gates before replacing M2-c, set now and not to be weakened:
   - exact gate OK in both regions on full compiles;
   - landing_crosscheck 0 mm at shared rows;
   - deck vs PC-1 p95 <= 10 mm;
   - no new ground holes;
   - Bergen elevated ends explained physically;
   - double compile byte-identical.
