# Validation baseline for M2 (VAL-1, 2026-12-03)

These are delivered-artifact validators (`compiler/validate/`, design in `compiler/validate/DESIGN_VAL1.md`). They
judge the release bytes (collision.o3col, features.json, visual.glb, provenance.json). Every product is first
proven consistent with the manifest digests and with the other products. Exact ownership (ownership.json) is not
read and is not treated as evidence of physical correctness. All numbers are LOCAL-MEASURED unless labelled. The
thresholds are declared policy (`compiler/validate/policy.py`, recorded in every report). Values marked
*provisional* have no cited source and were **not tuned to pass**.

Reproduce: `PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python; nice -n 19 $PY -I -B compiler validate --release
<build or release dir> --out report.json [--checks geometry,coverage,...] [--summary s.txt]` (exit 0 PASS, 1 FAIL,
2 usage, 4 integrity).

## Releases judged
| | Rotterdam (primary) | Bergen (primary) |
|---|---|---|
| build dir | out/val1/rotterdam/build (fresh compile, current tree incl. M1-fix + GEO-1) | out/val1/bergen/build |
| release (manifest sha256) | f71562498c17... | 8edc373a994e... |
| compile | 186 s, 2.31 GB RSS, 2948 features, 22 relations | 39 s, 1.22 GB, 1404 features, 175 relations |
| report | out/val1/reports/rotterdam.json (+ .summary.txt) | out/val1/reports/bergen.json |

The VIS-1 releases (out/current, pre-M1-fix, cdcd38e0 / f1cb9125) were also judged: out/val1/reports/legacy/.
Their frame records carry the pre-GEO-1 CRS label `EPSG:4936-approx`, which the current coordinates module refuses.
The validator therefore decodes them with a recorded fallback (origin + basis, error <= 1e-9 m; measured 1.1e-13 m).
**Every verdict and almost every number is the same as on the fresh releases** (differences are below 1 mm, or a few
counts: tiny triangles, grade-break joints, centreline failures 39 vs 43). The defects below are therefore construction
defects, not LEGACY_POINTER artefacts.

