# Owner decisions 2026-12-14 (Baltimore live demo)
- Editor is a core 4th component: visual tuning/editing of the generator, not only code.
- Long goal: pregenerate Maryland as ultralight instruction files with two readers (web browser, BeamNG).
- First step: ALL of Baltimore City, browser reader first, as a live public demo for early tester feedback; BeamNG reader and Maryland later.
- Hosting: Cloudflare R2 (storage) + Pages (site), set up by the owner; domain open3d.earth is owned by the owner. Agents never touch accounts or spend.
- Licence gate: publish everything built, with attribution shown in the reader (licence type is not a criterion).
- Tiles contain the full look baked in. Demo is built from OPEN sources only (no PRIVATE-class facts; denylist zone = public massing only).
- Downloads in stages, each stage with sizes shown and approved first. Disk: coordinator prepares a reviewed delete list; nothing deleted before the owner approves it.
- Terrain sculpting switched ON (no longer experimental); rules stay experimental.
- Terrain brush defaults confirmed: refuse to mix sculpt with other edits, strength in real metres (0.5 m default), ring + dashed core + faint bands.
- Each public publish step still needs the owner's explicit go at that time.

## Later 2026-12-14 (after WEB-1 M1)
- Privacy-zone flat-massing patch (326 of 1,179 buildings): owner chose BLEND THE EDGE (fade detail gradually around the zone, no hard patch), still hiding the zone.
- Interim usgs_3dep credit mapping in compiler/web/build.py stays; the terms-registry review must be done before any public upload.
- M1 measured in a real browser (first view 15.6 MB, first frame 0.3 s, 155-233 fps); commit cee6fb7.

## Later 2026-12-14 (after WEB-2)
- Facades are to be seeded by a stable external key (opt-in builder flag), so a feature gets the same facade for any chunk grid and for community edits.
- Privacy-zone core: owner chose to ADD PLAUSIBLE DETAIL inside (generic facades from public data so the zone looks like its surroundings), not to leave it as visibly simplified massing.
- Disk: batches A, B, C of research/places/disk1/DELETE_LIST.md approved and executed (238 -> 315 GB free); D (Fells chain steps) not approved.
- Instruction files: owner wants the ultralight, byte-optimised instruction format designed alongside the demo (INSTR-1).

## Later 2026-12-14 (after INSTR-1), owner answers
- Demo format: REPLACE facades now with the instruction files (reader expands facade records), accepting schedule risk.
- Compression: the SMALLEST achievable. Owner: "You can download anything you need. If needed we can create a custom format." (Tool/codec/library downloads are authorised by this; still state source, size and licence before each, keep inside the disk budget; large DATA downloads for the city still go in stages with sizes shown first.)
- Stable ids: ship them in public instruction files (ancillary chunk).
- Public instruction files must pass the zone/denylist scan inside the writer before they can be published (INSTR-1 file fells_v0.o3i is a local artefact only and must not be published).

## Later 2026-12-14 (after INSTR-2), owner answers
- Delivery: one object per chunk with native brotli (verify R2/Pages keep the encoding at hosting setup).
- Quantise expanded facades before the demo (GPU memory ~95 MB -> ~40 MB estimate for Fells).
- Next size win: make roads, roofs and ground parametric (58% of L2 bytes), not more codec tuning.
- INSTR-2 facts: JS facade expander identical to the generator on 1,177 Fells buildings; brotli-11 is the smallest practical codec (3.127 MB vs zstd-19 3.434 MB on the 7.46 MB corpus); writer refuses zone buildings (footprint + 3 m) and re-checks after write; Fells site ~33 MB -> ~14 MB estimate. Downloaded: fzstd 0.1.1 (MIT), brotli 2.2.0 npm (licence file missing, check before shipping).

## Later 2026-12-14: privacy scope clarified (supersedes the zone decisions above)
- The owner only wants their street ADDRESS kept out of public text (repo, commits, posts, web requests, credits). The house is a normal building: NO privacy zone, masking, blending, generic-core or special geometry treatment for it. Trying to hide it specifically draws attention.
- Therefore the zone machinery built in WEB-1/2/3 and INSTR-2 (zone edge blend, generic core, zone-gated writer refusing buildings near the zone) is to be switched OFF by default for the demo and removed from the plan; keep check_public_text.py (address in text) as the only privacy gate for the house.
- Unchanged and separate: the open-only rule (no PRIVATE-class facts such as county parcel points and street-photo facts, which are licence/terms questions, not about the house) and the general owner-maintained denylist mechanism may stay as optional tooling.

