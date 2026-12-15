# WEB-2 design notes: blended privacy-zone edge (A) and the chunk engine (B) (2026-12-14)

Labels per AGENTS.md. Code: `compiler/web/build.py` (EdgePlan, LookMean, `assemble`), `compiler/web/chunks.py` (new),
`compiler/web/__main__.py` (flags/commands). Tests: `compiler/tests/test_web2_edge.py`, `compiler/tests/test_web2_chunks.py`.
Outputs: `<data>/web2/` (outside the repository). Numbers: section 5 and handoffs/WEB-2-final.md.

## A. Blended zone edge (owner decision 2026-12-14: "blend the edge, still hiding the zone")

### A1. Invariants (unchanged from WEB-1, DEDUCED from the code paths)
1. Inside Z (denylist + 45 m, zone.py) a tile holds public-base geometry only. The scanner (scan.py) checks Z only and is NOT
   changed: any non-base triangle meeting Z, even by 2 mm, fails the build. Fade variants (`<mat>~e<k>`) are non-base
   materials and get exactly this check (fail-first test with a variant triangle 2 mm inside Z).
2. ONE authority for the edge: `EdgePlan` (build.py). It replaces `cut_region` in the default mode; `--zone-edge hard` keeps
   the WEB-1 path. LOCAL-MEASURED: hard mode rebuilds the WEB-1 site byte-for-byte (build id 68b6ef0260d1c82a).
3. The fade depends on the distance d to Z ONLY (radial, symmetric, no offset); no other zone property enters.

### A2. Mechanism
- **Buildings** with footprint distance d < 90 m (EDGE_BAND_M) are drawn as public-base massing with probability
  p(d) = 1 - smoothstep(d / 90 m). The draw u is sha256 of a fixed salt + the building's own rounded footprint centroid
  (public geometry; deterministic; independent of the zone). A massing building's adapter geometry is cut inside its
  footprint (+5 cm) for every material and in its 3 m relief strip for non-ground materials (facade relief, stoops,
  cornices), so neighbours and the pavement keep their look.
- **Texture detail**: every other adapter triangle within 90 m gets a material variant with downsampled maps: level
  k = ceil(4 (1 - d/90)); colour map 256/64/16/4 px for k = 1..4, normal/roughness/AO maps only at k = 1. d = its building's
  footprint distance (triangle within 3 m of a kept band building) else the distance of its 8 m ground cell centre.
  Cut-out (alpha) materials keep their maps (a 4 px cut-out would erase leaves).
- **Massing colours** (blend mode only): public-base buildings get two flat materials, `o3e_web_base_massing_wall` and
  `..._roof`, whose colours are the area-weighted per-channel MEDIAN of the adapter look kept outside the cut region
  (site-wide constants, no zone information). The first browser look showed the old pale release palette as a white patch;
  a mean turned roofs brown (light stone sills and caps): LOCAL-MEASURED, hence the median. The same two materials are used
  for L1 and L0 buildings in blend mode, which also narrows the WEB-1 residual "L1 paler than L2".
- Reader unchanged: variants are ordinary library materials.

### A3. Leak analysis (DEDUCED unless marked)
- What the published tiles reveal is the set of public-base triangles (Z core: zone buildings + Z ground) and, new, the
  band: which buildings are massing and which textures are downsampled. Both are functions of d only, so every isoline is
  an offset curve of Z; the band adds no information about Z beyond its shape, which the core already shows (Z's ground
  outline is drawn at triangle precision by the base ground in both modes).
