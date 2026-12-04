# BeamNG.Earth GitHub State Review — December 3, 2026

## Executive summary

**PUBLISHED:** BeamNG.Earth is already a remarkably broad, functioning planetary streaming system rather than a prototype. Its public repository documents a companion-server architecture that streams real elevation, imagery, roads, buildings, vegetation, weather, navigation and far-field terrain into BeamNG.drive, using a floating origin and real Earth curvature. It supports ground driving, a real horizon, far-field planetary visibility, weather, seasons, night lighting, traffic, navigation, cached offline revisits and multiple open-data sources. citeturn342635search0turn342635search1turn257771search3

**PUBLISHED:** The project’s hardest remaining problems are concentrated in physical world reconstruction and runtime coupling: bridges and stacked interchanges, tunnel portals and submerged tunnels, terrain grading around grade separations, missing structure semantics, water, deterministic multithreaded generation, cache invalidation, high-speed streaming and RAM/CPU spikes. Several of these are explicitly still open in GitHub issues as of late November 2026. citeturn230101search4turn230101search5turn729812search4

**DEDUCED:** The strongest lesson for the new offline compiler is not “copy BeamNG.Earth.” It is to preserve BeamNG.Earth’s successful ideas—planetary coordinates, local frames, hierarchical streaming, real-world semantics, living-world metadata, persistent caching—while moving difficult reconstruction out of the runtime path and making roads, terrain, bridges and tunnels share one authoritative physical model.

**Confidence:** High for public-repository architecture and released capabilities; medium for the exact latest `dev` state because no authenticated GitHub connector was available in this session and public indexing lagged the repository by several days.

## Repository and revision inventory

The project website points users to TecnaGamer’s GitHub releases, but the website itself explicitly says it is an independent fan-community site and not operated by TecnaGamer. The canonical public code repository is therefore the GitHub repository `TecnaGamer/BeamNG.Earth`; a separate `dbardi/beamng.earth` repository is a fork and is not treated here as authoritative. citeturn996597search0turn996597search1turn996597search2

| Repository / source | Role | State observed | Access | Confidence |
|---|---|---:|---|---|
| `TecnaGamer/BeamNG.Earth` | Main public project | Public; ~3,860 commits indexed; MIT | Public GitHub | High citeturn996597search1turn342635search5 |
| `TecnaGamer/BeamNG.Earth-data` | Prebuilt/public data artifacts and lane-tag products | Public GitHub data pipeline | Public GitHub | High citeturn286297search4 |
| GitHub Releases | Tested betas + automatically built dev prereleases | 1.10.1-beta family visible; dev builds explicitly less tested | Public | High citeturn729812search0 |
| `dev` branch / CI | Current development | Public CI showed `dev` commits through at least Nov. 30, including commit `8eceb78` | Public, but indexed snapshot lagged Dec. 3 | Medium citeturn729812search2 |
| GitHub issues / PRs | Current regressions and feature work | Public; active at end of Nov. 2026 | Public | High citeturn257771search2turn230101search6 |
| `worldgen-hard-list-1202.md` | Internal historical issue inventory supplied by user | Dated Dec. 2; explicitly says statuses may be stale | Uploaded internal source, not repository proof | Medium |

No authorized GitHub connector was available to me, so I used the public repository, indexed GitHub pages, public issue/PR/release pages and the user-supplied historical hard-list. I could not guarantee inspection of commits pushed after the latest publicly indexed `dev` state, private branches, deleted issue history, private project boards or non-public CI artifacts.

The repository is MIT-licensed. That license covers BeamNG.Earth’s code, not the third-party geographic data it consumes; data licensing is heterogeneous and must be evaluated source by source. citeturn286297search2turn286297search1

## Current capability matrix

The most important distinction is between **released**, **development**, **experimental/paused** and **planned or incomplete** behavior. GitHub’s own documentation often labels these states explicitly.

