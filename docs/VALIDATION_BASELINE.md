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

## After VAL-2 (2026-12-03, TASK VAL-2; validator code changed, compiler unchanged)
New/changed checks (design: compiler/validate/DESIGN_VAL2.md): coverage@2 (decision O), wall_closure@1,
source_fidelity@1 (+ independent raw reader compiler/validate/sources.py), landing_crosscheck@1, ground_contact@2
(pier tops vs the declared construction gap, pier_evidence). Fresh compiles of the current tree:
out/val2/{rotterdam,bergen}/build, releases 318bcf368e3b... (Rotterdam, 189.5 s, 2.49 GB peak) and c2cadbe87cef...
(Bergen, 54.4 s, 1.38 GB): byte-identical to M2-b's out/m2b/after_*. Reports: out/val2/reports/{rotterdam,bergen}.json
(+ .summary.txt). All numbers LOCAL-MEASURED; thresholds marked provisional in policy.py (val-policy@2) were not tuned.

| check (subcheck) | Rotterdam | Bergen |
|---|---|---|
| coverage: ground_holes (decision O: ring area with NO owned surface) | FAIL 474 rings, 1223 m2; largest 1214 m2 inside the 8194 m2 ring at (-48, 352) | FAIL 1095 slivers, 6.3 m2 (largest 0.37 m2) |
| coverage: rings covered by another level (not holes) | 12 rings: 2900 m2 at grade, 4112 m2 elevated only | 49 rings: 285 m2 at grade, 24 m2 elevated only |
| coverage: ground_under_elevated (provisional: cover >= 2 m above rim ground) | FAIL 10 rings, 4112 m2 (4082 m2 under the north approach deck, up to 9.0 m high) | FAIL 39 rings, 24 m2 (largest 6.6 m2) |
| wall_closure: elevated_edge (needs closure / unclosed) | FAIL 5642 / 4162 m, 47 features; mostly level-1 BGT `structure` surfaces 3.2-7.3 m above water/ground with no fascia or underside (774 / 487 / 394 m) | FAIL 3263 / 412 m, 11 bridge_structure (side edges along landing blends, up to 8.1 m uncovered) |
| wall_closure: overhang (edge under a ceiling/deck with nothing below) | FAIL 438 / 283 m (roads/terrain under the north approach deck, up to 8.2 m) | FAIL 1830 / 37 m (terrain under decks near viaduct ends) |
| wall_closure: bank | FAIL 3708 / 169 m (153 m of it <= 0.25 m high: quay `structure` edges) | FAIL 1306 / 11 m (<= 0.73 m) |
| wall_closure: step_edge | FAIL 22 / 22 m (<= 0.11 m) | FAIL 98 / 10 m (max 5.0 m) |
| wall_closure: portal_cut / tunnel_mouth | n/a (no tunnels) | portal_cut FAIL 0.3 m (one sample, 23 m uncovered); tunnel_mouth PASS (34 m needing closure, all closed) |
| wall_closure: void edges (plan gap, region edge excluded) | FAIL 385 m (roads under the north approach) | FAIL 0.46 m |
| source_fidelity: road (BGT wegdeel) | PASS: 1167/1167 matched, class IoU 0.99993, Hausdorff (untrimmed) p50 0.6 mm, p95 7 mm; 3 features lose 21.5 m2 without declared trimmed_mm2 | road_vs_source FAIL: NVDB centreline cover 98.1 %; 117 segments < 95 % (3027353-3-3: 139 m uncovered; Gangfelt 57 %); 891 m2 road > 12 m from any centreline; IoU NOT_CHECKED (no source polygons) |
| source_fidelity: road_verge / water | PASS (IoU 0.99977 / 0.999999) | water PASS (IoU 0.9996; sea rebuilt from OSM coastline independently) |
| source_fidelity: building | FAIL: IoU 0.959; 4 BGT pand missing, 5597 m2 (3 under the north approach: 2860 / 2272 / 435 m2) | PASS: IoU 0.99995; 3 OSM keys absent but 100 % covered by other delivered buildings (overlapping OSM outlines) |
| source_fidelity: pier | FAIL: 9/10 matched (IoU 0.9994); the missing one = declared pier_no_headroom | NOT_CHECKED: NVDB Bru has no pier geometry or span count |
| source_fidelity: domain_coverage (declared box, 5 cm edge strip) | FAIL 35 border slivers, 1.05 m2 (VAL-1's 1066 m2 was the estimated-domain artefact) | FAIL 34 slivers, 0.40 m2 |
| landing_crosscheck (from collision, at the release's landing stations) | FAIL: 14 ends (claim 20), vertex-exact max 107 mm within 0.25 m of a station (claim <= 37 mm); 3 ends > 50 mm (107 / 82 / 52); run-end samples max 242 mm (claim 187 / 68 / 232) | FAIL (cap only): centreline steps -0.1 / +0.3 mm (claim 1 / 5 mm: consistent); full-landing cap max 62.6 mm at Nonnekloppen (claim <= 50 mm); partial-landing centreline -0.4..+0.5 mm (consistent) |
| ground_contact: pier_tops (physical 0.10 m provisional / declared 0.20 m) | FAIL 5/9; gap p50 0.26, max 0.42 m; 5 exceed declared + 0.05 m | FAIL 33/33; gap 0.21-0.40 m; 23 exceed declared + 0.05 m |
| ground_contact: piers_ground | PASS 5 checked; 4 piers with NO ground probe (undecided, reported) | PASS 33 |
| ground_contact: pier_evidence | PASS: 9 piers from BGT pijler polygons (assert INFERRED: conservative) | PASS: 33 piers by NVDB span rule, all INFERRED; derived minimum 52 supports, 33 delivered; count is a derived lower bound, not observed |

Discrepancies with M2-b claims (reported, not re-labelled):
1. Rotterdam landing steps: M2-b measured at 1 m samples near landing stations (compiler/real/continuity.py) and
   claimed <= 37 mm. The delivered collision has deck-road joint vertices 0.25 m from a landing station with steps of
   107 mm (probe-confirmed: deck road level 3 at 3.940 m vs road level 0 at 3.835 m at (486.71, -24.58)). The deck is
   matched AT stations (<= 30 mm within 0.09 m) but not at road vertices between stations (DEDUCED from the probe:
   linear deck between stations vs road nodes off-station). The end count also differs (14 chained ends vs 20).
2. Bergen full landings: cap-wide claim <= 50 mm at 9 points; vertex-exact cap max is 62.6 mm (Nonnekloppen, 2 joint
   samples over 50 mm). Centreline values agree.
3. M2-b-4 says "count OBSERVED" for Bergen supports. The release labels every pier INFERRED; NVDB Bru carries no
   span count, so the count ceil(Lengde / Lengste spenn) - 1 is a derived lower bound (DEDUCED).
4. M2-b-4 item 3 lists "168 m2 of pand G0599.16fd01722b03 (5.9 %) kept as intended" under the north ramp. The delivered
   release has NO feature for that pand (or for 2 neighbours): manifest dropped.building_no_admissible_top = 3. The three
   footprints (5568 m2) lie entirely in the 8194 m2 ground ring; 1213 of its 1214 m2 no-surface area is inside them and
   4354 m2 of elevated deck lies over them (LOCAL-MEASURED).

Failed attempts (evidence kept in handoffs/VAL-2-1.md): (a) wall_closure read the neighbour at the 5 cm probe:
slope x 5 cm read as steps, 2.9 km false step edges in Bergen; fixed (plane at the edge point; mutation M1 fails the
slope test). (b) Low-side edges (water below terrain) were counted as voids (3.2 km); fixed with the low-side /
enclosed rules (mutation M2 fails the tunnel test). (c) Clipped coastlines did not node with the box outline (1 face,
water IoU 0); fixed by noding full coastlines (mutation M4 fails the coastline-side test).

Profile (final runs, nice 19, <= 6 threads, machine load 17-23 from other agents: timings are noisy):
| check | Rotterdam wall s | Bergen wall s |
|---|---|---|
| geometry / coverage / continuity / clearance | 21.3 / 27.0 / 10.9 / 10.1 | 11.9 / 11.5 / 1.6 / 7.4 |
| ground_contact / connectivity | 0.8 / 0.5 | 0.4 / 0.2 |
| wall_closure (818k / 454k edge samples) | 6.3 | 2.5 |
| source_fidelity (raw hash + read + transform + compare) | 18.2 | 4.3 |
| landing_crosscheck | 0.3 | 0.05 |
| total / process peak RSS | 97.7 s / 2.02 GB | 41.1 s / 1.07 GB |
| fully cached rerun | 0.19 s | 0.17 s |
coverage@2 roughly doubles coverage time (per-ring cover split). Cache key = check id/version + sha256 of every
compiler/validate/*.py + policy record + manifest/product digests + library versions; raw source bytes are bound
because sources.py refuses any raw file whose sha256 differs from manifest.inputs (inside the manifest digest).

Still NOT_CHECKED: watertight solids, non-2.5D self-intersection, navigational clearance, Bergen road polygons (no
source polygons), Bergen pier positions (no source), Rotterdam centreline vs source (judged by wegdeel polygons),
lane-level drivability; wall_closure is sampled every 0.5 m (gaps shorter than that can be missed).

## After M2-c (2026-12-03, TASK M2-c; compiler/validate unchanged, compiler/ownership_exact.py unchanged)
Root-cause reassessment and ONE mechanism: compiler/real/DESIGN_M2c.md. Detail: handoffs/M2-c-3.md. "before" = the
current validator on the VAL-2 releases (318bcf..., c2cadbe...; byte-identical to M2-b; HEAD compiles of the same
geometry: out/m2c/{rot,ber}_head). "after" = out/m2c/rot_a5 (524546cd6629...) and out/m2c/ber_a5 (6eba7533cd1c...). Every verdict is identical to
the pre-rename runs rot_a3 / ber_a4 (one edit-rule name changed: deck_band -> deck_clamp). Reports:
out/m2c/reports/{before_rot,rot_a5,before_ber,ber_a5}.json. All numbers LOCAL-MEASURED. The ownership gate is
OK in both regions (Rotterdam 1373 stacked, Bergen 1221 stacked).

| check (subcheck) | Rotterdam before | Rotterdam after M2-c | Bergen before | Bergen after M2-c |
|---|---|---|---|---|
| landing_crosscheck: landing_steps (every declared end) | FAIL 106.7 mm max, 3/14 ends > 50 mm, run-end 242 mm | 14/14 ends <= 50 mm, max 40.8 mm, run-end 33.8 mm; status FAIL only on claim_consistent (40.8 > M2-b claim 37 + 1) | FAIL full-landing cap 62.6 mm (Nonnekloppen) | PASS: full caps 24.8 / 0.1 / 0.1 mm; partial centreline -0.4..+0.5 mm |
| coverage: ground_holes (no surface) | 1223 m2, largest 1214 m2 | 11.6 m2, largest 1.7 m2 | 6.3 m2 | 6.3 m2 |
| coverage: ground_under_elevated | 4112 m2, 10 rings | 35 m2, 17 rings | 24 m2 | 24 m2 |
| source_fidelity: building_vs_source | FAIL 4 missing, 5597 m2, IoU 0.959 | FAIL 1 missing, 29 m2 (a BGT pand at relatieveHoogteligging 2: declared out of scope, bgt_pand(level!=0)), IoU 0.995 | PASS | PASS |
| wall_closure: overhang unclosed | 283 m | 12.6 m | 36.8 m | 37.6 m |
| wall_closure: void edges | 385 m | 0.01 m | 0.46 m | 0.46 m |
| wall_closure: elevated_edge unclosed | 4162 m | 4268 m (not addressed: thin level-1 BGT structures, taper sides) | 412 m | 412 m |
| continuity: bridge_end_steps (joints over 50 mm) | 17 / 90 | 16 / 90 | 10 / 15 | 10 / 15 |
| geometry: manifold / down-facing roofs / 2.5D overlap | 1 / 29 / 1 | 1 / 29 / 1 (unchanged) | 0 / 0 / 0 | 0 / 0 / 0 |
| ground_contact: pier_tops | FAIL 5/9 | FAIL 5/9 (policy question, handoff) | FAIL 33/33 | FAIL 33/33 |
| clearance: bridge_support | PASS | PASS | FAIL 8/11 | FAIL 8/11 (no source for positions) |
| connectivity: drivable_graph | 29 comps | 29 comps | 20 comps | 20 comps |

Every Rotterdam landing end (validator, max |dz| within 0.6 m of a declared station / at <= 0.25 m), ENU m:
(13.5, 481.6) 40.8/4.8; (498.8, -39.2) 40.5/7.4; (500.4, -25.2) 25.7/10.7; (494.1, -28.0) 25.2/14.2 (run-end 33.8);
(492.8, -44.3) 23.7/9.0; (-81.1, 434.7) 21.6/10.8; (-87.2, 433.7) 18.9/9.0; (-62.4, 438.6) 17.2/5.8;
(-38.9, 402.9) 16.8/15.3 (run-end 30.2); (478.7, -56.1) 15.5/7.7; (-91.1, 432.6) 13.3/6.6; (149.0, -496.1) 11.2/4.7;
(-7.5, 478.4) 3.0/3.0; (459.1, -65.3) 2.4/2.4 (run-end 30.5). Bergen full landings: Nonnekloppen cap 24.8 mm
(centre 0.3), II Venstre 0.1, II Hoyre 0.1. Partial landings: centreline -0.4..+0.5 mm. Their cap-wide maxima
(29-3779 mm) include stations the scene classifies as elevated (validator note: reported, not failed).

Clean compile (nice 19, <= 6 threads, load 1-4): Rotterdam HEAD 213.6 s / 2,158,576 KiB / release 87,470,030 B;
after 194.1 s (repeat 190.9 s) / 2,135,624 KiB / 87,946,441 B. Bergen HEAD 43.2 s / 1,409,340 KiB / 52,835,727 B;
after 41.1 s (repeat 42.4 s) / 1,380,504 KiB / 52,835,222 B. Double compile is byte-identical: Rotterdam
524546cd6629... == 524546cd6629...; Bergen 6eba7533cd1c... == 6eba7533cd1c....
Renders: out/m2c/render_{rot,ber}_{head,a3,a4}/, with 4 copied to docs/screens/m2c/.

## After EDGE-1 (2026-12-03, TASK EDGE-1; compiler/ownership_exact.py unchanged)

Design: compiler/validate/DESIGN_EDGE1.md. Detail: handoffs/EDGE-1-5.md. Folded review findings: M2-R2-03/04/06/07/08.
Findings M2-R2-01/02/05 remain open (construction work that overlaps REF-1).

Validator versions: landing_crosscheck@2, wall_closure@2, ground_contact@3, clearance@2, val-policy@3.

Columns:
- "before" = the NEW validator run on the M2-c releases out/m2c/rot_a5 and ber_a5.
- "after" = out/edge1/rotterdam/build (release 1d9c460e87bd...) and out/edge1/bergen/build (release ede5c64e1129...).
- Reports: out/edge1/reports/{before_rotterdam,rotterdam_build,before_bergen,bergen_build}.json.

The ownership gate is OK in both regions (stacked 1373 / 1221). All numbers are LOCAL-MEASURED.

Landing tolerance: 50 mm. This is an INTERIM development tolerance, recorded in policy.interim and in each report's
measured.tolerance_status. The final road-quality goal is shared continuous boundaries with no avoidable step.
The verdict now comes from that policy alone. The M2-b claims are kept as `historical_claims`, keyed by the M2-b
manifests. They are diagnostic only.

| check (subcheck) | Rotterdam before | Rotterdam after | Bergen before | Bergen after |
|---|---|---|---|---|
| landing: expected / unresolved / failing ends / failing undeclared crossings | FAIL 14 / 0 / 0 / 1 | FAIL 14 / 0 / 0 / 1 | FAIL 11 / 1 / 6 / 0 | FAIL 11 / 1 / 6 / 0 |
| landing: per-end max, mm (min / median / p90 / max over ends) | 3.0 / 22.6 / 38.5 / 40.8 | same | 0.1 / 271.4 / 632.1 / 1542.3 | same |
| landing: contact joint length over 50 mm, all contacts incl. lateral (diagnostic) | 167.3 m | 167.3 m | 38.1 m | 38.1 m |
| elevated_edge: failing / all unclosed / declared open (m) | FAIL 4268.0 / 4268.0 / 0 | FAIL 674.6 / 4268.0 / 3593.3 | FAIL 411.6 / 411.6 / 0 | FAIL 411.6 / 411.6 / 0 |
| . declared_open_over_water / _high_clearance | 0 / 0 | 3535.1 / 58.2 | 0 / 0 | 0 / 0 |
| . missing_structure_solid / _carried | 7.8 / 0.004 | 7.8 / 0.004 | 411.6 / 0 | 411.6 / 0 |
| . uncarried_travel_surface / open_surface_low_edge | 449.4 / 0 | 449.4 / 217.4 | 0 / 0 | 0 / 0 |
| . undeclared_open_edge / invalid_open_declaration / region_clip | 3810.7 / 0 / 22.7 | 0 / 0 / 22.7 | 0 / 0 / 0 | 0 / 0 / 0 |
| pier_tops (as-built bearing): piers / bearing / failing | FAIL 9 / 4 / 5 | PASS 9 / 9 / 0 | FAIL 33 / 0 / 33 | PASS 33 / 33 / 0 |
| pier_tops: gap at bearing point, m (min / p50 / max) | -0.000 / 0.263 / 0.287 | -0.000 / 0.048 / 0.051 | 0.207 / 0.279 / 0.397 | 0.051 / 0.051 / 0.052 |
| bridge_support: measured structural defects / piers not bearing | FAIL 1 / 5 | PASS 0 / 0 | FAIL 9 / 33 | FAIL 2 / 0 |
| bridge_support_observation_gap: bridges | PASS 0 | PASS 0 | FAIL 1 | FAIL 6 |
| pier_evidence (NVDB): derived lower bound / delivered / bearing | - | - | PASS 52 / 33 / 0 | PASS 52 / 33 / 33 |
| unchanged: overhang / void / step_edge unclosed (m); coverage no-surface / under-elevated m2; buildings missing | 12.6 / 0.012 / 21.4; 11.6 / 34.9; 1 | same | 37.6 / 0.46 / 9.9; 6.3 / 24.0; 0 (3 declared) | same |

### Landing steps per end (after; collision |dz| over every contact sample of the end, visual max at the same pairs)

Rotterdam, ENU m (n, then min / median / p90 / max in mm):

| end | n | min | median | p90 | max | visual max | status |
|---|---|---|---|---|---|---|---|
| (13.5, 481.6) | 289 | 0.0 | 0.0 | 0.6 | 40.8 | 40.8 | PASS |
| (498.8, -39.2) | 39 | 0.1 | 0.2 | 26.9 | 40.5 | 40.5 | PASS |
| (494.1, -28.0) | 215 | 0.0 | 0.3 | 5.6 | 33.8 | 33.8 | PASS |
| (459.1, -65.3) | 315 | 0.0 | 0.2 | 0.4 | 30.5 | 30.5 | PASS |
| (-38.9, 402.9) | 311 | 0.0 | 0.2 | 4.0 | 30.2 | 30.2 | PASS |
| (500.4, -25.2) | 5 | 1.2 | 10.7 | 23.5 | 25.7 | 25.7 | PASS |
| (492.8, -44.3) | 104 | 0.1 | 0.2 | 10.2 | 23.7 | 23.7 | PASS |
| (-81.1, 434.7) | 71 | 0.0 | 0.1 | 1.5 | 21.6 | 21.6 | PASS |
| (-87.2, 433.7) | 46 | 0.1 | 0.7 | 18.2 | 18.9 | 18.9 | PASS |
| (-62.4, 438.6) | 118 | 0.0 | 0.1 | 7.3 | 17.2 | 17.2 | PASS |
| (478.7, -56.1) | 167 | 0.1 | 0.2 | 9.0 | 15.5 | 15.5 | PASS |
| (-91.1, 432.6) | 37 | 0.1 | 0.1 | 13.1 | 13.3 | 13.3 | PASS |
| (149.0, -496.1) | 58 | 0.0 | 0.1 | 9.3 | 11.2 | 11.2 | PASS |
| (-7.5, 478.4) | 254 | 0.0 | 0.1 | 0.4 | 3.0 | 3.0 | PASS |
| UNDECLARED centreline crossing (-52.7, 440.7) | 5 | 91.7 | 94.8 | 99.8 | 101.1 | 101.1 | FAIL |
| UNDECLARED centreline crossing (-90.5, 433.5) | 5 | 0.5 | 3.0 | 6.0 | 6.5 | 6.5 | PASS |

Bergen full landings (the M2-c verdict holds):

| end | n | min | median | p90 | max | status |
|---|---|---|---|---|---|---|
| Nonnekloppen | 53 | 0.0 | 0.3 | 0.4 | 24.8 | PASS |
| II Høyre | 57 | 0.0 | 0.1 | 0.1 | 0.1 | PASS |
| II Venstre | 35 | 0.1 | 0.1 | 0.1 | 0.1 | PASS |

Bergen partial landings, now judged cap-wide as M2-R2-03 requires:

| end | n | min | median | p90 | max | status |
|---|---|---|---|---|---|---|
| I høyre (-260.4, -426.0) | 112 | 0.0 | 0.1 | 470.9 | 1542.3 | FAIL |
| III (-288.1, -456.0) | 27 | 0.2 | 0.3 | 228.6 | 531.0 | FAIL |
| I høyre (-270.3, -473.8) | 35 | 0.0 | 0.3 | 154.5 | 515.0 | FAIL |
| viad V (-313.2, -251.8) | 29 | 0.1 | 0.8 | 127.2 | 459.6 | FAIL |
| III (-327.1, -268.6) | 56 | 0.0 | 0.1 | 7.2 | 408.6 | FAIL |
| V (-192.0, -344.3) | 29 | 0.1 | 0.4 | 22.1 | 134.2 | FAIL |
| IV (-250.6, -394.6) | 29 | 0.0 | 0.1 | 0.1 | 29.0 | PASS |
| II Venstre (-257.0, -337.8) | 0 | - | - | - | - | UNRESOLVED |

II Venstre partial has no matched contact sample in its cap. The visual step equals the collision step within
0.1 mm everywhere.

### Interpretation (DEDUCED unless marked)

1. **Landings.** Construction did not change between before and after. The new verdicts come from the
   population and policy rules.
   - Rotterdam's 14 declared ends all pass the interim tolerance. The release now fails only on an undeclared
     centreline crossing at (-52.7, 440.7), a 92-101 mm step. M2-b's population never contained it (render:
     docs/screens/edge1/rotterdam_62_undeclared_crossing_step_after.png, a see-through slit along the joint).
   - Bergen partial caps carry steps of 0.13-1.54 m, all below the passage clearance. The render shows slits and
     an open side at I høyre (docs/screens/edge1/bergen_61_partial_cap_step_after.png). This is the construction
     problem of M2-R2-01/02 (REF-1) and is not patched here.
2. **Elevated edges, Rotterdam.**
   - 3593 m of the 4268 m are physical free edges of thin top-only BGT kunstwerkdeel steiger/ponton surfaces over
     water. The construction now declares these surface_model=open_surface. The validator checks each declaration
     against the geometry and the space below the edge.
   - 217 m are declared open surfaces whose edge is less than 2 m above non-water. They FAIL (open_surface_low_edge):
     a declaration does not hide a step. Features: 0532 173 m (stop 2.19 m), 0499 27.5 m, 0503 13.3 m, 0505, 0506.
   - 449 m are BGT wegdeel footpaths and green at levels 1-3 with no carrying structure in the sources
     (uncarried_travel_surface: missing structural geometry, no source evidence, not invented).
   - 7.8 m are a bridge slab side (missing_structure_solid).
   - No fascia or underside was added: BGT and PC-1 give no thickness or support data for these features.
3. **Elevated edges, Bergen.** All 412 m are missing_structure_solid: bridge_structure sides along landing blends.
   This is the construction fix of M2-R2-02 (joint walls from shared nodes) and is left open.
4. **Pier bearing.**
   - The exact gate makes FLAT surfaces closer than T = 50 mm one surface. Back-to-back contact is allowed for
     steep pairs only (compiler/ownership_exact.py docstring). A 0 mm pier gap failed the Bergen gate:
     DOUBLE_OWNERSHIP, min |dz| 7 mm (LOCAL-MEASURED).
   - pier_top_gap_mm is now 51 (T + 1 mm). The pier head sits at the exact minimum of the deck underside over its
     footprint, minus 51 mm, without the 2T lattice.
   - The remaining 51 mm void is a representation limit of the gate. It is declared in the region param_notes.
     Physically the gap is 0.
   - Validator bearing allowance: pier_top_gap_max_m = 0.10 (provisional, kept).
   - Two Rotterdam bearing-point values are below 51 mm (-0.1 mm and 47.7 mm) while the gate passes. They were not
     investigated. HYPOTHESIS: contact with a neighbouring level>=1 surface along the footprint boundary.
5. **Bergen supports.**
   - bridge_support counts only bearing piers. Its 2 defects are floating decks with no bearing pier and no
     abutment joint: Nygårdstangen I Venstre (14 m) and Fløyfjell sør (16 m).
   - The 6 observation-gap bridges have spans over NVDB Lengste spenn where inferred candidates were blocked. NVDB
     has no pier positions. No piers were fabricated.
   - Every candidate is accounted for: candidates = reported for all bridges.
   - The derived bound differs between NVDB Lengde and the centreline length (Fløyfjell 4 vs 3, Viad H 12 vs 11,
     II Venstre 2 vs 3). It is labelled DERIVED in both cases.

### Double compile

- Every product file (collision, features, visual, provenance, ownership, ledger) is byte-identical between the two
  compiles of each region.
- The manifest differs only in `code` (compiler/real/*.py digest). Other agents edited compiler/real/*.py
  between the two compiles (scene.py and scene_no.py hooks from M3-T/M3-B, new modules). LOCAL-MEASURED.
- A double compile of Bergen from a frozen snapshot of the tree is byte-identical (release 6979b0bf0587...).
- Rotterdam was not repeated from a snapshot (450 s per compile at load 12-25).

### Compile cost

| region | wall time | peak RSS | release size |
|---|---|---|---|
| Rotterdam | 451 / 470 s | 2.01 GB | 87,963,040 B |
| Bergen | 80 / 102 s | 1.36 GB | 52,843,817 B |

These timings are noisy: machine load was 12-25 from other agents' compiles.

### Cache (M2-R2-08)

The key now covers:
- the whole policy record;
- the shared compiler code the validator imports (product_formats, coordinates, workspace, canon, identity, store,
  build);
- the runtime (python, numpy, shapely, geos, pyarrow, pyproj, proj);
- for source_fidelity and landing_crosscheck, the sha256 of every raw file and PROJ grid.

The warm-vs-cold test is in compiler/tests/test_validate.py.

## After REF-2 (2026-12-03, TASK REF-2; compiler/validate and compiler/ownership_exact.py unchanged)
Design: compiler/real/DESIGN_REF2.md. Detail: handoffs/REF-2-3.md. Region switch params.refline_decks in
compiler/real/regions/{rotterdam,bergen}_slice1_refline.json (hook: compiler/real/pipeline_real.py; wrapper
compiler/real/scene_refline.py; mechanism compiler/real/refline/{integrate,scene_sites}.py).
Columns: "before" = the same code with the switch off (Bergen: out/ref2/bergen_base, validator verdicts identical to
the EDGE-1 "after" report out/edge1/reports/bergen_build.json; Rotterdam: the EDGE-1 "after" report). "after REF-2" =
out/ref2/bergen/build (dea34006b2b2...) and out/ref2/rotterdam/build (28a232547b3b...). Reports:
out/ref2/reports/{bergen_base,bergen,rotterdam}.json; per-group joints: out/ref2/reports/bergen_landing_compare.json.
Gate OK in both regions (stacked Bergen 1221, Rotterdam 1373). All numbers LOCAL-MEASURED.

Accepted refline groups: Bergen 1 of 11 (Nonnekloppen); Rotterdam 0. Every other group is declared in the manifest
(scene.report.refline.rejected / skipped) and keeps its M2-c/EDGE-1 geometry: Bergen 6 DECK_DECK_OVERLAP, 3
CONTACT_OVER_LEVEL0_PRISM, 2 FREE_END_AT_FOREIGN_STRUCTURE; Rotterdam Erasmusbrug GATE_WINDOW (M2-c banded building
parts under the south ramp, R2-05), deckgrp-dcd5 skipped (no NWB reference line configured).

| check (subcheck) | Bergen before | Bergen after REF-2 | Rotterdam |
|---|---|---|---|
| landing: Nonnekloppen end, collision max / p90 (n) | 24.8 / 0.4 mm (53) | 0.0 / 0.0 mm (17) | no accepted group |
| landing: expected / unresolved / failing ends | 11 / 1 / 6 | 11 / 1 / 6 | identical to EDGE-1 after |
| refline deck/approach joint samples, delivered release (landing.deck_road_samples) | - | 32 samples, max 0.0 mm | - |
| refline deck edge vs remnant of the replaced road beside the abutment (lateral, diagnostic) | - | 14 samples, max 1179 mm (3 m of edge) | - |
| elevated_edge: missing_structure_solid | 411.6 m | 397.0 m | identical |
| void edges / overhang unclosed / step-edge unclosed | 0.46 / 37.6 / 9.9 m | 0.12 / 41.6 / 10.7 m | identical |
| coverage: no-surface holes / under-elevated | 6.34 / 24.0 m2 | 6.38 / 24.0 m2 | identical |
| continuity: bridge_end joints over 50 mm / road_road over 50 mm | 10 of 15 / 0 | 10 of 16 / 0 | identical |
| road_road max grade break / drivable max grade | 16.1 / 16.2 | 21.0 / 20.9 (conformed ground at the abutments) | identical |
| drivable_graph components / headroom below limit | 20 / 23 of 48 | 20 / 22 of 47 | identical |
| pier_tops / declared_crossings | PASS / PASS (179) | PASS / PASS (176) | identical |

Trial (not delivered): with Nygardstangen V and III also accepted, their approaches ended at foreign decks and the
validator measured landing ends of 823 and 1435 mm (before: 134 and 531 mm), plus 2 road_road joints of 1.13 m and
41 m2 more ground under elevated surfaces. The FREE_END_AT_FOREIGN_STRUCTURE rule was added because of this.

Compile (nice 19, 3 threads, load from other agents): Bergen 65.7 s / 1,417,260 KiB / 52,863,650 B (repeat 79.6 s);
Rotterdam 272.2 s / 2,541,748 KiB / 88,053,494 B (repeat 269.6 s).
Double compile: Bergen byte-identical (dea34006b2b2... == dea34006b2b2...). Rotterdam: all five products and the
scene digest are identical. The manifests differ only in adapter.version.code (9e635dad... vs 1d9866a3...), because
another agent edited compiler/real/scene.py (22:53) and terrain_adaptive.py (22:59) between the two compiles
(out/ref2/mtimes_{before,after}.txt). A clean repeat needs a quiet tree.
Renders: out/ref2/render_bergen_bru703759791_{oblique,low}.png (copied to docs/screens/ref2/).

## Overall states and exit codes (REV-1)

Per-check `status` (PASS / FAIL / NOT_CHECKED) is unchanged and legacy `report.status` keeps its old aggregate (PASS
when nothing failed, even if subchecks were NOT_CHECKED). Gate on `report.overall_state`, with detail in `report.overall`.

| overall_state | meaning | exit |
|---|---|---|
| COMPLETE_PASS | every mandatory check ran, nothing FAIL, no unclassified NOT_CHECKED | 0 |
| FAIL | any FAIL subcheck (or integrity failure: exit 4) | 1 (integrity 4) |
| INCOMPLETE | a mandatory check did not run (e.g. `--checks` subset, empty check) or a NOT_CHECKED subcheck is unclassified; publication kind: a source check unavailable | 3 |
| PASS_WITH_OPTIONAL_UNAVAILABLE | only optional source checks (`source_fidelity`, `landing_crosscheck`) could not run (raw sources / PROJ grids absent) | 5 |

Usage error is 2. `--allow-incomplete` maps INCOMPLETE and PASS_WITH_OPTIONAL_UNAVAILABLE to exit 0 (the report still
records the state); it never rescues FAIL or an integrity failure. `--release-kind publication` makes the two source
checks mandatory. The report is always written, including on FAIL, so failed experimental outputs stay inspectable.

NOT_CHECKED subchecks are classified in `compiler/validate/report.py` (`classify_unchecked`): NOT_APPLICABLE (the release
has no such population, counted), KNOWN_GAP (documented non-certification, listed in `overall.not_certified`),
SOURCE_UNAVAILABLE. Anything else is UNCLASSIFIED and fails closed to INCOMPLETE.

Scope: exact ownership validation (`ownership_exact`) and this suite are NOT a general certification of solid
intersection, coverage obligations, continuity, clearance or drivability. COMPLETE_PASS means the implemented checks ran
and passed, not that those properties are certified; `overall.not_certified` lists the explicit gaps.
