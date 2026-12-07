# Road widths from the Kartverket point cloud (TERR-3-PW): STOPPED at the licence gate

Status 2026-12-07: **BLOCKED. No point cloud was downloaded, no width was estimated, `tools/eval/pointcloud_width.py` was not written.** The K/P width status in `NVDB_WIDTH_COVERAGE.md` is unchanged (default 6.5 m, ESTIMATE).
Question: may the public Hoydedata point cloud over the Bergen slice (EPSG:25833 -31670,6733100,-30670,6734100) be used to derive road widths, and can it be fetched without account, e-mail or contact? Finding: **no licence that permits it was found, and the documented export route needs an e-mail address.** This is not legal advice.

## 1. Which laser projects cover the slice (LOCAL-MEASURED)
Source: Hoydedata `Prosjekt_DTM` ImageServer footprints (`CATEGORY=1`), point-in-polygon on a 20 m grid. Coverage is of the DTM product footprint; the point cloud footprint is assumed equal (DEDUCED). Project licence: distribution records harvested by data.norge.no (`resource.api.fellesdatakatalog.digdir.no/v1/datasets/<id>`), field `distribution[].license`, LAZ and ZLAS (PUBLISHED).

| project (Hoydedata name) | slice cover | TILGANG | catalogue licence | record id |
|---|---|---|---|---|
| Bergen 10pkt 2026 | 100 % | 1 | no record found | - |
| Bergen 10pkt 2023 | 66 % | 1 | Norge digitalt-lisens | a0b4eef9-d3c3-370d-8475-a50363c9f65c |
| Bergen 10pkt 2022 | 100 % | 1 | Norge digitalt-lisens | ee70e74b-8116-399b-afef-3a8b1947cf8c |
| Bergen 5pkt 2020 | 40 % | 1 | Norge digitalt-lisens | 078a0e33-5a5b-3a5b-959a-cc1e73717bf5 |
| Bergen 10pkt 2016 | 100 % | 1 | Norge digitalt-lisens | 7ca82302-0e4b-3762-bb7d-a1d6098d1eb3 |
| Bergen 5pkt 2016 | 32 % | 1 | Norge digitalt-lisens | 5d5008ac-7ac0-3b4b-a066-ff21a146647a |
| Bergen 5pkt 2015 | 100 % | 1 | no record under that year (two "5pkt 2014" records are Norge digitalt; that they are this project is HYPOTHESIS) | - |
| Bergen 2pkt 2012 | 92 % | 1 | Norge digitalt-lisens | 0e3122ba-5332-3b37-b109-d7a197270e41 |
| Bergen 2pkt 2010 / 2011 | 38 % / 2 % | 1 | no record found | - |

The only Bergen project found with a CC BY 4.0 record, **Bergen 5pkt 2018** (`350ad100-4001-3e06-9ae5-80285ecf1a90`), covers **0 %** of the slice. Bergen 10pkt 2024 (Norge digitalt) also covers 0 %, so DR-1's example record was not the relevant one; its conclusion holds for the projects that do cover the slice.

## 2. Reading the licence
- Norge digitalt-lisens (PUBLISHED, Kartverket licence page, read 2026-12-07 through a summarising fetch tool): mutual use rights between Norge digitalt parties; processing and value-adding listed under internal use by parties and their clients; no grant found to non-parties for derived products. We are not a party (DEDUCED).
- Contrary signals (PUBLISHED): the umbrella record "Hoydedata - laser" (`f297e948-...`) says `noConditionsApply` and "most laser projects are open data, some have access restrictions" via Norge digitalt login; all slice projects have `TILGANG="1"`, which the LaserInnsyn2 app shows to users who are not logged in (LOCAL-MEASURED in the app bundle; meaning "open dataset" is DEDUCED from the login help text). So the files are probably downloadable by the public.
- DEDUCED: public downloadability and a generic umbrella statement do not override a project-specific Norge digitalt licence record. No project-specific open grant covers the slice. Treated as **not permitted**; insufficient evidence to say otherwise.
- Evidence limits: the per-project records are harvested copies; the Geonorge originals tried returned 404, so they may be stale or defaulted by the harvester. The data.norge.no SPARQL and search endpoints returned nothing, so records were found by web search and the list may be incomplete.

## 3. Access route (independent second blocker)
LaserInnsyn2 export (`https://hoydedata.no/LaserInnsyn2/`, bundle `index-Ch9KvXbd.js`) has a required e-mail field and "By registering your email, you agree to ..." (data protection policy) (LOCAL-MEASURED; export not exercised). Using it means sending an identity to an outside service, which agents may not do. No documented direct LAZ/COPC/Atom route was found. The project metadata carries a `POTREE_PATH` (3D viewer tiles); it was not probed, since pulling viewer tiles is not a documented download route and would not change the licence.

## 4. Options for the user (owner actions; agents may not do them)
1. Ask Kartverket (and Bergen kommune, client for 2022) in writing whether the Bergen 10pkt 2022 / 2026 point clouds are open data under CC BY 4.0, and whether widths derived from them may be redistributed. A yes unblocks this task.
2. If satisfied the data is open, order the export with your own e-mail (area = slice, product point cloud, 2022 or 2026) and place the files under `/home/tecnagamer/open3dearth-data/raw/`. This does not by itself settle redistribution.
3. Other width sources: OSM `width` tags (ODbL, LIC-2), a street-class rule with an explicit uncertainty band, or own field measurements. The 1 m DTM/DOM already held (licence discussion: `LICENSING_DECISION_SUMMARY.md` section 2) is likely too coarse for kerb-level width (HYPOTHESIS, not measured).
Note for the licensing owner: the national 1 m DTM/DOM the compiler already uses is a mosaic of laser projects, possibly including these (DEDUCED); its records are CC BY 4.0 / noConditionsApply, and that earlier assessment is not changed here.

## 5. If unblocked: acceptance criteria fixed in advance
Per station and side along NVDB centrelines, value + uncertainty or `NO_ESTIMATE`; labelled DERIVED, never OBSERVED. Validate first on E/F roads with NVDB `Kjorebanebredde` (12.1 % of slice road length, mostly 583 values from the 1990s, so the reference itself is weak) and report error distribution, bias and coverage, then coverage on K/P. E/F roads are wider and better marked than hillside lanes, so E/F error does not transfer to K/P without a K/P check (HYPOTHESIS).

## Evidence
`/home/tecnagamer/open3dearth-data/raw/hoydedata-pc-licence_2026-12-07/` (metadata only; `provenance.json` has URL, retrieval time, bytes, sha256).
