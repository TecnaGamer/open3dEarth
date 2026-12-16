# R2-4c-2 design before implementation

DEDUCED — Follow R2-4c_PLAN B1–B9 and decisions 10.7–9. Replace experimental
range merging after measuring it. Index version, node verdict, WebGL2,
quantization and opt-in govern requests only. Carry the one index cap
through worker init and readBlob. Match the response to its job, accepting
only a reported 208 downgrade. The validated header alone selects build
mode. No global layout state across jobs, cancellations, eviction or ID
reuse. Missing evidence stays classic. Both geometry gates must measure
every present class even when empty. Worker retry must preserve GPU bytes.

DEDUCED — Build off root until complete. Preflight transparency before any
chunk, reject the tile on failure. Use the chunk's frame, integer bounds
and one set of attribute views. Dense groups, materials and draw records
share an ordinal. Demote mixed alpha tests to classic draws to preserve
depth behaviour. Texture waits and slot fades visit each material. Picks
resolve records through that ordinal or the single draw and tile parent,
never by offsets. Only test stats expose identity. Warm admission keeps
mesh caps and byte accounting, adaptive estimates count draws. Restore
temporary upload state even on exceptions. Keep the default replay stable.

DEDUCED — Require plan A1–A9 including 33 tiles, 2251 draws, 80507314
bytes, per-vertex checks, seeded rays with ambiguity capped per tile,
mixed lifetime and corruption controls. Test browser only if available
in isolation. Rebuild distinct siblings, compare manifests and repin
live links separately. Discard interrupted outputs, preserve historical
sites and logs. Windows GPU timing and adoption remain R2-4d decisions.

## Reassessment after the first corpus run

LOCAL-MEASURED — Comparing two decoded positions directly exceeded 3.1 mm
at L0/L1 and 2 mm at L2. On the first eight tiles 173–307 of 1000 classic
rays already met the ambiguity rule before comparing identities.

DEDUCED — Per coordinator continuation, D2 constrains each reconstruction
against its source. For each tile/class, take exact emitted positions from
the R2-4b oracle (including facade partition ordering), reconstruct each
layout with the same f32 rounding, and measure E0 and E2 as the respective
maximum absolute component errors. Require both independently <= D2.
For every coordinate |p0-p2| <= |p0-p| + |p2-p| <= E0 + E2. A single D2
bound on that difference assumes correlated rounding, contradicted by the
two lattice origins and steps. This corrects the derivation while preserving
both absolute limits. Check actual mesh transforms separately.

DEDUCED — Keep the seeded corpus unchanged. Count the original classic
edge and near-tie rule first. Resolve every hit independently by faceIndex
against validated intervals, even on ambiguous rays. Test both layouts for
edge proximity, near ties and local geometric instability. A ray inside
a projected triangle can leave it only if its distance to a projected
edge is no greater than the largest displacement of the corresponding
vertices. A surface crossing the ray origin can also change the first
hit. Measure these effects from matched triangles, independently of pick
identity. Require exact hit/miss, zero stable identity mismatches and
at most two steps on stable hits. Report the original 5% outcome and
changed hits separately. A coverage limit on random overlapping surfaces
requires corpus evidence. Do not discard or redraw any sampled ray.

## Corpus decision and evidence

LOCAL-MEASURED — Pinned 5b04c17b6c86582b, seeded 1000 rays per tile.
The first diagnostic compared the f64 engine positions (largest difference
5.915587 mm). Matching the gate's Math.fround before measuring gives
5.920410 mm. The maxima below are mm over emitted vertices, by level and
class. Columns are independent maxima. Tests compare unrounded values
on every tile/class against the source and their measured sum.

| Level | Class | Classic | Baked | Cross | D2 per layout |
|---|---|---:|---:|---:|---:|
| 0 | GEO2 | 3.070313 | 3.070313 | 5.723953 | 3.1 |
| 0 | HGRD | 2.807076 | 2.807076 | 5.239010 | 3.1 |
| 1 | GEO2 | 2.986328 | 2.992432 | 5.920410 | 3.1 |
| 2 | GEO2 | 1.196289 | 1.197327 | 2.197266 | 2.0 |
| 2 | facade | 1.220703 | 1.221657 | 2.431870 | 2.0 |

