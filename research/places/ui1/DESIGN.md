# UI-1 design note: ops.api library and a local edit UI (UI-0 to UI-2 slice)

TASK UI-1. Inputs: research/places/edit5/DESIGN.md Part 2 (U1), research/places/edit3/{DESIGN,GUIDE,SCORES}.md, owner item 27.
Labels: DEDUCED unless stated. Nothing here authorises hosting, accounts, downloads, spending or outward contact.

## 1. Root invariants
I1 ONE op-writing path. Every byte of an `o3e.ops/1` layer file is written by `compiler/ops/api.py` (new_layer, fmt, append_op,
   remove_op, review_mark). CLI, UI server and generator agents call it; nobody else opens a layer for writing. Replaces: the three
   inline writers in cli.py (cmd_new, cmd_fmt, cmd_review_mark), which become thin wrappers.
I2 The UI writes nothing except the op log (through I1). No sidecar, region, release, or build file is written by the server. The server
   chooses every path (from its launch arguments); the browser names features and ops, never files.
I3 Local only: 127.0.0.1, random per-session token, no outward request, no hosting, no accounts, no telemetry, no CDN.
I4 Privacy: the browser only ever receives data from a release that is provably a public-window release (no part of the region window,
   no feature key, within the buffered private zone of `<data>/private/denylist.json`). Fail closed at start. Private-zone data is not
   filtered at serve time (GLB bytes carry all geometry); it is refused at start (edit5 section 14).
I5 Authorship: author and author_class are mandatory on every op and come from the launch arguments, never from the browser (a browser
   value that differs is refused). `intent` optional (drop-down), geometry-neutral.
I6 Reads are snapshots, writes are compare-and-set: every write names the sha256 of the layer bytes the page last saw
   (`base_sha`); a different current layer is refused (`OPS_STALE`, nothing written). Writers without a base (CLI, generators) are
   serialised by an flock on the layer's directory and append to whatever is current.

## 2. Owners, readers, writers
| thing | writer | readers |
|---|---|---|
| layer `*.ops.jsonl` | `api` only (atomic fd-based `safeio`) | api, CLI check/diff/pin/apply, compiler (`sources.open_input`), UI server through api |
| denylist `<data>/private/denylist.json` (+ `.sha256` pin) | owner (copied once from `roof_denylist.json` when absent; created now, 2026-12-12; identical bytes) | `ui/privacy.py` |
| release (read only) | compiler | `ui/server.py` (features.arrow, visual.glb, manifest) through `api.list_features` |
| region JSON, OSM and veg sources | owner | `api.list_features` (geometry of source keys), `api.check` |

