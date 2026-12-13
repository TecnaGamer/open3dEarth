# EDIT-19 design: the privacy/integrity group, reassessed (root cause, not a third patch round)

Labels: DEDUCED unless stated. Inputs: edit13/REVIEW.md, edit15/FINDINGS.md, edit17/REVIEW.md (9 findings on 1dd1241).

## 0. Root-cause reassessment
EDIT-15 answered a review by adding a check per endpoint (keys, GLB labels, op log, diagnostics, compile text). EDIT-17 found each
check incomplete in a new way (labels but not geometry, manifest fields recorded but not compared, field-by-field op scans, a gate
that runs after the data already influenced the result). The common cause: the gate asked "does this OUTPUT look private" over an
open-ended set of output fields, instead of fixing WHAT THE SESSION IS ALLOWED TO CONTAIN. Two rounds of that on one subject means
stop patching. The replacement is one ownership rule (section 3) from which the per-endpoint checks follow or disappear.

## 1. Threat model
**Setting.** The edit UI is a local server on 127.0.0.1 with a random per-session token, Host/Origin/Fetch-Metadata checks, used by the
owner on their own machine, reading from and writing to the owner's data root. It has no outward contact.

**Assets (what must never leak).** A1: the content of `<data>/private/denylist.json` (zone discs/polygons, denied feature keys) and the
home-area priorities. A2: any geometry or attribute of features inside/near a private zone, and the identity of denied features.

**Sinks (where a leak becomes a harm).** S1 the public repository (anything under the repo tree, incl. fixtures, docs, test output);
S2 a community/shareable ops layer (the `.ops.jsonl` file the UI writes; it is meant to be shared); S3 a released window (a release
directory/package handed to someone); S4 the browser page and its screenshots (the owner may share a screenshot); S5 logs.

**Actors.**
- Owner (trusted): operates the browser; can type free text, drag geometry. Will not try to leak, but can make mistakes (draw an
  edit near a zone, name a note after a private key).
- Agent writing op files (semi-trusted, generator_agent class): produces `.ops.jsonl` through the library or by hand. Can put ANY bytes in
  a layer: denied keys as op ids or target keys, coordinates in a zone, huge ints, malformed shapes. Its layer is then loaded by the UI.
  This is the realistic adversary: a buggy or over-eager tool, not malice.
- Other local processes of the same user / someone with local write access to the data root or the repo: OUT OF SCOPE. They can read the
  denylist directly (same uid, same files), replace the interpreter or the pinned files. No UI design protects A1 from them.
- Other web origins / other local users on the machine: handled by the existing token + Host + Origin + Sec-Fetch-Site + 127.0.0.1
  (held by every review); not part of this change.
- Network attacker: no listening interface except loopback; out of scope.

**Which leaks are reachable without local write compromise?**
1. Window choice (owner/agent): a region window that reaches a zone, so compile/served content includes private geometry. Reachable:
   the region file is a normal editable file. -> must be refused at start.  [root invariant R1]
