# RESEARCH REPORT: R-021b Academic and programme follow-up to R-021

- Task: R-021b   Workstream: cross-cutting (reuse-vs-build input)   Author model: Sonnet 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope note: documentation research only; nothing downloaded, installed or run. Fetch tool returns summaries of pages, not full text. Source-access grades used below: OPENED = page fetched and read (abstract/landing level, NOT full paper); SEARCH-ONLY = seen only in a web-search result summary (usable as a pointer, not as evidence of content); FAILED = fetch error (403/404/redirect), nothing learned. Most items are abstract-level; no paper full text was read. Licence readings are not legal advice.
- Companion: `R-021b-catalog.yaml`. Checkpoint: `handoffs/R-021b-1.md`. Builds on R-021 (not re-verified).

## 1. Executive summary
1. Building reconstruction is the best-covered area: 3DBAG methodology (arXiv 2201.01191, OPENED) and City3D (arXiv 2201.10276 / DOI 10.3390/rs14092254, search-confirmed; GitHub README OPENED, GPL-3.0, "research prototype") confirm footprint+LiDAR LoD2 is mature at country scale, but both are 2.5D-roof-centric and GPL-bound (City3D code; roofer per R-021).
2. 3D road modelling from OSM+DEM exists as academic work (MDPI Remote Sens. 14(22):5746; Galin et al. 2011 CGF) but search summaries say DSMs lack tunnel/interchange elevation and reported interchange error is ~1.94 m MAE (SEARCH-ONLY). No open, maintained, general inference pipeline was found: R-021 hypothesis 4 confidence unchanged to slightly up.
3. DSM-to-DTM: FABDEM (OPENED) is a learned correction of Copernicus GLO-30 with MAE 1.12 m in built-up areas, but its data is non-commercial; CSF is Apache-2.0 (OPENED, repo page); SMRF is available in PDAL (docs OPENED; PDAL licence BSD per R-021). A permissive ground-filter path exists; FABDEM-as-product is NC-blocked.
4. Conflation: no peer-reviewed OSM-Overture conflation paper was found. Overture's own building guide (OPENED) documents the method: IoU > 0.5 matching, source priority (OSM highest), GERS IDs for matched features, ODbL output. This is per-feature, one-to-one-bridge, with no per-property provenance or uncertainty (DEDUCED from page). Hypothesis 1 confidence maintained.
5. Procedural/terrain-LOD classics (Parish and Mueller 2001; geometry clipmaps; chunked LOD) are well established references; none handles true-3D/underground or planetary domains (DEDUCED).
6. City-scale neural/splat methods (Block-NeRF arXiv 2202.05263, CityGaussian arXiv 2404.01133, both OPENED) are appearance-only; neither supplies semantics, provenance or editability. Code licences not shown on pages.
7. National programmes: PLATEAU page (OPENED) confirms ~250 cities, CityGML, spec v5.0, licence not on page. IGN LiDAR HD, AdV LoD2: FAILED fetches (404), so unverified here. Danish/Vienna/Estonia/Singapore/NYC NOT covered (budget).
8. MSFS: only press/forum summaries (SEARCH-ONLY): ~400 photogrammetry cities, Blackshark.ai ML buildings elsewhere, heights hard. No primary technical disclosure opened.
9. Standards: COG is an OGC standard (cogeo.org OPENED); Zarr v3.1 spec CC BY 3.0 (OPENED); IFC 4.3.2.0 is ISO-approved, release CC BY-ND 4.0 (OPENED).
10. Net effect on R-021 hypotheses: section 9.

## 2. Requirements and problem IDs
Same mapping as R-021 section 2 (REQUIREMENTS.md table). traceability.md not read. This pass touches A1-A5 (coherence/true 3D), A1,A2,A5,A7,A9,A11 (networks), D1-D5,B3,C3 (provenance/conflation), B3,B4,E4 (global/LOD), F (interchange formats).

## 3. Existing research and implementations
Each entry: contribution; maturity; licence; assessment. Access grade in brackets.