LOCAL-MEASURED — Uniform classic surface-area triangle selection with
replacement, seed 0x2468ace per tile, centroid target, origin four class
steps along its normal. All 33000 rays hit both layouts. The original
classic-only rule counted 650 edges and 1255 near ties (first matching
reason). Eight tiles exceeded 50, all L0/L1, with 173–307 ambiguous
hits per tile and zero changed identities there. All L2 tiles had 0–11
classic ambiguities. 13 identities changed overall. One was a classic
edge and two were classic near ties. Two more met the same edge/tie rule
on the baked side. The remaining eight were near-origin losses of the
corresponding face under measured vertex motion. Across the entire set,
13 near-origin cases and zero additional projected seams were counted.
Both layouts' first hits were checked against independent triangle-interval
lookup on all rays, including ambiguous ones. Zero mapping errors. On
31080 stable rays zero identity changes, worst displacement 0.979086
baked steps. The per-tile table is in handoffs/R2-4c-2-1.md.

DEDUCED — The 5% hypothesis fails on the frozen classic geometry alone.
It measures coverage of overlapping surfaces, which cannot diagnose a
change in group identity. Per continuation, replace it with exact frozen
per-tile counts for both the original and symmetric geometry tests, plus
the total number of changed identities. No increased exclusion allowance,
rerolling, changed seeds or exception based on a pick disagreement.
The symmetric rule adds the baked side of the same barycentric/near-tie
test, then checks both corresponding triangles for a lost intersection.
For a lost face, classify near-origin only when the closest point on the
other layout's face is within that triangle's largest vertex displacement
of the ray origin. Otherwise require a projected edge within that same
displacement. No blanket exception for close hits in different layouts.
Stable hits retain zero identity tolerance and the two-step bound.

LOCAL-MEASURED — All three fresh site IDs matched the r24b references.
DEDUCED — build.py hashes the instruction JS manifests before copying
the STATIC shell. reader.js is shipped but outside those manifests.
Use the new siblings to get the refreshed shell and INSTR-5 verdicts.

## R2-4c-2-pix design before implementation

DEDUCED — Use the browser fixture as the single owner of arm selection.
Keep the production reader unchanged. In a private copy force only the
chunkBuild grouping decision off for a validated layout-2 job. Check
request outcomes, mesh and draw counts, camera matrices and dimensions
before comparing readPixels. A fresh classic profile measures repeat
noise. Require exact repeat and exact per-draw versus grouped pixels.
Keep the original cross-layout gate pending both controls and evidence
for an edge-only mechanism. L2 alone is visible in the shots. Its D2
component sum is 4 mm. A bound on projected vertex motion alone cannot
bound texture interpolation, shading or near-tied depth changes.

DEDUCED — Separate profiles and output directories prevent reuse across
runs. Reject missing frames, errors, wrong layouts or failed injection.
Use max RGBA delta, 8-connected components and flat 3x3 neighbourhoods
in both frames as an image-space diagnostic independent of grouping.
A flat patch is evidence about visible contrast, not a triangle ID.
Exercise fits at request, stale retry at response, library transparency
at preflight and uniform alpha arrays during fade. Require each removed
clause to fail its own fixture. No changes to persisted sites or jobs.

### R2-4c-2-pix results and corrected projection derivation

LOCAL-MEASURED — The sandbox denied netlink and Chromium startup. Reused
the coordinator's saved pytest-190/browser0 classic, baked and upload
JSON only. Baked and upload are byte-identical for all three shots.
Each frame contains 88,500 RGBA pixels. The old driver omitted width
and height. Inferred 500 × 177 from row correlation and reproduced all
six saved culled (calls, triangles) pairs with three r147, including
both close-ups aimed at the rounded marking centre (-18, 3, 15).
New captures record dimensions, camera world and projection matrices.