2. Release/region mismatch (stale or foreign release, wrong CRS/vertical/profile/frame, inputs that differ from the region's pins): the
   served bytes are not the bytes of the audited window. Reachable by pointing `--out` at another directory. -> manifest identity must be
   COMPARED (not merely recorded). [R2]
3. Compile output that is not a function of the window: a compile job pulls source records from outside the window (a rebinding by
   distance, a roof/neighbour remesh, a source key that is denied). Reachable via an agent-written layer. -> the output is accepted only if
   every vertex is inside the window and every key is allowed. [R3]
4. Layer content (S2): op ids, free text (`why`, `note`), target keys, `ekey` carrying a denied key; coordinates outside the window.
   Reachable via an agent layer. -> one scan of the layer, applied to the postimage of every write and to every read. [R4]
5. Echo: an error or diagnostic that repeats source keys, candidate lists, paths or child stderr (S4/S5). Reachable. -> responses built
   from vetted fields; one egress scan on every JSON body. [R5]
6. Crash/partial states that publish an unvetted artifact (refused compile output left on disk, a symlink swapped before the child
   resolves its path). Reachable only with local write access to `<out>` in a race: borderline; fixed anyway (cheap) as integrity. [R6]
Not reachable without a compromise: geometry inside the zone getting INTO a window-clear release (the window rule rejects it at the
source); a denylist swapped mid-session (loaded once, pinned by sha256).

## 2. Alternatives
A. Keep the per-endpoint gates and patch the 9 findings. Rejected: third round of the same pattern; every new endpoint/field must be
   remembered; the review keeps finding the next field. Measurable: 5 of 9 findings are "gate X looked at field Y not field Z".
B. Geometry-level gate over every GLB vertex only. Necessary (it is R3) but not sufficient alone: does not cover the layer file (S2),
   the manifest identity (R2) or the diagnostics (R5).
C. SEALED PUBLIC WINDOW (chosen): the session is constructed from, and may only contain, an identity-pinned public window. B is its
   output check; the layer and the responses are checked once at their two boundaries.
D. Cut the source files per window (a `make_window` that writes cropped OSM/veg/DEM copies, so the compile cannot even read private
   data). This is the strongest form of "cut at the source" but needs a new tool that rewrites provenance sidecars and pins (the sources
   are CC data with sidecar digests; a cropped copy is a new source with a new licence record) and changes every release hash. It is
   NOT implemented here (scope, and it needs the owner's decision on provenance of derived sources). Instead the compile is bounded by
   the window rule (the compile clips to bbox: measured max overhang 0.4 mm on the toy and 1.5 mm on a 143 000 m2 Fells window,
   LOCAL-MEASURED) and its OUTPUT is verified geometrically (R3). Residual below.

## 3. The ONE mechanism: the sealed public window (compiler/ops/ui/privacy.py)
`Seal` is built once at start from (region file, denylist, data root, CURRENT release) and holds: the window
`{name, bbox_mm, crs_epsg, vertical_epsg, profile, frame digest, conversion record}`, the digests of every non-ops input recomputed through
`sources.open_input` (sidecar and pin verified), and the window polygon in the release's local ENU frame. Its `digest` is sha256 of the
canonical JSON of all of that plus the release name and product digests; the session shows it (`/api/session.seal`) and every compile job
output must produce the same window/inputs section.

Invariants (each has one owner, one function):
- R1 `window_clear`: bbox farther than 135 m from every zone and no denied key anywhere in the window. Owner: `Denylist.window_clear` +
  the table check in `Seal.check_release`. Because of R1, "is this point near a zone" is TRUE-NEVER for anything inside the window, so the
  per-op point/bbox distance math is deleted; ops are checked against the window bounds only (integers, region_mm; wgs84_e7 refused).
- R2 `Seal.check_release(rel, ops_sha)`: manifest region/bbox/crs/vertical/profile/frame/conversion equal the window; input names and
  digests equal the sealed map (+ exactly one ops input whose digest equals the job's layer sha, or none); product bytes (read ONCE)
  equal the manifest digests.
- R3 same function: every `positions_q` vertex of the feature table and every vertex read from the GLB POSITION accessors lies inside the
  window polygon (+1 m); the GLB is parsed against a CLOSED vocabulary (no unknown top-level/node/mesh/accessor keys, one embedded buffer,
  views tile the binary, indices in range, nodes tie 1:1 to the feature table row incl. class/kind/source/key). Labels become irrelevant:
  an approved label with geometry in a zone fails the geometry test.
- R4 `Seal.check_layer(header, ops)`: header is region_mm and this region; ops inside the window bounds (typed ints before comparison);
  ONE denied-token scan of the canonical bytes of the whole layer (ids, keys, text, anything). Called from exactly three places: on every
  read (`Session.snap`), on the POSTIMAGE of every write under the lock (`api._finalize(gate=)`: the gate sees the complete validated
  document, not the incoming op), and on the compile snapshot. Replaces `guard`, `check_ops` field walks and `session_gate` duplicates.
- R5 egress: every JSON body goes through `Seal.egress` (denied-token scan; fail closed with a fixed 500 body) and diagnostics are built
  from codes (`SAFE_MSG`), op ids only when they match the safe pattern; roof-preview output is re-typed (`typed_preview`). The
  token scan is the only text rule; there is no per-endpoint field list.
- Binding (finding 5): `check_region.run(..., keep=seal.keep)` filters source records to the window and to allowed keys BEFORE
  binding, so a denied record can never influence rebinding or candidate lists (by construction, not after the fact).
- R6 compile job: rooted in the opened job-directory descriptor; clone verified against objects opened from the source descriptor;
  refused output deleted (finding 3).

Bugs independent of the model (fixed on their own): typed validation before spatial math and conflict analysis only on structurally valid
ops (6); one browser reconciliation path for 503 (7); roof_shapes ops + legacy `building_detail` refused explicitly (8); central sha
validator and Check sends the sha (9).

## 4. Failure cases and acceptance
Partial write: write_in_dir rename is atomic; postimage gated before the write. Crash during compile: job dir is job-local, removed on
refusal and replaced on the next job; CURRENT never touched. Restart: Seal rebuilt from files. Race: the layer lock covers
read-gate-write; reads gate every time. Reused ids: job ids random, exclusive mkdir. Stale versions: base sha (64 hex, one validator).
Cross-platform: Linux only (O_NOFOLLOW, dir fds; same as safeio).
Acceptance (fail-first fixtures, tests/test_edit19.py): (a) approved node label + geometry in a denied zone: refused; (b) manifest CRS/vertical/
profile/frame/input digest differ: refused; (c) planted link before the child resolves its path: nothing written outside, job fails
closed; (d) denied identifier as op id: refused on write and on read; (e) malformed geom.holes / huge ints / set:1 / set:[[]]: coded
400 not 500 through every endpoint and a malformed existing document; (f) 503 reconciliation; (g) touching-building roof regression;
(h) opt-in byte identity vs `git archive HEAD` (flags off).

## 5. Residual risk (accepted, with reason)
- Source files in the data root still contain the private area; only the compile reads them, it clips to the window (measured), and
  its output is geometrically verified. A compile bug that emits OUT-of-window geometry is caught; one that emits IN-window geometry
  derived from private data cannot exist while R1 holds (no private feature lies within 135 m of the window). Option D would remove the
  reliance on the clip; not built.
- Free text typed by the owner into the SHARED layer is the owner's disclosure, not a UI leak; the denied-token scan catches only
  the denylist's own keys, not semantics (a note saying "my house"). Zones are geometric, not textual.
- The denylist itself is trusted when its sha256 pin matches; someone with write access to both file and pin is out of scope.
- Float32 GLB precision and the 1 m window tolerance: a vertex between 0 and 1 m outside the bbox is accepted; the zone buffer is 135 m.
- Per-input digests are computed once at start; an input file replaced mid-session is not noticed until the next compile (which re-reads
  and re-hashes through sources.open_input and then fails R2).