### 3.1 Building reconstruction
- **3DBAG methodology** Peters, Dukai, Vitalis, van Liempt, Stoter, arXiv 2201.01191 [OPENED abstract]. LoD1/LoD2 for all 10M Dutch buildings from 2D polygons + LiDAR; one consistent source, designed for fast rerun and multi-step quality checks. Maturity: production national dataset. Paper CC BY 4.0; code licence not stated on arXiv page (R-021: roofer GPLv3). Assessment: **Reference** (method for rerunnable, QA-gated pipeline; Dutch-specific inputs).
- **City3D** Huang, Stoter, Peters, Nan, arXiv 2201.10276, Remote Sensing 14(9):2254, DOI 10.3390/rs14092254 [abstract via search summary; repo page OPENED]. Footprints + airborne LiDAR to watertight polygonal models via PolyFit-style hypothesis-and-selection; infers missing walls; 20k-building dataset released. Repo: GPL-3.0, CGAL + OpenCV, SCIP bundled, Gurobi optional (academic-free licence), self-described "research prototype", no releases listed. Assessment: **Reference-only** (GPL; prototype; optimisation solver dependency; watertight per-building, no cross-object coherence).
- **PolyFit, Kinetic Shape Reconstruction, Points2Surf, Building3D benchmark** (Building3D already in R-021, NC): PolyFit appears only as City3D's basis (SEARCH-ONLY). Not otherwise opened. **Insufficient evidence.**
- roofer: github.com/tudelft3d/roofer fetch returned 404 (path wrong or moved); R-021 reading stands, not re-verified.

### 3.2 DSM-to-DTM
- **FABDEM** Hawker et al. 2022, Environ. Res. Lett., DOI 10.1088/1748-9326/ac4d4f [OPENED]. Random-forest correction of Copernicus GLO-30 using LiDAR DTMs from 12 countries; MAE built-up 1.61 to 1.12 m, forests 5.15 to 2.88 m; known residual buildings, poor on steep slopes. Data: "freely available for non-commercial use" (data.bris DOI 10.5523/bris.25wfy0f9ukoge2gs7a5mqpq2j7; exact licence NOT read). Predictors include building footprints and population (so not independent of footprint sources). Assessment: **Reference** (method; learned correction idea); data **Not-suitable** if NC confirmed.
- **CSF** Zhang et al. 2016 (R-021) implementation: Jianbo Qi repo [OPENED]: Apache-2.0, C++ core with Python/R/CloudCompare bindings; author states code changed substantially since paper, "still working on it". Assessment: **Reuse** (candidate; paper-vs-code divergence means version must be pinned).
- **SMRF** Pingel, Clarke, McBride, ISPRS J. 77:21-30, 2013 [PDAL docs page OPENED; Elsevier page FAILED]. PDAL embeds it; defaults not universally optimal, uses last/only returns by default. Assessment: **Reuse** (via PDAL), tuning required.
- **MERIT DEM** Yamazaki et al. 2017, DOI 10.1002/2017GL072874: Wiley fetch 403 FAILED. Only a FABDEM comparison (floodplain median error 0.66 m vs -0.03 m) was seen via the FABDEM page. **Insufficient evidence** on its method/licence.

### 3.3 Roads, bridges, tunnels, HD maps
- **Elevation-aware 3D road network from DSM+OSM+FABDEM**, MDPI Remote Sens. 14(22):5746 [SEARCH-ONLY]: terrain correction + road-engineering rules; interchange MAE 1.94 m; states DSMs lack tunnel and grade-separated elevation. **Reference** (closest to R-NET need; not opened).
- **Galin et al. 2011**, Computer Graphics Forum, "hierarchical road networks on large terrains" [SEARCH-ONLY]: graph to parametric bridges/tunnels/interchanges with terrain carving. **Reference**.
- Wang et al. arXiv 2103.08275 and NASA NTRS 20110012094 (GIS to 3D road networks, intersections); StreetGen arXiv 1801.05741 [SEARCH-ONLY]. Pointers only.
- arXiv 2512.11249 OSM+USGS elevation via RoadRunner to CARLA [SEARCH-ONLY]: depends on a commercial tool (RoadRunner). Pointer only; licence not verified.
- **HD-map generation review** Bao, Hossain, Lang, Lin, arXiv 2206.05400 [OPENED abstract]: review of 2D/3D HD-map generation from LiDAR/camera/IMU/GPS. Survey, not method. **Reference**. Other surveys seen in search (arXiv 2509.12632, 2504.01989) not opened.
- Finding: AV HD-map literature is sensor-trip-centred (DEDUCED); doesn't address inference from heterogeneous open sources.

