# WEB-1 design notes: Fells Point as browser tiles + minimal static reader (milestone M1 of research/places/demo30/PLAN.md)

Labels per AGENTS.md. Code: `compiler/web/` (new package). Tests: `compiler/tests/test_web1.py`. Outputs: `<data>/web1/`.

## 1. Root invariants
1. **Open-only**: every published byte derives from open-class inputs. The level is rebuilt with the existing adapter flag
   `--facade-observations-open-only` and WITHOUT the inputs whose files are classed PRIVATE (`--waterfront`, `--pavilion-facts`,
   `--plaza-paving`) or come from imagery that may not be redistributed (`--roof-colour-facts`: MD iMAP 3-inch, EXCLUDED in
   PLAN 2.3). Two independent gates, both fail closed: `scan.open_only_problems` over the build report and facade layouts
   (any class other than OPEN, any `PRIVATE` value, any refused section), and `attribution.build(..., distributable=True)`
   (ATTR-4: PRIVATE facts and local-only layers are distribution blockers).
2. **Private zone = public massing only** (owner decision 2026-12-14). ONE rule, `zone.py`: Z = denylist polygons and discs
   placed in the level frame, grown by 45 m (the gate's point buffer `BUF_POINT_MM`) + 0.5 m placement margin. In a published
   tile no triangle of a non-base material meets Z. Base materials (`o3e_web_base_<release material>`) are flat colours with
   no texture; their geometry is the release's own (public sources: OSM, city layers, USGS lidar/DEM). The cut region used to
   build L2 is R = Z u ((footprints of buildings meeting Z) + 3 m - footprints of other buildings), so whole buildings switch to
   base and neighbouring rowhouses keep their look. The scanner checks Z only (independent of how R was built).
3. **Every published file is scanned before the site exists**: tiles (closed container subset, denylist text rule of
   export_package.FoldedDenylist, public-text rule of tools/check_public_text.py, zone rule), the material library (base
   materials flat, texture paths inside `materials/`), every text file (denylist + public text; vendored three.js gets the
   denylist rule only), start views (eye and target >= 135 m from Z), and every pack tile byte-equal to its scanned tile
   file. The site is built in a staging directory and renamed into place only after `scan_site` passes; a failed build leaves
   the previous site (or none).
4. **No backend**: the reader reads static files only (`latest.json` -> `index.json`, `materials.json`, tiles, textures).
5. **Flags-off identity**: no existing module is changed (compiler/real, verify, rules, adapter, export_package untouched);
   the new package is only reachable through `python -m compiler.web`. DEDUCED from `git status` (only new files).

## 2. Owners, readers, writers
| Artifact | Writer | Readers |
|---|---|---|
| `<data>/web1/build/` open-only adapter level | `compiler/adapters/beamng/run.py build` via `<data>/web1/build_open.sh` (unchanged code) | `compiler/web/build.py` |
| tiles `tiles/<area>/<build>/t/<id>.glbz` and `packs/<bx>_<by>.o3p` | `build.py` | reader, `scan_site` |
| `materials.json` (shared library) and `materials/<sha>.webp` | `build.py` | reader, `scan_library` |
| `index.json`, `latest.json` | `build.py` | reader |
| `credits/index.html`, `credits.json` | `build.py` from `attribution.build(distributable=True)` | visitors |

## 3. Choices (reversible) and why
- **DAE -> GLB converter, not a glTF emitter inside the adapter** (least invasive): the adapter keeps writing DAE; the converter
  reads the adapter's own DAE subset (same rules as tools/beamng/web_view.py, copied into `dae_read.py` because compiler/ must
  not import tools/). Cost: one extra pass and an XML parse per tile (DEDUCED). An emitter in the adapter would touch build.py.
- **Tile container**: glTF 2.0 binary, `KHR_mesh_quantization` (read by GLTFLoader r147 without a decoder): uint16 positions on
  a uniform per-tile grid (node scale + translation = per-tile origin), int8 normals, float32 UVs (texture repeat in metres),
  uint16/uint32 indices. No ids, no extras, no source records. Materials carry only a name and flat factors; the reader binds
  the name to the shared library, so a texture is fetched once per site, not per tile.
