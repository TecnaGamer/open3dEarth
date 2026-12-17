# R2-5/6 plan: facade rules port, the route to the hosting gate, and the prerequisite R2-4e0

- TASK: R2-5/6-plan. Role: designer/planner. Model: Claude Fable 5.2. Date: 2026-12-16, about 9:00 PM EST.
  Plan only: no code, no commit, no browser, no cargo build, no test suite.
- Base: f621833 (R2-4d outcome recorded). Machine load average while reading: 26-30 (another session is timing).
- Read: AGENTS.md; PROJECT_STATE.md; DECISIONS.md AC-AF; r2/DESIGN.md (2.1-2.9, 4, 5, 6, 7, 8); R2-4_DESIGN.md
  (1.3-1.5, 4.2-4.4, 7, 10.1-10.11); R2-4c_PLAN.md (0, 1.1-1.5); R2-4c2_NOTES.md; R2-4a_NOTES.md; R2-4d_NOTES.md;
  R2-4d_ANALYSIS_NOTES.md; reviews/R2-4d-review.md (5, 6); instr5/DESIGN_NOTES.md and VERIFY.txt;
  compiler/instr/FORMAT_V2.md; compiler/web/{build,facades,geoms,objects5,chunks}.py; compiler/instr/{records,shell,
  facade_file}.py headers; compiler/instr/js/{tile_worker,core_worker,reader_hook,o3i_facade,facade_expand,
  facade_quant,facade_check}.mjs; native/o3e-reader/src (abi, out, tile, error); the owner directive of 2026-12-16.
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. LOCAL-MEASURED items marked
  "(here)" were measured for this plan with two small scripts (node and python, nice 19, one core); every other
  LOCAL-MEASURED item is quoted from the named document.
- No handoffs/ checkpoint was written: this file is the whole result.

## 0. Findings that change the task wording (read first)

1. LOCAL-MEASURED (here, index.json of `<data>/instr5/site_r24c2` build 11d01dc0870ed760 and `<data>/instr5/site`
   build ee48fd8e8a4d0761): **the Fells format-2 site already has no baked geometry file.** 33 of 33 nodes have an
   `obj` entry, 0 have a `file` (`.glbz`), there is no `t/` or `packs/` folder, `requires` is `["o3e-tile-o3i@2"]`.
   The build folder holds `o/` 4,706,571 B, index.json 20,021 B, materials.json 65,442 B. So the geometry half of
   the hosting gate is met for Fells when the opt-in flags are used. What is missing is not "more geometry out of
   GLB". It is: the flags are opt-in, the city path does not write format 2, and the reader's default path is still
   the old JS path.
2. DEDUCED (facade_expand.mjs header, facades.py header): "facade rules" are two different things.
   - **Decision rules** (evidence -> one layout record per building): generator only, Python,
     `compiler/adapters/beamng/facade.py` (5,057 lines). They stay in the generator. Nothing in R2 ports them.
   - **Emission rules** (layout record + wall shell + tables -> triangles): authoritative in the same Python file
     (`_emit`, element builders, `_wall_pieces`, `Region`, `Segment`), ported line by line to
     `compiler/instr/js/facade_expand.mjs` (1,102 lines), which is what the reader runs today. R2-5/6 port THIS
     file and its two helpers to Rust. No Rust facade rule exists today.
3. DEDUCED (R2-4_DESIGN 2: "No instruction byte changes"; DESIGN.md 2.6): R2-5, R2-6, R2-7 and R2-4e add **no new
   stored bytes**. Rule output, feature runs, rectangle records and levels are all derived inside the core from the
   FACD/BSHL/FMAT/IDS chunks that exist today. The only stored changes on this roadmap are additive index fields and
   the shipped reader files. Consequence: instruction files written before the port stay valid after it.
4. DEDUCED (reader.js line 48: `BAKE=CORE&&Q.get('bake')==='1'`; line 17: core only on `core=1`; objects5.py
   `SITE_JS` has no core file): "bake=1 becomes the default" changes nothing for a visitor unless the core is also
   on by default, and the site does not ship the `.wasm`, `core_glue.mjs` or `core_worker.mjs` today. The reversible
   default slice therefore has to turn on core and bake together and ship the core files (R2-4f below). It is the
   reversible half of R2-9. The irreversible half (JS leaves the site, fail closed) stays R2-9.
5. DEDUCED (grep of facade_expand.mjs): the `setMath` hook that DESIGN.md 2.8 requires does not exist yet. Float
   library use in the rules: `Math.hypot` at 11 sites (all two-argument), `Math.sin`/`cos` at 9 lines, `Math.atan2`
   once (line 277), `**` twice (lines 682, 689, both `x ** 2`), `Math.sqrt` three times. Sort sites: lines 94, 799,
   959, 962, 1001. Insertion-ordered maps that reach output order: `Out.m` (331), `targets/foreign/spans` (428),
   `_aff` (196), two `Set`s (956, 962).
6. DEDUCED (objects5.py `SITE_JS`, build.py 1149-1170): `facade_expand.mjs` is hashed into the build id. Adding the
   hook moves the id of every format-2 site once (as the one-line tile_worker export did: 5b04... -> ee48...).
   Editing reader.js alone moves no id.
7. DEDUCED (chunks.py 1236-1272, instr5/DESIGN_NOTES 2 "Failure cases"): the city chunk engine writes format-1
   facade objects with a per-chunk frame; format 2 refuses framed facades "until wired". This is a city-build
   dependency (section 7), not part of R2-5/6.
8. LOCAL-MEASURED (here, all 33 objects of build 11d01dc0870ed760, raw chunk payload bytes; brotli-9 per chunk
   alone as a rough share, the published objects are brotli-11 over the whole file):

   | Chunk | Level | Raw B | br-9 alone B | What it is |
   |---|---|---|---|---|
   | FACD | L2 | 2,059,729 | 683,236 | layout records (rules input) |
   | BSHL | L2 | 1,365,471 | 542,472 | wall shell + rest soups (compact stored geometry, rules input) |
   | FMAT | L2 | 73,823 | 16,058 | material palette per building |
   | IDS | L2 | 27,277 | 6,902 | stable ids (ancillary) |
   | GEO2 + GMAT | L2 | 6,564,869 | 2,618,738 | compact stored geometry: roofs, ground, roads, kerbs, markings, trees, ... |
   | GEO2 + GMAT | L1 | 2,766,399 | 1,285,222 | compact stored geometry (TIN, building shells) |
   | GEO2 + GMAT + HGRD | L0 | 160,604 | 79,451 | stored geometry + parametric ground grid |

   About 1.25 MB of facade instructions expand to 62.7 MB of GPU data (1,638,235 triangles, DESIGN.md 1.2).
   Everything else is stored geometry, which the coordinator counts as instruction data for the gate.

## 1. Facade rules today: where they run, inputs, outputs, invariants

### 1.1 The chain (DEDUCED from the files named)

