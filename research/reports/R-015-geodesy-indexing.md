# RESEARCH REPORT: Planetary coordinates, geodesy and spatial indexing for whole-Earth reconstruction

- Task: R-015   Workstream: WS15 (with touch points to WS01, WS02, WS07, WS14, WS16, WS17, WS18, WS19, WS20)   Author model: claude-opus-5-5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- LOCAL-MEASURED here means only small arithmetic run in the scratchpad (IEEE-754 spacing via numpy, closed-form geodesy). No benchmarks were run.
- Status: research only. **No architecture decision is made or implied.** Every candidate below is a candidate (AGENTS.md rule 5).

---

## 1. Executive summary

1. A whole-Earth system has to answer five separate questions: (a) canonical storage coordinates, (b) the frames used for computation, (c) the identity and index keys, (d) the reconstruction domains, (e) the delivery tiles. The E4/B4 symptoms came from merging (d) and (e) and from making decisions in client-local floats. Whether any of the five share one structure is the main open design question. DEDUCED
2. Precision is not the hard part. IEEE double at Earth radius has a spacing of 9.3e-10 m, and int64 has room for nanometre quanta. The hard part is determinism: errors below a nanometre, from libm, FMA or reduction order, can still flip discrete decisions such as cell membership, ownership or snapping (E2). LOCAL-MEASURED arithmetic, DEDUCED consequence
3. Float32 is not acceptable for any absolute ECEF value (0.5 m spacing). It holds 1 mm spacing only within about 8 km of a local origin. LOCAL-MEASURED
4. Datum and epoch effects are much larger than numeric error. The WGS 84 datum ensemble carries a 2 m accuracy, and plates move up to about 7 cm per year. Centimetre claims therefore need a dynamic frame plus an epoch policy, and per-source CRS and epoch metadata (R-SRC). PUBLISHED
5. Some index families have no singularities and nest exactly: S2 (cube faces, exact closed-set children, Apache-2.0), HEALPix (equal area, nested, GPLv2), and quadtrees on cube or rHEALPix faces. H3's parent-child relation is only logically exact, not geographically exact (PUBLISHED). Web Mercator excludes |lat| > 85.0511° (DEDUCED), so it cannot be the global index (B3).
6. Seam consistency is mainly an ownership and algorithm property, not an index property. Each candidate index needs one of three rules: overlap and halo, boundary-first ownership, or geography-driven domains. Each rule needs a shift-grid invariance test (E4).
7. Recommendation: insufficient evidence to choose. Section 8 sets out 11 experiments with acceptance criteria fixed in advance.

## 2. Requirements and problem IDs

| ID | Requirement aspect addressed here | Sections |
|---|---|---|
| **B3** Polar/extreme latitudes | index and coordinates valid at poles and antimeridian; missing data is not zero (index must not create "no-cell" holes) | 4.3, 5.2, 6, 8 (X3, X4, X5) |
| **B4** Earth curvature, long sight lines | ellipsoidal canonical heights; local frames only in adapters; results invariant to origin and rebase | 4.1, 5.1, 5.3, 8 (X1, X7) |
| **E4** Seams: tiles, blocks, anchors | domains separate from tiles; partitions with boundary-invariant authoritative geometry; shared boundaries | 4.4, 4.5, 6, 8 (X6, X10) |
| E2 Determinism (secondary) | cross-platform bit-identity of coordinates, cell IDs and ownership decisions | 5.3, 8 (X2, X11) |
| E3 Cache keys (secondary) | frame, epoch, geoid model and index version as part of dependency identity | 7 |
| D1/R-SRC (secondary) | per-source CRS, datum realization, epoch, vertical datum and accuracy | 4.2, 7 |
| B5 Water (secondary) | geopotential versus ellipsoidal heights for water surfaces | 4.2, 6 |
| R-GLB, R-DET | whole planet; tiling, rebase and worker order never change geography | all |

Invariants these requirements imply (DEDUCED; candidates for the Phase-1 invariant list):
- **INV-G1 (tiling invariance):** canonical outputs are a function of canonical inputs and the declared domain partition only, never of the delivery tiling.
- **INV-G2 (rebase invariance):** no authoritative value is computed in a client-local or float32 frame.
- **INV-G3 (global coverage):** every point of the ellipsoid, including both poles and both sides of ±180°, maps to exactly one cell at each level of the authoritative index. Closed-set boundaries need an explicit tie rule.
- **INV-G4 (seam identity):** a boundary vertex shared by two domains is bitwise identical in both, and has exactly one owner.
- **INV-G5 (identity stability):** a feature ID does not change under re-tiling, rebase or worker count.
- **INV-G6 (frame explicitness):** every stored coordinate is tied to a named frame, a realization, an epoch where the frame is dynamic, and a vertical reference.

## 3. Existing research and implementations

All of the following were checked on 2026-12-03. Full references are in section 11.

**Geodetic reference frames**
- WGS 84 (EPSG:6326) is a datum ensemble of 8 realizations, from Transit to G2296, with an ensemble accuracy of 2.0. EPSG gives no unit, but EPSG convention is metres. PUBLISHED [R14]
- WGS 84 (G2296), EPSG:1383, is a dynamic geodetic reference frame with frame reference epoch 2024, "considered to be aligned to IGS20 and ITRF2020 at all epochs". PUBLISHED [R13]
- ITRF2020 adds models for nonlinear station motion: seasonal signals, post-seismic deformation and geocenter motion [R15]. ITRF2020-PMM represents the ITRF2020 velocity field of 13 plates to about 0.25 mm/yr WRMS, and reports an origin rate bias of 0.74 ± 0.09 mm/yr in Z [R16]. Both PUBLISHED, from the abstract metadata. The IGN ITRF site was down for maintenance during this session, so primary ITRF parameter tables were not read.
- Australia: GDA2020 coordinates sit about 1.8 m north-east of GDA94 coordinates, from plate motion of about 7 cm/yr. GDA2020 is static, and the time-dependent ATRF is linked to it by a plate motion model. PUBLISHED [R17]. Verified through Geoscience Australia and NSW pages as returned by search; primary PDFs were not opened.
- PROJ is MIT-licensed. It supports kinematic Helmert transformations, where a rate parameter triggers the kinematic form, `t_epoch` is the central epoch, and the observation time travels as the 4th coordinate [R11]. It also has `defmodel`, added in 7.1.0: a 4D deformation model built from a JSON master file and Geodetic TIFF grids, with the LINZ NZGD2000 model as the example [R12]. PUBLISHED

