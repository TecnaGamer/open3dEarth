# MARK-1 source survey and method assessment (2026-12-04)

Labels: PUBLISHED = seen in a primary source by the MARK-1 research verifier (read-only web, model sonnet; URLs below);
UNVERIFIED = snippet / secondary only; LOCAL-MEASURED = counted on files on disk. Single-agent verification: not
independent evidence (AGENTS.md rule 4). Raw verifier notes: handoffs/MARK-1-2.md.

## 1. Lane and marking sources per region

| source | what it gives for markings | on disk? | licence | label |
|---|---|---|---|---|
| NVDB 616 Feltstrekning | lane overview per direction (props 12647 / 5528), counts of bus / bicycle / turn lanes | no (only vegnett segments with `feltoversikt`) | NLOD (version UNVERIFIED) | PUBLISHED (datakatalog 616 spec) |
| NVDB vegnett `feltoversikt` | lane codes per segment: '1,2' 437, '' 318, '1S,2S' 25, '1,2,3S,4S' 10, '1,2,3,4,5,5H1,6' 6 ... (922 segments) | yes | NLOD | LOCAL-MEASURED |
| NVDB 99 Vegoppmerking, langsgaende | OBSERVED longitudinal markings: Bruksomrade (Midtlinje, Kantlinje, Delelinje ...), Type (1000-F Kjorefeltlinje, 1002-V Varsellinje, 1004-S Sperrelinje, 1012.1/.2 Kantlinje ...), Linjemonster, Bredde enkeltlinje 0.10-0.35 m, Farge Gul/Hvit, Materialtype Maling / Ekstrudert plast / Sprayet plast, line geometry | NO: download request (small: one bbox, ESTIMATE < 2 MB) | NLOD | PUBLISHED (type 99 definition) |
| NVDB 519 Vegoppmerking, tverrgaende | stop lines, Gangfelt 1024, arrows 1034.x, Sykkelsymbol 1039, text, point/line geometry | NO: download request (ESTIMATE < 1 MB) | NLOD | PUBLISHED |
| NVDB 174 Gangfelt, 953 Sykkelfelt, 836 forsterket oppmerking | crossings, cycle lanes, rumble/profiled markings | no | NLOD | PUBLISHED |
| NWB wegvakken | centreline topology (jte_id), rijrichtng; NO lane count, NO markings | yes (249) | CC0 | LOCAL-MEASURED |
| WEGGEG `wegvak_rijstroken` | lane counts + max speeds, RIJKSWEGEN only (none in the Rotterdam slice's local roads) | no | CC0 (snippet) | PUBLISHED endpoint, licence UNVERIFIED |
| BGT wegdeel `functie` | carriageway / bus lane / cycle path / parking polygons (rijbaan lokale weg 535, OV-baan 15, fietspad 172, parkeervlak 434); ondersteunend: verkeerseiland 88, berm 96 | yes | CC0 | LOCAL-MEASURED |
| IMGeo-plus `weginrichtingselement` plus_type `wegmarkering` | OBSERVED marking polygons/points where the bronhouder records them (optional plus content) | NO: download request (ESTIMATE < 5 MB for the slice) | CC0 | PUBLISHED (a real feature seen) |
| OSM ways | lanes 111 / 137, turn:lanes 33 / 41, lane_markings 28 / 83, cycleway:* ~70 / ~25, crossing:markings 3 / 40 (Rotterdam / Bergen) | yes (ways only) | ODbL (share-alike on derived DB) | LOCAL-MEASURED |
| OSM nodes (highway=stop/give_way/crossing, crossing:markings) | stop/give-way/crossing positions | NO (query was ways-only): request (ESTIMATE < 1 MB) | ODbL | DEDUCED from the query text |
| NDW Wegkenmerken | not found as an open marking dataset | - | - | UNVERIFIED |

## 2. Imagery (legality before feasibility)
| imagery | resolution | licence | verdict |
|---|---|---|---|
| PDOK luchtfotorgb `Actueel_orthoHR` (yearly `20xx_orthoHR`) | 8 cm (part of NL 5 cm, rotating; snippet) | capabilities: Fees None, AccessConstraints None, keyword "open data cc-by"; CC BY 4.0 only in snippets (NOT CC0) | usable with attribution once CC BY 4.0 is confirmed at primary level; FEASIBILITY not measured (no download: PC under timing measurement) |
| Norge i bilder | 10-25 cm typical (not verified) | Norge digitalt-lisens, WMS refuses anonymous access | NOT usable for extraction without an agreement |
| Mapillary | street level | images CC BY-SA (no version stated); derived detections owned by Mapillary, not clearly open | images only via CC BY-SA terms; detections REJECTED as a source until licensed |
| KartaView | street level | CC BY-SA 4.0 (secondary only) | UNVERIFIED |

MEASURED (MARK-1, one crop over Vasteland Rotterdam; raw/pdok-luchtfoto-mark1/ with provenance + capabilities.xml;
requested PNG, served JPEG 320 KB for 2208 x 1180 px): lane dashes, arrows, zebras, solid edge lines are clearly
visible; dash/gap measured 1.12 / 2.76 m (32 runs); paint contrast p50 80/255; FWHM 0.24 m => DETECTION and PATTERN
feasible, WIDTH not (JPEG + resampling at 1.25-1.9 px per line); position of generated (INFERRED) lane line vs paint
p50 +0.14 m, p10/p90 -0.80/+0.70 m. Scripts: out/mark1/rotterdam/{ortho_eval.py, overlay.py}; result
out/mark1/rotterdam/ortho_eval.json.
Prior reasoning (DEDUCED): a 0.10 m line covers 1.25 pixels, a 0.15 m line 1.9
pixels; after JPEG and resampling a 0.10 m line is a sub-2-pixel contrast ridge: DETECTION of line presence/pattern
(dash 1 m / 3 m = 12 / 37 px) is plausible; WIDTH measurement is not (+-1 px = +-80 mm); colour (yellow vs white)
plausible on fresh paint. Position accuracy is bounded by ortho geometry (true-ortho? not verified) and occlusion by
vehicles/trees. Measurement plan: research/prompts/MARK-1-DR2-aerial-extraction.md and a <= 10 MB WMS test tile when
load and approval allow.

## 3. Existing methods and models
| method | licence | decision | why |
|---|---|---|---|
| OpenDRIVE 1.8 lane / roadMark (s, t, laneSection, roadMark type/weight/colour/width, sOffset, explicit roadMark lines) | ASAM, free download (1.8 licence text unread) | REUSE CONCEPTS | our (s, t) authoring + pattern {line, gap, phase} map 1:1 to roadMark/type/line; an OpenDRIVE export is a delivery transform |
| Lanelet2 (lanelets bounded by typed linestrings: line_thin/thick, dashed/solid, virtual) | BSD-3-Clause | REUSE CONCEPTS (defer code) | boundary-typed lane graph = our boundary_role on lane tables; consumer export later |
| SUMO netconvert | EPL-2.0 | DEFER | lane graph and junction internal lanes are a connectivity reference for MARK-2; markings are not its product |
| CARLA | code MIT, assets CC-BY | REJECT for authority | engine-side decals on OpenDRIVE maps; engine-specific |
| BeamNG.Earth markings (server/markings.py, lanesections.py, groundpaint.rs dash_pieces, probes/markprobe.py) | MIT | ALGORITHMIC REFERENCE + REGRESSION REFERENCE | country Style table, OSM lane_plan, dash phase from road start, stop/give-way/gore/arrow rules; but tile/runtime meshes without lane identity or exact surface conformance (see research/BNE_REUSE.md) |
| Aerial lane-marking segmentation (SkyScapes, DLR) | registration; images CC BY-NC-ND 3.0 (dataset licence not stated) | REJECT as training data (NC/ND); method papers only via Deep Research | licence |

## 4. Country conventions (what was actually read)
- NO: N302 hearing draft 2015 table 3.1 (pp. 22-23): widths 0.10 m (0.15 m at >= 60 km/h with lane >= 3.25 m and paved
  >= 7.5 m; motorway edge 0.30 m at >= 90 km/h); kjorefeltlinje 1 m / 3 m (<= 50 km/h), 3 m / 9 m (>= 60);
  varsellinje 3 / 1 and 9 / 3; dashed edge 3 / 3, past junctions 2 / 2; yellow separates opposing directions and is
  the left edge on one-way ramps. In-force N302:2025 is a web viewer: NOT read; values labelled PUBLISHED-DRAFT.
- NL: RVV 1990 Bijlage 1 not readable (bot check); CROW RBBV/ASVV paid; 1991 Rijkswaterstaat Richtlijnen PDF exists
  (open.rijkswaterstaat.nl) but unread. All NL dimensions are SECONDARY (BNE research doc) or ESTIMATE.

## 5. MARK-2 update (2026-12-04)
Section 4 above is SUPERSEDED: conventions.py v2 was rebuilt from MARK-DR1/DR3 + VERIFY-1 (N302:2025 Table 3.1-1,
BABW ch. IV, CROW 2024 sections). Per-value source / verified flag / evidence label live in the registry itself;
`conventions.unverified_report()` enumerates what is still REPORTED-UNVERIFIED or UNKNOWN. See DESIGN_MARK1.md "MARK-2".
