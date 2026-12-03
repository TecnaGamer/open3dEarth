# DESIGN_M0: compiler skeleton (TASK M0)

Status: implemented as a local, replaceable skeleton. Revised by TASK M0-fix (review M0-R01..R08): identity, commit,
ownership gate, numeric boundaries and provenance terms changed; see compiler/ADR-identity.md and section 7. Every technology/format/quantum choice below is a
**PROVISIONAL DEFAULT** (reversible; DECISIONS.md "Undecided" still governs). Labels: DEDUCED unless stated.

## 1. Invariants implemented (from requirements/USER_DIRECTIVE_2026-12-03_implementation.md)
- I-ID: feature identity is opaque, persistent, never recomputed from position, tile, class or source ID;
  external IDs are mappings; update/split/merge/retire keep explicit lineage; assignment is reproducible.
- I-CRD: every coordinate is tied to an explicit frame record (CRS, datum/realization, vertical reference, unit,
  epoch); authoritative positions are globally referenced integers; no absolute float32 anywhere.
- I-OWN: each physical surface patch has exactly one owner feature; overlapping observations from different owners at
  coincident height are rejected; stacked surfaces (same XY, different Z) are kept distinct, never collapsed.
- I-PROV: every feature traces to immutable, content-addressed observations carrying source, version, vintage,
  licence, attribution, processing steps and a kind (OBSERVED / INFERRED / PROCEDURAL / UNKNOWN).
- I-ENG: one authoritative feature set; visual and collision products derive from it independently (neither reads
  the other); engine conventions (glTF Y-up, float32) live only in the exporter.
- I-DET: output = f(declared inputs, tool/config versions); byte-identical across runs and input orderings;
  incremental rebuild recomputes only affected actions; crash leaves the previous complete state or the new one.

## 2. One authoritative mechanism per concern (owner module; what it replaces)
| Concern | Single authority | Replaces |
|---|---|---|
| Identity | `identity.IdentityLedger` (M0-fix; ADR-identity.md): hash-chained log of explicit decisions; opaque `f-<authority>-<serial>` from a monotonic serial in CREATE/SPLIT/MERGE; source keys are aliases; SELECT picks canonical geometry; snapshot committed with each release via CURRENT. | Source IDs / tile IDs / position hashes; the content-derived M0 Registry |
| Coordinates | `coordinates.LocalFrame` record: origin = int64 ECEF quanta, basis = 9 float64 pinned as hex in the fixture. Authoritative position = int64 ECEF (EPSG:4978-like, WGS 84 G2296 label, epoch 2024.0) at q = 2^-17 m (~7.6 um), strict domain abs(k) < 2^40 (abs(x) < 2^23 m). | Ad-hoc float coordinates, absolute float32 |
| Ownership | `ownership.validate()` (v2) over claims (feature -> surface triangles) plus declared `crossing` relations (over, under, min clearance); shared pre-gate INVALID_CLAIM, steep coplanar predicate, per-piece order (see section 7). Status ERROR blocks the release. | Height-per-XY merging; implicit "last writer wins" |
| Provenance | `observations.Observation` (frozen, bytes-backed arrays; id = sha256 of canonical body) + `Provenance` record with resolvable `terms`; `terms.gate` (registry compiler/terms/registry.json + step evidence table); sidecar `provenance.json` with rehashable bodies. | Untracked source attributes |
| Manifest / deps | `build.Builder`: action key = H(action name, builder version, declared input digests, config); CAS blob store; manifest; `CURRENT` pointer. | Timestamp/mtime-based rebuilds |

