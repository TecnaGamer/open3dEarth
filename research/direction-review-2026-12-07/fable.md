# DIR-1 direction review (reviewer: Fable 5.2, Claude family), 2026-12-07

Labels: PUBLISHED (a page I opened today, URL given) | LOCAL-MEASURED (read or counted in the repo or data root today) |
DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. "LEAD" marks something that came only from a search-result summary: the
page itself was not opened, so it is not evidence yet. Nothing was downloaded, installed, compiled or committed. I did
not read the other reviewer's file. Not legal advice.

---

## 0. One-page summary

**Verdict.** The foundations are sound and worth keeping. The direction of the last four days is not leading to the
goal. The project is building an extremely strict geometry-correctness machine and has done almost nothing on the
things that make a world look real. If nothing changes, the likely outcome is the one you fear: more rounds of rework
on roads, bridges and the Rust port, and still no good-looking demo.

**Where it stands.**
- It works: two real 1 km2 areas (Rotterdam, Bergen) compile automatically from open data, with roads, lidar-derived
  roofs, bridges, trees and street furniture as instances, a separate collision product, provenance and licence
  tracking.
- It looks like a planning model, not a game. Every surface is one flat colour. There are no textures, no windows,
  no tree crowns at street level (trees are brown cylinders), no lighting beyond basic shading. Nothing has ever been
  loaded into a game engine. The last render was made on 5 December.
- Distance to "photorealistic / AAA": very large on appearance, moderate on geometry. The geometry skeleton is ahead
  of most open projects; the appearance layer has not been started.

**Top problems.**
1. **Appearance has no owner.** No task in the last three days touched textures, materials, facades, vegetation
   models, lighting or engine export. Three of your own directives say "no viewer lighting or rendering work". That
   was meant to avoid building a renderer, but its effect is that nobody looks at the output the way a player would.
2. **The exact-ownership gate has become the product.** Every new feature (kerbs, markings, potholes, road corridors)
   must pass a bit-exact "one owner per surface" check before it may be switched on. Kerbs, corridors, bridge decks and
   details are all still opt-in. The road/terrain task (TERR-3) has had seven independent reviews, all "changes
   required"; the latest objections are synthetic shapes (a spiral road) that do not occur in the demo areas.
3. **Rust port is early.** The checker got 10x faster, which is real, but it took ten commits, six reviews and one
   revert, and it is a small share of a pipeline whose design is still changing. Requiring the Rust and Python versions
   to agree byte for byte doubles the cost of every later change.
4. **Bergen is a data-poor demo area.** Buildings come only from OpenStreetMap (flat boxes), aerial photos are not
   open, the detailed point cloud is licence-blocked, and road widths are missing for the roads that cause 94 % of the
   slope problems. Much of the TERR-3 effort is fighting missing data, not building capability.
5. **Review never converges.** 34 of 37 review files contain "changes required". There is no rule for "good enough
   for the demo", so each review finds a new corner case and a new round starts.

**What to do next (in order).**
1. Put the existing Rotterdam build under real lighting with real materials (free CC0 texture libraries, sky, sun,
   shadows) in an existing renderer. Days, not weeks. This needs you to lift the "no rendering work" rule for an
   existing tool (not a custom renderer).
2. Add observed appearance from Dutch open data: 7.5 cm aerial photos on ground and roofs, lidar-measured trees with
   real crowns, then facades.
3. Export that 1 km2 to BeamNG.drive and drive it. This is the first true test of "engine independent".
4. Only then widen the area and return to the hard road/bridge cases, time-boxed.
5. Postpone: further Rust migration, Bergen as a showcase, the bridge-junction model, byte-identical determinism work,
   potholes, planetary edge cases.

**AI.** Hand-written rules plus measured data should carry the demo. Small custom models trained on Dutch open data
(for ground material and facade elements) are realistic on your machine. Local image generators with open licences
exist and can produce materials and facade textures, but they invent, so their output must stay labelled as generated.
Neural 3D reconstruction (Gaussian splats, image-to-3D) is a poor fit right now: it mostly needs NVIDIA/CUDA, and it
does not give clean collision or semantics.

**Only you can decide:** whether to scope the exact gate to physical surfaces only; whether to pause Rust; whether to
drop Bergen as a showcase; whether locally run open-weight models published by companies are acceptable; whether
facade photos (which contain what a street camera saw) may be baked into products; the demo's target engine.

---

## 1. State: what works, and distance to the goal

### 1.1 What exists (LOCAL-MEASURED unless noted)
- Project age: 5 days. 212 commits, 2026-12-03 to 12-07 (103, 38, 11, 22, 38 per day).
- Size: compiler 34.9k lines of Python outside tests, 19.2k lines of tests, 3.9k lines of Rust, 9.0k lines of tools.
  33.9k lines of Markdown, 238 hand-off files, 37 review files.
- Two 1 km2 slices compile end to end: Rotterdam (Erasmusbrug area) and Bergen (Nygard-Floyfjell). Raw inputs on disk
  total about 100 MB.
- Products per release: `visual.glb`, `collision.o3col`, `features.arrow`, provenance, optional markings and bridge
  records. Compressed sizes in `out/reg4/pkg`: Rotterdam 17.1 + 13.3 + 12.0 MB, Bergen 10.5 + 7.6 + 7.2 MB. That is
  about 42 MB per km2 for Rotterdam with no textures at all.
