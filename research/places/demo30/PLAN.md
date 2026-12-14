# DEMO-30: plan for the first public live demo, all of Baltimore City in a browser (2026-12-14)

Role: planner/estimator, read-only on code. Nothing was run except size and compression measurements on existing
outputs (`du`, `gzip -c | wc -c`, under `nice -n 19`). No download, no account, no outward contact. Labels per
AGENTS.md. Cloudflare facts are from memory, not read this session: marked **HYPOTHESIS (recalled, verify)**.
Owner decisions of 2026-12-14 are taken as given: browser reader first, Cloudflare R2 + Pages set up by the owner,
publish everything built with attribution in the reader, domain open3d.earth.
Note: this task id was used before (handoffs/DEMO-30-FIX-*, an unrelated lane-distance fix). This plan lives in
research/places/demo30/.

## 1. What exists today, per stage, and the gap to an all-city browser demo

| Stage | Exists (DEDUCED from code unless marked) | Missing for all of Baltimore City |
|---|---|---|
| Acquire | Fells data held under `<data>/raw/*fellspoint*` (fetched by scratch scripts outside the repo, SCALING.md) | A repeatable acquisition script for a city bbox (lidar tiles, DEM tiles, OSM, city and MD iMAP layers, NAIP) with manifests and checksums |
| Measure / derive | `real/places/derive.py`, `lidar_shapes.py`, roof, pavilion, tree, kerb measures, all per region | Run per chunk, unattended; one city-wide sea level (harbour) measured once |
| Compile (generator) | `compile-region` writes a verified release (`features.arrow`, `visual.glb`, `collision.o3col`, provenance, ledger) for ONE region JSON | **Chunking**: generate ~240 region JSONs from a city grid, one ownership rule at chunk edges (a feature belongs to the chunk holding its representative point; terrain and tiles on one global 128 m grid so edges coincide). Nothing in the code splits or stitches regions today |
| Look (facades, roofs, roads, materials) | Only inside the BeamNG adapter (`adapters/beamng/facade.py`, `road.py`, `matlib.py`, ...), emitted as DAE + PNG | A glTF emitter beside the DAE one (or a DAE->GLB converter of our own DAE subset), browser LOD levels, compressed shared materials |
| Instruction files | Release formats (`product_formats.py`), zstd delivery (`delivery.py`), closed scanned export package (`ops/export_package.py`: manifest + features.arrow + visual.glb, denylist-scanned) | The ultralight instruction format and an instruction reader do not exist (ROADMAP phase 3). Not achievable in 2 weeks |
| Reader | Static single-region viewer (`real/viewer.py`, three.js r147 vendored under `<data>/cache/three-0.147.0`, base64 GLB, attribution line); editor preview (`ops/ui/static/editor3d.js` + `core/*.js`) loads one release GLB | Tile index, quadtree LOD selection, streaming queue, memory budget/eviction, credits page, feedback link, mobile controls |
| Attribution | `attribution.py` (ATTR-1/2/4): fail-closed manifest from the terms registry; PRIVATE facts listed as distribution blockers; distribution status hard-coded BLOCKED | A publish-mode NOTICE for the demo (needs the owner's publish go, given today) rendered into /credits |
| Privacy | `<data>/private/denylist.json` (one polygon) honoured by ops/merge and the export-package scanner; `--facade-observations-open-only` drops non-OPEN facts; `tools/check_public_text.py` | Apply the denylist to every published tile: inside the zone only public-data generic massing, no observed facts, no bookmark, scan every tile and the site text before upload |

### 1.1 Measured per-km2 figures (Fells Point, 0.375 km2, 1,177 buildings, about 3,150 per km2: a dense place)
| Quantity | Value | Label / source |
|---|---|---|
| Whole chain (compile, remap, pav, roof, build, checks), one core | 412 s, **18.3 core-min per km2**, peak RSS 3.8 GB | LOCAL-MEASURED, research/places/speed1/REPORT.md |
| Latest build (cv9): compile / build | 77 s / 255 s | LOCAL-MEASURED, `out/cv9` logs, `build.build_timing.json` |
| Release (generator output) | 45.1 MB, **120 MB per km2** (visual.glb 13.0 MB, gzip 4.9 MB = 13 MB/km2) | LOCAL-MEASURED |
| BeamNG package | 315 MB (DAE 177 MB, PNG 139 MB), zip 182 MB = **485 MB per km2 zipped** | LOCAL-MEASURED |
| DAE tile geometry gzip | 45.3 MB for 25 tiles of 128 m = **121 MB per km2** | LOCAL-MEASURED |
| Texture library | 145 MB, 216 PNGs, shared by material, NOT per tile | LOCAL-MEASURED size; sharing DEDUCED from paths |
| Visual triangles | 2.21 M (5.9 M per km2); collision 0.47 M (not needed in a browser) | LOCAL-MEASURED (build log) |
| Old static viewer (plain release, no facades) | 9.2 MB for the area | LOCAL-MEASURED |
| Upstream lidar measures (building shapes, tree evidence, roof colour), acquisition | not timed | UNMEASURED |

## 2. Estimates for Baltimore City

Assumptions (HYPOTHESIS until measured at M2/M3): land area about 210 km2 (about 238 km2 with water, from the brief);
city-average detail is 0.3-0.6 of Fells (rowhouse blocks resemble Fells, parks, rail, industry and water do not).
That is 63-126 "Fells-equivalent km2". The city building count is not recorded in the repo; measure it from the
footprint layer once downloaded.

| Item | Estimate | Basis |
|---|---|---|
| Compute, whole chain | 20-40 core-h from 18.3 core-min x 63-126; x1.3-1.6 for unmeasured lidar measures; +10-20 % for browser tiles: **about 30-75 core-hours** | ESTIMATE |
| Wall time on this machine | 16 cores, 62 GB RAM; 3.8 GB per build worker leaves about 8-10 workers: **4-9 h** per full city run; plan for one overnight run plus reruns of failed chunks | ESTIMATE |
| Intermediates if all kept | 1.8 GB per Fells-km2 (build 1.37 + release/cache 0.41) x 63-126 = **113-227 GB**: does not fit safely | ESTIMATE from LOCAL-MEASURED |
| Intermediates, streamed per chunk | build chunk -> convert to browser tiles -> delete build dir, no BeamNG zip: peak about 2 GB x 10 workers = **20 GB**; keep releases 8-15 GB | ESTIMATE |
| Browser tiles, full detail (L2) | quantised GLB + deflate at 1/2-1/3 of gzipped DAE: 40-67 MB per Fells-km2 = **2.5-8.4 GB** | ESTIMATE |
| Coarse levels (L1, L0) | +15-25 % | ESTIMATE |
| Materials | 145 MB PNG -> 20-60 MB as WebP/KTX2 at 1024 px, downloaded on demand | ESTIMATE |
| **Total on R2** | **3-10 GB; target under 8 GB** (R2 free storage is 10 GB per month: HYPOTHESIS, recalled) | ESTIMATE |
| Object count | per-tile objects: 238 km2 / (0.128 km)^2 = about 14,500 L2 tiles plus coarse levels; packed per 1 km block: about 240-280 pack files | DEDUCED |

### 2.1 Tile scheme and LOD / streaming
- One city frame (UTM 18N, EPSG:6347 as the Fells regions use); every tile carries its own origin, float32 offsets
  inside, so 20 km of city has no precision jitter.
- Quadtree on a global grid aligned to the existing 128 m build tiles:
  - **L0** 2,048 m: terrain at 16 m, buildings as flat-coloured prisms (about 20 triangles each), water, major roads.
    Whole city about 60-100 files, 30-80 MB in total. ESTIMATE.
  - **L1** 512 m: terrain at 4 m, roof shapes, road ribbons, no facade detail.
  - **L2** 128 m: the full generator look (facades, kerbs, markings, furniture, trees), shared materials.
- File: glTF 2.0 binary, `KHR_mesh_quantization` (GLTFLoader r147 reads it with no extra decoder), no normals where
  they can be recomputed, no collision, no source ids or attributes beyond material and a feature id (keeps the
  tiles small and away from private and ODbL extraction concerns). Meshopt or Draco would save more but need a
  decoder download (needs approval; later).
- Packing: one **pack per 1 km block** holding all its tiles, each deflate-compressed, with a header index
  (offset, length). The reader fetches the header with one range request, then each tile by byte range, and
  inflates with the browser's built-in `DecompressionStream`. Why packs: about 250 objects instead of 15,000+
  is an upload the owner can do from the dashboard or one rclone command; each pack stays far below Cloudflare's
  cacheable-file limit (512 MB on the free plan: HYPOTHESIS, recalled). Per-tile files remain a fallback.
- Paths are versioned and immutable: `tiles.open3d.earth/baltimore/<build-id>/index.json`,
  `.../packs/<bx>_<by>.o3p`, `tiles.open3d.earth/materials/<sha256>.webp`. A tiny
  `tiles.open3d.earth/baltimore/latest.json` names the current build (short cache).
- Reader selection: screen-space error per node, at most 6 requests in flight, nearest-first queue, LRU eviction
  with a GPU budget (about 400 MB desktop, 150 MB phone), geometry and texture `dispose()` on eviction, skirts on
  terrain edges against LOD cracks.
- **First view** (camera over the harbour, about 1.5 km across): site shell 0.2 MB gzip (three.min.js plus reader),
  index 0.1-0.3 MB, L0 in view 2-6 MB, about 12-20 L2 tiles near the camera at 0.4-1 MB each, materials in view
  2-8 MB: **about 10-25 MB**, then streaming as the visitor moves. ESTIMATE; measured at M1.

### 2.2 Disk budget (LOCAL-MEASURED 2026-12-14: /home 3.8 TB, 94 % used, 238 GB free; btrfs)
| Data root part | Size | Action (owner approval needed for any deletion) |
|---|---|---|
| `out/` (215 experiment output dirs plus logs) | 179 GB | Review list, keep outputs that tests, reviews or baselines name; delete or move the rest: **frees about 120-160 GB** (ESTIMATE) |
| `build/` (of which `build/tmp` 10 GB) | 24 GB | clear `build/tmp` and old `demo22_bytes`-type dirs: about 10-15 GB |
| `envs/` 17 GB, `cache/` 5 GB, `raw/` 3 GB, models, tools | about 28 GB | keep |
- Need for the city run: downloads 15-22 GB (lidar deletable after derive), working set about 20 GB, kept releases
  8-15 GB, browser tiles 3-10 GB: **peak about 50-70 GB**. It fits in 238 GB without cleanup, but leaves /home at
  about 96 %. Recommendation: clean `out/` before M3.
- btrfs caveat (HYPOTHESIS): if snapshots of /home exist, deleting files frees nothing until the snapshots go. Owner
  to check with the snapshot tool in use.

### 2.3 Source data for the whole city (DO NOT download; each needs the owner's approval)
| # | Source | City size | Terms as recorded (LICENCES_BALTIMORE.md, terms registry) | Needed |
|---|---|---|---|---|
| 1 | USGS 3DEP lidar `MD_4County_D24`, about 1 km tiles | 250-280 tiles x about 43-55 MB = **11-15 GB** (ESTIMATE); coverage of the whole city by this project is UNVERIFIED (check the TNM index first; fallback `Sandy_Supplemental_MD_PA_QL2` 2014) | US public domain, credit requested, describe modifications, no endorsement (`us.usgs.3dep`, IN_USE) | yes; delete after derive, keep checksums |
| 2 | USGS 1 m DEM, 10 km tiles | about 6 tiles x 240 MB = **1.4 GB** (one held); tile list DEDUCED from an approximate city bbox | same | yes |
| 3 | OpenStreetMap, city bbox extract | 0.1-0.3 GB | ODbL 1.0 (`org.osm`) | yes |
| 4 | Open Baltimore layers: building footprints, edge of pavement, street centerline, water (contours, vegetated area optional) | 0.5-2 GB GeoJSON | open by City Code 9-8(b), credit "City of Baltimore" (DEDUCED settled) | yes |
| 5 | Baltimore City Real Property | 0.3-1 GB | CC BY 3.0 (`us.md.baltimore-city.real-property`) | yes (construction year) |
| 6 | MD iMAP CAMA and parcel points (SDAT) | 0.5-1 GB | MD iMAP: "freely distributed", derived data must acknowledge the State (`us.md.imap-cama`); parcel-point facts are classed **PRIVATE** in today's build | decision Q2 |
| 7 | NAIP imagery (roof colour) | 1-3 GB | US public domain; the registry holds only a North Dakota NAIP record, a Maryland record must be added | optional |
| - | NOT to fetch: MD iMAP 2023 3/6-inch imagery (EXCLUDED, vendor says no redistribution); city trees, hydrants, signals, meters, sidewalk, streetlights (terms "ask", Q1-Q4); new Mapillary photos (facts read by eye do not scale; token) | | | no |
**Total about 15-22 GB**, most of it lidar. Download bandwidth not measured.

## 3. The reader gap (minimum viable browser reader)
- **Camera**: map-style orbit/pan/zoom with tilt limits (OrbitControls, vendored), double-click to fly, a
  street-level walk toggle (later), touch gestures, start views as bookmarks (Inner Harbor, Fells Point waterfront,
  Canton, Federal Hill, Mount Vernon), view state in the URL fragment so a tester can share where they were.
- **Streaming**: index fetch, quadtree selection, range fetch from packs, inflate, GLTFLoader.parse, LRU, a small
  "loading" indicator; no server code (static files only).
- **Look**: renderer setup, sun and environment, ACES tone mapping and the material palette as in the editor.
- **Attribution overlay**: always-visible short line bottom-right ("(c) OpenStreetMap contributors, ODbL; USGS 3DEP;
  City of Baltimore; State of Maryland; ...") with a "Credits" link to the stable page `/credits`.
- **Privacy**: no geocoder or address search, no analytics or cookies by default, no bookmark or label in the
  denylist zone, the zone built from public data only (generic massing, no observed facts), every tile and page
  scanned before upload. A disclaimer: "generated from open data, approximate, not for navigation".
- **Reuse of the editor's three.js code**: same three.js r147 and GLTFLoader, so look code (`applyLook`, `makeEnv`,
  `paletteColour`, renderer settings), GLB parsing and ground raycast can be shared. The editing part (op log,
  session, refusals, handles, terrain brush) is not needed. Proposal: move the shared view code into
  `static/core/view.js` used by both, so the editor (4th component) and the reader show the same thing. Caveat: the
  editor shows the plain release GLB, while the demo tiles carry the adapter look; making the editor show the same
  look is a later step.
- Size of the work: reader about 600-1,000 lines JS; tile writer and packer about 500-800 lines Python; chunker and
  edge ownership about 400-700 lines plus tests (ESTIMATE).

## 4. Feedback without any account of mine (options; no implementation now)
1. **A form the owner creates** (any form service the owner already uses), linked from `/feedback` and a reader
   button that copies the current view link into the clipboard to paste into the form. Testers need no account.
   Default.
2. A feedback address at the domain via Cloudflare Email Routing to the owner's inbox (free: HYPOTHESIS, recalled),
   reader button opens a `mailto:` with the view link in the body. Exposes the address publicly (spam).
3. GitHub issues on the public repo with a template; testers need a GitHub account; public by nature.
4. Later: a Pages Function writing to a Cloudflare store; needs code, account work and a privacy note. Not now.

## 5. Attribution / credits text per source (from the terms registry and LICENCES_BALTIMORE.md; nothing invented)
| Source | Text to show | Extra duties | Status |
|---|---|---|---|
| OpenStreetMap | "(c) OpenStreetMap contributors, ODbL 1.0", link openstreetmap.org/copyright | ODbL notice; offer of the derived database (ROADMAP rule). Produced Work vs Derivative Database for 3D tiles: **UNCLEAR** (open question, OSMF LWG); shipping the notice and offer covers both readings (DEDUCED) | in use |
| USGS 3DEP lidar and DEM | "U.S. Geological Survey, 3D Elevation Program (3DEP)" | say it was modified; no endorsement | in use |
| City of Baltimore (Open Baltimore layers) | "City of Baltimore" | none beyond credit (9-8(b)) | in use; CHAP districts note "contact for access constraints" **UNCLEAR** (do not use) |
| Baltimore City Real Property | "City of Baltimore", CC BY 3.0 with licence link | indicate changes | registered |
| MD iMAP (CAMA, parcels, footprints) | "State of Maryland (MD iMAP, SDAT, MDP)" | keep metadata unmodified; acknowledge the State in derived metadata | in use; commercial use **UNCLEAR** (moot, non-commercial) |
| MD iMAP footprints with Microsoft content | registry: Microsoft footprints CDLA-Permissive-2.0; LICENCES note: treat as ODbL | | **UNCLEAR** (two records disagree; avoid this layer) |
| Mapillary-derived facts (Fells only) | "Mapillary contributors, CC BY-SA 4.0", creator per fact; Mapillary logo and link | BY-SA on adapted material | classed PRIVATE in today's build: decision Q2 |
| NAIP | "USDA Farm Production and Conservation Business Center, NAIP imagery" | none | a Maryland record must be added |
| Material textures | per material record (Poly Haven CC0; ambientCG CC0 wording "Created using <asset> from ambientCG.com ...") | | from the registry |
| Reader code | three.js (MIT); open3dearth (MIT) | licence files on the site | |
The `/credits` page must be generated by `attribution.py` from the build's pinned registry (fail closed), not typed.

## 6. URL layout on open3d.earth, and what the OWNER does in Cloudflare (I touch no account)
| URL | Served by | Cache |
|---|---|---|
| `https://open3d.earth/` reader | Pages | Pages default |
| `https://open3d.earth/credits` (stable; also `/credits.json`) | Pages | short |
| `https://open3d.earth/feedback`, `/about`, `/privacy` | Pages | short |
| `https://tiles.open3d.earth/...` packs, index, materials | R2 bucket, custom domain | versioned paths immutable 1 year; `latest.json` 60 s |
Pages limits (HYPOTHESIS, recalled: 20,000 files, 25 MiB per file) are why tiles live on R2.

Owner steps (all HYPOTHESIS as to exact menu names; check current Cloudflare docs):
1. Put open3d.earth on Cloudflare DNS (if registered elsewhere: change the nameservers at the registrar).
2. Enable R2 (it may ask for a payment method even for free use: HYPOTHESIS, recalled; a spending decision for the
   owner). Create bucket e.g. `o3e-tiles`, location hint eastern North America. Leave the `r2.dev` public URL off.
3. Bucket -> Custom domains -> add `tiles.open3d.earth` (Cloudflare creates the DNS record).
4. Bucket CORS policy: AllowedOrigins `https://open3d.earth` (plus `http://localhost:8000` during testing),
   AllowedMethods `GET`, `HEAD`; AllowedHeaders `Range`; ExposeHeaders `Content-Length`, `Content-Range`,
   `Accept-Ranges`, `ETag`; MaxAgeSeconds 86400.
5. Cache rule for host `tiles.open3d.earth`: eligible for cache, edge TTL 1 month, respect origin Cache-Control.
   Upload objects with `Cache-Control: public, max-age=31536000, immutable` (except `latest.json`: `max-age=60`)
   and correct Content-Type (`model/gltf-binary`, `application/octet-stream`, `application/json`, `image/webp`).
   R2 answers byte-range GETs (HYPOTHESIS, recalled); test with `curl -r 0-99 -I`.
6. Pages: create a project with **direct upload** of the built `site/` folder (no git link needed); add custom
   domains `open3d.earth` and `www.open3d.earth` (redirect www to apex).
7. Upload tiles: dashboard for a few hundred packs, or rclone with an R2 API token the owner creates and keeps
   (never shared with me).
8. Optional: Email Routing for a feedback address; cookie-less web analytics (default off).

## 7. Milestones (about 2 weeks; dates are targets)
| M | Target | Deliverable | Acceptance (measured, not judged) | Owner does |
|---|---|---|---|---|
| M0 | 12-15/16 | decisions Q1-Q5; disk review list | answers recorded in requirements/ | answer; approve cleanup and downloads; start Cloudflare steps 1-6 |
| M1 | 12-18 | Fells Point (existing area) as packs + L0/L1/L2 + minimal reader, served by a plain local static server | loads with no backend; first view <= 25 MB and first frame < 5 s on localhost (LOCAL-MEASURED); 30+ fps desktop; open-only facts; every tile passes the denylist scan; `/credits` generated by attribution.py; `check_public_text.py` clean; screenshots sent | look at screenshots, try it on the LAN |
| M2 | 12-21 | Fells + Canton (about 2-3 km2) as automatic chunks from a city grid | chunk edges: no gaps, no duplicate or missing features (counted against a single-region build of the same box); byte-identical rebuild; per-km2 time and size re-measured | approve the Canton downloads (about 1 GB) |
| M3 | 12-26 | whole city build, local | all chunks built or listed as failed with reason; total size and time measured against section 2; R2 total under 8 GB or a reduction plan | approve city downloads and the cleanup |
| M4 | 12-27/28 | site and packs ready for upload, checklist | owner uploads; owner runs the smoke checklist (range request answered 206, CORS headers present, credits page loads, mobile view works) | upload, deploy, run checklist |
| M5 | 12-29 | testers invited | feedback form live; first replies arrive | create form; invite testers |

## 8. Risks
1. Chunk seams (roads, kerbs, terrain, buildings crossing edges) never tested: may cost days. M2 exists to find it.
2. Look code lives in the BeamNG adapter; a browser emitter or DAE->GLB converter is new code; textures may need
   rework for WebGL limits on phones.
3. Size could exceed 10 GB if city detail is nearer Fells than assumed; mitigation: stronger quantisation, drop
   normals, thin L2 outside the core neighbourhoods.
4. Lidar coverage of the whole city by the 2024 project is unverified; a 2014 fallback has lower density.
5. Hand-tuned parts (region constants, facade style set chosen by hand, photo facts only in Fells) mean most of the
   city looks generic; DEMO-34 found unobserved blocks get balconies too freely.
6. Disk at 94 % with btrfs; BeamNG tests share the machine and GPU (GPU sharing protocol).
7. These tiles are baked meshes, not the planned ultralight instruction files: the demo does not yet prove part 2/3
   of the three-part plan.

## 9. Owner decisions needed (AskUserQuestion-ready; default first)
1. **What the demo tiles contain?** (a) Full generator look baked into mesh tiles, interim, 3-10 GB (default);
   (b) plain geometry only (release GLB, no facades or textures), about 1-3 GB, ugly but fast; (c) wait for the
   instruction reader (weeks to months).
2. **Facts classed PRIVATE today (SDAT parcel-point facts, Mapillary facts read by eye, Fells only)?** (a) Build the
   demo open-only and drop them (default; Fells loses some detail); (b) review and reclassify them first (MD iMAP:
   "freely distributed" with acknowledgement; Mapillary: CC BY-SA duties).
3. **Downloads?** (a) Approve in stages: Canton first (about 1 GB), then the city list (15-22 GB) after M2
   (default); (b) approve the whole city list now; (c) not yet.
4. **Disk?** (a) I prepare a list of `out/` dirs not named by tests, reviews or baselines, you approve, they are
   deleted (frees about 120-160 GB) (default); (b) move them to another drive; (c) no cleanup, stream chunks and
   accept about 96 % full.
5. **Feedback channel?** (a) A form you create, linked at `/feedback` with a copy-view-link button (default);
   (b) an address at open3d.earth via Email Routing; (c) GitHub issues.
