# REG-1 geographic regression corpus (seed, 2026-12-04)
Sources: requirements/source/worldgen-hard-list-1202.md (BNE internal, 2026-12-02) + research/external/dr2/REG-DR1_BeamNG_Earth_State_Review.md (user-supplied Deep Research; public-repo state to ~Nov 30, no GitHub API access; no BNE code run).
RULES: BNE defect statuses are HISTORICAL and possibly STALE (both sources say so); a case is an *invariant to satisfy*, not a claim BNE still fails. BNE is not a model: preserve capabilities, not implementations. Coordinates are NOT in the sources: each case needs a resolved bbox from open data (OSM name search / national registers) before use; never invent coordinates. Test the delivered artifact (validators), not a stand-in. Data licence per country must allow the fetch (see terms registry/VERIFY-1); US/UK/DE/JP/AU cases need new source adapters = later milestones.
Fields: id | hard-list ref | place | invariant (what must hold in the delivered artifact) | data route | priority.

## Tier 1: inside current adapters (NL, NO), do first
| id | ref | place | invariant | data route | prio |
|---|---|---|---|---|---|
| R-NL-1 | A1/A2 | Rotterdam Erasmusbrug (in slice) | deck lands continuous, window gate, approaches not blocked, ground clearance over water/road | have | in progress (REF-3) |
| R-NL-2 | A4 / NL epic | Rotterdam Maastunnel / other immersed tunnels (BNE: "left for separate tracking") | tunnel bore is ONE volumetric owner under water; no water in portals; terrain cut + road + bore consistent | AHN (water non-return), BGT/NWB, OSM | high, needs tunnel milestone |
| R-NL-3 | A6 | Rotterdam rail over/under road (Hef / viaduct class) | rail structure separated from road, deck/ground gaps >= 51 mm, no solid block across road | BGT/OSM | med |
| R-NL-4 | D3 | NL lidar holes / low-lying water (BNE NL epic: flooding, coarse profiles) | no flooded land; DTM holes filled with provenance | AHN | med |
| R-NO-1 | A3 | Bergen tunnel portals (Floyfjell, in slice) | portal lid, no terrain fill in mouth, bore continuous | have | in progress |
| R-NO-2 | A4 | Ryfylke, Aspfjord sub-sea tunnels | tunnel under fjord exists, dry portals, no water in tube | Hoydedata bathy?/NVDB tunnel | high, tunnel milestone |
| R-NO-3 | A1 | Bergen Nonnekloppen/Nygardstangen links, Puddefjordsbroen | reference-line deck generalises beyond Nonnekloppen | have/extend slice | high (REF-3) |
| R-NO-4 | A3 | "Bratenbrua white patches" (name from list; verify place) | no unclassified patches beside portals | NVDB | low |
| R-NO-5 | A8/A9 | Norwegian switchback/mountain road (pick via NVDB) | hairpin geometry from 1 m DTM, wall gaps not continuous | Hoydedata | med |

## Tier 2: need new national adapters (record now, do later)
| id | ref | place | invariant | route | prio |
|---|---|---|---|---|---|
| R-US-1 | A1 | SF-Oakland Bay Bridge; Fort Pitt (Pittsburgh); Miami interchanges; LA Four Level; I-405 deck end step (A2); DC blocked tunnel mouths; NYC FDR; Fort McHenry (A4); Pregerson rail tunnel (A6) | stacked decks keep separate heights, ends continuous, no 0.3 m step, tunnels as single owner | 3DEP + NBI (public domain) | later |
| R-UK-1 | A1 | Almondsbury tri-level | three levels remain distinct | EA lidar OGL | later |
| R-DE-1 | A3/A8 | Hamburg Elbtunnel; Stuttgart tunnel/low arch; McGraw-Graben walls | tunnel under river; clearance vs stone block in lane | state open data | later |
| R-AU-1 | A1/A4 | Perth interchange; Melbourne Burnley / Yarra tunnel | stacked decks; sub-river tunnel | state open data | later |
| R-JP-1 | A1 | Tokyo stacked expressways | continuous multi-level decks | PLATEAU (licence checked) | later |
| R-OTHER | A3/A5/A9 | Malta, Moscow tunnels; Nordschleife deck ends (8 reports at one site); Stelvio hairpins/walls; Hospental short ridge tunnels; BR-381 junction steps | per hard-list sections | various | later |

## Cross-cutting invariants distilled (apply to every case)
1. One owner per drivable face, no runtime reconciliation (BNE_ROADSYS "road surface is master geometry").
2. Deck ends: no step > interim 50 mm landing tolerance on delivered artifact; report distribution.
3. Tunnel = one authoritative volumetric object, one source, not per-cell clipped parts.
4. Grade separation inferred when tags missing must be labelled inferred (provenance), never silently stacked/merged.
5. Lane count/width changes smooth (no abrupt narrowing at bridges); lanes not lost on bridges.
6. Determinism: bit-identical across CPUs, no thread-ordered dicts, cache keys include every input (BNE E2/E3).
7. Terrain under/next to roads: no spikes/humps/trenches at 1 m class sources; sharp steps handled as breaklines (M3-T3 gap).
8. Water: engine-independent geometry (level, channel, bathymetry); not engine workarounds.

## Capability checklist to preserve (REG-DR1 'preserve' list; status vs compiler)
planetary ECEF + local frames (have, GEO-1); origin-independent geotile identity (identity ledger, have); far-field LOD continuity (contract only); living-world metadata (layers kept separate, have contract); lane tags -> markings (MARK-1/2); cached evidence extraction as provenance-bearing observations (PC-1 deck fits, have); pinned input products + manifests (have); invariant tests on final artifact (have); Sentinel-2 cloudless 2023 fallback is CC BY-NC-SA: do NOT use. Unverified in BNE: Overture/OSM disagreement handling (D1), rail grade-sep inference (A6), snow ground cover, sub-sea tunnels.