## Defect table (fresh releases)
| check (subcheck) | Rotterdam | Bergen |
|---|---|---|
| geometry: product consistency | PASS (collision == features exact; glb <= 1.5e-5 m) | PASS (glb <= 3.1e-5 m) |
| geometry: orientation / inverted | FAIL: 1 inconsistent edge (Erasmusbrug bridge_structure); 29 down-facing roof tris (3 buildings) | FAIL: 4 inconsistent edges (bridge_structure 101); 0 inverted |
| geometry: 2.5D self-overlap | FAIL: 1 building, 2.5e-5 m² | PASS |
| geometry: prisms open above base | PASS (after curvature correction, see failed attempts) | PASS |
| coverage: ground holes | FAIL: 478 holes, 5141 m²; one 5132 m² hole at (-35, 318), 85 % under the elevated approach deck; 246 more holes below the 1 cm² floor | FAIL: 1084 holes, 5.5 m² in total, largest 0.37 m² (slivers at building/terrain/road outlines); 307 below the floor |
| coverage: road-surface holes | FAIL: 72 holes in road features not covered by any other owner, 0.30 m² | PASS |
| continuity: landing steps (bridge end, step < 2 m) | FAIL: 20 joints, max 2.33 m; every landing step > 0.30 m (DEDUCED: the deck clamp keeps ramps >= level0_upper + 0.3 m) | none < 2 m (all 9 end joints are >= 2 m: decided per cluster) |
| continuity: elevated clusters (bridges) | FAIL 11/11 floating (no traversable end joint). Erasmusbrug cluster (29 features, cut by the region edge): best end 0.92 m, landing steps 2.33 / 2.00 / 1.22 m; 3 clusters with near-miss gaps 0.025-0.078 m | FAIL 7/7 floating. Minimum end step per bridge 9.66 / 6.54 / 5.36 / 4.54 / 3.78 / 3.19 m (one with no end joint); 2 clusters with 0.27 m gaps |
| continuity: elevated internal joints | FAIL: 0 steps, 19 grade breaks > 5 % (max 129 %) | FAIL: 3 deck-to-deck steps, max 0.40 m |
| continuity: road-road joints | FAIL: steps <= 1.3 cm; 306 joints with a grade break > 5 % (max 173 %) | FAIL: steps <= 4.5 cm; 282 grade-break joints (max 1606 %: near-vertical road triangles) |
| continuity: tunnel portals | n/a | PASS: 4 tunnel-road/portal-road joints, step 0.0 m |
| continuity: centreline (NWB) | FAIL: 43/247 lines (10 offset > 0.30 m from the surface, max 5.6 m; 26 with samples over no surface) | NOT_CHECKED (no centrelines shipped) |
| clearance: declared crossings | PASS: 22, min 0.43 m >= 0.15 m declared | PASS: 175, min 1.49 m |
| clearance: road headroom (4.0 m provisional) | FAIL: 3/5, min 2.51 m | FAIL: 20/47, min 1.68 m |
| clearance: tunnel cover (0.5 m) | n/a | PASS: min 2.19 m |
| clearance: bridge support | FAIL: 5/6 (five 1.3-3.4 m bridge_structure fragments, no pier or abutment); Erasmusbrug 5 piers, unsupported 281 m (pylon absent, no declared span) | FAIL 10/10: no piers, no abutment; modelled span = bridge length 10.7-475 m vs NVDB longest span 18.9-60 m |
| clearance: carried road | FAIL: 1/6 (a 1.7 m² fragment) | FAIL 10/10: share 0 (no road surface on any slab) |
| ground contact: buildings | FAIL: 1 sunk all-around (0.86 m); 0 floating; uphill embedding p50 0.31 m, p90 1.29 m, max 4.6 m | FAIL: 1 sunk (0.86 m); 0 floating; embedding p50 2.3 m, p90 6.0 m, max 25.0 m |
| ground contact: piers | FAIL: 4/5 piers' bases 2.57-2.73 m above the adjacent water surface; 5/5 tops 0.21-0.44 m below the deck underside | n/a (no piers) |
| connectivity: drivable graph | FAIL: 42 components, largest 55 % of drivable area; 10 isolated elevated components | FAIL: 27 components, largest 83 %; 7 isolated elevated (every bridge) |
| connectivity: drivable slope (0.15 provisional) | FAIL: 4531 m² of 245,410 m² over the limit; max 173 %; area-weighted p99 0.21 | FAIL: 34,008 m² of 152,136 m² (22 %); p99 1.26; max 16.2 |
| connectivity: NWB topology | measured: 247 links, 3 components, 37 dead ends (6 internal) | NOT_CHECKED |

