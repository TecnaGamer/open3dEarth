# DESIGN M3-B: detailed buildings (roofs, parts, facade semantics) (TASK M3-B, 2026-12-03)

Labels: LOCAL-MEASURED (LM), DEDUCED (D), ESTIMATE (E). ownership_exact.py and compiler/validate/ are not edited.

## Sources and technology selection (focused assessment)
| Candidate | Verdict | Evidence |
|---|---|---|
| 3D BAG LoD2.2 roof faces (CC BY 4.0, already fetched) | **REUSE as roof evidence, re-meshed** | 343 buildings, every one with LoD1.2/1.3/2.2 solids + RoofSurface semantics (LM). Footprints differ from BGT pand: IoU p10 0.84, Hausdorff p90 5.8 m (LM), so the solid cannot be shipped as is. |
| 3D BAG mesh as delivered geometry | REJECT | Its footprint is not the scene's partitioned BGT ring: a ground hole or double ownership at every mismatch (D). |
| AHN4 LAZ (CC0; 3 sub-tiles in cache) | **Independent evaluation only** | PDAL extract class 6 -> roof error of delivered meshes. Own roof fitting from AHN = re-implementing Roofer; deferred. |
| Roofer / 3dfier / City4CFD (GPL/AGPL) | DEFER (local eval only) | Not installed; installs not authorized. 3D BAG already IS Roofer output on AHN (D). |
| PDAL (BSD) | REUSE (eval) | Present in envs/pdal (pixi), already used by PC-1. |
| cjio / CityGML readers | REJECT as dependency | Not installed; the pages are CityJSON 2.0 JSON; a 60-line reader is enough. No CityGML locally. |
| CGAL straight skeleton, scikit-geometry | DEFER | Not installed. OSM roof:shape is tagged on 43/887 Bergen buildings only (LM). |
| OSM roof:shape templates on the oriented box (own) | **NEW, small** | gabled/hipped/pyramidal/skillion/flat on near-rectangular footprints; the BNE approach (algorithmic reference). |
| Procedural facades | **MATERIAL-LEVEL attributes only** | floors, storey height, bay spacing, emissive placeholder: PROCEDURAL; no geometry, so collision is unchanged. VISUAL-ONLY geometry (recesses, cornices) deferred: the products have no visual-only channel yet. |
| BNE buildings.py / lod2roofs.py / lod2_classify.py | algorithmic / regression reference (research/BNE_REUSE.md) | BNE reduces LoD2 to (shape code, heights) and re-predicts roofs; we keep the measured faces. |

## Root invariant
A building is ONE owner's closed shell above its flat base: roof triangles partition the footprint in plan (2.5D, up
facing), walls close every roof edge down to the base or to the lower roof piece, and every shared vertical edge has
the same column levels on both sides. The roof never meets another owner with a fading step: along every edge shared
with another owner, the height difference is 0 at both ends (identical vertices) or > T (50 mm) with one sign per owner
pair (D, ADR-reassessment 1a.5; the 2T lattice is the LoD1 special case). Collision comes only from this shell.

## ONE mechanism: per-block roof arrangement (replaces the LoD1 flat top for eligible buildings)
1. Block = buildings connected through shared ring vertices. A block is eligible only if no member is under a deck
   (deck_ceiling None, no band parts) and no ring vertex is shared with a pier. Others keep the LoD1 path unchanged.
2. Roof evidence per building: 3D BAG LoD2.2 RoofSurface planes (Newell normal; |n_z| >= 0.17), interior roof edges
   only (edges on the 3D BAG outline lie mm..m from the BGT ring), dangling ends extended 3 m. Lines are kept >= 0.25 m
   from the BGT ring, with a straight connector from each cut end to the ring (snapped to a ring vertex within 0.5 m).
   Unmatched building: one flat face at the LoD1 plan top (INFERRED).