Why int64 quanta at 2^-17 m (PROVISIONAL): R-015 (LOCAL-MEASURED) shows float32 spacing 0.5 m at ECEF magnitude and
double spacing ~1e-9 m; R-016d/XP-01 (LOCAL-MEASURED) show 2^-17 m with strict endpoints keeps translated orient3d within
127 signed bits (exact int128 predicates possible later) while |k| < 2^40 fits int64 with wide margin. Integers give exact
subtraction and bit-identical serialization. Float64 is used only transiently for offsets inside bounded frames. Exact
predicates are NOT implemented in M0 (ownership uses a 50 mm coincidence tolerance in float64 local-frame coordinates,
the policy value COINCIDE_TOL; DN-C/DN-D open).

Cross-platform rule: the authoritative path uses only integer ops and correctly rounded IEEE +,-,*,/ (numpy elementwise,
no reductions). Transcendentals (sin/cos/atan2) appear only in `coordinates.geodetic_to_ecef`/`frame_from_geodetic`, whose
output is pinned in the fixture as hex. Terrain shapes use polynomials, not exp().

Conversion error bounds (DEDUCED; tested): local->ECEF quanta: <= q/2 per axis + 1e-12 m for offsets < 8192 m;
ECEF quanta -> local: exact integer difference, then <= 4 ulp(offset); round trip <= 7 um. Geodetic<->ECEF (frame tooling
only): round trip <= 1e-6 m for |h| < 10 km (tested on samples incl. poles). Visual export float32 relative to frame origin,
frame extent <= 8192 m: error <= 1 mm (R-015 LOCAL-MEASURED spacing 9.8e-4 m at 8.2 km); tested.

## 3. Output layout (content addressed)
`<out>/cas/sha256/<hh>/<hex>` immutable blobs; `<out>/cache/actions/<key>.json` action results; `<out>/releases/<manifest
sha256>/` = {manifest.json, provenance.json, features.json, ownership.json, visual.glb, collision.o3col};
`<out>/CURRENT` = commit record {release, manifest digest, ledger digest}; each release also holds `ledger.json`;
`<out>/state/workspace.json` = initialization marker; `<out>/runs/last_run.json` (non-authoritative timings, written under the lock).
Manifest has no timestamps/hostnames; it records compiler + Python + numpy versions, adapter id/version, input digests,
frame digest, registry digest (after), observation ids, per-product digest/size/action key/deps.

## 4. Failure cases and handling
| Failure | Handling | Test |
|---|---|---|
| Partial write / kill mid-write | temp file in same dir, fsync, `os.replace`, dir fsync; release dir built in `tmp/` then renamed; `CURRENT` replaced last; registry written after `CURRENT` | SIGKILL at 3 points; every surviving blob re-hashes; rerun equals clean compile |
| Crash then restart | `tmp/` purged under lock; cached actions reused only if blob re-hashes; allocation is deterministic so no duplicate IDs | same |
| Concurrent compiles | `fcntl.flock` on `<out>/.lock` (POSIX only; Windows residual) | second compile refused while locked |
| Reused IDs | registry rejects re-registering/re-allocating any ever-seen ID; duplicate external key in a batch rejected; observation mapping to retired feature without successor rejected | invalid fixture + unit tests |
| Corrupt/truncated registry | hash chain + digest verified on load; failure is an error, never a silent reset | unit test |
| Stale versions | builder/compiler/tool versions in action keys; `verify` compares manifest inputs to current inputs (exit 3 STALE) and re-hashes products (exit 4 CORRUPT) | stale + tamper tests |
| Nondeterministic ordering | observations sorted by id; allocation by sorted birth keys; canonical JSON (sorted keys, ints/strings only, no floats) | shuffled-input byte identity |
| Cross-platform | int + IEEE basic ops only; little-endian explicit dtypes; libm only in pinned frame tooling | single host only (residual) |
| Missing provenance / float32 absolute | rejected at record construction / quantization boundary | invalid fixtures |
| Ledger lost/deleted | (M0-fix) ledger travels with each release + CAS; lost CURRENT in an initialized workspace fails closed (LEDGER_LOST); explicit `recover` | test_m0_fix R01/R05 |
| Undeclared builder input | builders receive only projected fields covered by their action key | provenance-only change skips visual/collision |