LOCAL-MEASURED — Max absolute RGBA channel difference histogram, including
alpha. All pixels counted. Components use eight neighbours, bounding boxes
are inclusive from the bottom left. Full per-value histograms and five
largest components per view are in scratch r24pix/report.log.

| View | 0 | 1 | 2 | 3–4 | 5–8 | 9–16 | 17–32 | 33–64 | 65–128 | 129–255 | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Overview |87974|67|18|28|52|98|213|50|0|0|47|
| East |86906|735|107|73|99|152|297|130|1|0|69|
| Marking |74597|13177|288|76|73|124|83|81|1|0|79|

| View | Changed | Fraction | Components | Singletons | All bounds | Largest size and bounds |
|---|---:|---:|---:|---:|---|---|
| Overview |526|0.00594350|392|310|145,16–340,115|10 at 209,98–214,101|
| East |1594|0.01801130|1124|851|33,0–499,170|16 at 227,90–230,97|
| Marking |13903|0.15709605|3012|1715|0,0–499,176|781 at 130,129–197,176|

DEDUCED — Corrected derivation for the diagnostic, **no change to T-B2**.
Only L2 is visible. The L0/L1 maximum of 5.920410 mm is irrelevant here.
L2's independent component budgets imply at most 4 mm per component
(measured maximum 2.431870 mm), hence Euclidean motion e ≤ 0.004√3 m.
Convex interpolation preserves the bound at corresponding points of
a segment. For a sample on a moving edge with camera depth z, perspective
division changes f·(x,y)/z by at most f·e·√(1+R²)/(z−e), by Cauchy-Schwarz,
where R is the distance from the optical axis in normalized image
coordinates. Use the screen corner R = hypot(250,88.5)/f, focal length
f = 88.5/tan(22.5°) pixels and minimum endpoint depth for each edge.
Expand by 0.71 px for any sample within a pixel and 0.02 px diagnostic
padding. This is a geometric screen-space test, not a bound on all GPU
rounding or shading. Include all edges, even hidden and back-facing, in
both layouts. No potentially visible near-plane cuts were detected.

LOCAL-MEASURED — CPU projection of all 2,144,226 L2 triangles per view,
real worker output, scratch project.mjs and map.py. The union bands cover
14,857 / 61,579 / 34,589 pixels. Changed inside bands 526 / 1,594 / 6,135.
Changed outside 0 / 0 / 7,768. The latter comprise 7,687 at delta 1,
76 at 2, three at 3, one at 5 and one at 9. Every changed pixel has
some 3×3 contrast in at least one frame. That image-only check is
uninformative on textures. Proximity to an edge cannot prove causation.

LOCAL-MEASURED — Close-up CPU centre samples using perspective-correct
UVs and nearest positive projected depth, ignoring polygon offset,
MSAA, shadows and shader evaluation. For all 7,768 changed pixels
outside the bands, the nearest tile, class, source and triangle match
across layouts. All have a colour map. Maximum absolute interpolated
UV component change per pixel ranges from 0.000001243 to 0.00148843,
median 0.000105836. 4,808 are asphalt and 1,615 sidewalk. Of 46,143
unchanged exterior samples, 45,107 also have a colour map and shifted
UVs. For layout 2 grouped versus per draw, CPU edge masks match in
all views and all 88,500 close-up centre records match exactly.
These are CPU measurements only.

HYPOTHESIS — Lattice motion explains the sparse overview changes and
can shift texture sampling on triangle interiors even with identical
vertex UVs. The close-up contradicts an edge-only acceptance rule.
UV shifts alone do not predict final quantized colour. The saved frames
cannot separate a grouping defect or repeat noise. New browser tests
require zero differences for classic repeat and layout-2 per draw versus
grouped, verifying blob hashes and actual mesh counts. Keep the 0.0006
cross-layout criterion, failed on all three saved shots. No production
defect demonstrated and no reader change. A host run is still required.
