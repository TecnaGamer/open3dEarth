# RESEARCH REPORT: Interoperability, export and streaming standards catalog (discovery only)

- Task: R-019   Workstream: WS19 (R-INT)   Author model: claude-haiku-5-5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Source tags used below: VERIFIED = primary page opened by this agent via WebFetch on 2026-12-03 (summarised by a small model, so exact wording should be re-checked before citing in a decision). UNVERIFIED = not opened; named from prior knowledge, facts not confirmed.
- Scope: catalog only. No architectural conclusions, no format selection (AGENTS.md rule 5). Machine-readable rows: `research/reports/R-019-catalog.yaml`.

1. **Executive summary**
   - 33 candidates catalogued; 19 had a primary page opened (VERIFIED), the rest are UNVERIFIED stubs listed so the coordinator can see coverage gaps.
   - Verified version anchors: glTF 2.0.1 (Khronos, build stamp 2021-10-11); 3D Tiles 1.1 (CesiumGS spec repo); I3S 1.3 (OGC); CityGML 3.0 (OGC); OpenDRIVE 1.9.0 (ASAM, released 2026-05-19); OpenUSD 26.11 docs; GeoPackage 1.4.0 (OGC 12-128r19); OGC API - Tiles Part 1 1.0 (OGC 20-057, 2022-11-10); MVT 2.1 (Mapbox, 2016-01-19); PMTiles v3; FlatGeobuf (no release number shown; magic implies major v3); COPC 1.0; EXT_meshopt_compression (Khronos, ratified).
   - Several sources are not formally standards (COG, GeoParquet is "incubating" OGC, Zarr community, PMTiles and FlatGeobuf are community specs). Licence status is unclear for several specs (I3S, CityGML, GeoPackage, OpenUSD, COPC): the pages show only "All Rights Reserved" or copyright notices. Per R-LIC these are flagged, not resolved.
   - Engine/viewer ecosystem facts were verified only for Cesium for Unreal (Apache 2.0, UE 5.5 last supported in v2.28.0 line). Other engine claims are UNVERIFIED.
   - Coverage gaps: CityJSON spec pages (fetch returned only navigation), 3D Tiles OGC document number and licence text, Lanelet2, IFC 4.3, LAS/E57, Quantized Mesh, KTX2, Datasmith, osgEarth, BeamNG, Godot/Unity/Blender/QGIS support.

2. **Requirements and problem IDs**
   - R-INT (open documented standards, export and streaming interfaces; no single format assumed sufficient) is the driver for all rows.
   - Related: R-SRC (licence, provenance per format), R-LIC (spec and reference-implementation licence), R-OFF (offline compile vs client streaming), R-DYN (time/dynamic state: only OpenSCENARIO and I3S-like layers are noted, both partly UNVERIFIED), R-NET (OpenDRIVE, Lanelet2 candidates).
   - Problem IDs A1-F10 were not mapped in detail (discovery only).

