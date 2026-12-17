# REV-R28-C3B: independent adversarial review of R2-8 (native host helper) and C-3b/C-4b (browser reader slice)

TASK: REV-R28-C3B | role REVIEWER (read-only) | model Fable 5.2 (implementer family: Codex) | 2026-12-17, about 12:15 PM EST
Reviewed: uncommitted working tree on HEAD 01d6161. (A) native/o3e-reader-host/, native/o3e-reader/src/{abi,error,tables,tile}.rs,
tests/core.rs, native/Cargo.{toml,lock}, THIRD_PARTY_CRATES.md (handoffs/R2-8-1.md). (B) compiler/web/static/reader.js,
compiler/instr/js/{core_glue,core_worker,tile_worker}.mjs, compiler/tests/{manifest_vectors.json,test_reader_manifest.mjs,
test_reader_manifest.py} (handoffs/C-3b-1.md). Not reviewed: native/o3e-beamng, handoffs/BNG-*, the place3 region file.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.

## Verdict: ACCEPT-WITH-RESIDUALS

I found no way to make either reader accept an edited manifest, a mixed revision, a swapped object, a path outside the
digest store, or a short/over-long Brotli stream. The legacy ABI 4 path is untouched by the diff. The dependency scope
is exactly the three authorised crates. The residuals are about proof, not about a hole I could open: the browser test
leaves 9 real guards without a witness (F1), the Rust canonical encoder is not tied to the shared vector file in the
repository (F2), the host's fault suite lives outside any test runner and depends on scratch (F3), and the two readers
do not accept the same set of manifests (F4, F5). F1 to F3 should be closed before these readers gate a city release.

## Evidence I produced (LOCAL-MEASURED, nice 19, core 15, logs in /tmp/claude-1000/rev2/)

| Check | Result |
|---|---|
| `cargo test --offline --locked -j1 -p o3e-reader-host` on the working tree (cargo-real.log) | 2 passed, lock accepted unchanged |
| Same crate in a scratch copy plus my test reading compiler/tests/manifest_vectors.json (cargo-scratch.log) | all 4 valid cases byte-equal and digest-equal in Rust, all 7 invalid refused |
| Three-way number print: Python `manifest._number`, JS `canonicalManifest`, Rust `canonical::number` (numbers.txt, gen.py, num.mjs) | 308,620 doubles (random bits, exact decimal ties near 2^49 to 2^52, every power of two from 2^-1074 with neighbours, decades 1e-12 to 1e6): 0 differences |
| compiler/tests/test_reader_manifest.py with the given WASM (pytest.log) | 3 passed |
| 27 single-guard mutants of the JS sources in a scratch copy, both Node entry points (jsmut.py, jsmut.log) | 16 killed, 11 survived (F1); clean replay passed before and after |
| Scratch Rust probe of one ancillary chunk `XTRA`, flags 0, correct key (cargo-anc.log) | legacy `Tile::read`: Empty (accepted as skippable); keyed `Tile::read_at`: ChunkFlags (F5) |
| Crate archives in the local cargo cache | SHA-256 cc7bb162…c6b3, 0e76a019…3195, a334ef7c…dfd equal the lock rows |
| Existing release binary in the implementer's scratch (SHA-256 49e0b421…f442, as in the handoff) on the C-4a one.site | good pin: exit 0, stdout equals file SHA; second run on same output, and output that is a symlink: exit 3 AlreadyExists; pin with last digit changed: exit 4 stale; output inside the site, repeated flag: exit 2 |

Not run, by scope: tests/check.sh (faults.py, mutants.py, fells.py, swap.py), o3e-reader's own tests, clippy, any wasm
build, any browser, GPU or engine. I did not rebuild the release binary, so the black-box row shows that binary, not
proof that it was built from this tree. No repository file was changed; scratch cargo target removed afterwards.

## Checked and found sound

- DEDUCED. Dependency scope: Cargo.lock goes from 13 to 17 packages: alloc-no-stdlib 2.0.4, alloc-stdlib 0.2.4,
  brotli-decompressor 4.0.3 and the local o3e-reader-host. No existing row moved. o3e-reader does not depend on
  Brotli (native/o3e-reader-host/Cargo.toml:9-11). None of the three crates has a build.rs. Host has
  `#![forbid(unsafe_code)]` (main.rs:1).
- DEDUCED. Legacy ABI 4: `o3e_tile_begin` and the harness entry pass `None` (abi.rs:244, 275); every new check in
  `Tile::decode` is inside `if let Some((x, y)) = xy` (tile.rs:134-144). tables.rs keeps the 17-digit rule, the
  2^20 value cap and the inline duplicate check when `tables` is true (tables.rs:105-106, 216, 255). No options,
  Info or version change. Output bytes of the legacy path cannot differ. Not re-measured by me.
- DEDUCED. Decompression bound (host): store bytes are hashed against the sealed manifest before decode
  (main.rs:150-152); output buffer is exactly `raw`, itself capped at 64 MiB (site.rs:111-117); one stream call,
  success + all input used + exactly `raw` written (main.rs:213-235); `new_strict` turns large-window off
  (brotli-decompressor-4.0.3 src/state.rs:409-415), so the ring buffer is at most 16 MiB.
