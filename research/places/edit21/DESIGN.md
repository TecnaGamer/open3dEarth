# EDIT-21 design: the sealed window, closed (EDIT-20 review of de66465: 6 findings, owner chose "another full round")

Labels: DEDUCED unless stated. This EXTENDS research/places/edit19/DESIGN.md (R1-R6); it adds no per-endpoint check. Each fix below is a
change to ONE owner of an existing invariant.

## 0. What the review showed about EDIT-19
EDIT-19 verified WHAT THE SESSION SERVES (geometry, manifest identity, one layer scan) but left three holes in WHAT THE COMPILE MAY READ and
WHAT A RELEASE IS: (a) the compile child still bound ops against full source records, so existence, position and `generated` of a
private-zone tree leaked through a success-vs-orphan difference and through the retained ops report; (b) "release" meant "the files the
checks happen to open": companions, accessor bounds and node coverage were not part of the verified object; (c) the identity record had
ambiguities (duplicate names, uncompared fields) and one mutable field (`Seal.release`).

## 1. Owner/invariant table (one owner each)
| Invariant | Owner (function) | What it replaces |
|---|---|---|
| R7 source scope: a compile job binds ONLY records inside the window whose key is not denied; a record outside is exactly as absent as one that never existed | `merge._Scope` (applied in `Ctx.apply_buildings` / `patch_veg`, before `bind`), fed by the job through the layer's acquisition sidecar (`window_scope`: bbox + sha256 of the key list) | the post-hoc key/geometry check being the only line; the pre-check `keep` stays as the SAME rule in the check helper |
| R8 package: the shareable package is exactly `manifest.json`, `features.arrow`, `visual.glb` (`privacy.PACKAGE`). Only these are read, verified, served and retained; a job's store, ops report, ledger and companions are deleted | `Seal._check` + `CompileJobs._run` (drop the whole job dir) | "retain the job directory (CURRENT, products)"; the unused `materials.json` read at startup |
| R9 identity record unambiguous and immutable | `Seal._check` (input names unique; `derived_products`, manifest `frame` record, ops input digest + sidecar compared), `Seal.bind_startup` once, `Verified` per release | `Seal.release` overwritten by each compile; ops input accepted unbound |
| R10 text rule: one regex over NFKC-normalised, control-stripped, case-folded text, boundary = not part of a longer identifier run, applied to the DECODED keys and values | `Denylist.text_denied` / `obj_denied` | raw-text scan with `/` inside the boundary class |
| R11 compile requires a passing check of the same layer sha | `POST /api/compile` runs `check_json(base)` under the check lock before `jobs.start` | pre-check that the browser may skip |
| R12 the page never changes local state from a response it did not validate | `validOps` in `mutate()` and `reloadOps()` | error body treated as a snapshot |

## 2. Why not cut the source FILES (EDIT-19 option D), now measured
The coordinator asked that compile jobs read only window-cut sources. A physically cut copy of the vegetation document has a new sha256, and the
terms registry scopes the Fells sources by digest (`us.usgs.3dep` `products` list: dem1m, lpc_surface, canopy; `us.usgs.3dep-kerb`,
`-shore`: LOCAL-MEASURED by reading compiler/terms/registry.json): `terms.check_product` would refuse the copy (UNKNOWN_TERMS). Registering
cut derivatives is a licence-evidence decision for the owner, not something to do inside a privacy repair. R7 therefore cuts at the first load
point the ops layer controls (before binding and before every derived output of the ops merge: `generated`, report, rebound keys), and the
whole job store is deleted after the package check (R8). Residuals: the child process still READS the full vegetation/OSM files (it must, to
instance trees and build the scene inside the window); other record sources (kerb/shore/deck) are not keyed targets of any op and reach the
output only as geometry, which R3 verifies. The OSM loader already clips every record to the region bbox before the ops binder sees it.

## 3. Failure cases considered
Scope file missing/altered (sha mismatch) -> `OPS_NOT_ENABLED`, the compile fails closed. Job released but sidecar differs from the one the
job wrote -> `check_job` refuses (the scope is part of the sidecar digest, which is part of the scene key and the manifest). A ordinary CLI
compile has no `window_scope` -> byte-identical behaviour. A foreign release started with a layer binding -> `check_startup` compares the
ops input digest with the layer sha the session starts with. Two compiles in a row -> separate `Verified` identities, the startup seal digest
is constant. Reconciliation read refused -> `unknown`, local ops/sha untouched, undo record kept.

## 4. Acceptance (tests in compiler/tests/test_edit21.py, each fail-first against `git archive HEAD` = de66465)
Private tree by exact key through a real compile fails identically to an absent key; compile endpoint refuses without a passing check; job
leaves nothing on disk; seal digest constant across a job; Arrow-only vertex shift refused; accessor bounds from bytes; node/row bijection both
ways; escaped and full-width denied identifiers in GLB metadata, material extras, response and layer bodies; reference boundaries; initial
header gated before write; startup errors never quote a member name; duplicate input names, derived_products and frame record compared;
startup ops bound to the layer; reconciliation read refused leaves the page state untouched.

## 5. Residual risks (stated, not hidden)
The compile child reads full sources (see 2). Homoglyph spellings (Cyrillic letters) are not folded: they do not equal the denied
identifier, so they disclose nothing. Release-hash movement: only `compiler/ops/*.py` changed under compiler/; the digest `ops_merge.code_digest`
(all files in compiler/ops) is part of the manifest only for regions that DECLARE an ops input, so those releases get a new hash; every
region without an ops input keeps its hash (see FINDINGS identity run).