| Step | Where | Language | Input | Output |
|---|---|---|---|---|
| Decide the facade | generator, `adapters/beamng/facade.py` | Python | evidence, release shells | `facade_layouts.json` (`o3e-facade-layout@1`), plus its own triangles in the level DAE |
| Truth dump | `compiler/instr/facade_dump.py` | Python | the level, adapter flags | per building: record, segments, emitter output |
| Write instructions | `compiler/instr/facade_file.py` `build_chunks` | Python | truth, footprints, material library | FACD (`records.py` columnar codec), BSHL (`shell.py`, 1 mm integers), FMAT, IDS; text gate, zone gate |
| Rule tables | `compiler/instr/facade_tables.py` | Python | constants of facade.py and matlib | `compiler/instr/js/facade_tables.json` (9,286 B, kind `o3e-facade-tables@1`: `cells` 90, `const` 11, `wall_repeat` 35, `oriel_wall_repeat` 20, `stone_boxes` 4, `style_version`) |
| Site objects | `compiler/web/facades.py` `Plan`, `objects5.merge` | Python + node checks | chunks | one `o/<lvl>_<x>_<y>.o3i.br` per tile; index fields |
| Decode records | reader worker, `o3i_facade.mjs` (214 lines) | JS | FACD, BSHL, FMAT | record objects, segments, soups |
| **Emit (the rules)** | reader worker, `facade_expand.mjs` (1,102 lines) | JS | record, segments, tables | per building `Map material -> {P, N, UV, T}` float64 |
| Frame and concatenate | reader worker, `reader_hook.mjs` (47 lines) | JS | per building output, `facOrigin`, `uvScale` | per material Float32 position (three frame, origin-relative), normal, uv, u32 index |
| Weld + quantise | layout 0: `facade_quant.mjs` then `add_packed`; layout 2: `pack.rs` through `o3e_tile_add_raw` | JS or Rust | float arrays | u16 positions, i8 normals, half/float uv |
| Blob, chunks | `out.rs` | Rust | packed draws | `TileOut` blob (abi 3, layout 0 or 2) |
| Meshes | `reader.js` `chunkBuild` | JS (main thread) | blob | three.js objects |

The hybrid is explicit: blob header bit 3 says "facades came from host input"; it turns 0 at R2-6 (R2-3_DESIGN 211).

### 1.2 Invariants that exist today (all gated in the build, fail closed)
- F-I1. Reader expansion equals the generator's output for every building: 0 decision differences, detail geometry
  <= 1 mm (0.07 mm measured), wall area within 5e-4 (`facade_check.mjs` file mode; facades.py check 3).
- F-I2. Quantised meshes inside `facade_quant.BUDGET`: 2.0 mm, 1 degree, 1/2048 uv (check 4); per layout against
  the exact source (R2-4 decision 10.10a).
- F-I3. Every building is in exactly one object; chunks keyed to their tile; root digest pinned in the index.
- F-I4. The rule is pinned: `style` `o3e-facade@1`, tables sha256 in `objects.tables_sha256` and in the build id.
- F-I5. FACD, BSHL and FMAT come together or not at all (tile_worker, `tile.rs` code 201).
- F-I6. Layout-0 Rust pack output is byte-identical to facade_quant.mjs on 1,790 draws (T-A1, R2-4a).

### 1.3 Owners, readers, writers, interfaces, dependents

| Thing | Only writer | Readers | Dependents that break if it changes |
|---|---|---|---|
| Layout record schema `o3e-facade-layout@1` | facade.py | facade_file.py, o3i_facade.mjs, facade_expand.mjs, chunks.py `facade_signature`, editor later | test_instr1/2/3, WEB-3 signatures |
| Emission rule (meaning of a record) | facade.py (authority); facade_expand.mjs (port) | facade_check.mjs, reader | F-I1 gate, test_instr2/3, every pinned site |
| facade_tables.json | facade_tables.py | tile_worker `loadTables` (sha check), facade_check, obj_check | index `objects.tables`, `tables_sha256`, `objects.files`, build id |
| FACD/BSHL/FMAT/IDS bytes | facade_file.py | o3i_facade.mjs, scan.py, obj_check.mjs | object sha256 -> build id; node `obj.root` |
| Shipped facade JS (`reader_hook`, `o3i_facade`, `facade_expand`, `facade_quant`) | repo files copied by `objects5.site_files` | tile_worker (lazy import), core_worker | `objects.files` hashes -> build id; `verify_sites.json`; the Windows copy's 273 site pins |
| Float arrays to the core | core_worker callback (`facadeMeshes`) | `o3e_tile_add_raw` / `add_packed` | abi 3 `RawDesc`; header bit 3 |
| Index fields | objects5 `index_block`, `bake_entry`; build.py | reader.js, scan.py, stamp_bake.py | `objects.{format,worker,dir,classes,codec,files,bake,tables,tables_sha256,style,quant}`, node `obj.{file,root,bytes,raw,bake}`, `fac.{origin,gpu}`, `geo.{origin,gpu}` |
| Tests | - | - | compiler/tests: test_instr2/3/5, test_r24a_facade, test_r24b_frame, test_r24c_bake/_browser/_index, test_reader_core_r2, test_reader2_chunks, test_r2_probe (pins a reader.js revision; 42 pre-existing setup failures per R2-4d_PREP_NOTES) |

## 2. The route to the hosting gate

### 2.1 What "the gate" needs, as checks (proposed; each is measurable)
- H1. Published build has no baked file: every index node has `obj`, none has `file`; no `.glbz`, no `.o3p`
  (a scan rule in `scan.py`, fail closed). LOCAL-MEASURED (here): true on Fells format 2 today.
- H2. The site build writes format 2 with all classes **by default**; format 1 remains reachable only by an
  explicit test flag (it holds the pinned ids 0f8838ac..., bbc79b6e..., 1232a655...).
- H3. The reader's default path is core + layout 2 with fallbacks = 0, badBlob = 0, bake.refused = 0 on the whole
  site, and the test suite passes with the default inverted (R2-4e0, R2-4f).
- H4. One implementation per stage on the shipping path. Either (a) the documented hybrid (JS emits, Rust packs)
  or (b) all Rust (after R2-6d). Which of the two the owner means by "reader finished" is owner decision O1.
- H5. The city path writes the same format-2 objects, verified on a small multi-chunk sample (section 7).

### 2.2 What is still baked, and what replaces it

| Geometry | State today | Replaced by | Slice |
|---|---|---|---|
| Facade detail (windows, doors, frames, arches, oriels, cornices, wall pieces) | not baked: expanded at run time from FACD + BSHL + FMAT by JS | same records, Rust rules | R2-5, R2-6 |
| Roofs, ground, roads, kerbs, markings, trees, furniture, water, L1 shells, L1 TIN | compact stored geometry (GEO2), decoded by Rust | nothing needed for the gate | - |
| L0 ground | parametric grid (HGRD), Rust | - | - |
| Default (flags-off) site build | baked GLB tiles | format 2 as the default | GEN-F2 |
| City chunk engine output | format-1 facade objects + GLB for the rest (DEDUCED from chunks.py; not run here) | format-2 objects | CITY-fmt2 (section 7) |
| GPU arrays per tile ("baked" at load, layout 2) | derived in the core | unchanged; R2-7 adds rectangle records as a second derived form | R2-7 |

