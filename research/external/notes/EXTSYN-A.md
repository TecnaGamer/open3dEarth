# EXTSYN-A: synthesis of EXT-01..04 (inputs, not authority)

Task EXTSYN-A, Claude Sonnet reader. Labels: PUB / DED / EST / HYP. "Internal" means grep of our reports found no mention (not a full audit). Nothing was run. One fetch: Roofer releases page.

## 1. Reusable technologies not in our internal research
| Tool / data | Licence | Maturity | Source |
|---|---|---|---|
| CommonRoad Scenario Designer (OSM/OpenDRIVE/Lanelet2/SUMO conversion, map repair) | GPL-3.0 | active | EXT-02 S06 |
| ASAM QC framework + OpenDRIVE checker | framework MPL-2.0; checker licence unconfirmed | active | EXT-02 S07/S08, "Lane-network validation stack" |
| IfcOpenShell (IFC 4.3 C++/Py) | LGPL-3.0 with GPL components | active | EXT-03 S7 |
| 3DCityDB 5.x (CityGML 3.0 DB) | Apache-2.0 | stable 5.1.4 | EXT-01 S11 |
| TerraGear, osm2city (offline sim scenery) | GPL family | mature, older | EXT-01 S17/S18 |
| SAM 2, MMSegmentation | Apache-2.0 | active; quality on aerial/street unmeasured | EXT-04 S20/S21 |
| SEPIA Driving (road-surface/lane labels tied to a 3D world model) | repo BSD-3; data terms unverified | new 2026 | EXT-04 S15 |
| Texture2LoD3 (facade imagery onto LoD2) | paper; code "announced" | research | EXT-04 S11 |
| Nerfstudio | Apache-2.0 | active | EXT-04 S30 |
| SurfaceNet, Material Palette (photo to PBR) | MIT / unverified | research | EXT-04 S24/S25 |
| RoadTracer; LaneGNN code | MIT | research | EXT-02 S25/S21 |
| OpenAerialMap | CC BY 4.0 | operational | EXT-04 S5 |
| SEDRIS (ISO 18023), OGC InfraGML | ISO / OGC terms | old / small ecosystem | EXT-03 S10/S12 |
| Knerr height-assignment LP (vectors + DEM) | not stated | published baseline | Codex EXT-002 only (S08-S13) |

PUB. Our R-021/R-021b already cover 3dfier, Roofer, val3dity, PDAL, CSF, Lanelet2, OpenCRG, CDB, USD, COPC, Mapillary and PLATEAU, so they are not listed here.

## 2. Contradictions
- **Determinism of OSM2World.** EXT-04 summary: "OSM2World for deterministic semantic 3D generation". No cited source tests this. Our R-016b holds that determinism needs an explicit contract. DED: treat as unsupported until measured.
- **Roofer maturity.** EXT-01 S5: "v1.0.0 stable". The determinism and val3dity claims it cites are in v1.1.0-beta.1 (30 Jul) and beta.2 (27 Nov). I fetched the releases page. Quote: "Region growing no longer uses a wall-clock time limit" (a building could fall back to LoD 1.1 on a rerun with identical input). Also "in the order of 10x less errors with val3dity". PUB. The claim holds, but the fixes are in betas. It supports our R-016 premise that wall-clock-dependent branches break L0 identity.
- **OpenDRIVE terms.** EXT-02: "ASAM copyright, not equivalent to permissive OSS". R-019b §3: spec 1.9.0 grants an "unlimited license to use". Both can be true (copyright on the text vs a licence to use it). EXT-03 S8 is vaguer.
- **Standards vs experiments.** EXT-03 says CityGML/CDB hold bridges and tunnels as S, and "no mature standard spanning terrain as ground and arbitrary 3D voids". It is consistent with R-023 ("no standard carries stacked surfaces + underground + provenance"). This is not independent evidence, since both read the same specs.
- **Scale precedent vs R-017.** EXT-03: the 3DBAG GeoPackage is 19 GB compressed / 111 GB uncompressed, buildings only. Our petabyte figure is for 1 m tiers. It is a different quantity, not a conflict. Use it to calibrate the building layer only.
- **NTI licence.** Codex EXT-002 S03 says CC0 on one portal and restrictions on another. EXT-02 says "verify downstream terms". Unresolved.