3. ONE exact float noding (shapely union_all, no grid) of all block rings + lines, polygonize. Every new vertex is
   shared by every face that touches it. Faces get the plane of the 3D BAG face containing their representative point,
   else the nearest face (extension, clamped to b3_h_dak_min/max; reported as uncovered area).
4. Heights per (face, vertex) in integer mm; construction rules raise only (monotone fixed point, cap 50 rounds):
   unify within T; one value per building at shared vertices; roof >= ground + T + 1 mm on the ring; crossing planes
   on an interior edge equalized; owner pair: cheapest of {equalize, lift A > B + T, lift B > A + T}.
5. Internal steps (two faces of one building > T apart along an edge): a transition band on the lower side (single-
   sided buffer, width max(0.20 m, 0.05 x step)) noded into a second arrangement pass; band vertices take the highest
   non-band plane there (steep, never vertical). Fail closed per building (demoted to its flat LoD1 top on the 2T
   lattice, block re-meshed): an edited non-band roof triangle steeper than any evidence plane (|n_z| < 0.17), or a
   remaining vertical step (two heights at one vertex, e.g. at a band end).
   Then per block: roof CDT per face (no Steiner points), exterior walls to the base with block column levels; shell
   checked closed above the base, else the whole block keeps LoD1 (reported).
6. Bergen: the same mesher with faces from the OSM roof:shape template (eave/ridge from height, building:levels,
   roof:height, roof:levels; INFERRED); untagged buildings stay flat (no fabricated roof shape).

## Why steps and crossing party profiles are demoted (root cause, LOCAL-MEASURED rounds rot_d1..d4, ber_d1)
Two up-facing surfaces that share plan xy at different z (a party edge, an internal step) are separated in the
shipped quanta by the up-axis tilt (<= ~3.5e-4 rad x dz) plus rounding. The exact gate then sees stacked slivers
(between owners: one sign per pair, never 0 < dz <= T) and validate.geometry sees self-overlap (same owner). Height
edits that force consistency make near-vertical slivers beside the neighbour's party wall (gate: steep, same-facing).
A crossing party profile (gable next to a flat roof between eave and ridge) cannot be represented by one owner per
pand. Structural options, not built here: building PARTS as separate owners split at step lines (one sign per part
pair), and band end caps that close the remaining vertical steps at band ends (205 of 226 demotions, LM).

## Semantics carried (per property kind)
footprint (BGT/OSM: OBSERVED), roof geometry (3D BAG faces: OBSERVED-derived; extension/edits: INFERRED; OSM template:
INFERRED), roof_type (3D BAG b3_dak_type or OSM roof:shape: OBSERVED), floors (3D BAG b3_bouwlagen: INFERRED estimate;
OSM building:levels: OBSERVED), usage (OSM building tag OBSERVED; BAG gebruiksdoel not fetched: UNKNOWN), roof material
(no source: UNKNOWN), facade grid + emissive placeholder (PROCEDURAL, MATERIAL-LEVEL), building part id (3D BAG
BuildingPart id, stable external key; OSM way id).

## Failure cases
Footprint vertex shared with a deck-capped building or pier (block excluded). Interior lines nearly collinear with the
ring (only interior roof edges used; faces < 0.05 m2 merged by dropping their face's plane choice to the neighbour).
Crossing planes along an edge (equalized). Non-convergence of the pair rule (cap 50 rounds, block falls back to LoD1,
reported). Exactly degenerate triangles after quantization (dropped by encode, as today). Missing 3D BAG match (flat).

## Acceptance (delivered releases, compiler/validate)
Gate OK both regions; geometry (manifold, orientation, prism_open_above_base, self_overlap) and ground_contact no new
failures vs M2-c; coverage ground_holes no new holes; source_fidelity building unchanged; double compile byte-identical;
roof RMSE vs AHN4 class 6 lower than the LoD1 release on the same buildings (independent read); triangle count, size,
compile time reported before/after.
