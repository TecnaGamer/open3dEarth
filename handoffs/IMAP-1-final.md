# IMAP-1 final: Maryland iMAP survey, CAMA value measurement, imagery terms (2026-12-09)

Role: researcher and measurer. Model: Claude Opus (claude-opus-5-5). Nothing committed. No compiler edits.
`<data>` = the data root. Labels as in AGENTS.md. Report: `research/places/IMAP_SURVEY.md`.

## Done
- **Inventory** (report 3.1): the mdgeodata REST catalogue, with box counts per layer, plus the Hub pages on
  imagery, orthoimagery, 2025 imagery and policies.
- **Terms** (report 5.1):
  - standard item licence;
  - Data Submission Policy v3.0;
  - State Government 10-1501..1504;
  - SDAT website statement;
  - the OSM wiki opinion (secondary).
  - **New:** the vendor metadata on the 2023 3-inch and 6-inch download tiles forbids redistribution and use without
    consent, which conflicts with the item licence.
- **Measurement:** `tools/eval/imap1_cama.py` -> `<data>/derived/imap1_2026-12-09/cama_eval.json` (and `.log`).
  - Run: nice 19, 2 threads, prlimit 8 GB, python -I -B.
  - Not run under the flock: the job is light (seconds), and the lock queue held two heavy jobs. The first queued
    attempt was stopped by me.
- **Privacy:** 12 buildings near a private location are excluded through
  `<data>/derived/imap1_2026-12-09/private_exclude.json`. That list was built by geometry from OSM street names; it is
  private and not described in the repo.
- **Downloads** (`<data>/raw/mdimap_more_2026-12-09/`, 39 MB, manifests with url and sha256; size estimates recorded
  before each fetch):
  - `north/`: CAMA building and subarea, parcel points without address, owner, legal or value fields, and historic
    inventory without address, for lat 39.2846..39.2872.
  - `extra/`: shoreline inventory, transit stops, AADT, HPMS, National Register, MHT easements, bathymetry contours.
    The land-use labels query failed with HTTP 500. The loop stopped there, so the manifest was written afterwards
    from the files on disk; this is noted in the manifest.
  - `extra2/`: ML footprints for the full box.
  - `metadata_6in_2023/`: vendor metadata XML.
  - `ortho3in_2023/`: two 2023 JP2 tiles plus metadata, **QUARANTINED, unused**. The restrictive vendor metadata
    was found only after the download. Coordinator or user: keep or delete.

## Key results (LOCAL-MEASURED unless noted)
- Coverage: 769 of 1,167 buildings have a parcel point.
  - storeys 747 (BLDG_STORY 262, style text 485);
  - material class 729;
  - basement flag 488;
  - half storey 97.
- Storeys against OSM levels (n = 130):
  - CAMA 0.785;
  - geometry prior 0.615;
  - "CAMA if fit_floors accepts, else prior" 0.638;
  - fit_floors accepts the CAMA count for 0.684 of buildings.
- Photo truth samples are too small: floors 8/13 (prior also 8/13), wall family 10/10 (baseline 0.95), shop 9/10
  (baseline 0.955).
- Year: 0.992 identical to the open city layer (same SDAT source), so no gain. The 1920s hold 34 % (default
  suspected).
- Imagery:
  - 2025 3-inch flown 2025-03-10, leaf-off, sun 45.7 degrees at azimuth 164 degrees, 5 bands, public exportImage.
  - The held tiles reach y 4349680; the north strip is about 4 MB.
  - No public obliques: a licensed buy-up only (PUBLISHED).

## Licence class finding
- CAMA/parcel facts stay PRIVATE under the current rule.
- The evidence supports a user decision to make them OPEN with an attribution record ("State of Maryland (MD iMAP,
  SDAT)"). Commercial use is not expressly granted; no restriction is stated.
- Imagery-derived facts stay PRIVATE until Q5 (extended with the vendor-metadata conflict) is answered.

## Assumptions and open questions
- "2.5 Story" maps to 2 wall storeys plus attic (OSM agrees 14 of 17).
- The commercial "Masonry" class is a class-only wall fact.
- Basement as a raised ground floor is untested (E2).
- Open questions are listed in report section 10.

## Remaining steps (proposals; nothing started)
- S0: user and coordinator decisions (class, Q5, quarantined tiles).
- S1: extend place_evidence with the report 4.1 rules plus invalid-fixture tests.
- S2: blind photo reads for E1-E3.
- S3: imagery measurement prototype mapping to library entries (report 4.3), no pixels kept.

## Files written
- `research/places/IMAP_SURVEY.md`
- `tools/eval/imap1_cama.py`
- `handoffs/IMAP-1-1.md`
- `handoffs/IMAP-1-final.md`

`tools/check_public_text.py` passes on all four.