## 3. Licensing restrictions
| Item | Restriction |
|---|---|
| 3dfier, Roofer, val3dity | GPL-3.0 |
| City4CFD, ODM, OpenMVS | AGPL-3.0 |
| CommonRoad Designer | GPL-3.0 |
| IfcOpenShell | LGPL/GPL |
| Entwine | LGPL-2.1 |
| TerraGear, osm2city | GPL family |
| SUMO | EPL-2.0 or GPL-2+ |
| AliceVision | MPL-2.0 |
| OSM data | ODbL (attribution, share-alike). EXT-02 S26 Microsoft road detections are also ODbL. |
| Mapillary, KartaView imagery | CC BY-SA. Mapillary map-feature terms are unclear (EXT-04 S13). |
| Cityscapes | non-commercial |
| OpenLane-V2, Argoverse 2, UrbanLaneGraph | CC BY-NC-SA data |
| Google Street View | Maps Platform terms ban building 3D/terrain models and bulk storage (EXT-04) |
| Original 3DGS code | research licence |
| IFC spec | CC BY-ND 4.0 (spec text) |
| Unverified | WorldRoadSeg-360K, CeyMo data, Material Palette, SEPIA data |
| swissBUILDINGS3D, PLATEAU | per-dataset terms |
| 3DBAG, Helsinki, 3D Basisvoorziening | CC BY 4.0 |
| USGS 3DEP, Poly Haven, ambientCG | public domain / CC0 |

All PUB. All three reports disclaim any legal analysis of process boundaries. Our standing rule (process separation is not assumed to resolve obligations) stands.

## 4. Changes for M0-M3 (DED unless stated)
- Use PDAL SMRF, PMF and CSF (pinned version, per R-021b) as the ground-filter baseline, and test them first on bridge decks and cuts. EXT-02 and EXT-04 both propose this. Do not write a ground filter before that test.
- Run val3dity (GPL) as an external CLI oracle only, never linked in. Use its error codes for fixtures. It checks geometry only, not physical or ownership errors (EXT-03 E5).
- Add ASAM QC OpenDRIVE and SUMO/Lanelet2 round trips to the lane-network fixtures. Write custom checks only for physical invariants such as terrain collision and clearance (EXT-02).
- Keep authority data separate from delivery data. 3DBAG, CDB and 3D Tiles all support this (EXT-03). A 3D Tiles/glTF path is a delivery experiment only.
- Fixtures: take explicit "height_field/level" input from 3dfier's model. 3dfier needs grade separation as an input and cannot infer it (EXT-01). That matches our untagged-flyover failure case.
- Roofer's wall-clock fix is a concrete rule for the M-series compiler: forbid time- or resource-dependent cutoffs in any L0 stage. The plane-count limit is the pattern.
- Provenance and uncertainty: map to W3C PROV and ISO 19157 for lineage fields. The conflicting-observation state is still ours (EXT-03).

## 5. Remaining risks
- No source gives a per-km2 compute figure. Only 3DBAG (10 M buildings, about 40 h, 30 processes) and per-road-km rates (9.5 s/km, 266 s/km) exist (PUB).
- Tunnel bores cannot be inferred without interior scans (EXT-02).
- ODbL produced-work status for compiled packages is still unresolved.
- All four reports are desktop research with no local measurements.
- Shared sources mean the four reports and Codex are not independent. EXT-01/EXT-02 and Codex EXT-001/EXT-002 converge on PDAL, Roofer, SUMO/OpenDRIVE, USGS 3DEP and FHWA inventories. They very likely draw on the same GitHub/doc pages, so convergence there is weak evidence.
- Likely single-sourced: "no open system infers grade separation", which all four state. It could be a gap in search coverage.

## 6. Small experiments (CPU-only, 1 day or less, ranked)
1. PDAL SMRF/PMF/CSF on a 3DEP overpass tile, with labelled deck, ground and abutment points (EXT-02 / EXT-04 E1). Cost: a small tile download, which needs approval.
2. Synthetic fixtures through val3dity, ASAM QC and SUMO, giving a detection-coverage matrix (EXT-02 / EXT-03 E5). No download needed.
3. Round trip of a synthetic bridge/tunnel through CityJSON to glTF/3D Tiles, listing which semantics are lost (EXT-03 E1/E6). No download needed.
4. Check that Roofer 1.1 repeated runs are byte-identical across thread counts. Needs a small sample and install approval.
5. OSM2World determinism: two runs on one small OSM extract, at different thread counts, compared by hash. It tests the unsupported EXT-04 claim. Needs install approval.

## 7. Untrusted or unsupported citations
- The "deterministic" label on OSM2World (EXT-04): no support. The "more than 250 tags" figure (EXT-04) is not checked.
- Texture2LoD3 "11% improvement" (EXT-04): single source, code not verified. Mapillary and KartaView licensing is secondary-doc only.
- The EXT-02 results (84%/98% correctness, >99.4%, 97.8%) come from abstracts ("partial" access, S11-S15). Code is unverified. Treat as PUB-abstract.
- Version dates in EXT-01 (val3dity 2.7.0 Aug 2026, PDAL 2.10.2, swissBUILDINGS3D beta Nov 2026) are not checked. I confirmed only the Roofer items.
- All four reports use opaque `citeturn` tokens, so claims cannot be traced to URLs. The tables give URLs, but per-claim traceability is lost.
- EXT-04 license "Repository appears MIT" (CeyMo) and EXT-02 S08 (QC checker) are admitted as unverified.
- EXT-01 says "no evidence" for commercial pipelines on the basis of a few searches. That is absence of evidence.