DEDUCED: the smallest correct route to H1-H3 and H4(a) needs **no rule port at all**: R2-4e0 -> R2-4f -> GEN-F2.
The port (R2-5/6) is what makes H4(b) true, gives BeamNG the same core, and cuts worker time. Both tracks can run
at once because they touch different files (track G: reader.js, tests, build defaults; track P: Rust + oracle).

### 2.3 Slices (sizes are ESTIMATE; S = up to half a day, M = one day, L = two days or more, each including one
review round; Codex 6.3 implements, Fable plans and reviews, coordinator runs GPU steps)

| Slice | Content | Size | Needs | GPU |
|---|---|---|---|---|
| **R2-4e0** | facade close-up check, over-draw tolerance, inverted-default test prep (section 3) | S + one window | nothing | 20-25 min |
| **R2-4f** | reversible default: ship `o3e_reader.wasm`, `core_glue.mjs`, `core_worker.mjs` as pinned site files; default core + bake on; `?core=0`, `?bake=0` switches; per-tile JS fallback kept and counted | M (about 60 lines reader.js, 40 objects5/build, 150 tests) | R2-4e0 pass | reuse of the 4e0 window if the reader diff is ready, else 10 min |
| **GEN-F2** | format 2 + all classes as the `build_site` default; H1 scan rule; format-1 flag kept for the pinned tests | S (about 40 lines, tests) | R2-4f | none |
| **R2-5n** | invariant note for the port (section 2.4): every JS semantic that can differ in Rust, the value model, operation order rules, error codes, tag list | S (note, about 250 lines) | nothing | none |
| **R2-5a** | oracle hooks in facade_expand.mjs: `setMath`, `x ** 2` -> `x * x`, element tap with class tags; dump tool; corpus census per tag | S (about 60 JS, 120 tool) | R2-5n sections 1-3 | none |
| **R2-5b** | Rust `value.rs` (ordered JSON-like value), `facade/records.rs` (FACD, FMAT, IDS), `facade/shell.rs` (BSHL), `tables.rs` (strict parser, sha pin, kind, style) | M (about 450 Rust, 100 test) | R2-5n | none |
| **R2-5c** | Rust `facade/geom2d.rs` (clip, area, merge, Region), `segments.rs` (Segment, solve3, affine, chainPhase), `emit.rs` (Out: quad, box, rename, stoneCell, planar), `walls.rs` (wallPieces, lift, rest soups), building driver with elements stubbed | L (about 900 Rust) | R2-5a, R2-5b | none |
| **R2-6a** | rectilinear openings: reveals, frame, sill, lintel, jackArch, door, transom, head, step, shop, kick, band, console, awning, shutter, stoop | M (about 350 Rust) | R2-5c | none |
| **R2-6b** | arches and round work: archGeom, arc, archOutline, spandrels, frameArched, archivolt, portalInfill, voussoirs, keystone, surround, hood, column | M-L (about 350 Rust, most trig) | R2-5c | none |
| **R2-6c** | projecting elements: balconette, balcony, oriel (planPts, edges, wall repeat), cornice | M (about 300 Rust) | R2-5c | none |
| **R2-6d** | integration: core expands facades itself (`o3e_tables_load`, abi 4, header bit 3 = 0), `facade/meshes.rs` (port of reader_hook: frame, uv scale, per-material concatenation), core_worker loses the callback | M (about 250 Rust, 80 JS) | R2-6a-c | 10 min timing check, optional |
| **R2-6e** (= R2-4e) | FEAT table, runs through the half/float partition, `pick().feature` | S (60 Rust, 60 JS) | R2-6d | none |
| **R2-7-0** | measurement only: rectangle share and candidate record bytes from the tap stream, float-uv share | S (node tool) | R2-5a | none |
| **R2-7a/b/c** | `rect.rs` + layout 1; instanced shader in reader.js; level tags E0-E2 | L + L + M | R2-6d, R2-7-0 | 35 min |
| **R2-8** | `o3e-reader-host` (native helper, brotli) | M | R2-6d | none |
| **R2-9** | JS decoders leave the site; fail closed without WebAssembly (AE 4) | S + decision run | R2-6d, R2-4f in use | 15 min |