3. **Existing research and implementations**
   - Catalog rows in the YAML file, one per candidate, with fields: name, steward, version, date, spec_url, spec_licence, ref_impl_licence, represents, streaming_lod, extension_mechanism, limits, ecosystem, maturity, verification.
   - Notable verified facts:
     - glTF: "not a streaming format"; binary buffers can be fetched incrementally; extensions via extensionsUsed/extensionsRequired (VERIFIED, registry.khronos.org glTF-2.0 spec, read as 100k of 826k chars; section 3.12 onward not read).
     - 3D Tiles 1.1: glTF 2.0 is the primary tile content; b3dm/i3dm/pnts/cmpt are deprecated in 1.1; implicit quadtree/octree tiling is defined (VERIFIED, github.com/CesiumGS/3d-tiles specification directory).
     - I3S 1.3: streams large datasets via JSON/REST/binary buffers; LOD model not read (VERIFIED, ogc.org I3S page, truncated).
     - CityGML 3.0: LOD concept and ADE extension mechanism stated; thematic modules not read (VERIFIED, ogc.org).
     - OpenDRIVE 1.9.0: static road network only; roadside objects, dynamics (OpenSCENARIO) and surface profiles (OpenCRG) are separate formats; OpenX suite "in maintenance mode"; licence by ASAM terms, free download with account/terms (VERIFIED, asam.net).
     - GeoPackage 1.4.0: SQLite container, vector and raster tile matrix sets, extension rules (VERIFIED, ogc.org).
     - OGC API - Tiles 1.0: discovery of tile sets, TileMatrixSets, vector/map/coverage tiles; positioned as alternative to WMTS (VERIFIED, docs.ogc.org 20-057).
     - COPC 1.0: LAZ 1.4 file, octree in variably-chunked LAZ with page hierarchy; LAS point formats 6-8; HTTP range requests needed; no open licence on page (VERIFIED, copc.io).
     - PMTiles v3: single file, HTTP range requests; read-only (whole-file rewrite to update); Python package beta (VERIFIED, docs.protomaps.com).
     - FlatGeobuf: header + optional static packed Hilbert R-tree + features; range requests; BSD-2-Clause; no random writes (VERIFIED, flatgeobuf.org).
     - COG: GeoTIFF on HTTP with range requests; standard-vs-convention status stated as both on the page; tiling/overview details not read (VERIFIED, cogeo.org).
     - EXT_meshopt_compression: bufferView-level compression of geometry, animation and instance transforms; stated limits include no interleaved data with compression filter, triangle strips not recommended, mode 1 triangle lists only; ratified (VERIFIED, Khronos GitHub README).
     - GeoParquet: vector geometry types in Parquet; page says v2.0.0 spec but also a "2.0 draft" mention; "incubating" OGC standard (VERIFIED, geoparquet.org).
     - MVT 2.1: protobuf-encoded tiled vector data; CC BY 3.0 US text; no royalties (VERIFIED, github.com/mapbox/vector-tile-spec).
     - Zarr: chunked compressed N-d arrays; v2 and v3 implementations; CC BY 3.0 site content; community-governed, NumFOCUS fiscal sponsor; no version or chunk-access detail on the page (VERIFIED, zarr.dev).
     - Cesium for Unreal: Apache 2.0; supports 3D Tiles and Cesium ion; policy is to support the three most recent UE versions; latest release tag not visible on the page (VERIFIED, github.com/CesiumGS/cesium-unreal).
     - OpenUSD: docs show v26.11; description as extensible scene platform (geometry, shading, lighting, physics); licence not stated on the page; copyright line shows Pixar 2021 (VERIFIED, openusd.org; partial).

4. **Candidate approaches** (catalogue only, no ranking)
   - Tile/streaming families seen in verified sources: (a) JSON-tileset + glTF content (3D Tiles 1.1), (b) JSON/REST layer tree + binary buffers (I3S), (c) single-file range-request archives (PMTiles, COPC, FlatGeobuf, COG, GeoPackage is not range-streamed by design), (d) tile-API over HTTP (OGC API - Tiles), (e) cloud array chunks (Zarr).
   - Interchange/runtime families: glTF (runtime asset), USD (scene composition), CityGML/CityJSON (semantic city models), OpenDRIVE (road network), GeoParquet/GeoPackage/FlatGeobuf (vector features).
   - These are categories observed in the fetched pages, not recommendations.

5. **Comparative evaluation**
   - Not performed (out of scope for a discovery agent). Attributes needed for comparison are in the YAML rows; gaps are marked UNVERIFIED.

6. **Failure modes and limitations**
   - Source reliability: all verified facts come from a small-model summary of the fetched page; quotes marked as such were checked against the summary only. Re-open the primary page before citing in a decision.
   - Truncation: glTF (100k of 826k chars read), I3S (truncated), CityGML (truncated). Extension and LOD sections of these were not read.
   - CityJSON: fetch returned navigation only; spec pages at /specs/overview/, /extensions/, /cityjsonseq/ were not opened.
   - 3D Tiles OGC document id (22-025r4 named in brief) and its publication date were not confirmed; the fetch of docs.ogc.org failed on size.
   - Several licence statements are site-level, not spec-level (GeoParquet, COG, PMTiles, Zarr).
   - No downloads, installs or accounts were used (per brief).