| Area | What BeamNG.Earth can currently do | Maturity | Evidence |
|---|---|---|---|
| Planetary geometry | Uses float64 ECEF in the companion and local ENU frames in BeamNG; curvature falls out of ECEF→ENU transformation | Released/core architecture | Architecture documentation citeturn342635search1 |
| Real horizon / far field | Horizon far-field LOD, moving local terrain blocks, real curvature, long-range view | Released | Roadmap and protocol docs citeturn342635search2turn342635search3 |
| Ground-to-space continuity | Architecture supports curved planetary geometry and very distant far tiles; public docs explicitly describe the planet-radius/horizon protocol | Released foundation; exact orbital visual quality not independently measured here | Server protocol / architecture citeturn342635search1turn342635search3 |
| Terrain | Near physical TerrainBlock, far LOD terrain, imagery draping, curvature and grading | Released | README/server docs citeturn257771search1turn342635search3 |
| Roads | Mesh roads, intersections, sidewalks, curbs, markings and grading | Released but still actively reworked | Roadmap, changelog, issues citeturn985793search2turn257771search5 |
| Lane semantics | OSM lane tags are rebuilt weekly and joined to Overture road segments for markings and traffic | Released data pipeline / evolving behavior | BeamNG.Earth-data README citeturn286297search4 |
| Bridges | Solid decks, lidar/national height sources in some regions, structural styles, collision | Released but one of the highest-impact weak areas | README, changelog, issue #182 citeturn257771search1turn257771search5turn230101search4 |
| Tunnels | Tunnel roads, bores/liners, grading, collision, some national height support | Released but incomplete / systemic edge cases | README, issue #660 citeturn257771search1turn230101search5 |
| Sub-sea tunnels | Protocol includes `waterguard`; historical hard-list says major examples remained open | Development / incomplete | Server README + internal historical source citeturn985793search4 fileciteturn0file9L1-L8 |
| Rail | Real 3D track, ballast, sleepers, rails, bridges and grading | Released | 1.6.3 changelog citeturn257771search5 |
| Buildings | Regional styles, roofs, windows, shopfronts, churches, towers, collision; country-specific 3D sources in places | Released / uneven regional fidelity | README and historical source citeturn257771search7 fileciteturn0file7L8-L18 |
| Vegetation | Trees and vegetation stream in geo-tiles; season-dependent tree coloration is implemented | Released, some known placement/billboard limitations | Server/architecture docs and historical source citeturn342635search3turn257771search4 fileciteturn0file4L23-L32 |
| Materials | Per-material surface physics, imagery color matching, road wetness work, PBR-oriented wet/puddle development | Released + active dev | Roadmap and releases citeturn985793search2turn985793search5 |
| Water | Sea, lakes and rivers exist; sea is off by default and water work is explicitly paused because of known issues | Experimental/paused | Architecture and roadmap citeturn985793search3turn985793search2 |
| Collision | Near terrain and lean collision meshes for buildings, decks, curbs and sidewalks | Released | README citeturn257771search1 |
| Navigation | Custom navgraph, GPS routes, search, world map, teleport and Autodrive | Released | Roadmap/readme citeturn342635search2turn230101search0 |
| AI traffic | Supported; default traffic is off; navgraph integration exists | Released but constrained by BeamNG’s terrain/navgraph model | Roadmap and navgraph research citeturn985793search2turn985793search6 |
| Real weather | Open-Meteo-driven clouds, fog, wind, rain, snow, temperature and sun attenuation | Released | README/architecture citeturn257771search3turn257771search4 |
| Seasons | Imagery grading plus deciduous-tree seasonal coloration | Released, incomplete physical season simulation | Architecture citeturn257771search4 |
| Snow accumulation | Snowfall exists; complete geographically observed ground snow cover was still an enhancement request in late Nov. | Incomplete | Issues + historical source citeturn985793search0 fileciteturn0file4L26-L30 |
| Night lighting | Window lighting and street lamps after dusk; road/highway lighting | Released | README citeturn257771search7 |
| Cache/offline revisits | Built regions cached locally; later visits substantially faster; offline play from cache | Released | Changelog/readme citeturn257771search5turn996597search2 |
| Companion server | Python orchestration with heavy Rust `earthfast` work; local socket to game | Released/core | README citeturn342635search0 |
| Distributed helper work | Optional second LAN computer can build distant landscape | Released/tinkerer feature | README citeturn996597search2 |
| Testing | Python unit suite, Lua tests, golden `.cdae` tests, geometry/determinism tests and multiple specialized CI workflows | Mature for an indie project | Developer/server docs and Actions citeturn230101search0turn230101search1turn230101search2 |

The breadth here is significant: BeamNG.Earth already contains solutions or partial solutions for many features a new platform would otherwise be tempted to rediscover.