Parallel: {R2-4e0, R2-5n} now; {R2-4f, R2-5a, R2-5b} next; {GEN-F2, R2-5c, R2-7-0}; then R2-6a, 6b, 6c side by
side (separate files, helpers frozen by R2-5c); R2-7 and R2-8 after R2-6d, side by side. Model families: Codex
implements, Fable reviews code. The R2-5n note is Fable's, so its reviewer should be Codex or Gemini (AGENTS.md:
reviewer family differs from designer). Limit: cargo builds on this PC are serial (`-j1`, nice 19) while timing
tests run, so three parallel Rust slices need either turns or a LAN build host (coordinator's load-splitting note).

### 2.4 Design of the port (ONE mechanism each)

**P1. One oracle, one math.** `facade_expand.mjs` gets `setMath({sin, cos, atan2, hypot})` (default: engine
`Math`), the two `** 2` become products, and the identity tests pass the core's own `o3e_sin/cos/atan2/hypot`
exports (they exist in abi.rs today). Replaces: nothing shipped (default behaviour unchanged). Proof obligation:
old file and new file give bit-equal float64 output on all 1,177 buildings with engine math.

**P2. One comparison unit: the tagged element stream.** `Out.quad`, `Out.box` and the soup path call an optional
tap `(building, tag, kind, material, floats...)`. The tag is the rule class (`wall`, `reveal`, `frame`, `sill`,
`lintel`, `arch`, `portal`, `column`, `oriel`, `balcony`, `cornice`, ... fixed list in R2-5n). The Rust side emits
the same stream from `emit.rs`. Identity = same sequence, same tags, bit-equal floats. Replaces: comparing only
final welded arrays (which hides order bugs behind the weld). The same tags are what R2-7 levels filter on
(DESIGN.md C5), so they are introduced once.

**P3. One value model.** Records are JSON-shaped and the rules use Python/JS dynamic semantics (`truthy`, `get`
with default, `null` against missing). Rust gets `value.rs`: `Null | Bool | Int(i64) | Float(f64) | Str | List |
Dict(Vec<(key, Value)>)` with insertion order, and the helpers `truthy`, `get_or`, `num` defined once from the JS
text. Typed structs are NOT used for records in R2-5 (a typed schema would need a second, independent reading of
5,057 lines of Python; revisit after R2-6). Cost: slower than structs (HYPOTHESIS: still far below the 78.5 ms JS
expansion; measured in R2-6d).

**P4. Rule output order is the JS order.** Material order = first-use order of `Out.m` (a `Vec`, never a
`BTreeMap`); triangles `0 1 2, 0 2 3` per quad; box faces in the order of the `faces` string. Sorts are stable
with `cmpTuple` as a total order; a NaN in a sort key is an error (DESIGN.md 2.7 item 4).

**P5. Errors.** New code family 400-419 in error.rs (free today: 1xx container, 2xx tile, 3xx streams, 500, 600,
601, 900): 400 record stream, 401 record token/back-reference, 402 shell counts, 403 tables kind/parse, 404 tables
sha, 405 rules version, 406 unknown element type, 407 unknown wall material, 408 segment/record mismatch, 409
NaN in a sort key or rule output (before pack; 500 stays for the blob check). The JS throws in the same places;
R2-5n lists each JS `throw` and its code.

**P6. Rules version.** The core has one compiled constant `RULES = "o3e-facade@1"`. `o3e_tables_load` refuses
tables whose `style_version` differs (405) or whose sha256 differs from the one the host passes from the index
(404). The blob header's `rules_version` field carries it. Replaces: the implicit pairing of shipped JS with
shipped tables.

### 2.5 Acceptance per slice (none may be weakened to pass)

| Slice | Criterion |
|---|---|
| 5n | lists every `Math.*`, `**`, sort, Map/Set, `throw`, `Object.keys`, string compare and number-to-string site of facade_expand.mjs, o3i_facade.mjs and reader_hook.mjs with its Rust rule; reviewer finds no unlisted site by an independent grep |
| 5a | old vs new facade_expand.mjs: bit-equal float64 output, 1,177 buildings, engine math; with core math: number of changed output floats reported and > 0 (shows the hook is live); the census: instances per tag on Fells; one build id move, old sites kept beside the new one |
| 5b | for the 24 facade tiles: canonical re-serialisation of decoded FACD/FMAT/IDS/BSHL (fixed writer in the test, floats as 16 hex digits) has the same sha256 from Rust native, Rust wasm32 and the JS decoder; every table number bit-equal to `JSON.parse`; fault set of DESIGN.md test 6 on each chunk: 100 % refused with 4xx or 3xx, 0 traps, heap back to baseline |
| 5c | tap stream for tags `wall`, `rest_wall`, `steep_roof` bit-identical to the oracle with core math on 1,177 buildings (elements still cut their holes; only their emission is stubbed); wasm32 = native digest |
| 6a, 6b, 6c | per tag: bit-identical tap stream on all 1,177 buildings; any tag with fewer than 5 instances on Fells (from the 5a census) also passes on synthetic records written by the Python encoder, at least 3 per tag, which the JS oracle expands and facade_check accepts against the Python emitter |
| 6d | 24 facade-tile blobs byte-equal to the hybrid blobs (both layouts; the 33-digest maps unchanged except header bit 3, compared with that bit masked AND listed unmasked as the new pinned map); wasm32 = native; F-I1 still passes with the Rust output fed to facade_check; worker time per L2 tile p95 <= 50 ms on the 25 tiles (one core, node, paired with the hybrid in the same pass) or reported with a profile; no change in GPU bytes (80,507,314) |
| 6e | every draw's runs cover its index range exactly once; feature rows equal the FACD building order on 1,177 buildings; `pick().feature` correct on 1,000 seeded rays per L2 tile; IDS missing -> feature "none", tile still renders |
| 4f, GEN-F2 | section 3.5 and H1-H3 |

**Fail-first** (shown before each port slice lands): the identity test against (1) a stub that returns the
neighbouring building's stream; (2) the oracle with ENGINE math (must fail on every tag that uses sin, cos or
hypot; count reported); (3) a record decoder with one decimal count off by one; (4) for 6d, the hybrid blob of a
different tile; (5) for 6e, a run table shifted by one triangle.