- DEDUCED. Path resolution (host): no manifest-supplied file name is opened. Paths are constants, the validated
  area (main.rs:86-93), the 16-hex build prefix of a validated digest and a validated 64-hex object digest
  (site.rs:28-41, main.rs:144-148). Every component under the canonical site root is refused if it is a symlink
  (main.rs:126-131). The check-then-open gap is real but needs a writer racing inside the site; the handoff says so.
- DEDUCED. Pointer and revision binding (host): latest.json and `<build>/pin.json` must each be exactly
  {build, manifest_sha256} and equal (site.rs:43-52, 239-243); the canonical digest of the whole index must equal
  the full pin and `build` its prefix (site.rs:246-252); materials and facade tables are hashed (site.rs:285-304);
  latest is re-read after the private file is synced and before the link (main.rs:194-197). All comparisons are
  over the full 64 characters.
- DEDUCED. Browser: latest.json is fetched `no-store`, the pointer shape and prefix are checked before any path is
  built (reader.js:103-108), a format-2 index without a full pointer is refused (reader.js:117), the digest is
  taken before any runtime field is added (core_glue.mjs:63-66 then 76-93), object URLs come only from the stored
  SHA (core_glue.mjs:93, reader.js:500), there is no retry through the `o/` alias, and both worker entry points run
  the same key/frame preflight before any decode (core_worker.mjs:52, tile_worker.mjs:57).
- DEDUCED. Duplicate-key detection in `parseJSON` (reader.js:88-100) is correct for valid JSON: each lost member
  lowers the reviver count below the colon count, including escaped spellings and `__proto__`.
- DEDUCED. No JavaScript facade expansion code is added. The diff adds only verification, the preflight and
  message fields; `classic.mjs` was already imported at HEAD.
- DEDUCED. CLI output: private sibling created with `create_new`, written, synced, then `hard_link` (never
  replaces, refuses a dangling symlink too), then removed (main.rs:185-200). A crash leaves at most the private
  file; the final name is complete or absent.

## Findings, by severity

### F1 (MEDIUM, tests). 11 of 27 single-guard JS mutants pass the whole Node suite; 9 of them are real guards
- LOCAL-MEASURED (/tmp/claude-1000/rev2/jsmut.log). Survivors, each one guard removed, both `node
  test_reader_manifest.mjs` runs still exit 0:
  1. core_glue.mjs:79 `key.join("_")!==n.id` (id round trip, the only defence against `2_01_0` aliasing `2_1_0`).
  2. core_glue.mjs:79 `key[0]!==n.lvl`.
  3. core_glue.mjs:79 `children.has(n.id)` (duplicate node; the existing case is caught by the hierarchy check instead).
  4. core_glue.mjs:91 `"file" in p||"root" in p`.
  5. core_glue.mjs:67 `"manifest_sha256" in index`.
  6. core_glue.mjs:87 GLB `sha256` shape / node with no content.
  7. core_glue.mjs:84 `!sha(o.root)`.
  8. core_glue.mjs:70 `ob.worker` value; 9. core_glue.mjs:70 `index.materials` name.
  10. core_glue.mjs:100 missing parent (mutant: skip the orphan instead of throwing).
  11. core_glue.mjs:113 unpinned bypass: mutant lets a pinned worker accept a job with neither `frame` nor `key`.
      The test only deletes `key` alone (test_reader_manifest.mjs:197), never both.
- DEDUCED. Two more survivors are equivalent and not counted: `level:msg.key?.[0]` (core_worker.mjs:62; the
  preflight already forces every chunk level to the key) and `!sha(msg.root)` in the preflight (the decoder rejects).
- DEDUCED. Cause: the resealed cases share one broad pattern, `/manifest|key|hierarchy|object|frame/`
  (test_reader_manifest.mjs:171-176), so a case passes whichever rule fires first. This is the same weakness
  REV-CITY-1 F10 named for the Python side. I read all eleven guards as correct today; they are unprotected
  against a later edit. Fix: one resealed fixture and one exact message per rule.

### F2 (MEDIUM, tests; closes REV-CITY-1 F9 only for Python and JS). The Rust encoder is not tied to the shared vectors
- LOCAL-MEASURED. compiler/tests/manifest_vectors.json is read by test_reader_manifest.py and .mjs only. The host's
  one canonical test uses its own inline string (canonical.rs:101-115). `cargo test` for the host runs 2 tests.
- LOCAL-MEASURED. The Rust encoder does agree: my scratch test over the shared file passed 11 of 11, and the
  three-way number run had 0 differences in 308,620. So this is a missing regression test, not a divergence.
  Fix: a host unit test that reads the vector file (about 20 lines; no new dependency, `parse_manifest` reads it).

