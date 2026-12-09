# FACT-1 final: Maryland CAMA facts as OPEN observation facts, blind photo check, level o3e_fellspoint_8 (2026-12-09)

Role: implementer. Model: Claude Opus. Nothing committed. No GPU. Nothing copied to ~/bnge-tests. facade.py and
facade_tex.py were not edited (GEN-1). `<data>` = the data root. Labels as in AGENTS.md. Design note (written before
the code): handoffs/FACT-1-1.md; pointer DESIGN.md 15.10. The level is a private local build: it contains PRIVATE
photo facts. Nothing private is in the repository.

## 1. Terms records (compiler/terms/registry.json, attribution.json)
- `us.md.imap-cama@1`:
  - licence_id `LicenseRef-MD-iMAP-Use-Limitation`; fact_class OPEN.
  - `terms_text` is the Use Limitation exactly as IMAP-1 quoted it. The ellipsis is IMAP-1's.
  - `commercial_use`: "not mentioned".
  - `decision`: the user decision of 2026-12-09 (silence = usable, State of Maryland credit). The record links
    to requirements/USER_DIRECTIVE_2026-12-09_decisions.md.
  - Credit: "State of Maryland (MD iMAP, SDAT, MDP)".
  - The scope excludes owner, address, value and sale fields, and all imagery.
  - Its attribution rule carries the unresolved item MD_IMAP_COMMERCIAL_SILENT.
- `us.md.imap-imagery-2023@1`:
  - fact_class EXCLUDED. It records the Sanborn vendor-metadata restriction (accconst/useconst text).
  - Other imagery vintages stay PRIVATE until Q5 is answered.
- Not touched: the ownership gate, policy thresholds, and the facade loader rules.
- Tests: test_attr1 25, test_rev4 29 and test_evidence 7 all OK with the new records
  (`<data>/build/tmp/fact1/tests_related.txt`).

## 2. Mechanism (tools/beamng/place_evidence.py; replaces the FELLS-1 PRIVATE md_parcels path)
- `facades --md-cama DIR... --exclude <private list> [--base-observations F] [--cama-apply ..] [--cama-validated ..]`.
- Input: parcel points (deduplicated across the south and north pulls) are joined to CAMA building records by
  account. Parking-space points are dropped.
- Majority rule: at least 60 %, as in FELLS-1.
- Facts and the fields they come from:
  - floors: BLDG_STORY, else the "N Story" text in DESCSTYL / BL_DSCSTYL. A ".5" value gives floor(N) plus
    `half_storey`.
  - basement: the text "With Basement".
  - wall: DESCCNST, mapped to brick / render / concrete. Frame and masonry (from BL_DSCCLSS) become `wall_class`.
  - shop: the use fields.
- Every fact carries:
  - ids `md_cama:<layer> OBJECTID n`;
  - `method` (the field read);
  - a note with the vintage (SDAT / CAMA 2026AUG) and the terms id.
- OPEN class:
  - The file source record is an object {licence_class OPEN, terms, terms_text, decision, attribution} with no
    free `licence` text.
  - The facade loader's text test only recognises named open licences, and the CAMA terms are not one. A record
    object without licence text is judged by its class (DEMO-REV3 code).
  - The producer builds that record only from the registry entry and fails closed without it (tested).
  - Proposal for the facade owner (not done): resolve `terms` in the registry inside `_open_source`.
- Precedence: OSM levels and photo facts win; CAMA fills gaps.
  - A differing CAMA value is not applied; it is listed under top-level `conflicts`. Painted brick counts as
    brick, not as a conflict.
  - Eave conflicts follow the existing rule: `fit_floors` refuses a count that does not fit the eave, and the
    fact is then not recorded.
- Facts the loader has no name for, and classes not in `--cama-apply`, go to top-level `unapplied`. They use the
  same strict schema (`check_cama_record`). The loader ignores these keys (tested equal).