**Mutants** (one substitution each; each must fail the named slice's test): `pyRound` as round-half-up; `pyRound`
with `trunc` for `floor` (negative values); `linspace` last element computed instead of set to `b`; `cmpTuple`
comparing the first element only; an unstable sort; `merge` tolerance 1e-4 -> 1e-3; `clip` keeping the boundary on
the other side; `solve3` without partial pivoting; `hypot` as `sqrt(x*x + y*y)`; native `f64::sin` for `fmath`;
`powi(2)` for the product; `f64::max` for `js_max`; quad triangles `0 1 3, 1 2 3`; box face order permuted;
materials in name order (BTreeMap); uv scale applied before the frame change; `Math.fround` applied one step
early; arch step count without the `- 1e-9`; `2 * nh + 1` off by one; span pick without the `i < best` tie rule;
zone boundary `<=` for `<`; a rejected element still cutting its hole; FEAT runs taken before the half/float
partition.

**Invalid fixtures the core must refuse (no blob):** tables of another kind; tables with another `style_version`;
a FACD back-reference that points forward; a non-canonical varint; an unknown element type; a wall material absent
from the tables; BSHL segment count different from the record's walls; an arch with rise 0 that yields NaN;
FEAT runs with a gap or an overlap; an abi 3 blob offered to the abi 4 parser.

## 3. R2-4e0: the prerequisite for making bake the default

Purpose: close the three conditions of R2-4d coordinator decision 2 so that R2-4f can flip the default.

### 3.1 Invariants
- E-I1. Each layout is within its own D2 budget against the exact source (already gated per tile). R2-4e0 adds no
  new geometry rule; it bounds what the budget means on screen for a viewer at street level.
- E-I2. The chunk-mesh path adds nothing over per-draw layout 2 (0 pixels; held in every earlier run).
- E-I3. A default flip changes which path runs, never what an explicit flag means: `core=0` stays the old reader
  request for request (R2-4c B6).

### 3.2 Step A, offline, no GPU (Codex, about 3 h; node on one core, about 1 min of CPU)
Tool `research/places/r2/tools/r24e0_shift.mjs` (new), inputs: the pinned r24c2 site, both layouts decoded by the
installed worker (as `r24d_uv.mjs` does), plus the exact float source from the expander.
- Cameras (fixed in the tool before any run; fly resolution 2,541 x 1,055, 45 degrees vertical):
  F1 square to a rowhouse front at 4 m, eye 1.6 m above the pavement; F2 along the same facade at 10 degrees
  (grazing); F3 a detailed front (arches or stone work, chosen from the R2-5a census or by triangle density) at
  5 m; F4 road paint at a grazing angle (review section 5 item 4). All four outside the private zone and off the
  home street (memory rule); chosen near start views Street 1-10, which already pass the zone rule.
- Reports per camera, facade and geometry classes separately: max, p99, p50 screen displacement in pixels of
  classic vs source, bake vs source, classic vs bake; max texel shift at mip 0 through the UV Jacobian; normals
  byte comparison between layouts.
- Pass rule, derived before running (DEDUCED from the 2.0 mm facade/L2 budget; one pixel at distance d is
  2 d tan(22.5 deg) / 1055 = 3.14 mm at 4 m): bake vs source <= 2.0 mm x sqrt(3) / 3.14 mm = **1.1 px** at 4 m,
  scaled by 4/d for other distances; classic vs bake <= twice that (the sum rule of decision 10.10a). A larger
  value means a budget or frame bug and stops the slice. The p99 and the texel shift are reported, not gated.

### 3.3 Step B, pixels, GPU window (coordinator runs)
- Fixture: the existing R2-4c/4d pixel page at full size, views F1-F4, arms classic / perDraw (layout 2 per
  draw) / bake, plus a classic repeat: 4 views x 4 captures = 16 captures, twice = 32.
- Pass rule (fixed here, before any image exists):
  1. classic vs classic repeat: 0 pixels. perDraw vs bake: 0 pixels.
  2. classic vs bake: every pixel with a channel delta >= 17 lies within 2 px of an edge of the classic image
     (Sobel mask, threshold fixed in the tool); no connected patch of >= 64 px with mean delta > 4 (the
     reviewer's rule, review section 5 item 4).
  3. Reported, not gated: share of changed pixels, maximum delta, delta histogram.
  4. Visual read by Fable on native-scale crops, three per view (window reveal, arch or cornice, wall/ground
     joint), written as "no visible difference" or a named difference. A named difference holds the flip.
- The crops go to the owner in chat (memory: send new renders; these cameras avoid the private area).

### 3.4 Step C, steady-frame over-draw tolerance
- Why it exists (DEDUCED): a chunk Mesh is culled as one sphere and three r147 then draws every group of it.
  LOCAL-MEASURED (R2-4d): 1.68x calls and +9.2 % triangles in culled views; 119 -> 419 calls (3.5x) and +17 % in
  the close-up; render delta p50 0.0-0.1 ms on the RTX 3060.
- Tolerance, stated from a frame budget and written after seeing that data (review finding 12 asks to say so):
  the steady render may cost at most 3 % of a 60 Hz frame more than classic.
  - T1: `renderer.render` time, bake minus same-rep classic, p50 <= **0.5 ms** and p95 <= 1.0 ms, on the three
    fixed views, on F1-F4, and along the street path restricted to the 8 dense run tiles (>= 99 draws).
  - T2: draw calls per steady frame in every street-level view <= **1,000** in the bake arm (ESTIMATE of a safe
    count for a draw-call-bound integrated GPU; HYPOTHESIS until such a device is measured; reported with the
    classic count beside it).
  - Triangles: reported only (+17 % of a close-up view is vertex work the T1 time already includes).
- If T1 or T2 fails: do not flip. Named remedies to design then (not now): order draws inside a class by a
  spatial key before chunking so chunks are compact; lower `max_groups`. Both change `out.rs` chunk tables and
  the 33 digests, so they are a slice with its own review.
- The dense-tile charged cost (bake 3.10 ms on 8 tiles, R2-4d correction) is re-measured in the same window and
  reported. It is not a new gate: the 3.0 ms gate was defined and met on the run mix. If the coordinator wants
  margin on dense tiles, that is the held `warmup=1` arm, outside this slice.

### 3.5 Step D, tests with the default inverted (prep in R2-4e0, flip in R2-4f)
- ONE switch (R2-4f): `CORE_REQUESTED = Q.get('core') !== '0'`, `BAKE = CORE && Q.get('bake') !== '0'`,
  `warmup` stays opt-in. Replaces: opt-in `core=1`, `bake=1`. Reverting is those two expressions.
- Prep (no behaviour change, lands first): every test and tool URL names `core=` and `bake=` explicitly; a lint
  test fails on any reader URL in compiler/tests and research/places/r2/tools that names neither.
- Fail-first: run the suite once with the two expressions flipped and no test edits; the failing tests are the
  ones that relied on the implicit default; the list goes into the notes and must be empty after the prep.
- Acceptance of R2-4f: suite green with the flip; `?core=0` gives the request, unit and show sequence of the
  reader before the edit (T-R14 unchanged); default gives exactly today's `core=1&bake=1` sequence; the site's
  `objects.files` lists the three core files with sha256, the reader checks the `.wasm` bytes against the index
  before compiling; fallbacks = 0, badBlob = 0, refused = 0 on Fells; a per-tile core error still falls back to JS
  and is counted (until R2-9). Mutants: default left off (lint and sequence tests fail); `bake=0` ignored;
  wasm sha check removed (fixture with one flipped byte must show the "unavailable" reason, not a tile).
- `test_r2_probe.py` pins reader.js to revision 093e794 and already fails setup on 42 tests; R2-4f must not
  "fix" that by repinning silently. Coordinator decides: retire the probe tests or pin a probe copy.

### 3.6 GPU window: what, where, minutes (ESTIMATE)
| Item | Minutes |
|---|---|
| Pin verify, warm-up load | 3 |
| Step B: 32 captures | 6 |
| Step C: street 30 m/s, classic and bake, 3 reps, ABAB, with per-frame render time and calls (6 runs) | 8 |
| Step C: the seven static views, 2 arms, 300 frames each | 3 |
| Margin | 3-5 |
| Total | **about 23-25** |

- Machine. Either satisfies condition (a); the plan asks for one and records the other as a residual.
  - Windows PC, RTX 3060, ANGLE D3D11: the machine of the gate numbers and of the 1.68x measurement, the driver
    stack most visitors have, and it does not wait for the BeamNG session. Needs a fresh project folder with the
    new tool pins and views (as R2-4d: fresh folder, plan hash before and after, run attached to a live session).
    About 25 min of window plus about 15 min of copy and pin checks.
  - Main PC, 7900 XTX, real Chromium on Linux: what R2-4d decision 3 named for the close-up and the dense-tile
    check. Needs "gpu clear 35 min" from Earth main; the same 23-25 min fit inside it. No copy step.
  - Recommendation: run on whichever is free first; prefer Windows for Step C (the tolerance is about weak
    devices and D3D11 call overhead; a 7900 XTX will pass T1 without telling us much). If the main PC goes first,
    Step C there is "reported" and the Windows Step C still gates the flip.
- No GPU is needed for Step A, the prep of Step D, or any R2-5/6 slice.

## 4. Failure cases for new data, and the ONE mechanism for each new thing

There is no new stored instruction format (finding 0.3). New things and their single owner:

| New thing | ONE authoritative mechanism | Replaces |
|---|---|---|
| Core files in the site (`instr/o3e_reader.wasm`, `core_glue.mjs`, `core_worker.mjs`) | listed with sha256 in `objects.files` by `objects5.site_files`; hashed into the build id; reader verifies the wasm bytes against the index before `WebAssembly.compile` | the test-site link made by `tools/make_site_r2.sh` |
| Default path | the two expressions of 3.5 in reader.js | opt-in flags |
| Rules in the core | `facade/*` behind `o3e_tables_load` + tile decode (abi 4); `RULES` constant checked against tables `style_version` | reader_hook.mjs, o3i_facade.mjs, facade_expand.mjs on the shipping path (they stay in the repo as oracles) |
| Tagged element stream | `emit.rs` (and the JS tap for tests) | implicit call order |
| FEAT runs | `out.rs` writes them from run lengths that `facade/meshes.rs` counts and `pack.rs` carries through the partition | reserved zero fields `feat_off`, `first_run`, `n_runs` |
| Oracle math | `setMath` with the core's exports | engine `Math` in identity tests |

| Failure case | What happens (required behaviour) | Test |
|---|---|---|
| Partial write of a site | unchanged rule: staging folder, checks, then rename; `latest.json` last. The wasm is written with the other `instr/` files in the same stage | existing build tests + a killed-build fixture that must leave no `latest.json` pointing at a build without its core files |
| Stale wasm against a new index (HTTP cache, mixed deploy; `instr/` is site-level, not under the build id) | sha mismatch -> core "unavailable", reason shown in `S.core.why`; before R2-9 the JS path serves, after R2-9 a message and no tiles. Never a tile from an unverified module | flipped-byte and old-file fixtures |
| Stale JS glue against a new wasm | `o3e_abi_version` mismatch refused by core_glue (exists) | abi fixture (exists, extend to 4) |
| Stale tables | sha256 from the index (404) and `style_version` (405); no tile | fixtures |
| Old blob layout offered to a new parser, or the reverse | `readBlob` refuses on `abi`/`layout`; counted in `badBlob` | invalid fixture list of 2.5 |
| Reused tile id across builds | root digest per object in the index; handle generations in the ABI (exists) | existing |
| Reused or shifted feature rows | rows are positions in THIS tile's IDS chunk and are never persisted; only the IDS triple (class, source, key) leaves the reader (R2-4 K10). An editor override keyed by a row is a defect | 6e test: two builds of one tile with a building removed: triples stable, rows differ |
| Missing data: IDS absent or its digest wrong (ancillary) | tile renders; feature = none | 6e |
| Missing data: one of FACD/BSHL/FMAT | 201, no tile (exists) | existing |
| Missing data: element class absent from the corpus | cannot be shown correct by the corpus; synthetic records required (2.5) | census in 5a |
| Crash or cancel in the worker mid-tile | handle poisoned and freed; whole-tile transaction (R2-4c B8); tables stay loaded or are reloaded on worker restart before any facade tile | 10,000 decode/free cycles, decode after error, decode after tables reload (DESIGN.md test 8) |
| Race: tile job before tables are loaded (lazy load) | core returns 403-class "no tables" and the glue loads then retries once; never expands with no tables | worker test |
| Cross-platform float | only `+ - * /`, sqrt, floor, ceil, trunc, abs and `fmath` (libm compiled in); no `mul_add`, no `powi`, no `f64::max/min/round`; big-endian and x87 refused at compile time (DESIGN.md 2.7) | wasm32 = native sha256 per blob, checked-in digest list |
| Decimal parsing of tables and records | records: integer n and decimal count d, value = n / 10^d with 10^d from an exact table (d <= 15), one IEEE division (as records.py states); tables: Rust decimal-to-f64 parse, which must be correctly rounded like `JSON.parse` (DEDUCED; shown by the bit-equality test of 5b on every table number) | 5b |
| JS object key order (integer-like keys iterate first in JS) | R2-5n must list every iteration over a table or record object; the Rust `Dict` keeps file order, so any site where JS order differs from file order needs an explicit rule | 5n review |
| NaN or infinity out of a rule | 409 before pack; no blob | arch rise 0 fixture |
| Determinism under load or thread count | the core is single-threaded per instance, no clock, no randomness (C1); p95 timing is measured, never an input | digest test repeated 3 times in one process and across two processes |

## 5. Effort, order for the next three days, risks, owner decisions

### 5.1 Effort (ESTIMATE; assumes one Codex implementer at a time on this PC because of the load rule)
- Track G (gate): R2-4e0 half a day + one window; R2-4f one day; GEN-F2 half a day. **About 2 working days.**
- Track P (port): R2-5n half a day; 5a half a day; 5b one day; 5c two days; 6a-6c three to four days (two if run
  on two build hosts); 6d one day; 6e half a day. **About 8-10 working days; it does not finish in three.**
  DESIGN.md called the port "the long pole"; the JS is 1,102 lines but each line carries Python-in-JS semantics.
- R2-7: about 5 days and a visual design; R2-8 one day; R2-9 half a day plus a decision run.

### 5.2 Proposed order
- **Day 1 (Dec 17):** R2-4e0 Step A tool and run (Codex; Fable reads numbers). R2-4e0 Step D prep: explicit flags
  in all test URLs + lint (Codex). R2-5n invariant note (Fable; Codex or Gemini reviews). GPU window for Steps B
  and C on the first free machine. Evening: R2-5a hooks and census.
- **Day 2 (Dec 18):** R2-4f (Codex; Fable review) if 4e0 passed; else the over-draw remedy note. R2-5b (Codex).
  R2-7-0 measurement from the tap stream (cheap, informs whether R2-7 is worth its five days).
- **Day 3 (Dec 19):** GEN-F2. R2-5c starts (two days). CITY-fmt2 design note (section 7) so the city path is not
  discovered late. Report to the owner: gate status H1-H5 and decision O1.
- After: R2-5c finish, R2-6a/b/c, 6d, 6e, then R2-8 and R2-9; R2-7 by its own decision.

### 5.3 Risks
1. Port semantics (HIGH likelihood of small findings): `truthy`, missing-vs-null, object key order, sort
   stability, half-even rounding. Mitigation: the note first (5n), the tagged stream (P2), mutants. A second
   repair round on one class triggers reassessment per AGENTS.md; the fallback is to stay on the hybrid.
2. Corpus blindness (MEDIUM): Fells may not exercise some element classes (portal, column, oriel, awning are
   candidates; unknown until the 5a census). Bit-exact on Fells then proves nothing for them. Mitigation in 2.5.
3. Over-draw tolerance fails on Windows (LOW-MEDIUM): then the default flip waits for a chunk-ordering slice.
4. Build id churn (CERTAIN, small): 5a and R2-4f each move the format-2 build id; pins on the Windows copy and
   in verify_sites.json must be re-made. Mitigation: land 5a's shipped-JS edit and R2-4f's site-file change in
   ONE site refresh if their timing allows; keep old builds beside the new one as before.
5. Value-model speed (LOW): if the generic `Value` makes Rust slower than 50 ms p95, typed fast paths for the
   hot classes are a follow-up; the criterion allows "reported with a profile".
6. Evidence base is one neighbourhood, 205 materials, no alphaTest and no transparent material; layout 2 refuses
   transparent materials (R2-4c O1). A city with glass canopies or fences hits that refusal. Listed in section 7.
7. The dense-tile number (3.10 ms) is above the line the gate was written for. Honest wording must stay:
   "met on the run mix, not on dense tiles".
8. Machine load: load average 26-30 today. Cargo builds and the node corpus checks must be serial and niced, or
   moved to a LAN host; timing criteria (6d p95) need a quiet core.

### 5.4 Decisions the OWNER must make
- **O1 (the only owner-level one now). What "reader is ready" means for the two gates.**
  The instruction files do not change with the Rust port (finding 0.3), and after track G the default reader
  builds everything from instruction files with nothing baked; the facade rules would still be JavaScript.
  - Option A: "ready" = track G done (about 2 days). City build may start then; hosting is announced then;
    the port continues behind it and swaps in without touching the files.
  - Option B: "ready" = rules in Rust and no JS on the shipping path (R2-6d + R2-9, about 2 weeks).
  - Planner's recommendation: A for starting the city build (it only writes instruction files, and it is the
    long-running job), B for hosting (the public demo then shows the final reader). This is a reading of the
    owner's words, so it is asked, not assumed.
- Later, not now: the look of the mid-distance facade level (R2-7c, a visual choice); fail closed without
  WebAssembly at R2-9 (AE 4 says it is decided then).
- Coordinator-level, not owner: which machine runs the window; T2's 1,000-call figure; retiring test_r2_probe;
  whether 5a and 4f share one site refresh; hybrid `Value` model (P3).

## 6. Adversarial self-review
- The claim "geometry gate already met on Fells" rests on two index files and a folder listing. It says nothing
  about a flags-off build or the city engine; both are named as open (H2, H5). It also relies on the
  coordinator's rule that stored geometry counts; under the owner's own words ("terrain, roads, roofs, ground,
  facades" replaced by instruction files) GEO2 is a compact copy of generator triangles, not a rule. If the owner
  means rules for those classes too, the gate is far away (INSTR-5 section 3 showed L1 cannot be parametric
  within 0.5 mm). The plan assumes the coordinator's reading and says so here.
- The 1.1 px rule of Step A is derived from the budget, but the budget itself was set at "no worse than today"
  (R2-4 section 8), not from a visual requirement. Step B's by-eye read is the only visual evidence.
- T2 (1,000 calls) is an ESTIMATE with no device behind it. It is a guard against an unmeasured class of
  hardware, and it could be wrong in either direction.
- The tagged stream needs edits inside every rule method of the shipped JS. "No output change" is proven on
  Fells only; a class absent from Fells could be changed by the edit unnoticed. The synthetic records of 2.5
  cover this only if they are written before 5a lands. Order them so: fixtures first, then the hook.
- Slice sizes for 5c and 6b are the least certain; arches use trig at fixed angles where 63 of 8,448 engine
  values differ from libm, so any slip in the hook shows up there first.
- The plan keeps a generic `Value` model for speed of porting. It defers a typed record schema, which the editor
  and the generator-calls-the-core step (R7) will want. That debt is stated, not solved.
- Not designed here: R2-7's record and shader, the transparent-material path, per-feature ids for geometry
  classes, texture streaming, the BeamNG adapter, the city engine changes.

## 7. What the city build needs beyond this (dependencies only, not planned here)
1. Owner decision O1.
2. CITY-fmt2: the chunk engine (`compiler/web/chunks.py`, `facade_objects`) writing format-2 one-object-per-tile
   output, including per-chunk facade frames, which format 2 refuses today; and where that frame lives for the
   core and for BeamNG (a host transform today).
3. Layout-2 fit on real tiles: full-size L0/L1 tiles exceed the 16-bit frame budget (R2-4 decision 10.8); they
   fall back to layout 0 per tile. Confirm the share on a city sample.
4. A material library with alphaTest or transparent materials: layout 2 refuses transparent tiles today (O1 of
   R2-4c); mixed alphaTest chunks are demoted.
5. Element classes and wall materials outside the Fells corpus (risk 2): the build must fail closed on 406/407,
   and the census must be rerun on the first city chunks.
6. Data scope: real property limited to the registered fields (PROJECT_STATE); lidar 277/277 done; the
   product-scoped terms registry decision named in the chunks.py header.
7. Disk and load rules: stop under 100 GB free on /home (444 GB free at the time of writing, LOCAL-MEASURED
   here); chunked build under `nice` with resume; a size estimate from a small multi-chunk sample first.
8. Index scale: one index.json with every node for a whole city (33 nodes today) and the reader's selection cost
   at that size: unmeasured.
9. Verification at city scale of F-I1 (facade_check per chunk) and of the H1 scan rule.

## 8. Owner decision O1 (recorded by the coordinator, 2026-12-16 about 9:25 PM EST)

The owner chose, through the question UI, that "reader ready" for starting the city build means: facade rules in Rust and NO JavaScript facade code shipped (track P, about 8-10 working days, plus R2-8, R2-9), not the cheaper track-G-only definition. Track G (R2-4e0, R2-4f, GEN-F2) still runs first because it makes the default path safe and reversible and does not conflict with track P. City build and hosting stay on hold until track P and the stored-geometry verification are complete.

## 9. Coordinator decisions on the R2-5n open questions (2026-12-16, about 9:35 PM EST; engineering, not owner-level)

1. 6d criterion: ACCEPTED. The pinned 33 engine-math digests may move; the gate is equality with the hybrid run on core math; pinned-map equality is reported only.
2. Value model: ACCEPTED, one `Num(f64)`.
3. Strict domain: ACCEPTED. Rust refuses the 8 classes the JS tolerates (RO-1..8, code 411), consistent with fail-closed decision AE.
4. The latent `z0 / q` tie rounding difference (shell.py half-even vs o3i_facade.mjs half-up): the JS is the oracle for the port, so the port follows the JS. The Python side is logged as a generator defect to be fixed or proven unreachable in R2-5b (owner: the R2-5b implementer; a test must show whether any real tie occurs in the Fells records). Not blocking R2-5a.
5. Plan P4 wording corrected as the note says (box faces fixed f, t, b, l, r).
6. Whether 6d changes the blob `abi` field: undecided; the note's masked-byte set covers both cases, so it does not block.
Status: R2-5n revision 2 awaits the Gemini re-review; R2-5a/5b start only after ACCEPT or ACCEPT-WITH-RESIDUALS.

## 10. New reader defect reported by the BeamNG-side session (O3E-BNG-01, 2026-12-16, about 9:55 PM EST)

LOCAL-MEASURED by that session on r2/r24d build 11d01dc0870ed760: 4 of 4 L0 to L1 and 13 of 25 L1 to L2 child boxes escape the parent box (example: parent 1_-1_0 max z 6.05 against child 2_-2_0 max z 26.69), and reader.js prunes children by the parent box (lines about 857, 884, and the select/ideal-at path about 1061), so a view whose ray lies behind the parent's box but inside a child's can skip real geometry; confirmed by a decoded roof triangle. Their proposed fix: bottom-up conservative subtree bounds (each node box = union of its own and its descendants' boxes) plus an independent leaf-traversal regression test. Status: NOT yet in any slice of mine. Added to track G as slice R2-4g (reader fix + generator or reader-side bound union + test), before R2-4f flips any default. The reviewer text is in their reviews/O3E-BNG-01.md (not yet read by me).

## 11. More findings from the BeamNG-side session (O3E-BNG-01, about 10:00 PM EST; LOCAL-MEASURED by them, not yet verified by me)

1. On build 11d01dc0870ed760, across 166 validated chunk keys, 173,098 of 505,991 L2 oriented triangle positions recur exactly (integer mm) inside their own L1 parent, including 137,145 of 222,395 `roads_surface` (61.67 %); two matches have repeated vertices. Candidate idea for the stored-size goal: parent-referenced runs with exact appearance residuals and a standalone fallback; measure cold dependencies before deciding. HYPOTHESIS for size benefit; goes to the R2-7-0 measurement slice, not a commitment.
2. tile_worker rejected a wrong root but accepted swapping both the file and the root of 1_-1_0 into 1_0_0 metadata (possible 512 m placement error). Requirement added to R2-8 and the generator: manifest-bound tile key and frame checks plus a build identity, failing closed.

## 12. City-build prerequisites from the BeamNG-side review (reviews/O3E-BNG-01.md, CHANGES-REQUIRED; about 10:05 PM EST; LOCAL-MEASURED by that session, I have read sections 1 and 3 only)

Added to my gate list (city build stays on hold until all are done, on top of owner decision O1):
1. R2-4g parent-box escape fix (section 10 above).
2. City writer: `compiler/web/stream.py` city-stitch still writes GLB plus INSTR-3 and framed facade files; needs one shared bounded single-tile format-2 writer used by both the region and the city path, with a multi-chunk fixture (crossing roads, frame rotation, empty cells, repeated assets, facade-only tile), zero GLB/pack dependencies, valid roots, stable ids, streaming peak memory within the limit.
3. Disk floor: the city scheduler admits jobs on 4,000 + 60,000 MiB and the stitch loop has no floor guard, so it does not enforce the owner's 100 GB rule. One byte budget per filesystem covering in-flight reservations, temporaries, stitch and final replacement; recheck before bounded writes; stop resumably on low space or ENOSPC; tests exactly at the floor, one byte below, concurrent workers, restart.
4. Placement identity: a canonical manifest digest over all spatial and dependency metadata (hierarchy, bounds, frames, LOD policy), requested tile key validated against the manifest, as in section 11 item 2.
Not mine to plan now (their domain, listed for awareness): collision/contact payload and Earth-fixed datum for BeamNG, Rust companion plus Lua mod, B-1..6 experiments; B-4 at 8192 samples x 2 m cannot cover the configured 16.5 x 21 km box.

## 13. Editor and release findings from the BeamNG-side review (about 10:10 PM EST; LOCAL-MEASURED by them, replay in their review section 11; not yet verified by me)

1. The city `chunk_region` does not project editor ops: a toy log passes on the full region but the east half gives OPS_OUTSIDE_REGION for a tree and a review mark. Needed before editor edits can reach a city build (EDIT-32 follow-up).
2. Two Fells releases share all 33 identical compressed objects (4,706,571 B) under different build URLs: use immutable digest-addressed object URLs, pin active releases, keep old dependencies, map approved edits by stable owner and support.
3. Reader failures are terminal (`reader.js` about lines 566, 904, 955): add a transient-retry path. Candidate reader slice with R2-4g; not yet scheduled.
No new city-build gates beyond section 12.

## 14. R2-5n revision 3: root-cause reassessment and scope cut (coordinator, 2026-12-17 about 12:00 AM EST)

Two CHANGES-REQUIRED rounds triggered the AGENTS.md root-cause reassessment. Cause (Fable, hypothesis confirmed): mutant inputs and slice gates were written on paper and never executed, so each round replaced unexecuted claims with new ones. Structural fix accepted: rule M-EXEC (a mutant counts as acceptance evidence only once it has been run and seen to fail; runner compiler/tests/r25_mutants.py with KILLED/SURVIVED output checked into each slice handoff; 22 must-demonstrate mutants).
SCOPE CUT accepted by the coordinator: on hostile (non-generator) inputs, "Rust output equals JS output" becomes a REPORTED residual, not a gate. Reason: production records come from the Python generator with its validators, and Rust refuses malformed input fail-closed. Gates that stay: byte-identity on the Fells corpus and S_valid, no trap, no 419, the refusal codes. This weakens invariant I-2 as first written and is recorded here on purpose.

## 15. R2-5n after review 3: owner decision (2026-12-17 about 12:20 AM EST)

Review 3 (reviews/R2-5n-review-3.md, Codex) again CHANGES-REQUIRED: 8 major + 1 minor findings. Third round, so AGENTS.md asked for redesign or scope cut; the owner chose IMPLEMENT-AND-MEASURE via AskUserQuestion. Meaning: no more paper revisions of R2-5n_NOTE.md. The byte-identity comparison (Rust vs the JS oracle on the Fells corpus) is the real gate; the 9 review-3 findings become a per-slice checklist in the slice dispatch prompts; the note is corrected only where a run proves it wrong. Findings most likely to change slice design: empty-facade refusal is 206 not 205 (tile.rs:273-276); the tap does not exist before 5a so 5a must freeze hand-written targets and prove hook neutrality first; two S_valid targets (M5c-8 zone-boundary, no-zone portal null) are unreachable as written; a Python-encoded z0 tie (2.5 vs half-even) needs a gate in 5b; glass balconies and >2 oriel windows are generator-reachable; 6e needs a triangle-ownership oracle (pack.rs:315-357).

## 16. R2-4e0 rule 2 replacement: independent review (Codex, 2026-12-17 about 2:20 AM EST)

reviews/R2-4e0-rule2-review.md: CHANGES-REQUIRED on the coordinator proposal (Gemini timed out twice, so Codex reviewed). Findings, all DEDUCED by the reviewer and accepted as the new design for a future R2-4e0 rerun (not yet run; needs a GPU window from Earth main):
1. Geometry-only is not enough: keep zero-pixel controls and cross-rep stability, and add a rendered appearance check of each production layout against a position-matched source reference (source re-rendered with only positions changed to independently computed grid positions per layout; keep material binding, transforms, culling under test), with the old edge and patch tests applied after subtracting the predicted displacement image.
2. Geometric limit per layout vs source: <= 2.0 mm per world axis at every corresponding vertex, and Euclidean screen displacement <= 4.4 / z px at source depth z (1.10 px at 4 m kept); pair limit 8.8 / z. With this, F2 (1.220703/1.221657 mm; 1.3493 px at 1.32054 m) passes without exception, including clipped interiors, by an analytic bound (<3.985 px*m).
3. F1 hairline and the visual read stay HELD: native-scale source/classic/bake side-by-side crops, flip-in-place, predeclared subpixel offsets; a classic-only crack closed by bake can be an improvement only if source continuity proves it; decide beforehand that registration alone or a removed classic artifact is permissible; supply missing feature crops (F2 foreground, F4 paint).
4. Timing T1 rerun: four fresh adjacent pairs per workload scheduled AB|BA|BA|AB (A classic, B bake), every pair must pass p50 <= 0.5 ms and p95 <= 1.0 ms, no pooling; new reducer, re-pin plan; separate timing from imagery (time budget 1,352 s for timing alone vs a 1,920 s window).
5. Narrow causal claims: 'no global bias detected on this corpus'; the different-rounding-grid explanation is supported but local offsets are not excluded.
Bake stays OPT-IN. Next step is after R2-6d/6e: write the frozen rerun plan, then request a window.

## 17. City prerequisites: owner decisions (2026-12-17 about 2:35 AM EST, AskUserQuestion) and slice order

Design note: research/places/r2/R2-CITY_PREREQ_NOTE.md (Fable, 399 lines; reviewer claims confirmed by source read). OWNER ANSWERS: (1) disk floor stays 100 GB (not GiB); (2) the 250 GB data-root cap of 2026-12-09 does NOT apply to the city build: only the free-space floor on /home applies; (3) reader retry is NOT required to start the build (before hosting); (4) the chunk phase may start only after the chunk-format slices are done and tested (C-0, C-2a, C-1a, C-1b with a multi-chunk fixture); stitch-side slices (C-1c, C-2b, C-3a, C-4a) may finish while chunks run. COORDINATOR: a second pinned checkout for the city run is acceptable (version_lock puts HEAD into the plan digest); the manifest digest changes every pinned build id once (tests, BeamNG kit must be told). Order now: C-0 ops guard + pinned checkout, C-2a byte budget (Python, compiler/web only), then C-1a writer extraction, C-1b format-2 stitch; reader slice only after R2-6d.
