# DESIGN_VAL1: delivered-artifact validators (TASK VAL-1, 2026-12-03)

Labels: DEDUCED unless marked. Status: implemented in compiler/validate/ (not committed).

## Root invariant
A release is physically plausible only if properties of **the delivered bytes** (visual.glb, collision.o3col,
features.json, provenance.json, bound by manifest.json digests) hold: valid meshes, covered ground, continuous
drivable surfaces, clearances, supported structures, grounded buildings, a connected network. The ownership gate
(ownership_exact) proves "no two owners claim one point and declared orders hold"; it says nothing about gaps, steps,
floating decks or buried buildings. Exact ownership is NOT evidence of physical correctness, so no check here reads
ownership.json verdicts.

## ONE mechanism
`compiler.validate.run.validate_release(release, checks, policy, cache_dir)`:
1. Resolve the release (build dir via the committed CURRENT ref, or a release dir) and sha256 every product file;
   any digest that disagrees with manifest.products is a hard INTEGRITY failure (nothing else is judged).
2. Each check is an independent module with `CHECK_ID`, `CHECK_VERSION`, `run(scene, policy) -> result`.
   Result = {check, check_version, status PASS|FAIL|NOT_CHECKED, subchecks[], findings[] (feature ids, measured values,
   location ENU m), policy (the thresholds it used), profile {wall_s, cpu_s, rss_kib before/after/peak}}.
   A subcheck that cannot be decided is NOT_CHECKED with a reason; a check is FAIL if any subcheck FAILs, NOT_CHECKED
   if all are NOT_CHECKED, else PASS.
3. Geometry the checks judge = collision.o3col (the physics product: f64 ENU, Z up, frame origin), joined to
   features.json by the surface table (feature id, class). The GEOMETRY check proves collision == features.json
   (exact) and glb == features.json (<= declared 1 mm) per feature, so judging one judges all three; line features
   (NWB centrelines) exist only in features.json/glb and are read from features.json.
4. Thresholds live in `policy.Policy` (declared, recorded in every result, reversible). They are semantic policy,
   never tuned to pass. Values without a cited source are marked `provisional` in the record.
5. Cache: verdict key = sha256(check id + version, sha256 of every compiler/validate/*.py, policy record, manifest +
   product digests, numpy/shapely/GEOS versions). Entries are written atomically (tmp + os.replace), carry their key,
   and are re-verified on read; any mismatch recomputes. Loading is lazy: a fully cached run hashes files only.

Replaces: VIS-1 raster heuristics (docs/BASELINE.md items 8/9: 1 m cell holes, sampled sunken buildings) as the
baseline instrument. Does not replace any compiler gate.

## Checks (v1 scope)
| id | decides | not decided (NOT_CHECKED, why) |
|---|---|---|
| geometry | NaN/inf, index range, exact-zero-area tris, duplicate tris, non-manifold edges, inconsistent orientation, inverted normals (up-facing classes must face up; prisms: signed volume with implicit base cap > 0), boundary edges above the base of prisms (holes in walls/roof), 2.5D self-overlap (sum of projected areas - area of union), product consistency | watertightness of closed solids: the release declares none (buildings/piers open at the base, bridge tops partial by construction, scene.py); self-intersection of non-2.5D solids (trimesh/manifold3d need closed manifolds) |
| coverage | ground holes: interior rings of the union of level-0 surface projections; road-feature internal holes not covered by another level-0 surface | road coverage vs SOURCE polygons (sources not in the release; needs an independent source reader) |
| continuity | joints = boundary segments of two walkable features coincident in plan (<= eps_xy), on OPPOSITE sides, sharing >= 1 segment; underground surfaces join only portal approaches; travel-surface steps < passage_clearance are landing steps, larger ones are decided per elevated cluster (floating = no traversable end joint); exact max step (max at a vertex of either side, both sides sampled at every boundary vertex); grade break across the joint; per elevated feature: end steps and free-edge gaps; centreline (NWB) grade, grade break and offset to the surface | Bergen centreline profile (no centreline geometry in the release) |
| clearance | per declared crossing: min (z_over - z_under) over every positive-area plan overlap piece of every triangle pair (affine dz: min at piece vertices); vs declared min_clearance and a provisional road headroom; tunnel cover above bore ceilings; bridge support (piers / abutment joints, unsupported span vs NVDB longest span) | navigational clearance over water (no policy) |
| ground_contact | buildings/piers: base vs adjacent level-0 ground (probes ON the outline, plane z at the probe; probes outside are biased by offset x slope): floating gap, sunk-all-around, roof buried; pier top vs deck underside | - |
| connectivity | drivable-surface graph from traversable joints (step <= policy): components, isolated / dead-end elevated components, tunnel ends; max drivable grade; NWB topology components and internal dead ends (Rotterdam) | lane-level drivability (no lane geometry); NVDB link topology for Bergen (not shipped) |

Vertical: ENU z of the frame. Over a 1 km region, the curvature drop is <= ~4 cm at 700 m, and local vertical
tilt is <= ~1.1e-4 rad. Steps, clearances and grades compare nearby points, so the error is << 1 mm (DEDUCED). No
correction is applied.

## Failure cases handled
Truncated or tampered product (digest mismatch -> INTEGRITY FAIL, no verdicts). Missing optional data (no centrelines,
no relations, no piers) -> NOT_CHECKED with reason, never PASS. Stale cache (code, policy or artifact change) -> key
miss. Corrupt cache file -> recompute. Concurrent runs -> atomic replace, last writer wins with identical content.
Region-boundary cuts are reported as such (feature within `boundary_m` of the delivered extent), never silently
excused.