## 3. Library (api.py), authoritative surface
`new_layer`, `fmt_layer`, `load_layer`, `validate_op(op, doc?)`, `append_op(path, op, expected_sha=None, guard=None)`,
`remove_op`, `review_mark`, `check_layer(path, region?, data_root?)`, `diff_docs`, `diff_files`, `list_features(release, region, data_root)`,
`read_feature`. All raise `schema.OpsError` (stable codes, op id). CLI output bytes are unchanged (existing test_ops, 73 tests, run
unmodified). `guard(op)` is a caller hook (the server's denylist position gate); the library does not know about privacy.

## 4. Server (ui/server.py)
`python -B -m compiler ops serve --region R.json --layer L.ops.jsonl --out BUILD_DIR --data-root DATA --author HANDLE [--author-class owner]
[--port N] [--denylist PATH] [--three-dir DIR]`. stdlib `ThreadingHTTPServer`, bound to `127.0.0.1` (no host option). Prints
`http://127.0.0.1:PORT/?t=<token>`.
Request gates, in order, every request: (1) Host header must be exactly `127.0.0.1:PORT` or `localhost:PORT` (DNS rebinding);
(2) path matched against a fixed route table, never joined to a filesystem path (no traversal: `..`, `%2e`, `//`, backslash, NUL all 404);
(3) token: header `X-O3E-Token` or query `t=` for GET (script tags cannot send headers), header only for POST; constant-time compare;
(4) POST: `Origin` must be absent-or-equal to `http://127.0.0.1:PORT`/`http://localhost:PORT` and, if `Sec-Fetch-Site` is sent, not `cross-site`;
Content-Type exactly `application/json`; `Content-Length` required and <= 64 KiB (413 above); (5) no CORS headers ever, `OPTIONS` is 405.
Response headers: CSP `default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'`, `nosniff`, `no-store`, `no-referrer`, `DENY`.
HTML, JS and CSS are three static files; all dynamic text is inserted with `textContent` (no innerHTML of server data).
Writes: one `threading.Lock` plus the api flock; the page's `base_sha` is checked inside the flock.

## 5. Failure cases and decisions
| case | decision |
|---|---|
| path traversal | no client path reaches the file system; route table is exact-match; test with raw sockets so the client cannot normalise |
| DNS rebinding | Host allow-list; wrong host 421 before the token is even compared |
| CSRF / cross-site form POST | token header needed (a cross-origin page cannot read the token, and a custom header forces a preflight that is never answered); Origin and Sec-Fetch-Site checks; JSON content type |
| token leak via Referer | `no-referrer`; the token stays in the local address bar so a reload works (changed from the first draft, which stripped it); the server never logs request lines; the token is per launch |
| symlink swapped in at the layer path | `schema.read_file` opens O_NOFOLLOW (refused), write replaces the name and never follows; layer parent opened with `safeio.open_dir` |
| large body / many bytes | 64 KiB request cap, 8 MiB layer cap (schema), header and socket timeouts |
| concurrent edits | api flock + `base_sha` compare-and-set; threads test: exactly one of two same-base writes succeeds |
| partial write / crash | temp + fsync + rename (safeio); the file is either the old or the new canonical bytes |
| stale release | release dir is content addressed and immutable; manifest digest shown; verify_release run at start |
| layer for another region / not canonical | schema checks (`OPS_REGION_MISMATCH`, `OPS_NOT_CANONICAL`) shown verbatim; server refuses a layer whose header region differs from the region file |
| private zone | start refuses unless the region window is outside zone + 135 m and no feature key is denied; each write also refused (generic message, no reason echoed) if its target key is denied or its position lies inside zone + 45 m |
| denylist missing / empty / symlink / in repo / bad pin | server refuses to start (same strictness as the roof loader) |
| unknown profile | only `generic` regions (ops limit) |
| footprint ops | schema returns `OPS_FOOTPRINT_DEFERRED`; the page shows a disabled "Footprint edits (deferred: EDIT-6)" control; nothing else |

## 6. UI scope (this slice)
UI-0 read-only: plan canvas (building polygons, trees, review marks, op targets highlighted) and a 3D preview (vendored three.js r147
and the release `visual.glb` streamed as a file, picking by `userData.feature_id`), feature panel with source key, attributes, assertions,
and the ops that target it. UI-1: forms for height_mm or levels, roof_colour, note, review-mark (box drawn on the plan), tree add/set/delete,
intent, why, confidence; op list with remove; `check` button (schema plus bind against the region sources) with results and errors shown
verbatim; op-log diff versus the session start. UI-2 "build preview" (running `ops apply` into a scratch dir and a before/after toggle) is NOT
in this slice (heavy job queue; residual). Footprint drawing (UI-3) waits for EDIT-6.

## 7. Acceptance criteria (measurable)
1. test_ops: all 73 pass unchanged; `compiler.tests.test_ui1` pass.
2. Same op by CLI, by `api`, by HTTP gives byte-identical layer bytes.
3. No module other than api.py opens a layer for writing (static scan test).
4. Negative tests (all with exact status codes): traversal variants 404; wrong/missing token 403; bad Host 421; bad Origin 403; cross-site 403;
   bad content type 415; oversize 413; symlinked layer refused and target file unchanged; concurrent same-base writes: one 200, one 409;
   private fixture refused at start, with no zone coordinate in the error; window fixture serves and no response contains a zone vertex or
   denied key; browser-supplied author refused.
5. Mutation checks: removing each gate (token, host, origin, base_sha, denylist start check, write guard, body cap, route whitelist) makes at
   least one test fail.
6. Identity: default compiler output byte-identical from a clean `git archive` of HEAD plus only my files; demo35 empty.
7. Screenshot on the toy region (non-private).

## 8. Findings during implementation (added after the build)
F1. `schema.check_static` does NOT validate individual op fields (author, set ranges, ids); that lives in `schema.parse`. The old
    `cmd_review_mark` therefore wrote whatever the caller built (for example a degenerate bbox) without field checks. `api._finalize`
    now validates the bytes it is about to write by parsing them back, so no unparsed dict (browser or agent) reaches a layer
    unvalidated. For every valid input the CLI bytes are unchanged; an invalid review-mark that was silently written before is now refused.
F2. EDIT-6 (parallel) added `compiler/ops/cli_footprint.py`, which calls `S.write_atomic` on a layer directly. That breaks invariant I1;
    it is listed in `PENDING_MIGRATION` in test_ui1 and must move to `api.append_op` (reported to the coordinator). The footprint
    schema is also moving: the UI therefore refuses every `building.*` op except `building.set` at the server (code OPS_FOOTPRINT_DEFERRED)
    whatever the schema accepts, until the owner enables footprint edits in the UI.
F3. The layer lock is an flock on the layer's DIRECTORY descriptor (the file itself is replaced by rename).
F4. UI-2 "build preview" (run `ops apply`, before/after toggle) is not implemented in this slice.
