# NVDB observed road widths for the Bergen slice (TERR-3-W)

Task TERR-3-W (measurement only; no compiler, policy or release change). Question: does NVDB hold OBSERVED carriageway widths for the Bergen slice roads, replacing the default `lanes(2)x3250mm` = 6.5 m (`width_rule`, ESTIMATE, not a survey)?
Short answer: **no for the roads that matter.** The 105 municipal (`K`) and 95 private (`P`) road features (11.2 km) have **0 %** coverage by any NVDB width object, including every one of the worst TERR-3a over-limit streets (Forskjonnelsen, Fjellveien, Ovre Kalfarlien, Byfjellene, Ole Irgens' vei). Widths exist only on state/county roads (E/R/F), which carry 2.5 % of the TERR-3a over-limit area.

Labels: PUBLISHED (NVDB catalogue/OpenAPI text), LOCAL-MEASURED (computed here from the files named), DEDUCED, HYPOTHESIS. Everything below was re-verified against the live API; the Deep Research report DR-1 was used only as a pointer.

## 1. Data, provenance, reproduction

- Acquisition: `tools/acquire/nvdb_width.py --out /home/tecnagamer/open3dearth-data/raw/nvdb_width_2026-12-06` (own empty directory; 34 requests, 3.0 MB; no account, no key, `X-Client` header only; 1 s between requests). Sidecar `provenance.json` there: URL, retrieval UTC (2026-12-06T23:27Z), selected response headers, bytes, sha256 per file, licence. Responses were only parsed as JSON.
- Analysis: `tools/eval/nvdb_width_coverage.py` (`nice -n 19 $PY -I -B`, read only, no network); full output `/home/tecnagamer/open3dearth-data/out/terr3w/nvdb_width_coverage.{md,json}`.
- Release/frames: Bergen release `a538dbd8...` (the one TERR-3a analysed, `out/reg3/ber`), slice bbox EPSG:25833 (-31670, 6733100, -30670, 6734100) = 1 km2; the raw NVDB segment file used is the release's digest-bound input (sha256 `53a72ef8...`, match verified by the script). 439 of the release's 697 `road` features have an NVDB segment (20.49 km clipped to the bbox, same as TERR-3a's 439 / 22.3 km source-centreline length incl. outside parts).
- API facts (PUBLISHED, from the live service): data `GET /vegobjekter/{typeId}?kartutsnitt=minx,miny,maxx,maxy&srid=EPSG_5973&inkluder=metadata,egenskaper,lokasjon&antall=..` (also `/api/v4/vegobjekter/{id}` in the OpenAPI document `/api-docs/vegobjekter`, `info.version v4`); definitions `GET /datakatalog/api/v1/vegobjekttyper/{id}` (catalogue 2.46, id 1041, 2026-10-18); `/vegobjekter/{id}/statistikk`. `X-Client` is mandatory (HTTP 400 otherwise). Data responses carry no version header; the only version signals are OpenAPI v4 and the catalogue version. `kartutsnitt` compares object bounding boxes (long objects can lie mostly outside the slice).
- Licence: the project records NLOD 2.0; the Les API OpenAPI document states `info.license = NLOD 1.0` (https://data.norge.no/nlod/no/1.0). Discrepancy recorded in the sidecar, not resolved here (DATA_LICENSING owner should confirm; both require attribution, "Contains data from NVDB, Statens vegvesen").
- Corrections to DR-1: the 5556 attribute is named `Kjorebanebredde` (not "Kjorebane bredde"); 583 states in its own catalogue description that it is "historisk", contains much outdated data, that 838 should be used instead, and that 583 is only recommended where no 838 exists. 838 has no `Malemetode`; its provenance fields are `Grunnlag` (9534), `Datafangstmetode FKB` (9535), `Dato grunnlagsdata eldste/nyeste` (9533/13098), `Noyaktighet grunnlagsdata` (9539, cm), `Beregningsinfo` (9540).

## 2. Q1: width object types and attributes (PUBLISHED definitions, populated counts LOCAL-MEASURED)

| type | name | role | attributes used (id) | in slice bbox |
|---|---|---|---|---|
| 838 | Vegbredde, beregnet | width computed from FKB / pavement-condition base data | Kjorebanebredde 9800 (+min 9801/max 9799), Dekkebredde 9537 (+min/max/median/normal), Vegbredde 9797 (+min/max), shoulder widths 12578-12581 | 408 objects (21.7 km whole-object length) |
| 583 | Vegbredde, historisk | registered widths, 1990-2011, flagged outdated in the catalogue | Kjorebanebredde 5556 ("sum of carriageway widths, mid of edge markings"), Dekkebredde 5555, Vegbredde totalt 5264, Malemetode 5262, Dataopprinnelse 5261, Dato registrert 5260 | 26 objects (102 km whole-object length) |
| 293 | Breddemaling | measured width as daughter of another object (`Bredde, start/slutt` 1705/7565) | not a carriageway width (no parent link followed) | 23 objects, not used |
| 982 / 647 | Tilstandsindikator dekkebredde / Statistikk vegbredde | derived indicators | no new width source | 30 / 64 objects, not used |

Populated attributes per category (LOCAL-MEASURED, objects whose bbox intersects the slice):

| type | vegkategori | objects | Kjorebane | Dekke | Vegbredde |
|---|---|---|---|---|---|
| 838 | E | 49 | 11 | 49 | 35 |
| 838 | F | 358 | 0 | 358 | 0 |
| 838 | R | 1 | 0 | 1 | 0 |
| 583 | E | 17 | 15 | 16 | 15 |
| 583 | F | 6 | 4 | 6 | 4 |
| 583 | R | 3 | 0 | 3 | 0 |

No `K` or `P` object exists in either type in the slice. 838 carries `Dekkebredde` on every object but `Kjorebanebredde` on only 11 of 408 (2.7 %). Municipality-wide (kommune 4601, statistics endpoint): 838 = 56 739 objects / 1 322 km; **838 with `vegsystemreferanse=KV` = 236 objects / 2.3 km**; 583 = 1 218 objects / 3 111 km, 583 KV = 39 objects / 109 km (none in the slice). Municipal roads are essentially absent from 838 (LOCAL-MEASURED).

## 3. Q2: coverage of the slice road features (length-weighted, LOCAL-MEASURED)

Projection (the only link mechanism): a release road feature owns one NVDB segment (`external_keys no.nvdb.vegnett` = `referanse`, with `veglenkesekvensid` and positions [s0, s1]). A width object carries `lokasjon.stedfestinger` = intervals on veglenkesekvenser (all with empty lane list, i.e. whole road, no direction filter). Position overlap on the same `veglenkesekvensid` gives the covered share of the segment (length proportional to position, DEDUCED; exact where fully covered); overlapping objects are averaged per elementary piece. No geometry or buffering is involved, so no nearest-line mismatch is possible.

| group | features | length km | % 838 Kjorebane | % 838 Dekke | % 583 Kjorebane | % 583 Dekke | % observed carriageway (838 else 583) | % any width attr | over-limit m2 | over-limit m2 on features with >=50 % observed carriageway |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | 439 | 20.49 | 3.6 | 19.9 | 12.1 | 13.9 | 12.1 | 22.5 | 23 472 | 577 |
| K municipal | 105 | 6.31 | 0 | 0 | 0 | 0 | 0 | 0 | 11 967 | 0 |
| P private | 95 | 4.86 | 0 | 0 | 0 | 0 | 0 | 0 | 10 190 | 0 |
| E state (Europaveg) | 108 | 5.57 | 13.3 | 43.9 | 24.5 | 25.5 | 24.5 | 49.2 | 1 121 | 419 |
| F county | 129 | 3.71 | 0 | 44.1 | 30.2 | 38.7 | 30.2 | 50.4 | 180 | 158 |
| R state (Riksveg) | 2 | 0.04 | 0 | 0 | 0 | 0 | 0 | 0 | 14 | 0 |
| Enkel bilveg (all categories) | 265 | 14.99 | 4.9 | 24.5 | 15.0 | 17.1 | 15.0 | 26.0 | 22 641 | 331 |
| Kanalisert veg | 144 | 3.21 | 0 | 0 | 0 | 0 | 0 | 0 | 28 | 0 |
| Rampe | 30 | 2.29 | 0 | 18.1 | 10.6 | 12.9 | 10.6 | 31.0 | 802 | 247 |

By category x type: `K / Enkel bilveg` 98 features, 6.24 km, 0 %, over-limit 11 967 m2 (50.0 % of all over-limit area); `P / Enkel bilveg` 84 features, 4.76 km, 0 %, 10 188 m2 (42.6 %). `E / Enkel bilveg` 98.2 % any width but only 54.3 % observed carriageway; `F / Enkel bilveg` 97.1 % any, 58.2 % carriageway. 2.5 % of TERR-3a over-limit area (577 of 23 472 m2) lies on features with >= 50 % observed carriageway width; 3.4 % (793 m2) with any width attribute (`Dekke`/`Vegbredde` included). By detaljniva: "Vegtrase og kjorebane" 17.19 km 14.5 %, "Kjorebane" 2.95 km 0 %, "Kjorefelt" 0.36 km 0 %.
Note (DEDUCED): `P` features are private roads (`PV...`), `K` municipal (`KV...`); NVDB's width products simply do not register them in this slice.

## 4. Q3: width distribution vs the 6.5 m default (observed values exist only for E/F/R roads)

Per feature with >= 50 % coverage; length-weighted quantiles (LOCAL-MEASURED):

| quantity | features | length km | median | p5 | p95 | min | max | count < 4 m | count > 6.5 m | median obs / feature default |
|---|---|---|---|---|---|---|---|---|---|---|
| 583 Kjorebanebredde | 39 | 2.48 | 7.37 | 7.20 | 16.7 | 4.1 | 22.4 | 0 | 37 | 1.14 |
| 838 Kjorebanebredde | 2 | 0.74 | 7.09 | 7.09 | 8.44 | 7.09 | 8.44 | 0 | 2 | 1.19 |
| 838 Dekkebredde (pavement, incl. paved shoulder) | 72 | 3.88 | 8.09 | 6.04 | 14.21 | 5.44 | 15.81 | 0 | 64 | 1.29 |
| 838 Vegbredde (incl. shoulders) | 22 | 1.94 | 9.65 | 6.85 | 14.96 | 6.85 | 15.81 | 0 | 22 | 1.60 |
| 583 Dekkebredde | 47 | 2.85 | 9.07 | 7.90 | 17.3 | 4.1 | 24.8 | 0 | 44 | 1.25 |

Observed widths are all on trunk/county roads (E39/E16/FV585/FV5332...); they exceed 6.5 m. This is **no evidence about the hillside municipal streets** (HYPOTHESIS only: those are likely narrower than 6.5 m, per TERR-3a offset analysis where over-limit area sits 2-4 m from the centreline, but NVDB cannot confirm it).

Semantics and quality (PUBLISHED catalogue + LOCAL-MEASURED counts over objects linked to slice road features):
- 838 `Kjorebanebredde` = total carriageway width, derived from FKB; `Dekkebredde` = pavement width excluding physical dividers (includes asphalted shoulder); `Vegbredde` includes shoulders. Only `Kjorebanebredde` is a carriageway width. 389 linked 838 objects: Grunnlag FKB 389; startdato 2025 (357), 2022 (27), 2015 (5); accuracy of the base data (cm): 18 (12), 25 (9), 54 (9), 200 (2), missing (357). Objects are short (median 5 m, max 101 m; 71 under 5 m), many per road (58 features have several).
- 583 (20 linked objects): 15 are "Generert fra Tverrprofilobjektet (ID 528)" registered 1993-1998 (28-33 years old), 3 "Overfort fra PMS/Dekke" (a pavement width), 1 "Malt i kart/ortofoto" (2009); `Malemetode` populated on 1 of 20. Treat as historical, low confidence, no stated accuracy.
- Equal-weight averaging of overlapping objects, segment values are means; per-object and per-segment min/max are kept in the JSON output.

## 5. Q4: worst TERR-3a clusters

Result of the linear-reference join AND of an independent bbox-free probe (`veglenkesekvens=<ids>` of each street, types 583 and 838; control sequence 805748 (FV585) returns 21 / 800 objects, so the filter works):

| cluster / street | over-limit m2 (TERR-3a) | NVDB width objects found |
|---|---|---|
| C1 Forskjonnelsen (755468, 755469, 761855-7, 3716491) | 4 177 | **0** (583: 0, 838: 0) |
| C1 Fjellveien (755456, 761813-6, 802427) | 3 846 | **0** |
| C1 Ovre Kalfarlien (756417-9, 762727-8) | 2 812 | **0** |
| C2 Byfjellene (772261, 772267; `P`) | 2 560 | **0** |
| C7 Ole Irgens' vei (755997, 762332-3) | 1 455 | **0** |
| C3 Kalfarveien / Seiersbjerget | 1 809 | partial (FV585 part only), 19 m2 of cluster over-limit area on features with observed carriageway |
| C4 / C8 / C9 Sotraveien, Fjosangerveien, Asaneveien (E/R) | 628 / 242 / 213 | present on state-road features (419 / 275 / 419 m2 of the street-level over-limit area on features with >= 50 % observed carriageway); these clusters are the NVDB-Z vs DTM structure mismatch (TERR-3a), not width |

Per-street segment tables: `/home/tecnagamer/open3dearth-data/out/terr3w/nvdb_width_coverage.md` section "worst streets". Cluster-level numbers are per named street in the TERR-3a cluster table (cluster 1 is a merged 75-feature district; all 33 over-limit features of its three named streets, 10 836 m2, have 0 observed width).

## 6. Q5: recommendation for TERR-3 S0 provenance

- **Usable as OBSERVED-width provenance: PARTIAL, and not for the problem.** 12.1 % of the slice road length (E/F/R trunk and county roads, 2.5 % of the over-limit area) has an observed carriageway width; **0 % on municipal and private roads, the K and P features hold 22 157 of 23 472 m2 (94.4 %) of the linked over-limit area, including clusters 1, 2 and 7**. NVDB cannot replace the 6.5 m default where TERR-3a needs it. The default must stay INFERRED/ESTIMATE for K/P and for every road with no object.
- Fallback ordering (per feature, from the per-segment linking above; each tier carries its own provenance and tolerance; the choice of a tier is the TERR-3 design owner's):
  1. 583 or 838 `Kjorebanebredde` with >= ~50 % coverage and (583) a stated `Dataopprinnelse` (OBSERVED for 838 base-data accuracy 18-54 cm; 583 "historical", weaker). Prefer 838 when both exist, per the catalogue.
  2. 838 `Dekkebredde` (pavement, includes paved shoulders: an upper bound on carriageway, label DERIVED, subtract `Skulderbredde asfalt` 12578/12579 where populated) and 583 `Dekkebredde`; do not mix with tier 1.
  3. Default `lanes(n)x3250mm` (INFERRED/ESTIMATE; unchanged).
  The fidelity validator's "NOT_CHECKED: delivered widths ESTIMATE" status stays correct for K/P.
- What a reviewer should not assume: that FKB-derived 838 will fill municipal roads (it does not in 2026-12 for Bergen KV: 2.3 km), or that 583 values from 1993-1998 cross-sections still describe the pavement.
- For the K/P hillside streets another source is needed (not measured here; DEDUCED candidates): FKB-Veg edge lines (DR-1 notes redistribution rights are unclear for Bergen), OSM `width`/`lanes` tags (ODbL, project LIC-2 question), point cloud / DTM-DOM curb detection (licence per DR-1 unclear), or a design rule (street class, min crown width) with an explicit uncertainty band. TERR-3 S0 should therefore record `width_source` in {`nvdb_838_kjorebane`, `nvdb_583_kjorebane`, `nvdb_838_dekke_upper_bound`, `default_lanes`} and must not claim OBSERVED for the last.
- Caveats: coverage uses 1 km2 slice only (Bergen centre); objects older than the 2026-12-06 retrieval are not versioned (only current versions; `sluttdato` objects dropped); linear-position-to-length proportionality is DEDUCED; Byfjellene and some Forskjonnelsen/Fjellveien branches are `P` (private) in the NVDB vegnett, so even a future municipal registration may not cover them.
