# ATTR-4: credits of a level's facade facts (2026-12-09)

Extends compiler/DESIGN_ATTR2.md. Code: `compiler/attribution.py`. Tests: `compiler/tests/test_attr4.py`.

## Root invariants
1. Every fact source that a level's applied facade facts cite is credited through exactly one terms record. A source
   with no reviewed mapping fails closed (FACT_SOURCE_UNKNOWN).
2. A distributable NOTICE never lists content that may not be distributed. PRIVATE facts, facts under a record that
   does not grant `redistribute_compiled`, and OPEN facts under a record whose `fact_class` is not OPEN are distribution
   blockers. `distributable=True` (CLI `--distributable`) refuses them (NOT_DISTRIBUTABLE). The status stays BLOCKED.
3. Every byte the NOTICE depends on is pinned: the build report (sha256 in `build_report`), each fact source record
   (`fact_sources[].source_record`), and each upstream sidecar (`sources[].upstream[].sidecar`).
4. The rendered credit lists carry one wording per credit. A wording never loses duty.

## One mechanism per invariant
- Fact source -> record: `fact_sources` in `compiler/terms/attribution.json`, keyed by fact source key, with the
  record id and the sha256 values of the reviewed source records (canonical JSON of the build report's
  `facades.observations.sources[key]`). It replaces the free-text `licence` of those records, which is never parsed.
  The free `source` text of a fact is used only to join facts with their credit entries. Keys come from the fact `ids`.
- Records that only facts use are read from the current registry. Facts are a level build input, not bound to the
  release's pinned registry. A record the release also reads (org.osm@1) stays pinned (TERMS_RECORD_CHANGED).
- Per-fact credits (Mapillary creators) come from `facades.observations.credits[].attribution`. Each is required when
  its record has `attribution_required`. The applied fact count per source text must equal the credit count
  (FACT_CREDITS_INCONSISTENT).
- A report whose `release` is not this release is a blocker (REPORT_RELEASE_MISMATCH). It is not a failure, because
  the Fells Point level 12 was built from release 342b8ba8, whose payloads ATTR-3 found byte-identical to 9aab....
- Aliases: `credit_aliases` maps an exact wording to a canonical wording. The canonical wording must be stated by a
  used record or its rule (ALIAS_UNANCHORED). Chains are refused (RULES_UNREADABLE). The collapsed wording keeps the
  strongest duty. Source, fact and sidecar records keep their own wording in the manifest.

## Failure cases covered (tests)
Unknown key, edited source record, cited key that is not declared, fact with no source id, credit counts off, a
credit for no fact, malformed class, facts without an observations block, a record denying redistribution, a report
of another release, no facts (output identical to no report except `build_report`), input order (identical text),
rerun (identical bytes), an edited upstream sidecar (digest changes), alias demotion, an unanchored alias, an alias
chain.

## Not covered / residual
- Each per-term credit list shows only the record's own wordings and per-fact credits. Sidecar attributions appear
  only in the global lists (unchanged from ATTR-1).
- The fact source records were reviewed for the level 12 build report and the FACT-1 `cama_source()` record only. Other
  levels with differently worded records fail closed until those records are reviewed.
- The release format is unchanged: upstream sidecar bytes are pinned in the NOTICE manifest, not in the release.