- **Levels**: L2 128 m = the adapter look (collision dropped); L1 512 m = the release geometry without trees (flat colours,
  flat shading in the shader, no normals stored); L0 2048 m = buildings as prisms (simplified footprint, about 20 triangles)
  over a 16 m ground grid. Geometric error 16 / 2 / 0 m, screen-space-error threshold 24 px.
- **Packs and per-tile files**: each tile is zlib-compressed once and written both as its own file and inside a pack per
  1,024 m block (`O3P1` + header JSON + streams; offsets also in index.json). The reader probes one 8-byte range: 206 ->
  packs by range; otherwise per-tile files. Reason: `python -m http.server` (3.14) answers no Range requests (LOCAL-MEASURED:
  no Range handling in http/server.py), R2 does (HYPOTHESIS, PLAN 6).
- **Textures**: package PNGs re-encoded as WebP (colour 1024 px, normal 512 px, roughness and AO 256 px), content-addressed
  `materials/<sha256[:32]>.webp`, shared across builds.
- **Shared view code**: `compiler/web/static/view.js` holds the look (renderer, ACES, sRGB, PCF shadows, sky, hemisphere fill,
  editor makeEnv, material binding). The editor (editor3d.js) is not switched to it in WEB-1: its files are being edited by
  another lane (git status) and its look functions are closure-private; switching is a later, separate change.

## 4. Failure cases considered
- Partial write / crash: staging directory, rename at the end; failed scans leave no site.
- Stale or mixed builds: versioned immutable `tiles/<area>/<build-id>/`, `latest.json` names one build; build id = digest of
  tile bytes + library.
- Wrong release or frame: refused (report `release` must equal the release dir; region frame digest must equal report `frame`).
- Denylist missing, unpinned, symlinked, inside the repo: refused by privacy.Denylist.load.
- Large triangle crossing Z with no vertex inside, zero-area slivers: zone.tri_hits tests polygon, edges and vertices (tests).
- Server without ranges, or a range answered 200: reader falls back to per-tile files and cancels the body.
- LOD cracks / holes: replacement refinement (a parent stays until every in-view child is ready).
- Memory: LRU eviction of hidden tiles above 400 MB (150 MB on phones) of raw tile bytes; geometry disposed.

## 5. Acceptance (PLAN M1) and how it is measured
See handoffs/WEB-1-final.md for the numbers (LOCAL-MEASURED in Chrome via claude-in-chrome on localhost, plain
`python3 -m http.server`): first-view bytes (Resource Timing, all resources), first frame and view-complete time,
fps over an automatic orbit (`?bench=10`), open-only gate, scan_site result, check_public_text over every site text file.

## 6. Measured (LOCAL-MEASURED 2026-12-14, Chromium-based browser via claude-in-chrome, 2648x1363 CSS px at DPR 1.45, localhost)
| Item | Pack path (compiler/web/serve.py, ranges) | File path (python -m http.server, no ranges) | PLAN M1 bar |
|---|---|---|---|
| First view bytes, start view "Overview east", cold origin | 15.61 MB body, 15.65 MB transferred, 174 requests | 15.61 MB, 174 requests (pack probe cancelled, 0 bytes) | <= 25 MB: MET |
| First frame with tiles (from navigation start) | 0.30 s (166 ms nav + 132 ms) | 0.13 s | < 5 s: MET |
| Tiles of the view complete / last texture | 0.52 s / 1.09 s | 0.38 s / 1.04 s | |
| Street start view (cold, before the colour fix) | 18.75 MB, first frame 0.63 s, complete 1.13 s | | |
| fps, `?bench=10` orbit (shadow map re-rendered every frame) | 155.8 fps overview, 233.4 fps street level | | 30+: MET |
The renderer string is masked by the browser; GPU class not recorded. Site build 49 s; site 57 MB on disk (tiles stored twice).
Fixed after the first browser run: base (L1/zone) colours linearised and the release's magenta kerb placeholder replaced; the
"Loading" label stuck after the first view; start views named; build id covers views. Shots: research/places/web1/shots/01-04.

## WEB-4 update (2026-12-14)
Owner clarified the privacy scope: only the street address stays out of public text; the house is a normal building. The zone
machinery described here is OFF by default since WEB-4 (`--privacy-zone on` restores it as opt-in tooling); the denylist text
rule and tools/check_public_text.py are the privacy gate. The waterfront section is accepted with its credits by default
(owner decision); see research/places/web4/DESIGN_NOTES.md.