- Exclusion:
  - `--exclude` is required.
  - Parcel points within 1 m of an excluded footprint are dropped before matching.
  - After writing, a check fails closed if an excluded building has any CAMA fact, unapplied record or conflict.
  - The IMAP-1 list (12 buildings, PLACE-3 ids) was carried to the PIER-1 release by OSM key:
    `<data>/derived/fact1_2026-12-09/private_exclude_pier1.json`, via `<data>/build/tmp/fact1/map_exclude.py`.

## 3. Tests (compiler/tests/test_fact1.py, 11 OK)
- Rules:
  - BLDG_STORY takes priority over the style text;
  - 2.5 storeys gives 2 plus half_storey;
  - "2 1/2" is parsed;
  - a 50/50 split gives no fact;
  - parking spaces are ignored;
  - commercial Masonry and Frame become wall_class.
- Exclusion: a point inside the excluded footprint, and a neighbour's point within 1 m of it, reach no one. The
  document check rejects facts, unapplied records and conflicts on an excluded building.
- Fail closed:
  - 14 invalid records are refused;
  - 4 corrupted registries are refused;
  - an undeclared or PRIVATE source is not OPEN;
  - the old `--maryland-parcels` flag and a non-loader apply name are refused.
- Loader checks:
  - `--facade-observations-open-only` keeps the CAMA facts;
  - the result is identical with and without `unapplied` / `conflicts`.
- Merge: OSM kept, conflict listed, gaps filled.
- Fail-first: on a HEAD archive the module fails all 11 tests (11 errors, the new functions and records are
  missing): `<data>/build/tmp/fact1/failfirst_base.txt`.

## 4. Blind photo validation of floors (LOCAL-MEASURED; bar fixed before scoring: >= 0.8 on >= 30 reads)
- Method:
  - `select_photos.py` picks Mapillary photos where a CAMA-covered building lies 6-25 m away. The building's front
    part must sit inside the image (about 66 deg FOV assumed) and be the first building hit on the mid ray.
  - Buildings already photo-read and excluded buildings are left out.
  - Yellow lines mark the target; the selection never prints CAMA values.
  - 119 photos looked at, 51 readable reads, all made before any CAMA value was seen
    (`photo_reads_round{1,2,3}.json`).
- Scores (`score_reads.py` -> `<data>/derived/fact1_2026-12-09/photo_score.json`):

  | Set | n | CAMA exact | Geometry prior | OSM levels | Within 1 storey (CAMA) |
  |---|---|---|---|---|---|
  | All reads | 51 | **0.647** | 0.588 | 13/15 | 0.902 |
  | High/medium confidence | 28 | **0.821** | 0.679 | 8/8 | 0.964 |

- Effective build rule (CAMA where fit_floors accepts it, else the prior): 0.608 on all reads, 0.75 on
  high/medium.
- By field: BLDG_STORY 0.583 (n 36); style text 0.80 (n 15), 1.0 on high/medium (n 8). This split was chosen after
  scoring, so it is a HYPOTHESIS for a new test.
- Most errors are CAMA 2 where the photo shows 3 (7 cases), or CAMA 1 where it shows 3 (3).
- Half storey: no read building had a CAMA half storey; 5 dormers were seen. Untested.
- **Verdict: the 0.8 bar is NOT met.**
  - All reads: 0.647.
  - High/medium reach 0.821 but n = 28 < 30.
  - My low-confidence reads are noisy: targets are uncertain in street views.
- CAMA beats the geometry prior in both sets (+6 and +14 points).
- Safe to ship as OBSERVED: none.
  - floors: INFERRED (better than the prior it replaces).
  - wall: INFERRED (IMAP-1 sample 10/10 against a 0.95 baseline, n < 30).
  - shop: INFERRED and not applied (IMAP-1 9/10, below its 0.955 baseline).
  - basement, half_storey, wall_class: not validated; recorded under `unapplied` only.
- Code default `CAMA_APPLY_DEFAULT = ()`.

