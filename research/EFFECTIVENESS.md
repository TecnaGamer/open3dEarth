# Research effectiveness log (started 2026-12-03; user request; updated by coordinator)
Purpose: learn which agents/tools produce useful research. NOT a productivity score: no word counts, no task counts. Entries are observations with evidence pointers; "n/a" means not observable. Token figures are the harness-reported tokens for the Claude subagent only; Codex work done inside Codex's own runtime is NOT included in them, so they are not comparable across families.

| Task | Agent (family/model) | New relevant technologies or existing implementations found | Primary-source accuracy / citation reliability | Challenged an assumption | Useful finding | Notes / cost |
|---|---|---|---|---|---|---|
| R-003b | Claude Opus (desk + web) | none beyond known literature; found no joint-reconstruction paper (insufficient evidence) | Codex review: memory citations real and correctly scoped; no fabrication | yes (identifiability limits) | moderate; plan section unusable (leakage) | ~141k tokens; review found critical leakage defect |
| R-024/R-024r | Claude Sonnet (web fetch) | many providers; no new category | Codex challenge found a GiB/GB unit error and summariser-fetch figures; fixed after raw refetch | yes (S3 not excluded; R2 not cheapest) | high (cost model reused by XP-04) | ~132k + ~187k tokens; review essential |
| R-016c/d | Claude Opus | n/a (theory) | Codex review found inflated widths (130/173/218) that my own relay repeated; Opus recompute agreed with Codex after correction | yes | high (XP-01 later measured it) | ~175k + ~145k tokens |
| R-014b | Codex (web) | confirmed Mapillary CC BY-SA/ODbL route; ToS needed login (unverifiable) | not yet independently checked | n/a | moderate | Codex tokens n/a |
| R-025, R-026, R-027, R-028 | Claude Sonnet (desk synthesis of repo reports) | ZERO new external technologies; no new sources fetched; PUBLISHED labels inherited | not re-opened by construction | limited | LOW discovery value: restated and reorganised existing reports | ~75-120k tokens each; confirms the user's concern about theory-heavy output |
| T-010, EX-0 | Claude Opus (design) | n/a | n/a | n/a | produced documents that failed Codex review three times on one defect family; EX-0 parked | high review cost, no measurement |
| XP-01 | Codex (implementation) | none external | n/a (own code) | yes (sign agreement is a poor proxy for value recovery) | high: first measurements; coordinator reproduced byte-identical | 8.6 CPU s |
| XP-02 | Codex (implementation) | none external | n/a | yes (blanket DSM-only ambiguity claim; window geometry matters) | high; reproduced identical | 36 CPU s |
| XP-04 | Claude Sonnet (implementation) | none external | n/a | yes (delivery multiple dominates; object size does not change cheapest stack) | high; reproduced | 22 CPU s |
| EXT-001/002/006 | Codex independent (running) | pending | pending | pending | pending | first test of independent discovery; compare with user's external Deep Research runs |

## Observations so far (EVIDENCE-LIMITED; small sample)
- Measurement tasks (XP-01/02/04) produced more decision-relevant information per effort than the document tasks, and all were cheap to reproduce.
- Codex reviews caught substantive defects in Claude-authored work (units, widths, leakage) three times; Claude review of Codex work (R-001e) also found a real defect (circular framing). Cross-family review has paid off; same-family review should not be trusted alone.
- Desk-synthesis tasks that do not fetch new sources add little discovery value.
- Wrapper agents for Codex frequently hand back before the Codex job ends or report "not checked"; the coordinator must read files and reproduce results directly (done for XP-01/02/04).
- Not yet measured: citation accuracy for Codex web research (R-014b), Deep Research tools, cost per finding in money terms.

## EXT-006 Codex (discovery, 2026-12-03)
- New: 20 candidate open datasets with licence/access metadata; no measurements (metadata-only by design).
- Citation accuracy: 3/3 spot-checked primary claims confirmed on the points checked; two licence-to-product inferences (swisstopo per-product, PLATEAU commercial) went beyond what the cited page states. Source table marks all "Partial" access.
- Cost: one agent run; verification 3 cheap fetches. Not independent of any prior agent (new area).

## EXT-001 / EXT-002 Codex (2026-12-03)
- Both discovery-only; found reusable tools (PDAL, GDAL/PROJ, netconvert, Roofer, OSM2World, qc-opendrive, Clothoids, OpenLane-V2). No measurements.
- Citation accuracy: 2 of 3 spot-checked version/licence claims confirmed; SUMO 1.28.0 date unsupported (current is 1.29.0). Overlap between the two reports is not independent confirmation.
- Interim wrapper hand-backs again arrived before files existed; read files directly.