## Later 2026-12-14: photo-derived facts in the demo (supersedes "open sources only" for these inputs)
- Owner: INCLUDE the waterfront facts, pavilion facts and plaza paving facts (street-photo-derived, classed PRIVATE by the earlier open-only gate) in the demo. Reason: the Pendry (Recreation Pier building) lost its pillars and arch on the front facade in the open-only demo build; licence type is not a criterion, only whether we are allowed to use the data, and the project is non-commercial.
- The WEB open-only gate and the attribution distributable gate (ATTR-4) must therefore accept these inputs with their credits; they stay out only if a source's terms actually forbid use (check recorded terms). Roof colour facts (MD iMAP 3-inch) stay excluded until the owner says otherwise.
- Acceptance: a before/after render shows the Pendry front facade pillars and arch restored in the browser reader.

## Later 2026-12-14 (after WEB-4), owner answers
- Include the street-photo facade facts (Mapillary-derived, e.g. storey counts that give the Pendry its arch and 6 columns) in the demo with credits; Mapillary Terms s.11 asks for its logo: add it.
- Use the pavilion facts and plaza paving inputs (owner-supplied reference observations of third-party imagery; provider/terms not recorded): credit as owner-supplied reference observations.
- WEB-4 facts: privacy zone off by default (commit afc8c7b); waterfront facts accepted via compiler/terms/level_sections.json (sha-pinned); Pendry still lacked arch/columns after WEB-4 because floors=2 comes from the Mapillary facade facts that --facade-observations-open-only drops.

## 2026-12-15 owner answers after CITY-1
- Crop terms: a cropped window of a listed USGS 3DEP product carries the parent product's reviewed terms (no per-crop registry entry).
- Stage 1 data download APPROVED: Open Baltimore layers (building footprints, edge of pavement, street centerline, water; est. 0.5-2 GB) and the city OpenStreetMap extract (est. 0.1-0.3 GB). Later stages (lidar 11-15 GB, 1 m DEM 1.4 GB, real property 0.3-1 GB) need separate approval, sizes shown first.

## 2026-12-15 owner: hosting waits for 100% instruction files
- Do NOT start hosting/domain setup (Cloudflare R2/Pages, open3d.earth) until (a) the instruction files and the web reader are finished and (b) the instruction files REPLACE 100% of the baked geometry (terrain, roads, roofs, ground, facades; no baked meshes left in the tiles).
- Tell the owner when (b) is reached; only then prepare the hosting steps (PLAN section 6). Until then keep building/testing locally.

## 2026-12-15 owner: reader speed goal (verbatim intent)
"The reader needs to be able to build the world as fast as possible. Instantly if possible. The goal is it's so fast and it can use LODs in a way you don't even notice it's loading. When we bring it to BeamNG I want it to feel like you're driving around a prebaked map. Use Rust or faster programming languages or libraries where possible. Still I want to use the instructions for everything, so we only need to read off of 1 source. And remember the generator makes the instructions."
- One source: the instruction files are the only runtime input of every reader (browser, BeamNG); generator emits them; no second baked format.
- Target: world appears with no perceptible loading (LOD streaming ahead of the camera, no pop-in, no hitches); BeamNG feel = prebaked map.
- Faster languages/libraries allowed where they win: Rust (native reader core, WASM for the browser, native/FFI/plugin for BeamNG), SIMD, GPU compute expansion.

## 2026-12-15 owner answers after READER-1
- APPROVED: download the Rust wasm32-unknown-unknown target (rustup component, est. 20-40 MB) for the browser reader core. Nothing else.
- BeamNG host: Rust helper + disposable cache (a native helper expands instruction files into a cache keyed by file digest; a small Lua streamer places it). Not a DLL in the mod zip.
- A reader MAY keep a local disposable cache of expanded tiles (keyed by content digest, always rebuildable from the instruction files; the instruction files stay the only source).
- Models: fable or Codex may plan/program.

## 2026-12-15 owner answers after INSTR-4
- Hosting gate: compact stored geometry inside instruction objects COUNTS for the demo; hosting can start once the web reader is finished and the stored-geometry path is verified. Parametric rule ports (roads, kerbs, roofs, markings, L1) continue afterwards to shrink the files. (The reader-speed goal still applies to "reader finished".)
- UV in stored geometry: lossless.

## 2026-12-15 owner answers after READER-2 (research/places/reader2/REVIEW.md, verdict CHANGES-REQUIRED, direction accepted)
- BeamNG design: START with a static Baltimore level (all collision built before load, render-only streamed tiles). ALSO RESEARCH building our own custom collision system from the ground up, aiming to be better than the current BeamNG.Earth implementation (owner goal).
- The BeamNG.Earth session may be asked to run the six game experiments B-1..B-6 (REVIEW section 8.3) when it is free, without disturbing its timing tests.
- GPU-compressed textures (KTX2/Basis): trial on Fells; adopt only if visually identical enough.

## 2026-12-15 owner answers after INSTR-5
- L1 tier stays EXACT stored geometry (no approximate prism+grid version); an exact parametric port of the building emitter is a later task.
- The reader MAY reorder triangles inside a mesh for stronger compression, only if a pixel comparison shows no visible difference.