**Vertical datums and geoid**
- EGM2008 (Pavlis et al. 2012) differs from independent GPS/levelling by about ±5 to ±10 cm in well-surveyed areas. PUBLISHED, from abstract excerpts [R18]
- GeographicLib geoid grids: interpolation error against the NGA models (quantization included) runs from 0.025 m max / 0.8 mm RMS (EGM2008, 1′ grid, bilinear, 470 MB) to 0.478 m max (EGM2008, 5′, bilinear). Cubic interpolation is much better, for example 2.2 mm max on the 1′ grid. RMS difference is about 0.5 m between EGM96 and EGM2008, and about 1.5 m between EGM84 and EGM96. The relation is h = N + H. PUBLISHED [R20]
- The stored offset and scale of the egm96-5 grid imply geoid heights roughly between −108 m and +87 m. DEDUCED from [R20]
- GeographicLib 2.7 is MIT-licensed. Its stated general target is errors near round-off, about 5 to 15 nm. Geocentric reverse (ECEF to geodetic, Vermeille with Karney's changes) has error_h < 8 nm for |h| < 5000 km, and degrades near the Earth's centre (about 80 mm for h0 < 0 near hypot(x, y) = a e², z = 0). PUBLISHED [R19]
- Karney, "On auxiliary latitudes" (Survey Review 2024): conversions between geodetic, authalic and other auxiliary latitudes at full double accuracy, using series in the third flattening. PUBLISHED [R21]. This matters for equal-area DGGS on the ellipsoid.

**Spatial indexes and DGGS**
- S2: six cube faces projected to the sphere, a quadratic (s, t)→(u, v) transform for near-uniform cells, a Hilbert curve on each face linked into one loop, and a 64-bit ID (3 face bits, 2 bits per level, a sentinel 1 bit). Leaf cells are at level 30, "about 1 cm across". Cells are closed sets that contain their 4 children, with containment as an ID-range test [R1, R2]. Level 30 area is 0.44–0.93 cm² (average 0.74 cm²), and level 24 is 0.18–0.38 m² [R1]. S2 uses a spherical model because ellipsoidal predicates are "orders of magnitude slower" and "it is not known how to implement all of the necessary predicates for ellipsoidal geometry". It relies on conservative error bounds, exact predicates and snap rounding, under Apache-2.0 [R3]. PUBLISHED
- H3: icosahedron-based hexagons, aperture 7, 122 base cells of which 12 are pentagons (the same 12 at every resolution). Resolution 15 averages 0.895 m², and areas are computed on a sphere of authalic radius [R4]. "Geographic containment is approximate", while "logical containment in the index is exact" [R5]. Apache-2.0, C core [R6]. PUBLISHED
- HEALPix: 12 base pixels, each split in 4 per level, with equal pixel area at a given resolution [R7, R8]. The main package is GPLv2. The `healpix_bare` C subset is BSD-3. PUBLISHED, through official-site statements returned by search [R7]
- rHEALPix extends HEALPix to ellipsoids of revolution, with horizontally and vertically aligned nested square grids, and has an open implementation. PUBLISHED [R9]. Its refinement ratio was not checked this session.
- ISEA3H (Icosahedral Snyder Equal Area, aperture 3, hexagons) was proposed by Sahr, White and Kimerling (2003) [R10]. DGGRID generates icosahedral DGGS under AGPL-3.0 and can optionally use H3 [R22]. PUBLISHED
- OGC Abstract Specification Topic 21 (DGGS) v2.0 (2021-09-23) is "consistent with ISO 19170-1:2020". It splits the Core from Equal-Area Earth, handles dynamic and static datums explicitly for Equal-Area Earth, and extends the Core to 3 spatial dimensions plus time [R23]. OGC API – DGGS Part 1: Core is doc 21-038r1, v1.0 [R24]. PUBLISHED. The normative body of both was too large to read here, so no claim is made about their specific nesting or aperture requirements.
- Geohash interleaves longitude and latitude bits (a Z-order curve) and was released into the public domain in 2008. Points close together on either side of the antimeridian, the equator or the prime meridian can share no prefix, and points near the poles can have very different hashes. PUBLISHED [R25], a secondary source (Wikipedia).

**Delivery formats (not domain schemes)**
- 3D Tiles 1.1: the global frame "will often be" WGS 84 ECEF (EPSG:4978). A region volume is [west, south, east, north, minH, maxH] in radians with heights above the WGS 84 ellipsoid. Tiles carry column-major transform matrices, and implicit QUADTREE/OCTREE subdivision is defined. The spec text read does not address regions that cross the antimeridian, and does not discuss precision. PUBLISHED [R26]
- The `3DTILES_bounding_volume_S2` extension uses S2 cells extruded along ellipsoid normals as bounding volumes, chosen because S2 has "no singularities" and cells "nearly equal in size". Implicit quadtrees follow the S2 hierarchy, availability uses Morton order, and odd faces are mirrored to keep the Hilbert curve continuous. PUBLISHED [R27]
- I3S is an OGC Community Standard, now v1.3 (17-014r9). The spec is CC BY-ND 4.0, which allows implementation without restriction but forbids redistributing modified versions. PUBLISHED [R28]

**Rendering precision**
- Ohlarik (2008): float32 gives about 1 cm steps only up to about 131 km. Relative-to-centre (RTC) rendering fails for objects larger than that. Relative-to-eye (RTE) splits each double into a high and a low float, with a maximum error of about 1.35 cm. Cesium's EncodedCartesian is based on this. PUBLISHED [R29]

**Correctly rounded math**
- CORE-MATH provides correctly rounded functions for binary16 through binary128 under MIT. Some binary32 functions are in glibc from 2.42, and 9 binary64 functions from 2.44. PUBLISHED [R30]

## 4. Candidate approaches

### 4.1 Canonical coordinate representation (B4, E2, E4)

| ID | Candidate | Description |
|---|---|---|
| C1 | Geodetic double (φ, λ, h), EPSG:4979-like | Human-friendly and matches source data. Singular at the poles (λ undefined), wraps at ±180°, and metric operations need trigonometry. |
| C2 | ECEF double (X, Y, Z), EPSG:4978-like | No singularities. Linear algebra is direct. "Up" depends on position. Absolute values are large. |
| C3 | ECEF fixed-point integer (int64 at quantum q, e.g. 1 µm or 0.1 mm) | Exact addition and subtraction, exact predicates with 128-bit intermediates, bit-identical storage. Conversions to and from geodetic are float, so the quantization point must be fixed and deterministic. |
| C4 | Hierarchical: cell ID (S2/DGGS/octree) plus an integer or float offset in a cell-local frame | Compact, and locality is built in. Points near cell edges need a canonical home-cell rule. A feature crossing cells has several bases. |
| C5 | Per-domain local ENU or tangent frame (double or float), with an exactly defined anchor | Convenient for solvers. Results depend on the anchor unless the anchor is part of the canonical definition and conversion is exact or deterministic. |
| C6 | Projected zone systems (UTM/UPS and similar) | Conformal with small scale error, but zone seams are E4-class discontinuities by construction. UPS is needed at the poles. |
| C7 | Extended precision (double-double, binary128, x87 80-bit) | For error-sensitive kernels only. x87 is non-portable. binary128 and double-double are software and slow (ESTIMATE, not measured). |

### 4.2 Datum, epoch and vertical policy (B4, D1, B5)

| ID | Candidate | Notes |
|---|---|---|
| D-a | Store in a dynamic frame (ITRF2020, or WGS 84 G2296 aligned to it [R13]) with a per-coordinate epoch | Most faithful. Every comparison needs a propagation model. |
| D-b | Store at one fixed project epoch in a dynamic frame, propagating sources with PMM or deformation models (PROJ kinematic Helmert or defmodel [R11, R12]) | Static-like behaviour, the way GDA2020 relates to ATRF [R17]. Deforming zones (plate boundaries, post-seismic, GIA) need grids where they exist. |
| D-c | Plate-fixed regional frames (ETRS89, NAD83, GDA2020) | Locally stable, but seams at frame boundaries are E4-class. |
| V-a | Canonical ellipsoidal height h, with the geoid (EGM2008) as a separate versioned model to derive H | Purely geometric and globally uniform. Water surfaces are not constant in h. |
| V-b | Canonical orthometric height H in a chosen vertical datum | Matches most DEMs and hydrology intuition. Ties the canonical world to a geoid model version and to national vertical datums. |
| V-c | Store h plus an explicit geopotential or geoid layer used by water logic | Hybrid. Needs ownership rules between WS07 and WS15. |

### 4.3 Global index and hierarchy (B3)

Web Mercator quadtree, geographic (equirectangular) quadtree, geohash/Morton on (φ, λ), S2 (cube with quadratic transform and Hilbert curve), quadrilateralized-cube variants, H3 (icosahedral hex, aperture 7), HEALPix and rHEALPix, ISEA hex/triangle/diamond DGGS (DGGRID), OGC DGGS-conformant DGGRS (a framework, not a grid), ECEF octree with Morton or Hilbert keys, 3D Tiles implicit quadtree/octree (and S2 extension), I3S node trees. Compared in section 5.2.

### 4.4 Domain partitioning, separate from delivery tiles (E4)

| ID | Candidate | Mechanism | Invariance claim to test |
|---|---|---|---|
| P1 | Grid-driven domains, halo, crop | A domain is a fixed-level cell of the authoritative index. It is solved with a halo of width w and kept only inside its own cell. | Invariant only if the influence radius ≤ w and the solver is deterministic. Violations show up as seam steps. |
| P2 | Boundary-first, shared authoritative boundaries | Seam curves (cell edges or feature-aligned cuts) are first-class objects with one owner, solved first. Interiors are solved with those boundaries fixed. | Bitwise identical shared vertices by construction (INV-G4). Interiors depend on the partition unless the boundary solve is global. |
| P3 | Geography-driven domains | Domains follow physical structure: road-network components, watersheds, coastlines, interchanges. The grid is used only for scheduling. | Insensitive to grid shift by construction. Domain sizes are unbounded or uneven, and the partition depends on data versions. |
| P4 | Iterative domain decomposition (Schwarz-type) to convergence | Overlapping solves exchange boundary values until a tolerance is met. | Converges to a partition-independent answer only within tolerance. Bit-identity needs a fixed iteration order. |
| P5 | Global solve, partitioned only for compute | One logical solve. The partition is purely an execution detail, with deterministic reductions. | Strongest invariance. Scalability unknown. |

### 4.5 Delivery tiles (E4, E5)
Delivery tiles (3D Tiles, I3S, custom) are views derived from canonical data by deterministic clipping and simplification. Two candidates: T-a, tiles derived from the same hierarchy as the domains; T-b, an independent tile scheme per consumer, possibly Web Mercator for 2D web maps. With T-b, clipping must be exact (integer coordinates help) and must never feed back into canonical geometry. DEDUCED

## 5. Comparative evaluation

### 5.1 Floating-point and geometric error budget (B4, E2), with derivations

Rows marked LM are LOCAL-MEASURED (spacing values via `numpy.spacing`, closed forms evaluated in Python). Rows marked D are DEDUCED. "Spacing" means ulp, and the worst rounding error is half of it.

| Quantity | Value | Derivation | Label |
|---|---|---|---|
| double spacing at |x| = 6.4e6 m (ECEF surface) | 9.31e-10 m | 2^22 ≤ x < 2^23, so ulp = 2^(22−52) | LM |
| double spacing at 4.2e7 m (GEO orbit) | 7.45e-9 m | ulp = 2^(25−52) | LM |
| double longitude in degrees at 180° | 2.84e-14° = 3.16e-9 m | ulp = 2^(7−52), × 111.32 km/° | LM |
| double angle in radians at π | 4.4e-16 rad = 2.83e-9 m | ulp = 2^(1−52), × a | LM |
| float32 spacing at 6.4e6 m | **0.5 m** | ulp = 2^(22−23) | LM |
| float32 spacing at 1 km / 8.2 km / 10 km / 65.5 km / 131 km / 1000 km | 6.1e-5 / 9.8e-4 / 9.8e-4 / 7.8e-3 / 1.56e-2 / 6.25e-2 m | ulp = 2^(⌊log2 x⌋−23) | LM (agrees with [R29]) |
| int32 lon over 360° / lat over 180° | 9.33 mm / 4.67 mm at the equator | 360/2^32 or 180/2^32 degrees × 111.32 km | LM |
| int32 at 1e-7° (OSM-style) | 11.1 mm | 1e-7 × 111.32 km | LM |
| int32 ECEF range at 1 cm / 1 mm quantum | ±21,475 km / ±2,147 km (1 mm is too small for Earth) | 2^31 × q | LM |
| int64 ECEF range at 1 nm quantum | ±9.2e9 km | 2^63 × 1e-9 m | LM |
| ECEF octree depth for ~1 cm cells | root side 2^24 m (16,777 km, covers 12,756 km diameter); level 31 gives 7.8 mm; 3 × 31 = 93-bit Morton key, so it does not fit in 64 bits | 2^24 / 2^31 | D |
| S2 level 30 cell area | 0.44–0.93 cm² | – | PUBLISHED [R1] |
| H3 res 15 average area | 0.895 m², so cm data needs an extra offset | – | PUBLISHED [R4] |
| Naive sum of n absolute ECEF values (worst case) | n = 1e6: 0.71 mm; n = 1e9: 0.71 m | n · u · |x|, u = 2^-53 | LM (bound) |
| Pairwise summation, same | n = 1e6: 1.4e-8 m; n = 1e9: 2.1e-8 m | log2(n) · u · |x| | LM (bound) |
| 1-ulp libm difference in sin/cos, scaled to Earth radius | about 7e-10 m | 1.1e-16 × 6.4e6 | D |
| BNE observed ARM vs x86 difference | ~1e-12 m typical, 9e-7 m max | – | Traceability E2 (historical, not re-measured) |
| Curvature drop d²/2R | 0.31 m at 2 km, 7.85 m at 10 km, 196 m at 50 km | R = 6,371,008.8 m | LM (matches the B4 symptom) |
| Tangent-plane arc − chord, d³/24R² | 1.0e-6 m at 1 km, 1.0 mm at 10 km, 1.03 m at 100 km | – | LM |
| Transverse Mercator scale error, x²/2R² | 1.2e-8 at 1 km, 1.2e-6 at 10 km, 1.2e-4 at 100 km from the central meridian | spherical approximation | LM |
| Meridian radius of curvature range | 6,335,439 to 6,399,594 m (±0.50% around the mean) | a(1−e²) to a/√(1−e²) | LM |
| Spherical-model distance error versus the ellipsoid | up to about 0.5% | from the row above | ESTIMATE (bound order, not a geodesic comparison) |
| max |geodetic − geocentric latitude| | 0.192° | tan ψ = (1−e²) tan φ | LM |
| max |geodetic − authalic latitude| | 0.128° (≈14.3 km) | standard q(φ) formula | LM |
| Web Mercator latitude limit | 85.0511287798° | atan(sinh π) | LM |
| Mercator area scale sec²φ | 4.0 at 60°, 33.2 at 80°, 134 at 85.05° | – | LM |
| WGS 84 ensemble accuracy | 2.0 (m by convention) | – | PUBLISHED [R14] |
| Plate motion | about 7 cm/yr in Australia, so 0.7 m per decade | – | PUBLISHED [R17] / D |
| EGM2008 versus GPS/levelling | ±5 to ±10 cm | – | PUBLISHED [R18] |
| EGM96 versus EGM2008 | about 0.5 m RMS | – | PUBLISHED [R20] |

What the table shows (DEDUCED):
- In double or int64, the representation budget is about 1e-9 m. The datum and epoch budget is about 1e-2 to 2 m. The model budget (geoid) is about 5e-2 to 5e-1 m.
- Centimetre-level *local relative* accuracy is numerically easy. Centimetre-level *absolute* accuracy is a datum, epoch and source-metadata problem (R-SRC, WS14/WS02), not a numerics problem.
- The only representation risk that matters is a discrete decision flipping on a sub-nanometre difference.
- The B4 numbers (0.3 m at 2 km, 7.8 m at 10 km) are exactly d²/2R, which confirms the root cause was a planar approximation, not precision.
- Under a spherical index (S2, H3, HEALPix on a sphere), geodetic latitude is used as a spherical parameter. That is a deterministic reparametrization, not a positional error, as long as metric quantities are computed on the ellipsoid. Using spherical distances or areas for decisions gives errors of order 0.5% (ESTIMATE). For an *equal-area* claim on the ellipsoid, authalic latitude is needed: the shift is up to 0.128°, and the conversion is available at full double accuracy [R21].

### 5.2 Index comparison table (B3, E4)

"Nesting exact" means child cells partition the parent geographically, not just logically.

| Scheme | Poles | Antimeridian | Area variation | Nesting exact | ~1 cm cells | 3D | Ellipsoid handling | Libraries / licence | Evidence |
|---|---|---|---|---|---|---|---|---|---|
| Web Mercator quadtree | **excluded** beyond ±85.0511° | edge of tile x-range (wraps) | sec²φ: ×4 at 60°, ×33 at 80°, ×134 at 85° | yes (aligned squares in projection) | yes (zoom ~31–32), but distorted | no | ellipsoidal geodetic latitude used in spherical formulas (EPSG:3857 "pseudo") | widely implemented; EPSG:3857 | D; LM |
| Geographic quadtree (lat/lon) | included, but degenerate polar cells (area tends to 0) | at a tile edge | ∝ cos φ, unbounded ratio | yes | yes | no | any (parameter space) | trivial | D |
| Geohash / Morton on (φ, λ) | as above; prefix jumps near poles | prefix breaks across ±180°, equator, prime meridian | ∝ cos φ | yes (Z-order) | yes (length ~15–16 chars) | no | parameter space | public domain [R25] | PUBLISHED / D |
| S2 | no singularities | no seam at ±180° | max/min ≈ 2.1 at level 30 [R1] | yes: closed cells contain 4 children, ID-range containment [R2] | level 30 ≈ 0.74 cm² | 2D (3D Tiles extension extrudes it [R27]) | sphere; ellipsoidal predicates "not known" [R3] | C++ reference, Apache-2.0 [R3] | PUBLISHED |
| Other quadrilateralized cubes (equal-area QSC-type) | no singularities | none | equal-area variants exist (not verified here) | yes | yes | 2D | sphere (D) | not surveyed | D |
| H3 | no singularities, but 12 pentagons | none | not equal area (areas on authalic sphere [R4]) | **no**: geographic containment approximate, logical exact [R5] | no (res 15 ≈ 0.9 m²) | 2D | sphere | C core with bindings, Apache-2.0 [R6] | PUBLISHED |
| HEALPix | included, polar-cap cells | none | equal area on the sphere [R7] | yes (4 children) [R7] | yes (deep levels) | 2D | sphere (rHEALPix extends to ellipsoid [R9]) | GPLv2; healpix_bare BSD-3 [R7] | PUBLISHED |
| rHEALPix | included (square polar cells) | none | equal area, ellipsoid supported [R9] | nested square grids [R9] | yes | 2D | ellipsoid of revolution [R9] | open implementation [R9] (licence not checked) | PUBLISHED / unverified licence |
| ISEA aperture-3 hexagons (ISEA3H) and other DGGRID grids | no singularities; 12 pentagons on hex grids | none | equal area (Snyder ISEA) [R10] | hex aperture 3/7: not geographically nested (D; same geometric reason as H3); triangle/diamond variants can nest (D) | depends | 2D | sphere/authalic (not verified) | DGGRID AGPL-3.0 [R22] | PUBLISHED / D |
| OGC DGGS (Topic 21 / ISO 19170-1, OGC API DGGS) | framework; depends on the DGGRS | – | Equal-Area Earth profile | depends on the DGGRS | – | Core allows 3D plus time [R23] | dynamic or static datums explicit [R23] | standards | PUBLISHED |
| ECEF octree (Morton/Hilbert) | no singularities | none | uniform in 3D; surface cells cut obliquely | yes (8 children) | level 31, needs keys > 64 bits | **native 3D** (tunnels, bridges, stacked surfaces; R-3D) | frame-agnostic (pure Cartesian) | trivial | D |
| 3D Tiles implicit quadtree/octree | depends on root bounding volumes; region not defined across ±180° in the text read | – | – | yes | – | octree available | WGS 84 heights above ellipsoid [R26] | spec; S2 extension [R27] | PUBLISHED |
| I3S node tree | depends on CRS | – | – | node pages (not studied) | – | yes | – | spec CC BY-ND 4.0 [R28] | PUBLISHED (partial) |

Curve ordering (DEDUCED):
- Hilbert order keeps consecutive IDs spatially adjacent, which S2 uses across faces [R2].
- Morton (Z) order is plain bit interleaving and simpler to compute, but has larger jumps.
- Both are exact integer bijections at a fixed level. Locality is a storage and performance matter (WS17), not a correctness one.

### 5.3 Coordinate candidates against requirements

| | C1 geodetic double | C2 ECEF double | C3 ECEF int64 | C4 cell + offset | C5 local frame | C6 UTM-like |
|---|---|---|---|---|---|---|
| Poles (B3) | singular λ; needs special cases | fine | fine | fine if the index has no singularity | fine locally | needs UPS; zone seams |
| Antimeridian (B3) | wrap logic everywhere | fine | fine | index-dependent (fine for S2/HEALPix/DGGS) | fine locally | zone seams |
| Representation precision | ~3e-9 m (LM) | ~1e-9 m (LM) | = quantum q | quantum q | depends on extent and float type | ~1e-9 m |
| Exact predicates and bit-identical storage (E2) | no (float) | no (float) | **yes** (with 128-bit intermediates) | yes if integer offsets | no unless integer | no |
| Origin and rebase invariance (B4) | yes | yes | yes | yes | only if the anchor is canonical | yes within a zone |
| Cost of geodetic and up-direction ops | low for up, high for metric | needs conversion (~nm accuracy [R19]) | conversion plus quantization step | conversion per cell | low | moderate |
| Storage | 3 × 8 B | 3 × 8 B | 3 × 8 B (compressible) | 8 B ID plus small offsets (ESTIMATE: compact) | small | 3 × 8 B |
| Main risk | singularities and wrap bugs | float decision flips | quantization rule must be one deterministic function | home-cell ambiguity at edges | anchor dependence (E4 "rebase changes anchors") | seams |

Licensing summary (not legal advice):
- Permissive: PROJ (MIT), GeographicLib (MIT), S2 (Apache-2.0), H3 (Apache-2.0), CORE-MATH (MIT), healpix_bare (BSD-3).
- Copyleft: HEALPix full package (GPLv2) and DGGRID (AGPL-3.0). Linking or network-service obligations need WS14 review before any use beyond research.
- Specifications: I3S spec text is CC BY-ND 4.0 (implementing is allowed, redistributing modified spec text is not).

## 6. Failure modes and limitations

1. **Decision flips at boundaries (E2, E4).**
   - Cell assignment, ownership, snapping and simplification thresholds are discontinuous functions.
   - Platform differences below a nanometre (libm 1-ulp, FMA contraction, vectorized reduction order) change outcomes for inputs near ties.
   - Quantizing *after* a float computation does not fix this: the rounding boundary is itself a tie. DEDUCED
   - Mitigations to test: integer canonical inputs with exact predicates (S2 states it uses exact predicates [R3]), correctly rounded libm (CORE-MATH [R30]), fixed reduction trees, and explicit tie-breaking rules (for example, lowest cell ID wins).
2. **H3 and aperture-3/7 hex hierarchies used as authoritative domain trees.** Children are not geographically inside their parents [R5]. Aggregating authoritative geometry up the hierarchy can double-count or miss slivers. Safe uses: a single fixed resolution, or logical-only grouping. PUBLISHED / DEDUCED
3. **Web Mercator as the authoritative index (B3).** It has no coverage beyond ±85.05° and up to 134× area inflation at the limit. BNE's "heights 0 m past 85" symptom is consistent with this. DEDUCED
4. **Spherical index with ellipsoidal data.**
   - Cell edges are great-circle arcs on the sphere, which correspond to non-geodesic curves on the ellipsoid. Boundary geometry must be defined by the index's own predicate, not reconstructed by ellipsoidal geodesics. Otherwise the two neighbours disagree about the seam. DEDUCED
   - Spherical metric shortcuts carry errors of order 0.5% (ESTIMATE).
5. **Halo-and-crop domains (P1).** Any process whose influence radius is larger than the halo (long-range smoothing, hydrology flow accumulation, road alignment optimization) breaks invariance silently. The radius must be declared per algorithm and tested. DEDUCED
6. **Boundary-first domains (P2).** These guarantee bitwise seams, but interiors still depend on where the boundaries are. Moving the partition changes the answer near the boundaries. This is "E4 by another name" unless the boundary placement is canonical (for example, feature-aligned). DEDUCED
7. **Identity tied to cells (E3, D1, INV-G5).** If a feature ID includes the cell that contains it, a centimetre correction across a cell edge changes the ID. Index keys and identity should be separable. This is a design question for WS02. DEDUCED
8. **Undocumented epochs in sources.** Sources labelled "WGS84" carry the 2 m ensemble ambiguity [R14]. Fusing multi-epoch data in a deforming region without propagation produces tens of cm to metres of offset (0.7 m per decade at 7 cm/yr) that look like conflation errors. PUBLISHED / DEDUCED
9. **Ellipsoidal heights for water (B5).** Equipotential surfaces such as lakes and the mean sea surface are not constant in h, because N varies by tens of metres globally ([R20], DEDUCED). Flat-in-h water planes would show the B4/B5 symptoms again. The magnitude of local geoid slope was not quantified here.
10. **Geoid model and grid choice.** Bilinear interpolation of a 5′ EGM2008 grid can be off by up to 0.478 m against the model [R20], which exceeds cm targets. Model choice and interpolation method must be part of the dependency identity (E3).
11. **Float32 in clients (E5, B4).**
    - Absolute float32 ECEF is unusable (0.5 m spacing).
    - RTC fails beyond about 131 km object extent.
    - RTE error is about 1.35 cm [R29].
    - These limits belong to adapters and renderers and must never feed back into canonical data (INV-G2).
12. **3D Tiles region volumes across ±180°.** The spec text read did not define behaviour. Any adapter needs a convention or must avoid regions there, for example by using box volumes or the S2 extension [R26, R27]. PUBLISHED (silence) / DEDUCED
13. **ECEF octree key width.** Centimetre cells need 93-bit Morton keys, and most octants are empty because the surface is a 2D manifold. Storage overhead is unmeasured. DEDUCED / unmeasured
14. **Limits of this report.**
    - The OGC normative bodies, the primary ITRF tables and the full EGM2008 paper were not read.
    - The rHEALPix refinement ratio and licence, and DGGRID's grid list, were not verified.
    - No library was run.

## 7. Cross-system dependencies

| WS | Dependency | Ownership conflict risk |
|---|---|---|
| WS01 canonical representation | Coordinate type (C1–C7) and 3D indexing for stacked, underground and overhanging geometry (R-3D) | A 2D surface index cannot index tunnels or bridges on its own: 2D cell plus height interval, or a 3D octree. Joint decision. |
| WS02 fusion and identity | Source frame and epoch handling; ID scheme independent of cells (failure 7) | Who owns datum and epoch normalization of inputs: WS02 or WS15. |
| WS07 water | Vertical policy V-a/b/c, geoid model, bathymetry depths (negative h, chart datums) | Water surface definition (h versus geopotential). |
| WS14 licensing | GPL/AGPL libraries, geoid model licences, source CRS metadata | Blocks use of HEALPix full and DGGRID beyond research. |
| WS16 compile and determinism | Reproducibility contract, quantization point, domain partition as a build input, frame, epoch and geoid versions in cache identity (E3) | Determinism policy for libm and FMA is shared. |
| WS17 storage | Bytes for int64 ECEF versus cell + offset versus double; key locality (Hilbert/Morton) | – |
| WS18 rendering | RTE/RTC or double emulation in clients; float32 origin policy | Clients must not compute authoritative values. |
| WS19 interop | 3D Tiles (ECEF, region, S2 extension), I3S, OGC API DGGS adapters; Web Mercator as a 2D adapter only | Adapter conventions at ±180° and at the poles. |
| WS20 validation | Hosts the X1–X11 test suite; polar and antimeridian benchmark regions (B3) | – |

## 8. Recommended experiments and acceptance criteria (set BEFORE running)

All experiments are Phase-3 candidates and not authorized yet. They need no datasets except where noted. The thresholds below are **proposals** for the coordinator to ratify before any run, and must not be loosened after results arrive. Test coordinates should include adversarial sets: φ = ±90 exactly, λ = ±180 exactly, points within 1 ulp of cell boundaries, h ∈ [−11,000, +9,000] m and extreme values (±1e5 m, centre of the Earth).

| # | Experiment | Candidates | Metric | Acceptance criterion (proposed, fixed in advance) | Issues |
|---|---|---|---|---|---|
| X1 | Coordinate round-trips geodetic ↔ ECEF ↔ ENU ↔ integer, 1e8 points | C1–C5 | max horizontal and vertical error; integer bijection | double paths: ≤ 1e-6 m everywhere outside 50 km of the Earth's centre. Integer: decode(encode(x)) error ≤ q/2, and encode(decode(k)) == k for 100% of sampled k. No NaN or Inf at the poles. | B3, B4 |
| X2 | Cross-platform determinism: x86-64 (2 compilers, FMA on and off) and aarch64, 1, 8 and 64 threads | C2, C3, C4 and index assignment | bitwise equality of integer coords, cell IDs, owner assignment | Authoritative outputs: **0 differing bits** across all configurations. Raw float intermediates: report the difference distribution (no threshold). | E2, E4 |
| X3 | Hierarchy exactness: logical (parent(child) == cell) and geographic (sampled child points in the parent by the index's own exact predicate) | S2, HEALPix, rHEALPix, geographic quadtree, ECEF octree, H3, ISEA3H | violation counts | Nesting schemes: 0 logical and 0 geographic violations in 1e8 samples. H3 and ISEA3H: characterize the geographic violation rate, sliver area per level (no pass/fail; used to rule out authoritative aggregation). | E4 |
| X4 | Pole and antimeridian coverage: polygons containing a pole, crossing ±180°, a 1 m ring at 89.9999°, an Antarctica-sized polygon | all indexes | gaps, overlaps, neighbour symmetry | covering has 0 uncovered sample points; neighbour relation symmetric in 100% of cells including face and pentagon edges; area of union versus polygon ≤ 1e-9 relative (on the index's reference surface). Web Mercator expected to FAIL (records the B3 baseline). | B3 |
| X5 | Area and shape distortion on the WGS 84 ellipsoid (not the sphere), at levels near 1 km, 100 m and 1 m | all indexes | max/min area ratio, aspect ratio | Report only. Criterion: finite ratio over 100% of the globe, including the polar caps. | B3 |
| X6 | Tiling and partition invariance on a synthetic world (terrain + road corridor + water plane + one tunnel) with a toy solver per P1–P5 | P1–P5 × delivery tilings T (3 tilings shifted by 0.37 and 0.5 cells, two depths, two index families) | bitwise diff of canonical outputs; seam cracks; T-junctions | Across delivery tilings: **bit-identical canonical outputs**. Across domain partitions: bit-identical for algorithms claiming invariance; otherwise max deviation ≤ 1 mm, declared in advance per algorithm. Seams: 0 cracks, 0 T-junctions, shared vertices bitwise equal. | E4, B4 |
| X7 | Rebase invariance: client origins at 0, 1 km, 100 km, 6,378 km offsets; float32 RTC, float32 RTE, double paths | renderer stubs (WS18) | hash of authoritative data; rendered vertex error versus distance from origin | Authoritative hash unchanged (100%). Rendered error ≤ 1 mm within 8 km of origin (float32 RTC); RTE error ≤ 1.5 cm everywhere (matches [R29]); report jitter versus distance. | B4, E4 |
| X8 | Datum and epoch pipelines: ITRF2014↔ITRF2020 at several epochs, WGS 84 (G2296), GDA94→GDA2020, NZGD2000 defmodel, via PROJ | D-a, D-b, D-c | difference against agency-published test points | ≤ 1 mm against published agency check values where they exist. If none exist for a pipeline, mark it "unvalidated" (no pass). Needs small agency test files (size estimate first). | D1, B4 |
| X9 | Geoid tooling reproduction: EGM2008 1′, 2.5′, 5′ with bilinear and cubic, against the spherical-harmonic model at 1e6 points | V-a, V-b | max and RMS error | reproduce the published GeographicLib table [R20] within 10% of each figure. Needs a 470 MB grid download, so coordinator approval first (AGENTS rule 13). | B4, B5 |
| X10 | Identity stability: synthetic features, then re-tile, rebase, change worker count, then perturb inputs by 0.1 mm, 1 cm, 1 m | ID schemes from WS02 × C3/C4 | ID churn | 0 churn from re-tiling, rebase and worker count. Churn under perturbation reported against a WS02 threshold set before the run. | E4, E3, D1 |
| X11 | Exact integer predicates: orient2d/3d and in-cell tests on int64 coordinates with 128-bit intermediates, against an exact rational reference | C3, C4 | disagreement count; throughput | 0 disagreements in 1e7 adversarial cases. Throughput reported (no threshold yet). | E2, E4 |

## 9. Recommendations supported by evidence

**Insufficient evidence to choose** the coordinate representation, the index family or the partition strategy. The evidence supports only these narrower, testable statements, which are not decisions:

1. Run X1–X5 and X11 first. They need no datasets and settle the representation and index questions that block WS01 and WS16. (DEDUCED from the dependency table)
2. Treat Web Mercator only as a possible 2D adapter scheme, not as the authoritative index. It cannot satisfy INV-G3 or B3 (DEDUCED: 85.0511° limit). This restates the B3 prevention text; it is not a new decision.
3. Do not use float32 for any authoritative value (LOCAL-MEASURED 0.5 m spacing). Keep client float strategies (RTC/RTE) in adapters [R29].
4. Any candidate that keeps authoritative geometry in H3 or other non-nested hexagonal hierarchies must show it never aggregates geometry across levels [R5].
5. Carry frame realization, epoch, vertical datum and geoid model or grid version in provenance and dependency identity, whichever candidate wins [R13, R14, R20]. This follows from R-SRC and E3. Keep "cm absolute" and "cm relative" as separate requirements, because their error sources differ by about 7 orders of magnitude (section 5.1).
6. Evaluate seam strategy (P1–P5) independently of index choice. X6 should be run with at least two index families so that index and partition effects are not confused.

## 10. Unresolved questions

1. **Accuracy target:** is the "centimetre" target relative (within a domain or scene) or absolute (global, against ITRF)? What epoch should the canonical world represent: a fixed project epoch, the observation epoch, or "now"? (User or coordinator decision)
2. **Vertical reference:** canonical h with derived H, or H canonical? How do water surfaces (B5) relate to the geopotential? Who owns the geoid model: WS07 or WS15?
3. **3D indexing:** should underground and stacked geometry (R-3D, A3/A4) use a 2D cell plus height interval, a 3D octree, or a hybrid? How does any of these interact with bathymetry and negative heights?
4. **Domain placement:** are reconstruction domains grid-driven (P1/P2), geography-driven (P3) or global (P5)? Can a road alignment solve (WS03) be made partition-invariant at all, and at what scale?
5. **Quantization:** where does the float-to-integer quantization happen, with what quantum q (µm? 0.1 mm?), and who owns that function? Can the geodetic↔ECEF conversion be made bit-reproducible across platforms (correctly rounded libm [R30], or a custom implementation)?
6. **Identity:** what is the relationship between spatial keys (cell IDs) and feature identity (WS02)?
7. **Deforming zones:** for regions without published deformation models (most plate boundaries), what is the policy? Accept degraded absolute accuracy and label it? (R-SRC)
8. **Licensing:** is GPLv2 (HEALPix) or AGPL-3.0 (DGGRID) acceptable for compile-time tools, given the project's licence? Not legal advice; route to WS14.
9. **OGC DGGS conformance:** does conformance to OGC DGGS (Topic 21 / OGC API DGGS) matter for R-INT? The normative requirements were not read here and need a follow-up reading task.
10. **Antimeridian in 3D Tiles:** does the 3D Tiles implicit-tiling spec or the region volume define behaviour across ±180°? Only the core README was read.
11. **Rebase and physics:** does the client rebase policy (WS18) interact with physics engines that need float32 within ±N km (F1-class adapter limits)?

## 11. Primary-source references

All accessed 2026-12-03. "Licence of source" is the licence of the document or software where it was stated. A dash means it was not stated on the page read.

| # | Reference | URL / DOI | Licence of source |
|---|---|---|---|
| R1 | S2 Geometry, "S2 Cell Statistics" | http://s2geometry.io/resources/s2cell_statistics.html | – |
| R2 | S2 Geometry, "S2 Cells" (hierarchy) | http://s2geometry.io/devguide/s2cell_hierarchy.html | – |
| R3 | S2 Geometry, "Overview" | http://s2geometry.io/about/overview | library Apache-2.0 |
| R4 | H3, "Tables of Cell Statistics Across Resolutions" | https://h3geo.org/docs/core-library/restable/ | – |
| R5 | H3, "Indexing" highlights | https://h3geo.org/docs/highlights/indexing/ | – |
| R6 | uber/h3 repository README | https://github.com/uber/h3 | Apache-2.0 |
| R7 | HEALPix home and software intro (licence statements as returned by search) | https://healpix.sourceforge.io/ ; https://healpix.sourceforge.io/html/intro_HEALPix_Software_Package.htm | GPLv2; healpix_bare BSD-3 |
| R8 | Górski et al. (2005), HEALPix, ApJ 622:759–771 | doi:10.1086/427976 ; arXiv:astro-ph/0409513 | – |
| R9 | Gibb, Raichev, Speth (2016), "The rHEALPix Discrete Global Grid System" | doi:10.7931/J2D21VHM ; https://datastore.landcareresearch.co.nz/dataset/rhealpix-discrete-global-grid-system | CC-BY 4.0 (one repository listing) |
| R10 | Sahr, White, Kimerling (2003), "Geodesic Discrete Global Grid Systems", CaGIS 30(2):121–134 | doi:10.1559/152304003100011090 | – |
| R11 | PROJ, Helmert transform | https://proj.org/en/stable/operations/transformations/helmert.html | PROJ MIT (https://proj.org/en/stable/about.html) |
| R12 | PROJ, defmodel (multi-component time-based deformation model) | https://proj.org/en/stable/operations/transformations/defmodel.html | PROJ MIT |
| R13 | EPSG:1383, WGS 84 (G2296) datum | https://epsg.io/1383-datum | – |
| R14 | EPSG:6326, WGS 84 datum ensemble | https://epsg.io/6326-datum | – |
| R15 | Altamimi et al. (2023), "ITRF2020: an augmented reference frame…", J Geod 97:47 (abstract via search; publisher page redirects to login) | doi:10.1007/s00190-023-01738-w | – |
| R16 | Altamimi et al. (2023), "ITRF2020 Plate Motion Model", GRL (abstract via search/DOAJ) | doi:10.1029/2023GL106373 | – |
| R17 | Geoscience Australia GDA2020; NSW Spatial Services GDA2020 (content via search results) | https://www.ga.gov.au/scientific-topics/positioning-navigation/geodesy/datums-projections/gda2020 ; https://www.nsw.gov.au/environment-land-and-water/surveying/geodesy-and-geocentric-datum-of-australia/gda2020 | – |
| R18 | Pavlis et al. (2012), "The development and evaluation of EGM2008", JGR 117:B04406 (abstract excerpts via search) | doi:10.1029/2011JB008916 | – |
| R19 | GeographicLib C++ docs (v2.7) and Geocentric page | https://geographiclib.sourceforge.io/C++/doc/ ; https://geographiclib.sourceforge.io/C++/doc/geocentric.html | MIT |
| R20 | GeographicLib, "Geoid height" | https://geographiclib.sourceforge.io/C++/doc/geoid.html | MIT |
| R21 | Karney, "On auxiliary latitudes", Survey Review 56(395):165–180 (2024) | doi:10.1080/00396265.2023.2217604 ; arXiv:2212.05818 | – |
| R22 | DGGRID repository README | https://github.com/sahrk/DGGRID | AGPL-3.0 |
| R23 | OGC Abstract Specification Topic 21, DGGS Part 1, v2.0, 20-040r3 (front matter read) | https://docs.ogc.org/as/20-040r3/20-040r3.html | OGC document licence (not checked) |
| R24 | OGC DGGS standards page (lists OGC API – DGGS Part 1: Core, 21-038r1, v1.0) | https://www.ogc.org/standards/dggs/ | – |
| R25 | Wikipedia, "Geohash" (secondary source) | https://en.wikipedia.org/wiki/Geohash | CC BY-SA |
| R26 | 3D Tiles specification README (v1.1 content) | https://github.com/CesiumGS/3d-tiles/blob/main/specification/README.adoc | – |
| R27 | 3DTILES_bounding_volume_S2 extension | https://github.com/CesiumGS/3d-tiles/tree/main/extensions/3DTILES_bounding_volume_S2 | – |
| R28 | Esri I3S specification repository (OGC I3S 1.3, 17-014r9) | https://github.com/Esri/i3s-spec | spec CC BY-ND 4.0; resources Apache-2.0 |
| R29 | Ohlarik, "Precisions, Precisions" (2008), AGI | https://help.agi.com/AGIComponents/html/BlogPrecisionsPrecisions.htm | – |
| R30 | CORE-MATH project | https://core-math.gitlabpages.inria.fr/ | MIT |
| – | requirements/traceability.md (B3, B4, E2, E4 text, BNE historical numbers) | local | project |

Not counted as independent evidence:
- R17 and R18 were read through search-result excerpts, not primary PDFs.
- R7's licence statement came through search summaries of the official pages.
- R15 and R16 are from abstract metadata only.