- The core is unchanged by WEB-2 (same Z, same R_zone), so the centre of the zone is as recoverable as in WEB-1. LOCAL-MEASURED
  with two naive estimators over the L2 tiles (cells where base building area dominates; scalar errors only, no
  coordinates): centre error 30.5 / 33.1 m on the hard site, 52.2 / 55.4 m on the blend site. The blend makes the naive
  estimate worse, not better; this is NOT a proof against a careful observer (who can still fit Z's ground outline).
- The fade shape itself cannot be made uninformative while centred on Z: any symmetric fade is centred where Z is. Options
  that would hide the centre (not implemented; owner decision): a larger Z, decoy blends elsewhere, or a whole district in
  massing.
- The draw u uses only the building's own public geometry; it cannot carry the zone. Material variant names carry a level
  number only. Start views: unchanged rule (>= 135 m from Z, eye and target). Screenshots: a frustum check (0 of 5,422
  Z + band sample points visible in every saved shot) before anything goes into this public repository; edge views were
  only looked at, not saved.

## B. Chunk engine

### B1. Root invariants
1. Every feature of the single-region build appears exactly once in the chunked build (counted by stable identity: class +
   external key; feature ids are sequential per release and cannot be used).
2. Every tile triangle has exactly one owner; L2 tiles sit on one global 128 m grid of the region frame R.
3. A chunk build is the existing pipeline unchanged (compile-region, adapter build); only new region JSONs and input crops
   are written. Flags-off output of compiler/real and the adapter: not touched (no file changed there).
4. Rebuild of the same grid gives byte-identical tiles.

### B2. Ownership rule (ONE rule, `chunks.py`)
- Cores: the region split by L2 grid lines in frame R (outer cores open to infinity), half-open [a, b). The frame R is a
  local ENU frame; Baltimore UTM grid north differs by about 1 degree (LOCAL-MEASURED 0.0176 rad), so cores are rectangles in R
  and the UTM compile boxes are their bounding boxes plus the halo (Euclidean), clipped to the region box, whole metres.
- Released building: owned by the chunk whose core holds its footprint's representative point; the WHOLE building comes from
  that chunk (no building is cut at a seam). Adapter triangles of non-ground materials within 3 m of a footprint follow
  that building; every other triangle follows its centroid.
- Halo: every owned building must lie inside its chunk box; `convert` counts owned buildings touching an inner box edge.
  Fells: buildings crossing the 2x2 split lines extend up to 26.5 m to the shorter side, the largest building diagonal is
  134.5 m (LOCAL-MEASURED, cv9 release), so the halo is one L2 cell (128 m).

### B3. Blockers found (each is a finding, none was worked around inside compiler/real)
1. `sources.load_dtm` requires the raster origin to equal the box's NW corner, so each chunk needs window crops of the DEM
   and the lidar surface (written by chunks.py with sidecars; values unchanged, deterministic bytes, tested).
2. The terms registry is product-scoped for 3DEP: a crop is a new product (new sha256) and fails UNKNOWN_TERMS. The proof
   compiles in a clean `git archive HEAD` copy whose registry gets LOCAL-PROOF product records (label DEDUCED). A city build
   needs a reviewed rule (e.g. "a window crop of a listed product inherits its terms", checked by the parent sha256 in the
   sidecar) or reviewed product records per chunk: OWNER / reviewer decision.
3. Facade randomness is seeded by the sequential feature id (facade.py `o3e-demo10-facade:` + feature_id): the same building
   gets a different id, hence a different facade, in a chunk release than in the single build. Whole-building ownership
   keeps each building consistent across seams, but the look depends on the chunk grid. Minimal fix (not done here; it
   changes adapter output, so it needs its own opt-in flag and review): seed by class + external key.
4. Id-bound derived inputs (facade observations, building shapes, roof elements, height facts, pavilion order, tree
   evidence) are keyed by release ids: a chunk needs `tools/remap_ids.py` (which fails on ids missing from the chunk) or a
   per-chunk measure chain. The proof uses the chunk-safe flag set (`chunks.chunk_safe_flags`), so the chunked look is NOT
   the WEB-1 look. OSM furniture is limited to a route corridor and the adapter needs a route: a per-chunk route is
   generated (one OSM centreline segment); furniture left out.
5. `shore_obs` is measured ON the region DEM grid (shore_surface.corrected_dtm refuses another grid) and its accepted piers
   must have an OSM polygon in the box ("stale" refusal, LOCAL-MEASURED on chunk c00). The engine writes a per-chunk copy:
   the same cells re-indexed to the chunk grid, piers outside the box not accepted (chunk_shore_obs). Product-scoped too.
6. compile-region refused two chunks with DOUBLE_OWNERSHIP (building/building "steep"; building/terrain "flat"), LOCAL-
   MEASURED. Causes found: (a) `terrain.build_field` anchors its 2 m grid at the box's SW corner, so a chunk edge an odd
   number of metres from the region edge gives a different terrain surface (c01, 1 m off); (b) buildings clipped at an
   arbitrary edge. Engine rules (no compiler change): every inner box edge moves OUTWARD by 0-17 m to an even-metre offset
   on the region's grid with the fewest building cuts (`snap_edges`), and the chunk's OSM input drops the buildings that
   cross an inner edge (they lie in the halo, never owned; `chunk_osm`). The adapter's `--us-markings` then names the
   chunk's OSM file (sha256-bound). Whether the compiler's region-edge clipping should itself be made robust is a
   separate (compiler) question; with these rules all four Fells chunks compiled.

## 5. Measured (LOCAL-MEASURED 2026-12-14 unless marked)

### A. Fells site, blended edge (<data>/web2/site, build bd859420bb637c0a; same open-only level as WEB-1)
| Item | WEB-1 hard patch | WEB-2 blend |
|---|---|---|
| Buildings drawn as public base at L2 | 326 | 326 zone + 75 band massing |
| Adapter triangles on fade variants | 0 | 131,086 |
| Site build | 46-50 s | 64 s |
| First view (Overview east, cold origin, pack path via serve.py) | 15.61 MB, 174 req | 15.91 MB, 234 req |
| First frame / view complete (from reader t0; t0 = 57 ms after navigation) | 0.13-0.30 s | 79 ms / 280 ms |
| fps, `?bench=10` orbit | 155.8 overview, 233.4 street | 224.2 overview, 237.4 street 1 |
| Naive zone-centre estimators, error (scalar only) | 30.5 / 33.1 m | 52.2 / 55.4 m |
Same browser and window as WEB-1 (2648x1363 CSS px, DPR 1.45); GPU masked by the browser. A first, hidden-tab
measurement gave a 4.2 s first frame (background tabs throttle animation frames); the numbers above are from a visible
tab. Shots: research/places/web2/shots/01-03 (zone and band outside every frustum, checked numerically).

### B. Chunk engine, Fells window 500 m x 750 m (0.375 km2), chunk-safe flag set, halo 128 m
| Item | 1x1 (single region, same engine) | 2x2 |
|---|---|---|
| Compile boxes, total | 0.375 km2 | 0.797 km2 (2.1x: halo overlap) |
| compile / build / convert, wall s | 84 / 208 / 37 = 329 s | 187 / 465 / 75 = 727 s |
| Wall time per km2 of region, one core | 14.6 min | 32.3 min |
| Peak intermediates on disk (deleted per chunk) | 457 MB | 306 MB per chunk |
| Stitched site tiles (L0+L1+L2), zlib | 25.1 MB (67 MB/km2) | 26.3 MB (70 MB/km2) |
| L2 adapter triangles kept | 2,340,322 | 2,432,625 |
| Owned buildings clipped by their own box | - | 0 |
Feature counts against the single build (stable identity = class + external key; geometry hash of ECEF quanta):
buildings 1,179 = 1,179, missing 0, extra 0, owned twice 0, geometry differs 2; trees 786 = 786, missing 0, extra 0,
geometry differs 1; footway / road / kerb / water / bank_wall area per key identical (max per-key difference 0.000 m2);
terrain total area identical (102,029.284 m2) but split into 58 keys instead of 40 (terrain features are tiled from the
box); road centrelines: same 164 keys and total length, parts differ per key by up to 21 m (split differently).
Seams (ground triangles of ground materials within 6 m of a seam): gap 0.09 m2 (single minus chunked) and 3.3 m2 extra in
a band of 8,961 m2; overlap within the band 186.8 m2 chunked vs 95.4 m2 single (neighbouring chunks triangulate the
seam ground differently; no exact triangle is kept by two chunks). Only 19 % of L2 triangles match the single build at
1 cm: the look differs by construction (blocker 3, facades seeded by sequential id; adapter tiles anchored on each chunk's
own frame). Rebuild identity: a second full 2x2 run (scratch repo, crops, compile, build, convert, stitch) gave a
byte-identical stitched site (`diff -r` clean, build 179bb1d99c3a6aa2) and byte-identical per-chunk owned geometry.
Shots of the stitched 2x2 site across the seams: research/places/web2/shots/04-06 (frustum-checked clear of zone + band);
06 shows one large building that spans a seam, drawn whole from its owner chunk.
Projection (ESTIMATE): with 1 km cores and the same 128 m halo the overlap factor is (1.256)^2 = 1.58 instead of 2.1, so
about 23 core-min per km2 of region for this flag set, plus the unmeasured per-chunk measure chain.

## WEB-4 update (2026-12-14)
Owner clarified the privacy scope: only the street address stays out of public text; the house is a normal building. The zone
machinery described here is OFF by default since WEB-4 (`--privacy-zone on` restores it as opt-in tooling); the denylist text
rule and tools/check_public_text.py are the privacy gate. The waterfront section is accepted with its credits by default
(owner decision); see research/places/web4/DESIGN_NOTES.md.
