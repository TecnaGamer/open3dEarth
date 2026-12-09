# FACT-1 checkpoint 1: design note (written before code), 2026-12-09

Role: implementer. Model: Claude Opus. Nothing committed. `<data>` = the data root.

## Invariants
1. One mechanism for Maryland CAMA facts: `place_evidence.py facades --md-cama DIR...` replaces the FELLS-1
   PRIVATE `--maryland-parcels` path (that flag now fails closed with a pointer). Source key `md_cama`.
2. A CAMA fact is OPEN only through the terms record `us.md.imap-cama@1` in compiler/terms/registry.json: the producer
   resolves it and refuses to write OPEN facts unless the record exists and carries the user decision (silence on
   commercial use = usable, 2026-12-09). The file-level source record is an object {licence_class OPEN, terms,
   terms_text, attribution}; no free-text `licence` (the facade loader's text test names open licences only; the
   CAMA terms are a custom use limitation, not a named licence). facade.py is not edited (GEN-1 owns it).
3. Private exclusion: `--exclude` is REQUIRED with `--md-cama`. Excluded buildings get no CAMA fact, no unapplied
   record and no conflict entry; parcel points within 1 m of an excluded footprint are dropped before any matching,
   so a neighbour cannot adopt them. Checked again after writing (fail closed).
4. Provenance per fact: ids `md_cama:<layer> OBJECTID n`, `method` = field read (BLDG_STORY | DESCSTYL text |
   BL_DSCSTYL text | DESCCNST | BL_DSCCLSS | use fields), note = vintage (SDATDATE / CAMADATE).
5. Precedence (existing rule kept): OSM levels and photo facts win; CAMA fills gaps. A CAMA floors value that differs
   from an existing floors fact is NOT written; it is listed under top-level `conflicts` (fid, values, sources).
   The eave check stays the generator's own (`fit_floors` refuses a count that does not fit; existing rule).
6. Facts the loader schema has no name for (basement, half_storey, wall_class masonry/frame) go to a top-level
   `unapplied` section with the same fact-record schema (strictly checked by the producer). The loader ignores
   top-level keys other than kind/frame/sources/buildings (tested: same result with and without the sections).
7. Which fact classes are applied in the build is a CLI choice `--cama-apply` decided by validation with bars set
   before scoring: photo agreement >= 0.8 on >= 30 blind-read buildings and not below the majority baseline; else the
   class goes to `unapplied` with label INFERRED.

## Failure cases
Duplicate records across south/north pulls (dedupe OBJECTID); parking-space points; mixed majorities (< 60 %: no
fact); ".5" storeys (floor + half_storey); style text without storeys; storeys 0 or > 60; points in an excluded
footprint; base file of another frame (fail); base file with old md_parcels facts (dropped, counted).

## Progress (checkpoint at ~36 tool calls)
- Done: place_evidence.py CAMA path (cama_source, load_cama, cama_facts, check_cama_record, merge_cama, _exclusion,
  _check_exclusion; --md-cama/--exclude/--base-observations/--cama-apply/--cama-validated; --maryland-parcels refused);
  registry.json + attribution.json records us.md.imap-cama@1 (OPEN by decision) and us.md.imap-imagery-2023@1
  (EXCLUDED); compiler/tests/test_fact1.py 11 OK, HEAD tree 11 errors (`<data>/build/tmp/fact1/failfirst_base.txt`).
- Run: `<data>/derived/fact1_2026-12-09/obs_all_applied.json` (base FELLS-6 file, all three facts applied; 769
  buildings with CAMA, 611 floors applied, 31 floor conflicts, 320 old md_parcels facts dropped; 12 excluded).
- Blind photo sample: `<data>/build/tmp/fact1/select_photos.py` -> `<data>/derived/fact1_2026-12-09/photos/`
  (45 buildings, values never printed). Next: read photos -> photo_reads.json, then score, then final apply set,
  rebuild level o3e_fellspoint_8 into <data>/out/fact1, check --obstruction, Rotterdam demo35 identity.