### 3.4 Conflation
- **Overture buildings guide** [OPENED]: IoU > 0.5 match; source priority with OSM highest, then authoritative/community, then ML footprints; `building_part` only from OSM; GERS ID shared across matched sources; one-to-one bridge files; output ODbL; other sources must be ODbL-compatible. Maturity: production, global. Assessment: **Reference** (documented conflation baseline); data **Reuse subject to ODbL share-alike review** (R-LIC, non-advice).
- **Global building product accuracy**, arXiv 2607.19766 [OPENED abstract]: Overture, GHSL, TEMPO, GBA compared; GBA/TEMPO generally most accurate, all worse in Africa/Asia and dense urban. **Reference** (independent accuracy evidence; Overture not top performer in abstract).
- **osm-merge** (hotosm/conflator URL redirected to this repo) [OPENED]: AGPL-3.0, Python + C build, 851 commits, no releases; methodology not on page. **Reference-only** (AGPL).
- No published OSM-Overture or map-matching conflation papers were found in one search; Hootenanny, JCS/RoadMatcher, Valhalla map-matching NOT looked up. **Insufficient evidence.**

### 3.5 Procedural generation
- **Parish and Mueller 2001**, SIGGRAPH '01 pp. 301-308 [SEARCH-ONLY, secondary descriptions]: extended L-systems for roads from terrain/population maps, lot subdivision, parametric building L-system. Critique: no usage differentiation. **Reference**.
- CityEngine/CGA papers: not opened. **Insufficient evidence.**

### 3.6 Planetary terrain and LOD
- **Geometry clipmaps** Losasso and Hoppe 2004 [OPENED project page]: nested regular grids around viewer; 40 GB US height map compressed ~100x; 60 fps. Height-per-xy by construction (DEDUCED). Licence/patent not stated on page (Microsoft-era; unverified). **Reference**.
- **Chunked LOD** Ulrich, SIGGRAPH 2002 Course Notes [SEARCH-ONLY]: chunked quadtree, skirts for cracks, out-of-core. **Reference**.
- Cesium: no new peer-reviewed source read (R-021 covers cesium-native).

### 3.7 City-scale neural/splat (appearance only)
- **Block-NeRF** Tancik et al., arXiv 2202.05263 [OPENED abstract]: per-block NeRFs, 2.8M images, SF neighbourhood. Code licence not stated. **Not-suitable** as geometry source; **Reference** for blockwise decoupling.
- **CityGaussian** Liu et al., arXiv 2404.01133 [OPENED abstract]: divide-and-conquer 3DGS with LOD; code licence not on page; underlying 3DGS reference code is non-commercial (R-021). **Not-suitable** as base (licence chain unverified; no semantics); appearance **Reference-only**.

### 3.8 Programmes
- **Project PLATEAU** [OPENED]: MLIT; ~250 cities open data; CityGML; product spec v5.0; licence not stated on page; LoD not mentioned there. **Reference**.
- **AdV (Germany) LoD2** and **IGN LiDAR HD**: both fetches 404. **Insufficient evidence.** Denmark, Vienna, Estonia, Singapore, NYC: not searched in this pass.
- **MSFS**: SEARCH-ONLY press (TechCrunch, PC Gamer, forums). ~400 cities photogrammetry; Blackshark.ai ML buildings; heights hard (no shadow timestamp). No primary technical paper. **Reference-only**; the pipeline is proprietary.