### F3 (MEDIUM, reproducibility). The host's 45 refusal cases, 9 mutants and 132 parity outputs are not in any test runner
- LOCAL-MEASURED. tests/check.sh:5 fixes TMPDIR to an implementer scratch path; faults.py:13 and swap.py:8 import
  `brotli`, which the project interpreter does not have (import fails in the data-root env, present only in the
  system Python); fells.py and faults.py need the C-4a scratch sites under /tmp. Nothing in `cargo test` or pytest
  starts the binary.
- DEDUCED. After a reboot or scratch cleanup the R2-8 evidence cannot be replayed from the repository, and a later
  change to site.rs or main.rs is guarded by 2 unit tests. Fix: build the small fixture from the existing
  `city(instr_format=2)` pytest fixture (as test_reader_manifest.py does) and run the binary from pytest, skipped
  when the binary is absent.

### F4 (LOW to MEDIUM). The two readers accept different manifests
- DEDUCED. Rust requires each `geo`/`fac` origin to equal key × cell (site.rs:147-154), ordered bbox and err >= 0
  (site.rs:136-139), `objects.encoding`/`dir`, the axes string (site.rs:262-275), `raw`/`bytes` <= 64 MiB
  (site.rs:111-117) and an area of letters, digits, `_`, `-` (main.rs:86-93). JS requires only a finite 3-vector
  for the origin (core_glue.mjs:90), checks none of bbox, err, encoding, dir or axes, has no size ceiling
  (core_glue.mjs:85) and also allows `.` in the area (reader.js:103).
- DEDUCED. All of these fields are under the manifest digest, so this is not a bypass. It matters because the
  browser takes placement from `origin` (facOrigin, geo origin) while its independent key check covers only the
  chunk table: a publisher bug that seals a wrong origin is caught by the native host and shown displaced by the
  browser. Fix: add the origin equality to `verifyManifest`, or record why the browser must not have it.

### F5 (LOW). The keyed entry point adds a criticality rule that the legacy entry point and the browser do not have
- LOCAL-MEASURED (cargo-anc.log). An object whose only chunk is an unknown ancillary type with flags 0 and the
  correct key: `Tile::read` skips it (Empty), `Tile::read_at` returns ChunkFlags (tile.rs:141-143).
- DEDUCED. The rule equals the format-2 writer profile (compiler/web/tilewriter.py:64-66) and scan, so no current
  object is affected. But container.py:14 defines non-critical chunks as skippable, the JS preflight says it
  accepts "unknown noncritical chunks" (core_glue.mjs:107-108), and the rule is not about keys. A future ancillary
  chunk would load in the browser and be an INTEGRITY failure in the native host. Decide one behaviour and state
  it in the README; if kept, the handoff sentence "No version, options or blob change" should mention it.

### F6 (LOW). Private output name is the process id; a leftover blocks, and "output exists" is reported as TRANSIENT
- DEDUCED. main.rs:185-189: `.o3e-<pid>.tmp` with `create_new`. After a kill the file stays (documented). A later
  process with the same pid in that directory gets exit 3 AlreadyExists; in a pid namespace where the host always
  has the same pid this repeats until someone deletes the file. The same exit 3 / AlreadyExists is returned when
  the final output already exists (measured), and the README tells callers to retry class 3. Suggest a distinct
  detail word for each case; no directory fsync after the link (power loss is declared out of scope).

### F7 (LOW, design limit, documented by both implementers). Freshness rests on latest.json
- DEDUCED. Host without `--manifest`, and the browser always, trust whatever complete release latest.json names;
  a retained older release (C-4a keeps them) replayed as a whole is accepted. `--manifest`/`--frame` close this
  for the host only when the caller has an independent selection. Browser: when the server applies
  Content-Encoding br, the stored-bytes SHA is skipped (reader.js:504-507); root, raw length and key still bind.

### F8 (LOW). Browser has no output ceiling on the Brotli fallback
- DEDUCED. `unbrotli` buffers the whole stream (reader.js:285-289) and `raw` is compared only afterwards
  (reader.js:508). Reached only after the stored SHA matches the sealed manifest, so it needs a publisher fault.

### F9 (LOW, operational; unmeasured)
- PUBLISHED (web platform rule), DEDUCED here. `crypto.subtle` exists only in secure contexts (core_glue.mjs:20):
  a format-2 site opened over plain http by address, not localhost, fails at start. The handoff lists this as open.
- ESTIMATE. `parseJSON` runs a reviver and a whole-text regex on the main thread (reader.js:88-100) and worker
  start now waits for verification (reader.js:1331; the fix-8 early spawn is removed). Start-up cost on a
  city-size index is not measured. The host re-parses and re-verifies the whole index for every tile (one process
  per request) and stops at 64 MiB or 2^23 JSON values (tables.rs:105); fine for Fells and a city, not for a state.
- DEDUCED. `o3e_tile_begin_at` is additive without an ABI number change; callers can detect it only by the export.
  The shipped wasm does not have it, and the next wasm rebuild changes the module digest and so the build id.

## What would change the verdict
- CHANGES-REQUIRED if F1 item 1, 3 or 11, once given a witness, turned out to be reachable; I could not reach them.
- ACCEPT once F1 to F3 are closed and F4/F5 are decided and written down.
