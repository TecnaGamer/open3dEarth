# REQUIREMENTS (authoritative index)

Detailed per-issue traceability: `requirements/traceability.md` (A1-F10, 46 issues). Source:
`requirements/source/worldgen-hard-list-1202.md`. Status in this project: nothing implemented or verified.

## Foundational requirements (mechanisms undecided; each needs research + ADR)
| ID | Requirement | Main issue IDs | WS |
|---|---|---|---|
| R-ENG | Canonical world independent of any engine; engine compromises only in adapters | B2,C4,F1-F10 | 01,19 |
| R-COH | Physical coherence; single geometry owner per physical surface/volume; no silent overwrite | A1,A2,A3,A5,A8,B6 | 01,03-06 |
| R-3D | True 3D: stacked surfaces, overhangs, underground, cliffs, water volumes; not height-per-xy | A1,A3,A4,A8,B1 | 01,05,06 |
| R-NET | Roads/rail as continuous parametric networks (alignment, banking, width, lanes, junctions, roughness separate) | A1,A2,A5,A7,A9,A11 | 03,04 |
| R-SRC | Provenance, dates, CRS, accuracy, licence, lineage; measured/corroborated/inferred/procedural/unknown; missing != 0; shared-origin sources not independent; corrections layer on stable IDs | D1-D5,B3,C3 | 02,14 |
| R-GLB | Whole planet incl. poles, oceans, antimeridian; domains separate from delivery tiles; tiling/rebase/worker order never change geography | B3,B4,E4 | 15 |
| R-OFF | Offline-first compile; clients download/decode/instantiate/render; retain compact procedural/instanced forms when measured to pay off | E1,E5,E6 | 16-18 |
| R-PRG | Consistent baseline everywhere; better data improves properties locally; inferred details identifiable | D3,B8,C1,C2 | 02,12 |
| R-DYN | Persistent geometry separate from weather/snow/water conditions/traffic/season; snow only from observation | B7,C5 | 13 |
| R-INT | Open documented standards, export and streaming interfaces; no single format assumed sufficient | all F | 19 |
| R-DET | Documented reproducibility contract per subsystem; order/thread/time-independent authoritative decisions; frozen manifests, content addressing, full dependency identity, atomic releases, incremental rebuild, schema vs cache versions | E2,E3,E7,D3 | 16,20 |
| R-ECO | Storage/bandwidth/compute cost measured per environment type; no spending without user permission | E1,E6 | 17 |
| R-LIC | Licensing per source and per product from day one (access, bulk, storage, modify, derive, ML, commercial, redistribute, attribution, share-alike, API, privacy); unclear rights block redistribution | D1,D2,D4,D5 | 14 |
| R-VAL | Publication gated by validation; synthetic ground truth, invalid fixtures, property tests, real references | all | 20 |

## Non-requirements / constraints
- No production implementation until phase gates pass. No technology choices yet (see DECISIONS.md).
- BNE numerics (7 s cold, 500 mph, 30 fps Deck) are historical targets from another project; they are not accepted targets here until the user sets them.