### 3.9 Formats
- **COG**: OGC standard (OGC 21-026 per cogeo.org) [OPENED]. Site CC BY 4.0; format licence not stated. **Reuse** (candidate).
- **Zarr v3.1** [OPENED]: spec CC BY 3.0, accepted ZEP0001 2023-05-15; OGC adoption not on page. **Reference** (candidate for chunked arrays).
- **IFC 4.3.2.0** [OPENED]: ISO-approved (ISO catalogue 84123); formal releases CC BY-ND 4.0; page does not show road/bridge/tunnel scope text. **Reference**; no-derivatives licence on schema text limits modifying the schema document itself (non-advice).

## 4. Candidate approaches (patterns, not choices)
1. Footprint + LiDAR hypothesis/selection (City3D) vs rule/primitive fitting (roofer, 3DBAG): different failure modes (solver cost vs rule coverage).
2. Learned DEM correction (FABDEM) vs rule/morphological filtering on point clouds (CSF, SMRF): learned correction scales on global DEMs but depends on footprint/population predictors; point-cloud filters need LiDAR.
3. Parametric road graph + terrain carving (Galin) vs DSM-derived elevation with engineering constraints (MDPI 2022).
4. Priority-ranked IoU conflation (Overture) vs evidence-weighted per-property fusion (nothing found published).
5. Window-clipmap / chunked quadtree terrain LOD vs 3D-tile hierarchy.

## 5. Comparative evaluation
| Aspect | FABDEM | CSF/SMRF | City3D | Overture conflation |
|---|---|---|---|---|
| Accuracy documented | MAE 1.12 m built-up | ISPRS benchmark (R-021; SMRF page gives no figures) | not read | accuracy via third-party study only |
| Scale shown | global 30 m | per-LiDAR tile | city scale (README) | global |
| Licence | data NC | Apache-2.0 / PDAL | GPL-3.0 | ODbL output |
| Provenance/uncertainty | none | none | none | ID bridge only |
No benchmarks run. Resources/cost: insufficient evidence.

## 6. Failure modes and limitations
- FABDEM: residual buildings (coastal), steep slopes, seasonal vegetation; footprint predictor couples DTM to building sources (PUBLISHED + DEDUCED).
- Overture-style IoU 0.5: cannot express partial matches or many-to-one except via hierarchical merge; bridge files cover 1:1 only (PUBLISHED).
- CSF: code diverged from paper (PUBLISHED, README). SMRF defaults not universal.
- 3D road work reports DSM-missing tunnels/interchanges (SEARCH-ONLY), so DSM-only elevation is unsafe for R-NET.
- Splat/NeRF: baked appearance, no semantics.
- Access failures (Elsevier, Wiley 403; AdV, IGN, roofer 404) mean those items are unverified, not negative.

## 7. Cross-system dependencies
Licence workstream: GPL City3D, AGPL osm-merge, NC FABDEM, ODbL Overture, CC BY-ND IFC. Terrain workstream: FABDEM provenance depends on footprint sources (circular dependency risk with building workstream). Network workstream consumes elevation from terrain workstream.

## 8. Recommended experiments and acceptance criteria (set before running; not run)
1. FABDEM vs CSF/SMRF-derived DTM on one LiDAR region: report MAE/RMSE vs LiDAR DTM stratified by built-up/forest/slope; thresholds fixed beforehand; independent holdout where no footprint predictor trained on that region is unknowable (document).
2. Re-measure Overture matching: sample 200 OSM/ML building pairs, record IoU distribution and false-merge rate; acceptance: error rates reported with CI.
3. Read full text of MDPI 14(22):5746 and Galin 2011 and list assumptions, then test on 3 fixtures (stacked interchange, bridge, tunnel) as in R-021 exp. 6.
4. Confirm data.bris FABDEM licence text, Overture per-source licences, PLATEAU data terms (document review only).