## Known struggles ranked by impact

### Physical transport geometry remains the central problem

**PUBLISHED:** Bridges and stacked grade separations remain the highest-impact world-generation weakness. Issue #182 is still open and reports impassable bridge approaches and overly thick bridge structures in lower-quality elevation regions. A separate closed regression, issue #306, documented a specific failure where a bridge deck extended onto a road segment that was not treated as bridge geometry, causing the approach to disappear and the deck to sit roughly 15 ft too low. citeturn230101search4turn257771search0

**HISTORICAL INTERNAL SOURCE:** The Dec. 2 hard-list ranks stacked interchanges and bridge-to-ground meeting as the project’s hardest problem and records substantial residual survey failures after multiple mitigations: steep bridge grades, end steps and blocked roads. Because the file itself warns that its statuses can lag later commits, these numbers should be treated as historical evidence, not the Dec. 3 current state. fileciteturn0file8L8-L26

**DEDUCED root cause:** BeamNG.Earth’s runtime architecture historically reconstructs road deck profiles, terrain grading and map-cell pieces from incomplete and sometimes contradictory observations. The difficulty is not primarily rendering; it is deciding one consistent 3D physical solution when DEM, OSM/Overture topology and structure tags disagree.

### Tunnels remain systemically fragile

**PUBLISHED:** Issue #660 remains open and records tunnels where only the roadway renders while tunnel liners are absent, allowing the vehicle to fall into the void off the road; another user reports an invisible obstacle at a portal. citeturn230101search5

**PUBLISHED:** AI navigation is still known to stop at tunnel portals in current open bug listings. citeturn230101search6

**HISTORICAL INTERNAL SOURCE:** The internal hard-list attributes many tunnel defects to the same tunnel appearing as separately clipped parts in different cells while terrain, road tiles and grading operate in different processes/zooms. It also records underwater tunnels as deliberately incomplete because water treatment and tunnel dryness conflict. fileciteturn0file9L1-L8

**DEDUCED root cause:** The physical tunnel is not always represented as one authoritative volumetric object whose bore, portal, road and terrain cut are solved together. That is precisely a problem the offline compiler should avoid structurally.

### Terrain grading is entangled with infrastructure

**PUBLISHED:** The Netherlands epic documents a concrete example of DEM/data semantics causing bad physical results: lidar holes, low-lying water, road/tunnel geometry and sea-level assumptions interacted to produce flooding, coarse road profiles and river-tunnel failures. Most of that epic’s fixes were released, but immersed tunnels were explicitly left for separate tracking. citeturn985793search1

**HISTORICAL INTERNAL SOURCE:** The hard-list ranks grading around nearby roads and grade separations as another top-three difficulty and describes surface-model artifacts, 2 m terrain lattice limitations and independent road-piece smoothing as causes of spikes, humps, trenches and junction steps. fileciteturn0file8L27-L38

### Water works, but is not production-clean

**PUBLISHED:** The roadmap explicitly labels water “Paused,” despite sea, lakes and rivers being implemented. The architecture documents substantial BeamNG-specific workarounds: tiled WaterBlocks, a separate invisible physics water block around the player, special handling when water appears around a stationary car and different strategies for rivers. citeturn985793search2turn985793search3

**DEDUCED:** Much of the remaining difficulty is engine coupling rather than geographic reconstruction itself. The new compiler should represent water geometry, level, channel and bathymetry cleanly and let the consumer implement engine-specific water physics.

### Runtime generation remains expensive and timing-sensitive

**PUBLISHED:** The public changelog reports meaningful revisit improvements from disk caching, but the architecture still relies on runtime geographic fetching, planning and generation. citeturn257771search5

**PUBLISHED:** Open issue #1482 reports a severe Miami case where worker processes exceeded the configured RAM cap and aggregate memory rose to 30–35 GB, with one road worker near 10 GB. This is a user-reported reproduction, not an independently benchmarked project-wide number. citeturn729812search4

**HISTORICAL INTERNAL SOURCE:** The Dec. 2 hard-list records fresh-city load times measured in tens of seconds to minutes, road-tile starvation and a major ongoing effort toward a more centralized Rust architecture. fileciteturn0file5L22-L33