- Real capabilities: adaptive TIN terrain; road polygons from BGT (NL) and NVDB (NO); LoD2.2 roofs from 3D BAG on
  310 of 345 Rotterdam buildings (TASKS.md); lidar tree and furniture instances; markings from lane topology; bridge
  decks with piers; tunnel portals; an OSM-free Rotterdam profile; a licence registry; exact integer coordinates.
- Open defects: validators fail 26 subchecks in Bergen and 22 in Rotterdam (docs/VALIDATOR_TRIAGE.md). Reference-line
  bridge decks accepted: 1 of 13. Kerbs, corridor roads, bridge chains and surface detail are all opt-in, off by default.

### 1.2 What it looks like (LOCAL-MEASURED: I viewed the images)
Viewed: `out/int3/render/rot_base/contact_sheet.png`, `out/int3/render/rot_ground/contact_sheet.png`,
`withdrawn_gallery_2026-12-06/screens/int1/rot_04_street_A.jpg`, `.../int1/ber_02_oblique_SE.jpg`.
- Flat single colours per class: dark grey road, beige paving, green verge, blue water, cream buildings.
- Buildings are untextured solids. Roof shapes are good from the air. At street level they are blank walls.
- Trees and lamp posts are thin cylinders. No crowns are visible in ground views.
- Water is a flat blue plane. Sky is a flat colour. Shadows exist in some views; there is no ambient occlusion, no
  sky lighting, no reflections.
- Bergen terrain is one brown colour with roads as dark ribbons.
- `compiler/real/materials.py` says so directly: "no textures shipped", UVs "computed by consumers from positions,
  NOT stored per vertex".
- No image under the data root is newer than 2026-12-05 14:15. Two and a half days of work produced no new picture.

### 1.3 Distance to the goal
| Aspect | Today | Gap to "AAA, accurate, game-usable" |
|---|---|---|
| Position and shape accuracy | Good where sources are good; heights mostly labelled INFERRED | Small to moderate (DEDUCED) |
| Roads, bridges, junctions | Flat Rotterdam mostly fine; Bergen slopes and 12 of 13 decks unresolved | Moderate, and expensive per case |
| Surface appearance (materials) | None | Very large, but cheap to start: no research needed |
| Buildings at eye level | Blank | Very large; the hardest appearance problem |
| Vegetation | Positions and heights only | Large; standard techniques exist |
| Lighting, sky, water | None | Belongs to the engine, not the compiler |
| Game usability | Never loaded in an engine; no exporter | Unknown until tried; that is the risk |
| Scale | 2 km2 total | LOD, tiling, streaming not started (correctly deferred) |