## 9. Recommendations and updated new-development hypotheses
No architecture selection. Changes versus R-021 section 9:
| # | Hypothesis | Change | New evidence |
|---|---|---|---|
| 1 Conflation w/ per-property provenance | 80% to 80% (unchanged, evidence slightly firmer) | Overture guide documents ID-level, priority-ranked, 1:1 bridge conflation only; no published paper found (one search) |
| 2 Single-owner geometry coherence | 75% unchanged | City3D/3DBAG are per-building; no cross-class resolver seen |
| 3 True-3D planetary representation | 75% to 78% | clipmaps/chunked LOD/FABDEM are height-per-xy; no source addresses underground (DEDUCED) |
| 4 Road network inference | 60% to 65% | Academic OSM+DSM/DEM road work exists but is SEARCH-ONLY, reports 1.94 m interchange error and missing tunnel elevation; no open maintained pipeline found; HD-map surveys are sensor-trip based |
| 5 Global domain model | 60% unchanged | nothing new; clipmap/chunked papers are viewer-local |
| 6 Deterministic compile | 55% unchanged | 3DBAG paper stresses rerunnability and QA but gives no determinism evidence |
| 7 Licence-aware gating | 60% to 70% | New NC (FABDEM data), GPL (City3D), AGPL (osm-merge), ODbL (Overture) and CC BY-ND (IFC) cases make the licence matrix larger |
| 8, 9, 10 | unchanged | no new evidence |
Likely reusable (HYPOTHESIS): CSF (Apache-2.0), SMRF via PDAL, COG, Zarr (as chunk-array candidates), Overture data (subject to ODbL). Likely reference-only: City3D, osm-merge, FABDEM data.

## 10. Unresolved questions
- FABDEM exact licence; MERIT DEM method/licence; PolyFit/KSR details.
- Full texts for 3DBAG paper, City3D, MDPI road paper, Galin.
- AdV, IGN, Denmark, Vienna, Estonia, Singapore, NYC programmes; PLATEAU licence.
- MSFS/Google Earth primary disclosures; CityEngine papers; Cesium papers.
- Conflation libraries (Hootenanny, JCS, Valhalla map matching) and any published OSM-Overture papers.
- Does zarr/COG/IFC fit tile-independent domains (not assessed).

## 11. Primary-source references (accessed 2026-12-03)
OPENED:
- arXiv 2201.01191 Peters et al. (paper CC BY 4.0; code licence not stated)
- https://github.com/tudelft3d/City3D (GPL-3.0)
- https://iopscience.iop.org/article/10.1088/1748-9326/ac4d4f FABDEM (article CC BY 4.0; data NC per page)
- https://pdal.io/en/stable/stages/filters.smrf.html
- https://github.com/jianboqi/CSF (Apache-2.0)
- https://arxiv.org/abs/2404.01133 CityGaussian (arXiv licence; code licence not stated)
- https://arxiv.org/abs/2202.05263 Block-NeRF
- https://arxiv.org/abs/2206.05400 HD map generation review
- https://arxiv.org/abs/2607.19766 global building product accuracy
- https://docs.overturemaps.org/guides/buildings
- https://github.com/hotosm/conflator/ (redirects to osm-merge; AGPL-3.0)
- https://hhoppe.com/proj/geomclipmap/
- https://www.mlit.go.jp/plateau/en/
- https://www.cogeo.org/ (CC BY 4.0 site)
- https://zarr-specs.readthedocs.io/en/latest/v3/core/index.html (CC BY 3.0)
- https://github.com/buildingSMART/IFC4.3.x-development
SEARCH-ONLY (pointers, not verified): arXiv 2201.10276 / DOI 10.3390/rs14092254 (City3D); MDPI 14(22):5746; Galin 2011 CGF; arXiv 2103.08275; arXiv 1801.05741; arXiv 2512.11249; arXiv 2509.12632; arXiv 2504.01989; Parish and Mueller 2001 (history.siggraph.org/?p=116923); Ulrich 2002; TechCrunch 2020-08-17 MSFS article.
FAILED: doi 10.1016/j.isprsjprs.2012.12.002 (redirect, empty), agupubs MERIT (403), adv-online.de, ign.fr, ogc.org/standards/cog, tudelft3d/roofer path (404). First search-returned arXiv ID guess 2201.10277 was a wrong paper and discarded.