**DEDUCED:** This is the clearest architectural motivation for your offline compiler. BeamNG.Earth has already demonstrated that runtime world reconstruction can work, but it pays complexity in scheduling, memory, network timing and partial-result consistency that an offline compiler can avoid.

### Determinism and cache invalidation are hard

**HISTORICAL INTERNAL SOURCE:** Cross-CPU floating-point differences, thread-filled dictionary ordering, inconsistent rounding and cache-key omissions had produced non-bit-identical plans; the document also warns about mixing old and new per-anchor results at seams. fileciteturn0file2L1-L24

**PUBLISHED:** The public test documentation shows explicit determinism and lattice-identity tests, demonstrating that the project treats these as real engineering requirements rather than theoretical concerns. citeturn230101search1

**Lesson:** Your new compiler’s exact manifests, immutable inputs, content hashes and validation of the shipped artifact are directly aligned with a real BeamNG.Earth pain point.

### BeamNG engine limits leak into world design

**PUBLISHED:** BeamNG.Earth’s own navgraph research documents that the AI graph is rebuilt wholesale rather than incrementally, must be bounded to the current physical terrain block and must work around stale internal game state after resets. citeturn985793search6

**HISTORICAL INTERNAL SOURCE:** Other engine limitations include bounded terrain collision, one-sided terrain, WaterBlock behavior, terrain-hole conventions, limited light pools and Lua API peculiarities. fileciteturn0file1L1-L13

**DEDUCED:** These are strong reasons to keep your new authoritative world representation engine-independent. Exporters should absorb BeamNG-specific limitations rather than allowing them to dictate world topology.

## Architectural lessons and reusable approaches

Several BeamNG.Earth designs are worth preserving almost verbatim at the conceptual level.

**Planetary reference plus local frame is proven in this project.** The companion keeps float64 WGS84/ECEF and emits local ENU geometry around a moving anchor, giving curvature and polar geometry without storing an enormous flat world. Your compiler’s current ECEF foundation is therefore directionally consistent with BeamNG.Earth’s strongest architectural decision. citeturn342635search1

**Separate near physics from far visuals.** BeamNG.Earth uses a near TerrainBlock for vehicle interaction and a hierarchical far field for distant visibility. Its protocol carries geometric error and LOD metadata, skirts and horizon information. The specific BeamNG objects need not be copied, but the separation of authoritative near collision from much cheaper distant geometry is directly reusable. citeturn342635search3

**Origin-independent geo-tiles are valuable.** Vegetation, roads and far buildings increasingly use globally keyed geotiles that survive rebases, while only anchor-dependent skins or exact variants are regenerated. This is an excellent precedent for your offline world compiler’s distinction between global feature identity and delivery tiles. citeturn342635search3

**Precompute expensive observations, not just final meshes.** BeamNG.Earth’s lidar-height pipeline publishes compact measured bridge/approach answers keyed by the source inputs and DEM samples used to validate them; Manhattan’s published example reduced a very large point-cloud fetch to a much smaller answer set for clients. citeturn342635search4 This is particularly relevant to your architecture: expensive evidence extraction can be cached as provenance-bearing observations before physical reconstruction.

**Weekly/monthly data products are a good model for reproducibility.** The data repository builds lane tags and Overture-derived archives at pinned revisions and provides manifests/checksums. citeturn286297search4 Your compiler should adopt this “version input products first, then compile worlds” pattern rather than talking directly to mutable live services inside reconstruction jobs.

**The testing culture is worth copying.** BeamNG.Earth has unit tests, Lua tests, golden mesh tests, deterministic geometry tests and specialized CI such as bridge-clearance and urban-geometry workflows. citeturn230101search0turn230101search1turn230101search2 The strongest lesson from your own new compiler’s first-day review is compatible with this: test invariants against the final artifact, not an easy stand-in.

### Reusable code and licensing caveats

BeamNG.Earth’s own source code is MIT, making reuse legally straightforward in isolation. citeturn286297search2 But embedded assumptions and data-derived products need separate review.

The strongest candidates to reuse or adapt are the geodesy/local-frame logic, far-field LOD selection concepts, spatial cache keys, geotile placement, lane-tag ingestion, source/provenance metadata patterns, bridge lidar measurement logic, streaming prioritization ideas and test fixtures. Any actual code reuse should preserve MIT copyright notice.