## Known defects (docs/BASELINE.md): flagged or not
| VIS-1 defect | flagged by | result |
|---|---|---|
| bridge-end vertical slab edges | continuity landing steps + bridge_ends | YES: Rotterdam 0.30-2.33 m steps, no traversable end on any cluster |
| floating deck gap at SE end (Rotterdam) | bridge_ends gap search | **NOT as a gap.** The Erasmusbrug cluster is flagged floating and cut by the region edge (`at_region_boundary`), but the 1 m / 1 m near-miss search finds no gap at that end. The gap is wider or higher, or it lies at the cut (UNVERIFIED). Gaps are found elsewhere (0.025-0.078 m). |
| Bergen slabs 9-13 m up, no piers / road | bridge_ends, bridge_support, carried_road, drivable_graph | YES: 7/7 floating clusters (min end step 3.2-9.7 m), 10/10 without support, 10/10 without a road surface |
| buildings below ground | ground_contact | PARTLY: "sunk all around" (base > 0.5 m below the LOWEST adjacent ground) flags 1 building per region. Uphill embedding (up to 25 m in Bergen) is measured, but no policy was declared for it, so it does not FAIL; a policy (e.g. buried share of the wall height) is a coordinator decision. VIS-1's "59 sunken" used a different metric (highest walkable surface under the building) |
| small interior holes | coverage ground_holes | YES: exact polygon holes. Rotterdam 478 (one 5132 m² under the approach deck = VIS-1's 576-cell patch near e=2.8, n=304); Bergen 1084 slivers (5.5 m²). VIS-1's 1045-cell Bergen patch does not exist in the exact union of the fresh release |

Also new: Rotterdam piers float above the water and do not reach the deck; NWB centrelines hover up to 5.6 m; Bergen
road surfaces carry cross-slopes and near-vertical triangles (slope is |gradient|, so it includes cross-fall);
Bergen deck-to-deck steps reach 0.40 m.

## Profile (single runs, nice 19, <= 4 threads, load 2-7 from other agents; LOCAL-MEASURED)
| stage | Rotterdam wall s | Bergen wall s |
|---|---|---|
| hash 5 artifacts + load scene | ~0.3 + 1.05 | ~0.2 + 0.66 |
| geometry | 14.9 | 9.5 |
| coverage | 13.6 | 9.0 |
| continuity | 6.7 | 1.1 |
| clearance | 2.3 | 5.5 |
| ground_contact | 0.4 | 0.4 |
| connectivity | 0.3 | 0.2 |
| total | 39.4 | 26.5 |
| RSS after checks / process peak | 1.49 GB / 1.93 GB | 0.99 GB / 0.99 GB |
| fully cached rerun | 0.11 s (hash only) | - |
The hot spots are the per-feature GEOS unions in geometry (self-overlap) and coverage, built separately per check
with the same input. They are not optimised yet (candidate: one shared union cache when checks run together).

## Failed attempts (kept as evidence)
1. Building probes placed 0.3 m outside the footprint flagged 312 of 583 Bergen buildings as floating. That was
   probe offset x slope bias. Probes now sit on the outline (plane z at the probe): 0 floating. A mutation test
   restores the old probe and fails `test_slope_does_not_bias_contact`.
2. A raw ENU z test for "prism open above base" flagged 8027 Bergen edges. That was Earth curvature: a level base
   drops by r*dr/R, about 7 mm per 100 m at 470 m from the origin. Fixed with h = z + r²/2R and a 10 mm tolerance.
3. Treating any plan-coincident boundary as a joint produced a 170 m "portal step" (a bore floor below terrain).
   A joint now requires opposite sides and >= 1 shared segment, and underground surfaces meet only portal
   approaches. Two mutation tests (opposite-side rule, gap "touching" exclusion) fail the suite.

## Not decided (NOT_CHECKED, with reasons in the reports)
Watertight solids (none claimed); non-2.5D solid self-intersection; road coverage against SOURCE polygons (needs an
independent source reader); border coverage (domain estimated); portal-cut and elevated-edge steps (need a
wall-closure test); navigational clearance; Bergen centreline profile and NVDB link topology (not shipped);
lane-level drivability.

## After M2-b (2026-12-03, appended by TASK M2-b; VAL-1 code unchanged)
Fresh compiles with the same validator: "M2-a" = snapshot of the HEAD "M2-a" tree (out/m2b/before_*), "M2-b" = working
tree after M2-b (out/m2b/after_*). Reports: out/m2b/reports/{before,after}_{rotterdam,bergen}.json (+ .summary.txt).
All LOCAL-MEASURED. Design: compiler/real/DESIGN_M2b.md; detail: handoffs/M2-b-4.md.
| check (subcheck) | Rotterdam M2-a | Rotterdam after M2-b | Bergen M2-a | Bergen after M2-b |
|---|---|---|---|---|
| geometry: manifold / orientation | 1 / 1 edge | 1 / 1 (unchanged) | 0 / 4 edges | 0 / 0 |
| geometry: 2.5D self-overlap | FAIL 1 building | FAIL 1 (unchanged) | PASS | PASS |
| coverage: ground holes | 476, 8707 m2 (largest 8195) | 477, 8235 m2 (largest 8194) | 1084, 5.5 m2 | 1128, 315 m2 (largest 74 m2, 44 under elevated) * |
| coverage: road-surface holes | 72, 0.30 m2 | 72, 0.30 m2 | PASS | FAIL 1 hole 0.59 m2 (level-1 deck, Nygardstangen I hoyre) |
| continuity: bridge_end_steps (joints over 50 mm / joints) | 30 / 63, max 4.78 m | 17 / 90, max 4.78 m | 1 / 1, 0.53 m | 10 / 15, max 6.34 m (elevated ends by rule) |
| continuity: bridge_ends (floating / elevated clusters) | 8 / 11 | 2 / 6 | 8 / 8 | 2 / 9 |
| continuity: elevated internal steps | 0 over step | 0 over step | 3, max 0.41 m | 4, max 0.95 m (deck-deck junctions next to a landing blend) |
| continuity: tunnel ends | n/a | n/a | PASS | PASS |
| clearance: declared crossings | PASS min 0.56 m | PASS min 0.51 m | PASS min 0.37 m | PASS 179, min 0.28 m |
| clearance: bridge support | FAIL 5/6 (the 5 were level-1 BGT pier plates) | PASS 1/1 | FAIL 11/11, no piers | FAIL 8/11; 33 inferred piers; max unsupported 81 m (viaducts: 2+2 supports blocked by roads) |
| clearance: carried road | FAIL 1/6 | PASS | FAIL 11/11 | FAIL 11/11 (no road surface on NVDB slabs: unchanged scope) |
| ground contact: piers | FAIL 4/5 bases 2.6 m above water | PASS (base at the water level) | n/a | PASS 33 |
| ground contact: pier tops (<= 0.10 m) | FAIL 5/5 | FAIL 5/9 (0.26-0.42 m: pier_top_gap 200 mm + 2T lattice) | n/a | FAIL 33/33 (same rule) |
| connectivity: drivable graph | 34 comps, 6 isolated elevated | 29 comps, 1 isolated elevated | 28 comps, 8 isolated elevated | 20 comps, 2 isolated elevated |
| connectivity: elevated dead ends | 7/10 | 2/5 | 8/8 | 4/9 |

\* Bergen ground holes: the under-elevated holes (largest 74 m2) lie under at-grade deck zones, where by
design (DESIGN_M2a rule 3) the deck IS the surface and no level-0 face exists. The validator counts only level-0
surfaces as ground. Recorded as a validator-semantics question in handoffs/M2-b-4.md (not changed: VAL-1 code is
read-only for M2-b). Rotterdam's 8194 m2 hole is the pre-existing one under the north approach deck.

Landing steps (scene measure, compiler/real/continuity.py, emitted meshes):
- Rotterdam: 20 landing ends, every one <= 37 mm at landing stations (M2-a: 5 ends 129 / 159 / 336 / 345 / 2744 mm).
  Three run-end samples (sample on an elevated-end station 0.5 m past the last landing station) are reported
  separately: 187 / 68 / 232 mm.
- Bergen (centreline ends with a road): median |step| 1471 -> 44 mm, max gap 1200 -> 1000 mm; every end classified
  as a landing and crossed by the centreline is <= 5 mm (II Venstre -1, Nonnekloppen 5); partial landings -40..49 mm;
  the 1.1-6.2 m ends are elevated ends by the PC-1 1 m rule (NVDB Z vs DTM) or deck-deck junctions. Nygardstangen VI
  (NVDB Brukategori Stottekonstruksjon, a retaining wall) is no longer a deck (explicit rule; M2-a dropped it only by
  its mask).