7. **Cross-system dependencies**
   - Engine adapters: Cesium for Unreal depends on 3D Tiles 1.1 and Cesium ion (ion is a service with an account; not used here).
   - Compression extensions (meshopt) constrain glTF buffer layout (no interleaved data under filter), a dependency to note for any glTF export.
   - OpenDRIVE and OpenSCENARIO are separate by design (static network vs dynamics), per the OpenDRIVE page.

8. **Recommended experiments and acceptance criteria**
   - Not in scope for R-019. Suggested for the coordinator: open the remaining UNVERIFIED rows (CityJSON specs, IFC 4.3, LAS 1.4, E57, Lanelet2, KTX2, Datasmith, osgEarth, Quantized Mesh, IndoorGML, OGC API Features/Coverages, 3D Tiles Next) in a follow-up discovery task.

9. **Recommendations supported by evidence**
   - Insufficient evidence for any recommendation. This is a catalog only.

10. **Unresolved questions**
    - See the "Open questions for architectural judgement" section at the end of this report.

11. **Primary-source references** (all opened 2026-12-03 via WebFetch unless marked)
    - glTF 2.0: https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html (partial)
    - 3D Tiles spec (repo): https://github.com/CesiumGS/3d-tiles/tree/main/specification
    - Cesium for Unreal: https://github.com/CesiumGS/cesium-unreal
    - OGC I3S: https://www.ogc.org/standards/i3s/ (truncated)
    - OGC CityGML: https://www.ogc.org/standards/citygml/ (truncated)
    - CityJSON (navigation only): https://www.cityjson.org/specs/
    - ASAM OpenDRIVE: https://www.asam.net/standards/detail/opendrive/
    - OpenUSD: https://openusd.org/release/index.html (partial)
    - OGC GeoPackage: https://www.ogc.org/standards/geopackage/
    - OGC API - Tiles 1.0: https://docs.ogc.org/is/20-057/20-057.html
    - COPC: https://copc.io/
    - PMTiles: https://docs.protomaps.com/pmtiles/
    - FlatGeobuf: https://flatgeobuf.org/
    - EXT_meshopt_compression: https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Vendor/EXT_meshopt_compression/README.md
    - COG: https://www.cogeo.org/
    - GeoParquet: https://geoparquet.org/
    - MVT: https://github.com/mapbox/vector-tile-spec
    - Zarr: https://zarr.dev/
    - Licence of this report: not applicable. Legal readings are non-advice.

---

## Open questions for architectural judgement (not answered here)

1. Which of the streaming families (tileset+glTF, layer tree+buffers, single-file range archives, tile API, chunked arrays) fits the R-OFF offline-first compile model, and at which layer?
2. Is a semantic model (CityGML/CityJSON) a canonical store, an export, or both under R-ENG?
3. Do OpenDRIVE and Lanelet2 (or neither) serve as the R-NET export, given OpenDRIVE's static-only scope?
4. Which specs with unclear licence (I3S, CityGML, GeoPackage, OpenUSD, COPC) are acceptable under R-LIC, and who decides?
5. How should non-standard formats (Zarr, PMTiles, FlatGeobuf, MVT, COG-as-convention) be weighted against OGC-standardised ones under R-INT?
6. Which time/dynamic-state representation (R-DYN) is in scope for the export contract: OpenSCENARIO, USD time samples, I3S layers, or none?
7. Engine adapter scope: does the adapter list (Unreal via Cesium, Unity, Godot, Blender, BeamNG) need verified support before selection?
8. Should the SDK-approach catalog (engine-adapter API patterns) be a separate discovery task?