Data reuse is much more complicated. BeamNG.Earth uses ODbL-derived OSM/Overture transportation data, CC BY sources, public-domain data and other source-specific licenses. Its currently documented Sentinel-2 cloudless 2023 fallback is CC BY-NC-SA 4.0 and therefore unsuitable as a default input for a commercial or donation-supported redistributed product without careful legal analysis; the repository itself explicitly labels it non-commercial. citeturn729812search3turn286297search1

The repository also explicitly distinguishes data that is **in use**, **branch**, **planned** and **reference** in `CREDITS.md`; this is a good pattern for your own license register. citeturn286297search1

## Capabilities the new compiler should preserve

The new system should not regress on features BeamNG.Earth already demonstrates successfully.

First, preserve the **continuous planet**: true geodetic positioning, local high-precision frames, real curvature, horizon-scale far terrain and support for movement from ground level toward orbital viewpoints. citeturn342635search1turn342635search3

Second, preserve the **living-world semantics** rather than compiling a frozen decorative mesh. BeamNG.Earth already drives real weather from Open-Meteo, supports seasonal imagery/tree treatment, night window and lamp illumination, traffic and navigation. citeturn257771search3turn257771search4turn257771search7turn985793search2 The offline compiler should store the semantic and physical properties required to reproduce these behaviors without hard-wiring their runtime implementation.

Third, preserve **rapid revisits and offline operation**. BeamNG.Earth’s disk cache materially reduces repeat load time and supports offline play from cached map data. citeturn257771search5turn996597search2 Your offline compiler can improve on this further by shipping already-compiled products.

Fourth, preserve **global fallbacks plus regional upgrades**. BeamNG.Earth mixes worldwide sources with better national/regional imagery, lidar and infrastructure databases where available. citeturn286297search0turn342635search4 The new compiler should formalize that into source adapters and confidence/provenance rules, rather than reducing everything to the weakest global dataset.

Fifth, preserve **high-speed predictive loading**. BeamNG.Earth already looks ahead for physics and road content and has explicit work around high-speed collision readiness; the new architecture should move heavy generation offline but retain predictive streaming for compiled products. Historical measurements in the internal hard-list indicate that this mattered at highway speeds and beyond. fileciteturn0file3L1-L11

The key architectural change should be that these capabilities consume a **pre-reconciled physical world**, rather than asking the runtime to reconcile terrain, roads, bridge decks, tunnels and source data under time pressure.

## Explicit unverified items

I could not verify the exact repository tip as of the final hours of December 3, 2026. Public GitHub indexing exposed `dev` activity through November 30 and release pages through late November, but there was no authenticated GitHub connector available to query the repository API directly. Any commits after the indexed snapshot may supersede specific issue statuses. citeturn729812search2

I could not inspect private branches, unpublished agent work, local-only developer notes, deleted issues or Discord-only bug reports. The uploaded `worldgen-hard-list-1202.md` references internal memory files and surveys that are not all public; I used it only as explicitly labeled historical internal evidence. Its own header warns that later commits may have changed statuses. fileciteturn0file0L1-L10

I did not run BeamNG.Earth, execute its test suite or reproduce its performance claims. Therefore no claim in this report is labeled MEASURED. Numbers from changelogs, issue reports or internal notes remain PUBLISHED or historical-source measurements rather than independent measurements.

I could not establish that “entire planet visible from space” has a formal automated acceptance test. The architecture and protocol clearly support planetary curvature and horizon-scale rendering, but the exact orbital rendering quality, maximum stable camera altitude and whole-Earth texture/LOD behavior were not independently validated here. citeturn342635search1turn342635search3

I also could not confirm that every open issue listed in late-November search results still remained open at the exact end of December 3. The bridge, tunnel, memory and Autodrive examples cited above were current in the publicly indexed issue pages I could access. citeturn230101search4turn230101search5turn729812search4turn230101search6

The most actionable conclusion is that BeamNG.Earth already proves the viability of a curved, living, globally streamed Earth inside BeamNG.drive. Its recurring failures are not evidence that the overall concept is wrong; they are evidence that **runtime reconstruction from inconsistent sources, split among terrain, road and structure subsystems, is the wrong place to solve the hardest physical geometry problems**. The separate offline compiler should preserve BeamNG.Earth’s successful planetary and living-world capabilities while making physical reconstruction authoritative, deterministic and engine-independent before the game ever sees the data.