## 5. Acceptance criteria (measurable; all exercised by `python3 -I -m unittest discover -s compiler/tests -t .`)
A1 two clean compiles and a shuffled-order compile give identical release hash and identical bytes for every file.
A2 rerun with unchanged inputs: 0 actions executed. Changing one feature's geometry: exactly that feature record +
ownership + visual + collision + features + provenance re-executed, all other feature records skipped. Provenance-only
change: visual and collision skipped. Visual builder version bump: collision skipped.
A3 SIGKILL during blob write, before release rename, before CURRENT update: no corrupt blob/release; CURRENT absent or valid;
rerun yields the clean release hash.
A4 each invalid fixture (double ownership, collapsed stack, float32 absolute, missing provenance, reused external ID)
fails with its specific error; valid fixtures pass. Stale manifest detected (exit 3); tampered product detected (exit 4).
A5 feature IDs unchanged when a feature's geometry changes; split/merge/retire lineage resolves; retired IDs never reused.
A6 visual float32 error <= 1 mm; collision float64 error <= 1e-6 m vs authoritative; collision builds with the visual module
disabled.

Byte identity holds for identical compiler/Python/numpy versions and byte order: those are recorded in the manifest and
in every action key, so a different toolchain yields a different (correctly attributed) release hash.
Identity caveat (DEDUCED): birth_key is a content digest (it includes source ID and geometry digests) used once as an
order-free, reproducible allocation seed; IDs are never recomputed from content afterwards. A random UUID would remove
even that link but breaks reproducible assignment; revisit with WS02 when matching/conflation lands.

## 6. Out of scope / provisional (explicit)
No fusion/conflation (more than one geometry observation per feature is an explicit error), no exact predicates, no real
data, no datum/epoch transformation (frames must match; mismatch is an error), Python triangle-overlap validator is
fixture-scale only (to be replaced by GEOS/Shapely or native code), glTF not checked by Khronos validator (unavailable).
Migration hook `canon.migrate()` is a stub (accepts current version, rejects unknown).

## 7. M0-fix revisions (2026-12-03; review reviews/M0-review.md)
- R01/R02/R05: ADR-identity.md (ledger, atomic decisions, one-commit generation, fail-closed recovery).
- R03 supported geometry domain (fail closed outside): claims are non-empty (m,3,3) float64 finite triangles with 3D
  area > 1e-6 m^2 each (INVALID_CLAIM otherwise). Triangles with |n_z| >= 0.05 use the XY predicate; steeper/vertical
  ones a facing-aware 3D coplanar predicate (same-facing coincident = DOUBLE_OWNERSHIP, back-to-back = allowed).
  Order is classified per overlap piece (scaled validator: per connected intersection part); a category (conflict,
  above, below) counts if its total area > 1e-3 m^2 or >= 1% of the smaller claim; opposite significant orders =
  INCONSISTENT_STACK_ORDER; pieces thinner than 5 mm (2*area/perimeter) are boundary contact. Coverage obligations
  over a declared reconstruction domain and missing-patch detection are NOT implemented (residual).
- R04: domain checked before every narrowing cast (explicit lower/upper compares; int64-min and uint safe); one tie
  policy (half-even on the absolute quantum grid) for quantize_ecef and local_to_ecef_q; inverse checks dtype, shape,
  domain and extent; CRS contracts (SUPPORTED_CRS) and exact frame records; float16/32 scalars in sequences rejected.
  Error budget in coordinates.py docstrings; tested against an exact rational oracle.
- R07: terms registry + evidence gate (terms.py); Observation arrays immutable; provenance.json carries bodies.
- R06 (partial): manifest shape + exact release file set; malformed cache entries are misses; visual default colour
  in config/action key. Per-product dependency descriptors remain opaque action keys (claim narrowed).
- Acceptance criterion A2's "0 actions" and A1 byte identity are unchanged; the release file set gained ledger.json.
