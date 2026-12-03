# ADR-identity: the identity ledger is the sole authority for feature IDs (TASK M0-fix, 2026-12-03)

Status: accepted for M0/M1 (PROVISIONAL and reversible, per DECISIONS.md "Undecided"). Addresses review findings
M0-R01, M0-R02 and M0-R05 (reviews/M0-review.md). Labels: DEDUCED unless stated.

## Decision (one authoritative mechanism)
`compiler/identity.py::IdentityLedger` is an append-only, hash-chained, versioned log (`o3e.identity_ledger/1`) of
explicit identity DECISIONS: CREATE, ALIAS, RELEASE_ALIAS, MOVE_ALIAS, SELECT, SPLIT, MERGE, RETIRE, IMPORT.
All identity state is derived by replaying the log through one transition function (validate, then mutate). Live
operations and replay use the same rules, so a rejected request changes nothing in memory or on disk.

- IDs: `f-<authority>-<serial>`. The serial is allocated monotonically from 1 and recorded in the CREATE, SPLIT or
  MERGE event. No content, position, class, tile or source key enters an ID, and serials are never reused.
- Source keys `(source_id, external_key)` are aliases. Each alias is bound to at most one active feature. RETIRE
  releases the feature's aliases. Rebinding a released alias needs an explicit `reuse_released` decision; reconciling
  it otherwise fails with RELEASED_SOURCE_KEY.
- Multi-source features: several aliases may be bound to one feature. A SELECT decision names the alias that provides
  the canonical geometry, and the other observations are recorded as supporting (provenance.json `selection` and
  `role`). If no SELECT names an alias present in the batch, reconciliation fails with UNRESOLVED_MULTI_OBSERVATION
  and nothing is published.
- SPLIT retires the parent and allocates a fresh ID for each child. Every parent alias must be given to exactly one
  child or released. MERGE needs two or more distinct active parents. It retires all of them and allocates one fresh
  ID that takes the union of their aliases, with an optional SELECT.
- Reconciliation (`reconcile`) validates the whole batch before recording anything. Never-seen source keys get CREATE
  decisions in sorted source-key order, never in observation-content order. With `create_unmatched=False` they are
  held instead (UNRESOLVED_NEW_KEYS).
- Reproducibility: replaying the same ledger checkpoint with the same declared inputs gives the same IDs. A fresh
  workspace replays from genesis. Raw observations alone cannot recover identity, and this is deliberate.

## Commit and recovery (one transaction)
Each generation is a release directory holding the products, `manifest.json` and `ledger.json`, the ledger snapshot.
The ledger snapshot is also stored in the CAS, and its digest is in `manifest.identity.ledger`. It is committed by ONE
atomic write of `CURRENT`, a canonical `o3e.current/1` record naming {release dir, manifest digest, ledger digest}
(`compiler/workspace.py`, `build.commit_generation`). The authoritative ledger at startup is the one CURRENT names. If
the CAS copy is missing, the release copy is used. If CURRENT is missing in an initialized workspace
(`state/workspace.json` says so, or releases exist without a pending marker), the compile fails with LEDGER_LOST. It
never starts a silent genesis. `compiler recover --out D --release NAME` explicitly selects a verified release,
whose ledger then becomes authoritative. A malformed CURRENT fails closed: verify reports CORRUPT and compile refuses.
A corrupt release is republished under `<hex>~n`, and the corrupt directory is quarantined only after CURRENT has
moved, so the live path is never removed.

## What it replaces
`identity.Registry` with content-derived IDs (H(namespace, birth observation digest, counter)), UPDATE events,
`state/registry.json` written after CURRENT as a separate transaction, and a missing registry silently treated as
genesis. That replaced design allowed alternate birth observations to change IDs, lost or stale registry windows,
non-atomic SPLIT/MERGE/IMPORT, foreign-alias reassignment and source-key reuse.

## Migration
- No releases have been published. M0/M1 output directories made before this change (old `CURRENT` = bare hex,
  `state/registry.json`) are refused. A malformed CURRENT raises StoreError, and a legacy registry without CURRENT
  raises LEGACY_REGISTRY. Recompile into a fresh output directory. Feature IDs change format once, from `f-<32 hex>`
  to `f-<authority>-<serial>`.
- Where old IDs must be kept, `IdentityLedger.import_legacy(fid, aliases)` records IMPORT decisions that keep the
  opaque legacy ID and its aliases. Legacy IDs can never collide with the serial namespace. A CLI importer for old
  registry files is not implemented, because no consumer needs one yet.
- The schemas `o3e.identity_ledger`, `o3e.current` and `o3e.workspace` are registered in `canon.CURRENT_SCHEMAS`.
  Future versions migrate through `canon.migrate`.

## Failure cases covered (tests: compiler/tests/test_m0_fix.py R01/R02/R05, test_identity_obs, test_crash)
Alternate birth observation gives the same ID. Recovery after updates keeps IDs when non-release state is lost. Lost
CURRENT fails closed. Multi-source SELECT and lineage survive restarts. Invalid SPLIT/MERGE/ALIAS/IMPORT/RETIRE/
reconcile requests are rejected atomically, with the in-memory state and the persisted replay both unchanged. A
three-child split terminates with fresh IDs. Source-key reuse needs a decision. A forged event with a valid hash chain
is rejected on replay. The old registry-kill window no longer exists. An update crash keeps the old generation, and a
restart with different inputs keeps the old IDs. An interrupted repair leaves CURRENT valid. A malformed pointer fails
closed. Without flock, writes are refused. Verify reads one captured generation.

## Residuals (explicit)
- No automatic matching or conflation. ALIAS and SELECT decisions come from the API or curators, and no CLI exists
  for them yet.
- Features missing from a later batch are not retired automatically (retire-on-absence policy is still open).
- A source that recycles a key without retiring it first cannot be detected by the ledger. Adapters must supply keys
  that are never reused, as BGT lokaal_id is.
- Ledger growth is linear in decisions: 850,905 B for 2,949 features on Rotterdam (LOCAL-MEASURED). Compaction or
  checkpointing is future work.
- Durability is qualified for process crashes (SIGKILL tests) on local POSIX filesystems only. Power loss is not
  tested, although directory fsync errors now propagate.