## 5. Level o3e_fellspoint_8 (`<data>/out/fact1/beamng/`, script `<data>/build/tmp/fact1/run_fact1.sh`)
- Inputs:
  - PIER-1 release 342b8ba8 and PIER-1 flags (FELLS-8 set, PIER-1 shapes 7196a55b), `--level o3e_fellspoint_8`.
  - Facts: `<data>/derived/fact1_2026-12-09/facade_observations.json` (sha256 982ce78c...9df7). That is the
    FELLS-6 file minus its 320 md_parcels facts, plus CAMA `--cama-apply floors,wall`.
  - All CAMA facts are labelled INFERRED. Applying them is a deliberate opt-in for this requested demo, not a
    pass of the bar.
- File counts: 769 buildings with CAMA records; 611 floors and 397 walls applied; 31 floor conflicts kept the
  OSM or photo value; 1 shop conflict.
- Exclusion check in the level: 0 excluded buildings carry CAMA facts or records; no md_parcels facts remain.
- Build: exit 0; 25 tiles; 2,280,227 visual and 438,320 collision triangles (the same collision count as PIER-1).
- `run.py check --obstruction`: exit 0, pass; 3 wheel lines with 0 gaps (max |dz| 0.0213 m).
- `check --zip`: ok, level identity ok. Zip sha256 51b9f8c4...0938.
- Effects against the PIER-1 level (`<data>/build/tmp/fact1/effects.json`):
  - Facts used in the level: CAMA floors 377 (the other 234 were refused by fit_floors against the eave) and
    CAMA walls 397.
  - **Storey counts changed on only 5 buildings** (3->4 x2, 2->3 x2, 4->3), all from "fitted to eave" to CAMA.
    Most accepted CAMA counts equal the old fit or the old PRIVATE md_parcels count.
  - **Wall palette changed on 145 buildings.** The CAMA wall fact is class-only ("brick"), so the family redraws
    within the brick class. Most changes are brick hue swaps (salmon / redbrown / orange to red, and so on). About
    40 moved between plain and painted brick (for example redbrown -> painted white, painted green -> red).
  - Buildings with PRIVATE facts: 306 -> 31. The CAMA facts are now OPEN.
- What looks worse or is unproven:
  1. The 145 wall swaps are random redraws, not measured colours. The painted <-> plain moves are not evidence
     based: CAMA "Brick" does not say whether the brick is painted.
  2. 234 CAMA floor counts are silently refused by the eave fit (existing rule). Neither side is checked.
  3. The README credit for the CAMA facts says "no licence field in the facts" (no free licence text). The README
     also has a generic line about facts "read by eye from photos". Both are facade-owner items.
- Not seen in the game; no renders made.

## 6. Identity
- Rotterdam demo35 flag set from the working tree vs `<data>/out/fells8_ident/rot_new`: see section 8.
- My changes do not touch adapter code. The registry is read only for a release's own terms.

## 7. Files
- Modified: tools/beamng/place_evidence.py, compiler/terms/registry.json, compiler/terms/attribution.json,
  compiler/adapters/beamng/DESIGN.md (15.10).
- New: compiler/tests/test_fact1.py, handoffs/FACT-1-1.md, this file.
- Private (in `<data>` only): `derived/fact1_2026-12-09/` (exclusion map, observation files, photo samples and
  reads, scores) and `build/tmp/fact1/` (scripts, logs).
- `tools/check_public_text.py` is clean on every repo file I wrote.

## 8. Rotterdam result
- The demo35 flag set, built from the working tree (which includes GEN-1's uncommitted facade.py), is byte-identical
  to `<data>/out/fells8_ident/rot_new` (HEAD-equal code).
  - `diff -rq` is EMPTY: `<data>/build/tmp/fact1/ident_rot.txt`.
  - Build: exit 0, references ok, route pass.
  - Output `<data>/out/fact1_ident/rot_new` can be deleted.
- The full repository suite was not run.