Honest ceiling (ESTIMATE): from open data alone, "looks real from a drone and plausible at driving speed, with
accurate geometry" is reachable in well-covered countries. "Indistinguishable from a hand-built AAA level when you
stop and look at a shopfront" is not reachable automatically anywhere today. Flight Simulator 2024, with commercial
imagery and a large team, works by classifying ground into roughly 40 material types and blending pre-made asset sets
(PUBLISHED, https://www.techradar.com/gaming/consoles-pc/microsoft-flight-simulator-2024-ceo-on-how-the-team-achieves-about-4-000-times-more-detail-than-its-predecessor).
That is the realistic model: measured layout, library detail.

---

## 2. Direction: what is right, what is wrong

### 2.1 What is right (keep)
- **Real data from day one.** A real scene compiled on day 1 and every claim since is measured. That is rare.
- **Evidence classes** (observed / derived / inferred / procedural / unknown) on every property. This is exactly what
  makes generated detail safe to add later. It is the most valuable design decision in the repo.
- **Coordinates:** exact integer ECEF quanta with bounded local frames. No float32 planet problem. Done once, cheap to keep.
- **Identity independent of tiles and sources.** Prevents the classic re-tiling rewrite.
- **One pointwise ground height function** (`ground_z`, described in DESIGN_TERR3_V1.md): shared vertices get identical
  heights by construction. This is also the right interface for engine heightmaps.
- **Licensing discipline:** per-source registry, gallery withdrawn when ODbL was unclear, an OSM-free Rotterdam profile.
- **Cross-family review found real defects early** (tolerance-based ownership hid about 625 and 1239 double-ownership
  defects, docs/PROGRESS_REPORT_2026-12-03.md).
- **Content classes** (PHYSICAL / VISUAL-ONLY / MATERIAL-LEVEL) from your 2026-12-03 addendum. This already contains
  the answer to problem 2.2.2 below; it is just not being used that way.

### 2.2 What is wrong or risky

**2.2.1 Appearance has no owner and is actively discouraged.**
- Evidence: over the whole history the largest commit groups by task prefix are "R-" (40: reviews plus the early
  research reports), TERR (10), RUST (10), BRG (10). Since 12-05 the subjects are TERR-3, RUST, BRG, reviews, LIC, DET,
  VAL, QUAL, KERB, ATTR. None since 12-05 concern textures, materials, facades, foliage, lighting or export
  (LOCAL-MEASURED, `git log`). The appearance tasks (M3-B roofs, M3-V instances, M3-T terrain) all date from 12-03/04.
- The directives of 12-04 and 12-06 both say not to prioritise viewer rendering. The backlog addendum limits viewer
  work to debug views. DEDUCED: the intent was "do not write a renderer". The effect is that the only way anyone sees
  the world is a debug viewer with flat colours, so appearance defects generate no pressure and correctness defects
  generate all of it.
- Risk: the appearance layer will impose requirements (stored UVs, texture atlases, material layers, instanced
  foliage, LOD) on product formats that are currently being hardened without them. Discovering those late is the
  rewrite you want to avoid.

**2.2.2 The exact single-owner gate is applied to everything.**
- The gate proves that no two features own the same surface, in exact integer arithmetic at 2^-17 m. It is a good
  check for physical surfaces.
- But it is used as a release blocker for every addition. Evidence (LOCAL-MEASURED): kerbs "stay opt-in" after a
  second task (KERB-2); a decal on a road counts as DOUBLE_OWNERSHIP so a manhole needed a special "recess" design
  (DESIGN_DETAIL1.md); the shared exact kernel for corridors took 528 s on a 1 km synthetic road and ended NO_CLOSURE
  (commit 8:01 on 12-07); QUAL-1 found that over 1000 "ground hole" findings per region are validator artefacts of
  wall triangles under 1 mm wide.
- DEDUCED: a millimetre-exact global invariant is being used where a tolerance plus a visual check would do. AAA
  detail means thousands of small things per km2. If each must be exact-gate clean, the target is unreachable.
- The fix does not weaken correctness; it scopes it: the gate applies to PHYSICAL class surfaces at collision
  resolution. VISUAL-ONLY and MATERIAL-LEVEL content never enters it. This is your decision (section 7).

**2.2.3 TERR-3 is not converging, and Bergen is the reason.**
- Seven review rounds (R-TERR3, b, c, d, e, V1, V2), all CHANGES-REQUIRED. The task was parked and resumed within
  twelve hours. Three designs were tried: analytic corridor module, exact integer kernel, thin vertical slice.
- The thin slice (V1) is the right shape and did improve Bergen, but it only treats 109.6 m of road, because only
  stretches with observed width qualify.
- docs/NVDB_WIDTH_COVERAGE (commit message): observed width exists for 0 % of the municipal and private roads that
  hold 94 % of the over-limit area. docs/POINTCLOUD_WIDTH.md: the point cloud that could supply widths is under a
  restricted licence for every project covering the slice.
- DEDUCED: this is a data problem being attacked as an algorithm problem. No mechanism can recover the true road
  platform on a steep hillside from a 1 m DTM and a default 6.5 m width. AGENTS.md says a second repair round on
  related findings triggers a root-cause reassessment; this is round seven.

**2.2.4 Rust migration ahead of design stability.**
- RUST-2 to RUST-5 in three days; reviews R-RUST3, 3b, 3c, 4, 4b, 5; RUST-5 reverted.
- Result is real: gate 9.2 s to 0.9 s (Bergen), about 31 s to 2.7 s (Rotterdam) (docs/NATIVE_SWITCHOVER.md).
- But the gate was about 9 to 30 s of a compile of roughly 35 to 105 s on 1 km2, and compile time is not what blocks
  the demo. Meanwhile the surrounding Python (scene builders, corridor, kerbs) is still being redesigned.
- The rule "native must match the Python reference byte for byte, shadow mode fails closed" is safe but means every
  future change to gate semantics must be made twice. That is a standing tax on exactly the code that 2.2.2 says
  should change.
- Recommendation: freeze Rust at the current opt-in kernel. Resume when a profile of a 10+ km2 compile shows where
  time goes.

**2.2.5 Process: reviews without a stopping rule; documents out of date.**
- 34 of 37 review files contain CHANGES-REQUIRED (LOCAL-MEASURED, grep). Reviewers are asked to find
  counterexamples and always can. R-TERR3V2's first finding is a 150-segment spiral with a 1.25 m pitch. No such road
  exists in either slice.
- Missing rule: classify each finding as (a) occurs in the demo region, measured; (b) plausible in real data
  elsewhere; (c) synthetic only. Only (a) blocks. (b) goes to backlog. (c) is recorded.
- Stale authority documents (LOCAL-MEASURED): REQUIREMENTS.md still says "nothing implemented" and "no production
  implementation until phase gates pass"; PROJECT_STATE.md says "Accepted decisions: none" below a header saying
  otherwise; RISKS.md still lists "/home 99 % full" and an NVIDIA driver problem on an AMD machine. Agents are told
  to read these first.
- Volume: Markdown is the same size as the compiler. research/EFFECTIVENESS.md already recorded that measurement
  tasks beat document tasks. The same lesson applies to implementation: pictures and drives beat design notes.
- Byte-identical determinism (DET-1, DET-2: pinning BLAS threads) is being defended now, across three platforms,
  for a product nobody can ship yet. Useful later; premature today.

**2.2.6 "Engine independent" is untested.**
- There is no exporter and no code mentioning any engine in `compiler/` (LOCAL-MEASURED, grep). The only consumer is
  the project's own three.js viewer.
- BeamNG wants a heightmap terrain plus Collada static meshes (LEAD: docs.beamng.com level-format pages, search
  summary only). The compiler emits a TIN with roads cut into it. Whether that maps cleanly is unknown until tried.
- BeamNG.Earth (read-only reference) is a released, planet-wide, textured product with users (its README). It solved
  delivery into BeamNG already. The new project has not yet used that advantage.

**2.2.7 Vision wording that may mislead agents.**
VISION.md says "not a photogrammetric skin". Correct as architecture. But agents have read it as "no imagery in the
product". Only one 8 cm ortho crop has ever been fetched, for markings. Observed imagery is the cheapest source of
realism and of accuracy for appearance. The right reading: imagery is an observation that feeds a semantic model
(textures, facade openings, material classes), not the delivered geometry.

---

## 3. Rewrite risk: keep, change now, or defer

| Decision | Cost to change later | Verdict | Why |
|---|---|---|---|
| Coordinates (int64 ECEF quanta, local frames, explicit datums) | Very high | **Keep** | Sound, done, cheap. Stop adding planetary edge-case fixtures (poles, antimeridian) until a region needs them |
| Feature identity and lineage | Very high | **Keep, freeze** | Tile-independent IDs are the main anti-rewrite asset |
| Provenance and evidence classes | High | **Keep; extend to textures and assets** | Needed for generated content (section 5.6) |
| Single-owner exact gate | High (it shapes every module) | **Change now: scope it** | Physical surfaces only; tolerance tier for demo; see 2.2.2 |
| Authoritative data model (features.arrow with integer geometry) | High | **Keep for physical features** | Do not force visual detail into it |
| Height model (`ground_z` sampler + arrangement) | High | **Keep; make it a public interface** | Lets any engine adapter derive a heightmap or a TIN |
| Road/corridor mechanism (TERR-3) | Medium | **Keep V1 thin slice; stop generalising** | Extend only when a demo-region road needs it |
| Mesh and material pipeline (visual product) | High once content exists, low today | **Change now** | Stored UVs, material library binding, texture sets, instancing. Today there is nothing to migrate |
| Asset system | Medium | **Settle the record shape now, build little** | asset id + digest + parameters + seed + evidence class + licence. `assets/library.py` and DETAIL-1 are close |
| Tiling, LOD, streaming | High at planet scale, low for a demo | **Defer** | Add only the manifest slots (bounds, geometric error, LOD level). Decide formats after the first engine export |
| Delivery format (glTF now; 3D Tiles later) | Low to medium | **Defer** | Visual product is derived; regenerate at will. DEDUCED |
| Languages (Python now, Rust later) | High if done piecemeal with dual implementations | **Defer Rust; decide once** | Port after interfaces stop moving, module by module, deleting the Python twin each time |
| Engine export | Unknown, which is the problem | **Change now: build one thin adapter** | The only way to learn real constraints |
| Validation | Medium | **Keep; re-tier** | Blocking tier = demo-region physical defects; report tier = everything else; add a visual tier |
| Licensing registry | Medium | **Keep** | Add texture and model-weight entries |

### 3.1 Smallest set of interfaces to settle
Settle these five and a good-looking demo will not force a rewrite (DEDUCED):
1. **Authority record:** feature id, class, evidence class per property, frame, integer geometry. Exists. Freeze as v2.
2. **Ground sampler:** `height(x, y)` and `surface_class(x, y)` over a region, from which TIN, heightmap and collision
   are all derived. Exists internally; declare it.
3. **Visual product contract:** glTF with stored UV sets, a material id per primitive that resolves to a library
   material (texture set + parameters), optional per-feature observed textures, instances as transforms on shared
   meshes. Authority never depends on it.
4. **Generated or library content record:** content hash, generator or library id and version, seed, parameters,
   licence, evidence class. Generation runs offline and its outputs are cached inputs to the compile, never recomputed
   inside the deterministic core.
5. **Engine adapter boundary:** an adapter reads released products only. Engine limits (heightmap grid, mesh size,
   material format) live in the adapter. The first one proves the boundary.

Plus one policy, not an interface: the gate tiering in 2.2.2.

---

## 4. Data

Licences are as stated on the page opened; redistribution of derived output follows from the licence family
(DEDUCED): CC0 and public domain: free; CC BY 4.0, Etalab 2.0, NLOD: attribution travels with the product; ODbL:
share-alike on derived databases (your decision X); CC BY-SA: share-alike on adaptations (unclear for baked textures);
NC: unusable for products.

### 4.1 Rotterdam and the Netherlands
| Source | What | Resolution | Licence | Visible gain | Status |
|---|---|---|---|---|---|
| AHN4 DTM / LAZ | Lidar terrain and points | 0.5 m DTM; dense points | CC0 (repo registry) | Terrain, kerb steps, tree crowns, bridge decks | In use |
| AHN5 | Newer lidar | as AHN4 or better | CC BY 4.0 (decision Q) | Fresher heights | Not used |
| BGT | Road parts, verges, water, structures as polygons | Survey grade | CC0 | Exact surface layout; free training labels for material models | In use |
| NWB | Road centrelines | n/a | CC0 | Topology | In use |
| 3D BAG | Buildings LoD1.2 to 2.2 | Roof planes | CC BY 4.0 | Roof shapes | In use |
| Kadaster 3D Basisvoorziening | 3D Tiles and CityJSON buildings LoD2.2 (LoD1.3 where no AHN), terrain, **DSM point clouds at 8 cm and 20 cm made from aerial photos**, LAZ, 250 m tiles | 8 cm / 20 cm point spacing | CC BY 4.0 on the data.overheid.nl records | Fine relief, roof clutter, trees at photo date | PUBLISHED https://3d.kadaster.nl/productbeschrijving/ and https://data.overheid.nl/dataset/75649-3d-basisvoorziening--digitaal-oppervlakte-model-20-cm . No textures. Whether points carry colour: not stated |
| Beeldmateriaal aerial photos | Orthophoto 7.5 cm and 25 cm, RGB and infrared; **stereo images also open** | 7.5 cm | CC BY 4.0, reference beeldmateriaal.nl | Real ground and roof colour; markings; infrared separates vegetation; stereo allows own photogrammetry | PUBLISHED https://www.beeldmateriaal.nl/dataroom . Oblique images are not mentioned there |
| Rotterdam 3D (municipal) | Buildings from BAG + lidar "including textures based on an aerial photo" | LoD2 | LEAD: public domain per data.overheid.nl record, updated 2024-10-16 | Possibly textured roofs and facades | Not opened: data.europa.eu and 3drotterdam.nl pages did not render. Verify before relying on it |
| Amsterdam panoramas | 360-degree street-level images, also from the water | not stated | CC BY 4.0; API listed | **Observed facades at eye level** | PUBLISHED https://data.overheid.nl/dataset/jtwywakh0dstkg (record updated 2023-06-02) and https://api.data.amsterdam.nl/panorama/ (endpoints live). Years and resolution not stated |
| OSM | Furniture, benches, some trees | varies | ODbL | Clutter | In use; excluded in the OSM-free profile |

Conclusion (DEDUCED): the Netherlands is one of the best-covered places on Earth for this project, and the current
build uses only the geometric half of it. No street-level open imagery for Rotterdam was found in this review
(insufficient evidence either way). Amsterdam has it.

### 4.2 Bergen and Norway
| Source | Status |
|---|---|
| Hoydedata DTM/DOM 1 m | In use; CC BY 4.0 adopted |
| NVDB roads, bridges, tunnels | In use; NLOD 2.0. Width missing on municipal roads |
| Buildings | OSM only (ODbL). FKB-Bygning restricted. No open LoD2 |
| Aerial imagery | Norge i bilder is not open (decision Q) |
| Dense point cloud | Norge digitalt licence on every project covering the slice; export needs an e-mail (docs/POINTCLOUD_WIDTH.md) |
| Municipal 3D model | Not found (one search; insufficient evidence) |
| Street-level | Only crowd sources (Mapillary, CC BY-SA; terms not opened) |

Conclusion (DEDUCED): Bergen has no open imagery, no open building models and no usable open dense point cloud. It
cannot become a good-looking demo from open data. Keep it as a hard-terrain regression set, not a showcase.

### 4.3 Other well-covered places (candidates for region two)
| Place | What is open | Evidence |
|---|---|---|
| Amsterdam | Everything in 4.1 plus CC BY street panoramas | PUBLISHED above |
| Switzerland | swissSURFACE3D lidar, swissBUILDINGS3D 3.0, SWISSIMAGE 10 cm; free use with source credit | Repo spot-check of swisstopo terms (TASKS.md, EXT-006); product pages are a LEAD here |
| Helsinki | City reality mesh (textured photogrammetry) and CityGML | LEAD; hri.fi returned 403 |
| Japan (PLATEAU) | CityGML city models for 250+ cities | PUBLISHED https://www.mlit.go.jp/plateau/en/ (count and format only). LOD2 textures, LOD3 coverage and licence: LEAD; repo spot-check says PDL 1.0, CC BY compatible |
| France | IGN LiDAR HD about 10 pulses/m2, Etalab 2.0, about 78 % published by Sept 2026; Panoramax street imagery with per-picture licences | LEAD |
| United States | 3DEP lidar, NAIP imagery, city open data | Not researched today; insufficient evidence |

### 4.4 Planet-wide fallbacks
| Layer | Source | Note |
|---|---|---|
| Elevation | Copernicus GLO-30 and national models | Already solved in BeamNG.Earth (its README) |
| Ground colour | Sentinel-2 10 m | Same |
| Buildings | Overture / OSM footprints | ODbL |
| Building heights | GlobalBuildingAtlas LoD1 | LEAD: CC BY-NC 4.0, so **not usable** for products |
| Tree height | Meta/WRI canopy height maps from Maxar imagery, model weights included | CC BY 4.0, PUBLISHED https://registry.opendata.aws/dataforgood-fb-forests/ |
| Land cover | ESA WorldCover 10 m, CC BY 4.0 | Repo catalogue |
| Street-level | Mapillary (CC BY-SA), Panoramax | LEAD; share-alike on baked textures unresolved |

### 4.5 Materials and assets
- Poly Haven: all assets CC0 (HDRI skies, textures, models); scraping the site without permission is against its
  terms. PUBLISHED https://polyhaven.com/license
- ambientCG: CC0 1.0; raw files may be included in a game. PUBLISHED https://docs.ambientcg.com/license/
- These two cover asphalt, paving, brick, concrete, grass, soil, bark, skies. A set of about 30 materials is enough
  for the first demo (ESTIMATE). Size: a 2K PBR set is tens of MB uncompressed; needs your download approval.

---

## 5. Generation methods compared

### 5.1 Summary table
| Method | Accuracy to the real place | Look | Game geometry and collision | Runs on this machine | Verdict for the demo |
|---|---|---|---|---|---|
| Rules and procedural generation from measured data | High for layout; invented detail is labelled | Good with good materials and assets | Clean, semantic, light | Yes, CPU | **Core** |
| Lidar and DSM processing (classical) | High | Supplies shape, not colour | Clean after simplification | Yes, CPU | **Core** (already in use) |
| Observed texture projection (ortho, later street images) | High | Real, but baked lighting and occlusions | No effect on collision | Yes, CPU | **Core, next step** |
| Own photogrammetry from stereo aerials | High from above, poor on facades | Realistic from the air, "melted" at street level (DEDUCED) | Heavy, noisy, no semantics | CPU possible, slow | Skip; Kadaster already publishes the 8 cm DSM |
| Gaussian splats / neural surfaces | Good for view synthesis | Best from captured viewpoints | Not directly: splats are not meshes | Poor fit (below) | **Postpone** |
| Classical ML (small trained models) | Good where labels exist | Indirect | n/a | Yes | **Use selectively** |
| Local generative image models | None: they invent | Good | n/a (textures) | Probably, with friction | **Use for labelled fill-in only** |
| Image-to-3D generative models | None | Mixed | Needs cleanup | No (NVIDIA required) | Skip |
| Models trained from scratch for this project | Depends on data | Depends | n/a | Small ones only | Later, two specific cases |

### 5.2 Rules and procedural
- What it does well: roads, kerbs, markings, roofs, bridges, furniture placement, and facades from building type, age
  and use (BAG gives construction year and use per building).
- Limit: procedural facades are plausible, not true. They must carry evidence class PROCEDURAL.
- This is what every shipped large world does (PUBLISHED for Flight Simulator 2024, link in 1.3).
- BeamNG.Earth already has country-specific house and furniture rules (its docs list). Reuse the ideas.

### 5.3 Reconstruction
- **Gaussian splatting for cities** exists as research: CityGaussianV2 targets large scenes and claims improved
  geometry with mesh extraction (PUBLISHED abstract only, https://arxiv.org/abs/2411.00771 ; no hardware or accuracy
  figures on that page). Search summaries describe meshes extracted with 1 m voxels and one baseline producing a
  mesh over 1 GB (LEAD). That is far from a game mesh.
- I found no source showing splat-derived city geometry used as game collision (insufficient evidence).
- **Hardware:** mainstream splat trainers are CUDA-based (DEDUCED from the tooling I know; not opened today). Brush is
  an Apache-2.0 trainer that runs on AMD cards, loads COLMAP data, and outputs splats only, no mesh
  (PUBLISHED https://github.com/ArthurBrussee/brush).
- **Fit:** splats give a look, not a semantic, drivable, editable world. They conflict with "single owner",
  provenance per feature and engine independence. Possible later role: distant-view backdrop, or a source of
  observations (facade texture, depth) feeding the semantic model.
- **Facades from street imagery** is active research: Texture2LoD3 projects street panoramas onto existing low-detail
  building models, then segments windows and doors; it reports an 11 % segmentation improvement on its own benchmark
  of 27 buildings (PUBLISHED abstract, https://arxiv.org/abs/2504.05249 ; code licence not stated there). This is the
  right pattern for this project: existing LoD2 walls as projection targets, panoramas as observations. It is research
  code, not a product. Expect to write your own simple version.

### 5.4 Classical ML and small custom models
Good candidates, in order of value (DEDUCED; costs are ESTIMATE):
1. **Ground material classifier.** Input: ortho RGB + infrared + lidar height and intensity. Labels: BGT surface
   classes, which are free, exact and CC0 across the whole Netherlands. Output: material class per square metre where
   no cadastral data exists (other countries). Small convolutional network; hours to a day of training on this GPU if
   PyTorch on ROCm works, days on CPU.
2. **Facade element detector** (windows, doors, shopfronts) on rectified facade images. Needs labelled data; public
   facade datasets exist but I did not check their licences today (insufficient evidence). Fallback: label a few
   hundred facades from the demo city by hand-assisted tools.
3. **Individual tree extraction** from lidar (crown position, height, width). Classical algorithms suffice; the
   compiler already finds trees.
4. **Shadow and seam removal on orthophotos.** BeamNG.Earth already does this for its ground (its README).
- Training-data licences matter: a model trained on CC BY data is generally treated as a new work, but that is
  unsettled law (HYPOTHESIS). Record training sets in the registry like any other source.

### 5.5 Local generative models
| Model | Licence | Needs | Use here | Evidence |
|---|---|---|---|---|
| FLUX.2 klein 4B | Apache 2.0 (the 9B variant is non-commercial) | about 13 GB VRAM; text-to-image and multi-reference editing | Tileable material variants; facade texture fill-in where no photo exists; cleaning occluders out of observed facades | PUBLISHED https://huggingface.co/black-forest-labs/FLUX.2-klein-4B |
| TRELLIS.2 (image to 3D with PBR) | MIT, but depends on NVIDIA libraries with their own licences | "An NVIDIA GPU with at least 24GB of memory is necessary"; CUDA | Would make props | PUBLISHED https://github.com/microsoft/TRELLIS.2 . **Does not run on this machine as published** |
| Hunyuan3D 2.x | LEAD: community licence excluding EU, UK, South Korea | CUDA | Avoid | Not opened |
| Stable Diffusion family | Not verified today | | | Insufficient evidence |

- **Hardware reality.** AMD's current Radeon-on-Linux page lists ROCm 7.2.1 with PyTorch for "select 7000 series"
  cards; the page I opened does not name the RX 7900 XTX (PUBLISHED
  https://rocm.docs.amd.com/projects/radeon/en/latest/docs/compatibility/native_linux/native_linux_compatibility.html).
  Older matrices listed it (LEAD). Plain PyTorch models (diffusion, segmentation) are likely to run; anything with
  custom CUDA kernels (splat rasterisers, sparse 3D convolutions, nvdiffrast) will not without porting (DEDUCED).
  Nothing is installed; a one-hour smoke test would settle it and needs your install approval.
- **Training cost.** Fine-tuning (LoRA) a 4B image model on a few thousand facade or material images: hours to a few
  days on 24 GB (ESTIMATE). Training an image generator from scratch: not feasible on one consumer GPU (ESTIMATE:
  thousands of GPU-hours).
- **Your constraint.** These models run fully offline, but they are published by companies. Your wording allows
  "local"; I flag it as your decision because it is a matter of principle, not technology.
- **Never use a generator for layout.** Where things are and how big they are must come from data. Generators only
  fill appearance inside a measured outline.

### 5.6 Keeping invented detail distinct from observed fact
The evidence-class system already does this for geometry. Extend it, unchanged in spirit:
- Every texture, material assignment and asset instance carries one class: OBSERVED (pixels from a dated photo of that
  place), DERIVED (a model or rule read a class from observations, e.g. "brick"), PROCEDURAL (rule-generated),
  GENERATED (model output; record model id, weights hash, licence, prompt or conditioning, seed), UNKNOWN.
- Generated outputs are stored as content-addressed files and referenced by hash. They are inputs to the compile.
  The compile stays deterministic even though GPU inference is not bit-reproducible (DEDUCED).
- The viewer's existing "kind" debug view becomes an evidence view for appearance too. A user can always ask "is this
  window real?".
- Rule already in DETAIL-1 and worth keeping everywhere: OBSERVED requires a source whose resolution is finer than
  the feature.

---

## 6. Plan

Effort figures are ESTIMATE, in calendar days at the project's current agent pace, for one stream of work.

### Milestones
| # | Milestone | Content | Measurable acceptance | Effort |
|---|---|---|---|---|
| A | **Looking glass** | Render the existing Rotterdam release in an existing renderer or engine: sky, sun, shadows, ambient light, water; about 30 CC0 PBR materials bound by the existing material ids with world-space tiling | 10 fixed cameras (4 aerial, 6 at 1.2 to 1.7 m eye height). Zero flat-colour surfaces in any frame. Scripted, repeatable. No compiler geometry change | 1 to 2 |
| B | **Observed ground and roofs** | 7.5 cm ortho on terrain, roads and roofs with stored UVs; class-masked blending with library materials close up (photo for colour, library for fine detail); infrared to mask vegetation | Aerial frames beside the real orthophoto: user cannot pick the render in under 5 s at 300 m altitude (blind test, 10 pairs, at least 5 wrong). Attribution manifest lists Beeldmateriaal | 3 to 5 |
| C | **Vegetation** | Lidar-measured trees as instanced crown models sized to measured height and width; grass and shrub cover from BGT classes | Tree count, height and crown width within stated tolerance of lidar; no cylinder trees in any frame | 2 to 3 |
| D | **Facades, first pass** | Procedural facades from building use, age, height and wall length (PROCEDURAL), with ground-floor variation; decide the observed route with a short time-boxed comparison: Rotterdam 3D textures versus Amsterdam panoramas | Every wall in the eye-level frames has openings and a material. Evidence view shows PROCEDURAL. Comparison note: coverage, resolution, licence, privacy | 4 to 6 |
| E | **Drive it** | Thin BeamNG adapter for 1 km2: heightmap from the ground sampler, static meshes, materials, tree instances; reuse BeamNG.Earth loader knowledge | Level loads; a car drives every road in the slice and over the bridge without falling through or hitting invisible steps above 3 cm; frame rate recorded on this machine | 4 to 7 |
| F | **Area and LOD** | 5 to 15 km2; first tiling and LOD for the visual product; measure cost | bytes/km2, compile time, peak memory, load time reported; seams invisible in fly-through | 5 to 10 |
| G | **Observed facades** | The route chosen in D, on one neighbourhood | Fraction of street-facing walls with OBSERVED texture reported; window positions within 0.3 m on a hand-checked sample of 30 buildings | 7 to 14 |
| H | **Second region** | A different well-covered place (4.3) on the same code | Same acceptance as B to E with only a new adapter and configuration; lines of region-specific code counted | 7 to 14 |

Hard geometry (bridge junctions, hillside corridors, tunnels) continues only as bounded items triggered by a
visible defect in a demo frame or a failed drive in E.

### How visual quality is judged
1. **Fixed cameras**, including driver's-eye views. Same cameras every milestone.
2. **Blind pairs against reality** where a held-out real image exists from the same viewpoint (ortho from above;
   street panorama later). Score: how often you pick the render, and how fast.
3. **A rubric you score 1 to 5** per frame: ground, buildings, vegetation, small objects, lighting. Target for the
   first demo: no category below 3 at eye level, none below 4 from the air (ESTIMATE of what is reachable).
4. **Tell-tale checklist**, automatable: no untextured surface; no stretched texture beyond a set ratio; no floating
   or sunk objects; no visible tiling repetition within 20 m.
5. **Accuracy is scored separately** by the existing validators. A frame can be beautiful and wrong; both scores are shown.

### Stop or postpone
| Item | Action | Reason |
|---|---|---|
| RUST-6 and further native work | Postpone | 2.2.4 |
| TERR-3 beyond V1 | Stop generalising; keep opt-in | 2.2.3 |
| Bergen as a showcase | Postpone; keep as regression | 4.2 |
| BRG-4 junction complex | Postpone until a demo frame needs it | 1 of 13 after three days |
| Byte-identical cross-platform determinism | Postpone | No shippable product yet |
| DETAIL potholes and manholes | Postpone | Contract proven on synthetic data; enough |
| Attribution automation, ODbL method-offer work | Keep minimal | You handle licensing research |
| Planetary fixtures, storage and CDN economics | Postpone | Not on the path to a demo |
| Review rounds on synthetic-only counterexamples | Stop blocking on them | 2.2.5 |

### Reuse
- All of the current compiler: terrain, roads, roofs, instances, markings, provenance, registry.
- The OSM-free Rotterdam profile: with CC0 and CC BY inputs only, the first demo could be publishable with
  attribution alone (DEDUCED from docs/LICENSING_DECISION_SUMMARY.md section 4; needs the build verified).
- BeamNG.Earth: orthophoto cleaning, ground colouring, country rules for houses and furniture, and above all its
  working delivery path into BeamNG.

### Main risks
| Risk | Likelihood | Mitigation |
|---|---|---|
| Facades stay the weak point | High | Procedural first; observed route chosen by a time-boxed comparison; accept "plausible at driving speed" for demo one |
| AMD GPU blocks ML tools | Medium | Keep the demo path CPU-only; smoke-test PyTorch on ROCm before planning any model work |
| Street images bake people, plates and private windows into textures | Medium | Check each source's blurring; detect and inpaint; your decision whether to ship observed facades |
| Texture data explodes product size | Medium | Library materials by default; observed textures only where they add truth; measure bytes/km2 at B |
| Appearance work reopens product formats | Certain, and intended | Do it now while there is no content to migrate |
| Scoping the gate lets real physical defects through | Low to medium | Gate stays blocking for PHYSICAL surfaces; the drive test in E is the real acceptance |
| Enthusiasm for generators blurs fact and invention | Medium | Section 5.6 record is mandatory before any generated asset enters a build |

---

## 7. Decisions only you can make
1. **Lift "no rendering work"** to allow lighting and materials in an existing renderer or engine (not a custom one)?
2. **Scope the exact ownership gate** to PHYSICAL surfaces, with VISUAL-ONLY and MATERIAL-LEVEL content outside it, and
   demo-region findings as the only blockers?
3. **Pause Rust** at the current kernel until interfaces are stable and a larger compile is profiled?
4. **Bergen:** showcase or regression set? If showcase, are you willing to request the point cloud and ask Kartverket
   about its licence yourself?
5. **Demo region:** stay with the Rotterdam slice (no rework), or move the showcase to Amsterdam for open street
   panoramas? My recommendation: Rotterdam for A to E, decide at D.
6. **Target engine for the first drive:** BeamNG through the BeamNG.Earth mod path, or a standalone level?
7. **Local models from companies** (for example an Apache-licensed image model run offline): acceptable or not?
8. **Approvals needed for the plan:** downloading CC0 material sets and aerial photos for 1 km2 (sizes to be
   estimated first), installing a renderer or PyTorch for a smoke test.
9. **Observed facade textures:** may street-camera pixels be baked into distributed products, given privacy and
   share-alike questions?
10. **Review policy:** adopt the three-way finding classification (demo-region / plausible elsewhere / synthetic)?

---

## 8. Sources and limits

### Pages opened today (PUBLISHED)
- https://3d.kadaster.nl/productbeschrijving/
- https://data.overheid.nl/dataset/75649-3d-basisvoorziening--digitaal-oppervlakte-model-20-cm
- https://www.beeldmateriaal.nl/dataroom
- https://data.overheid.nl/dataset/jtwywakh0dstkg
- https://api.data.amsterdam.nl/panorama/
- https://www.mlit.go.jp/plateau/en/
- https://registry.opendata.aws/dataforgood-fb-forests/
- https://polyhaven.com/license
- https://docs.ambientcg.com/license/
- https://rocm.docs.amd.com/projects/radeon/en/latest/docs/compatibility/native_linux/native_linux_compatibility.html
- https://github.com/ArthurBrussee/brush
- https://github.com/microsoft/TRELLIS.2
- https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- https://arxiv.org/abs/2411.00771 (abstract page only)
- https://arxiv.org/abs/2504.05249 (abstract page only)
- https://www.techradar.com/gaming/consoles-pc/microsoft-flight-simulator-2024-ceo-on-how-the-team-achieves-about-4-000-times-more-detail-than-its-predecessor

All were read through a summarising fetch tool, so quoted wording is second-hand. Re-read the licence pages
directly before any publication.

### Pages that failed
- hri.fi Helsinki 3D dataset: HTTP 403.
- data.europa.eu "Rotterdam 3D" and 3drotterdam.nl: rendered no content.

### Leads from search summaries only (not evidence)
Rotterdam 3D licence and textures; Helsinki mesh; swisstopo product terms; PLATEAU LOD and licence detail; IGN LiDAR
HD; Mapillary and Panoramax terms; GlobalBuildingAtlas licence; Hunyuan3D licence; BeamNG terrain limits; older ROCm
matrices listing the RX 7900 XTX.

### Limits of this review
- I read design notes, reviews and renders, not every module. Claims about code are from documents and greps unless a
  file is named.
- United States sources, oblique imagery and public facade training sets were not researched: insufficient evidence.
- No tool was run on the GPU. All statements about what runs on this machine are DEDUCED from published requirements.
- The other reviewer may reach the same conclusions from the same repo documents. That agreement would not be
  independent evidence (AGENTS.md rule 4).
- Checkpoint notes: handoffs/DIR-1-fable-1.md.
