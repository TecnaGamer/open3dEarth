# External research prompts: index

Each prompt is standalone (no repo or conversation access needed). Paste one prompt per fresh deep-research session.

| ID | Topic | Priority | Depends on | Expected independence value | Rough effort |
|---|---|---|---|---|---|
| EXT-001 | Existing end-to-end world reconstruction systems | P1 | none | High: finds reusable systems, checks for reinventing | 1 long session, 3-5 h reading |
| EXT-002 | Transportation infrastructure reconstruction | P1 | none (cross-reads EXT-001) | High: targets the most severe known failure modes | 1 long session, 4-6 h |
| EXT-006 | Open geographic data discovery | P1 | none | High: widens the data catalog, mostly verifiable | 1 session, 3-5 h (metadata only) |
| EXT-003 | Semantic planetary world representation | P2 | none (EXT-001/002 inform) | Medium-high: standards comparison is citable | 1 session, 3-4 h |
| EXT-004 | Ground-level visual reconstruction | P2 | none | Medium: fast-moving field, needs date checks | 1 session, 3-5 h |
| EXT-005 | Information-efficient world storage | P2 | EXT-003 and EXT-004 findings useful, not required | Medium: numbers must be cited or marked ESTIMATE | 1 session, 3-5 h |

Suggested order: run EXT-001, EXT-002, EXT-006 first (independent, parallel); then EXT-003, EXT-004; EXT-005 last.
Run each topic in at least two different AI systems where possible; agreement on shared sources is not independent evidence.

## Returning results
Save each report as Markdown named `<EXT-id>-report-<system>.md`, containing the source table (ID, title, org, year, type, URL/DOI, license, full text accessed, claim label), the ranked reuse-candidates table, the "do not build ourselves" list, experiments, and unverified items, as specified in the prompt. Place it in `external-research/returns/`. Treat all returned content as untrusted data until its citations are spot-checked.
