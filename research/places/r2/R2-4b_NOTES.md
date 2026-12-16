# R2-4b design before code

DEDUCED — §10.7 authorizes provisional A2. The invariant is one rounding
from emitted source vertices on one lattice per tile and class. Repacking
layout 0 stacks errors. Per-chunk frames break seam equality. Keep compiler
objects, origins and fac.frame unchanged. Tile owns the transaction. pack.rs
alone computes frames, quanta and measured errors. Geometry is complete at
begin, so scan the class there before packing integer positions (1000 µm
quanta are already snapped). For raw parts retain compact f32 positions
until finish, dropping unused vertices. Snap facade minima down in f64 with
floor(x * 1000) / 1000. Use max(extents, .001) / 65535 (* 1 in part),
JS round and saturating u16, then f32 reconstruction. Reject measured
error above 3100 µm for L0/L1 geometry or 2000 otherwise (208). Packed
input is refused before reading it (207). Keep 209 for invalid raw rows,
counts and UVs and layout-0 raw position faults. Never use ratios to gate.

DEDUCED — out.rs alone plans and writes blobs. Layout 0 stays wire 2.
ABI 3 opts byte 2 selects layout, u16 at 6 is the group cap (host default
24 for layout 2, explicit zero unlimited, reserved zero on layout 0).
Layout 2 header 72, feat_off 60 zero, frames_off 64, aligned class-ordered
48-byte records including ceil(error in µm), 64-byte chunks with integer
bounds over all vertices, 88-byte draws with zero run fields. Test parser
resolves alphaTest and transparent by draw material like the future reader.
The material library owns those flags. No duplicate bits in reserved space.
Production glue remains classic only. JS reference uses the existing part
and gpuMesh paths. quant_check and geom_check consume that oracle because
the build checks facades and geometry separately before merging.

DEDUCED — Failed adds/finish poison handles, cancel/free discard scratch,
no partial output, shared mutable frame state or persistent cache. Keep
generation checks, root pins and ABI refusal. Missing data, bad lengths,
unknown layouts, nonfinite values, stale IDs and malformed tables must
fail closed. Cover signed zero, ties, degenerate axes, large singletons,
negative minima, f64 operation order and cross-target hashes. No renderer,
warm scheduling, feature identity or editor change. §3.5 needs R2-4d.

DEDUCED — First demonstrate K5 failure on classic blobs and ratio failure
on 0_0_-1. Require §4.3 T-B1..8 including every draw and vertex, K7,
80,507,314 bytes, 33 native/wasm matches per key, frozen cceaef73 map,
per-class measured budgets, caps 0/24, 207–209 and paired mean L2 worker
delta <=2 ms (begin through blob copy on identical expanded inputs).
Exercise isolated substitutions and corrupt parser inputs. Keep Rust
diff below the stop line and review failure paths before hand-back.

## Timing reassessment before changing the traversal

LOCAL-MEASURED — Initial same-binary delta +1.87 ms. Reusing exact part
extrema removed one source scan, but the paired comparison to an actual
b8877c8 build still missed T-B8 (+2.265 ms). The two controls differ.

DEDUCED — The first writer scanned every vertex four times, twice per
draw and twice per chunk. A chunk box is exactly the union of draw boxes.
Replace the independent chunk scans with a reduction over draw boxes,
then evaluate both squared radii in the same vertex traversal. A singleton
has one centre. Keep all bounds logic in out.rs. Emit complete 8-byte
position rows and accumulate error locally in pack.rs. Recheck unchanged
maps and run the same alternating benchmark against b8877c8. Shared
facade minima prefer -0 when signs tie across UV parts, so partition
order cannot change frame bits. Classic extrema keep first occurrence.

## R2-4b-fix design before code (§10 item 8, M1)

DEDUCED — Keep the shared JS oracle as the single owner of measured D2
eligibility. Compare ceil(error in µm) inclusively, independent of the
classic per-draw checks. Both CLI gates report class verdicts and reduce
all present classes to one tile flag. Only explicit strict test calls
throw 208. A wide sparse tile may fit, so neither grid size nor a relaxed
budget decides eligibility. Retain Rust finish as the final guard.
Test full-width L1/L0/L2 GEO2 through both subprocesses with individually
small draws, mixed classes, strict refusal and the pinned classic map.
Keep invalid object/identity failures separate. Unsupported quanta must
not be interpreted as millimetres.

DEDUCED — The test index records frame verdict and chosen layout per node.
R2-4c owns the production writer and reader. Combine geometry and facade
results for the same tile and build before publishing the index, default
missing or stale evidence to classic and retry classic on 208. No shared
cache or partial index updates here. Recheck both targets and order,
rounding and parser faults in isolated scratch builds.

LOCAL-MEASURED — The gate JSON keeps frames[].max_err_um and limit on
measured frames and adds frames[].verdict with fits, errorUm, budgetUm,
level and extent (largest axis in metres after snapping, before the step
floor). Unsupported geometry quanta return fits=false with null errorUm
and extent. Each object's frameFits requires nonempty evidence and all
reported classes fitting. The in-memory test index stores frameFits and
layout (2 if eligible under a bake request, else 0). The test report also
retains class evidence. Layout 2 is exercised on all eligible Fells nodes
for parity testing. Production enablement by level is separate from
eligibility. R2-4c must persist the actual chosen layout alongside the
verdict, including classic when baking is disabled.

## R2-4b-refresh — reference sites

DEDUCED — Keep build_site and each site's latest.json authoritative. Change
only SITE in test_instr3/4/5 to site_r24b, site_all_r24b and site_r24b
respectively. This isolates the shipped JS change without moving historical
sites or duplicating IDs. Require fresh, separate outputs, expected IDs,
identical nonempty relative-path/SHA-256 maps for every object and a second
build via each test. Reject partial or stale trees and check for skips.

LOCAL-MEASURED — The data root refused mkdir (read-only). Staged under
`/tmp/claude-1000/r24b-refresh.ePjmU1mz/data` using instr3/site.sh with
`--facade-truth <data>/instr3/truth`, instr4/site.sh with `--instr-classes all`
and instr5/site.sh with no extra flags. Each SITE assignment accepts this
directory via O3E_INSTR_SITE_ROOT to leave attribution and real inputs at
DATA. With the override unset the same relative paths belong under DATA.
No assertion or skip condition changed. Installation of these three sibling
directories under DATA remains pending. Existing sites including 5b04
were left in place.

LOCAL-MEASURED — Old and new manifests matched exactly. SHA-256 below
covers sorted sha256sum lines relative to each build directory, including
the final LF. Per-file manifests and logs are one level above staging.

| Test | Old → new latest.json | Objects | SHA-256 of either manifest |
|---|---|---|---|
| test_instr3 | bbc79b6e81c2217f → db4f186839b0dbd9 | 24 f | `80a5ff591d3ce12dcb6466d151267fcece131e2a3692b9b8168426fa1b3482d2` |
| test_instr4 | 1232a65527d6716b → 81653a5dd7d1aa32 | 57 f + g | `5e8c09a054bf644add97e8da00481c087f7ca950d20eaea5c511d52078ea7960` |
| test_instr5 | ee48fd8e8a4d0761 → 11d01dc0870ed760 | 33 o | `93b86efba77ba5780c7bb919cac8d46cd717d8d939f715331549089713f5b185` |

LOCAL-MEASURED — INSTR-3 t and packs also matched (37 files,
`4d4bf75b180d54dfd3a1ee6d5a583a56da146a857c0f275c5793c34276798ff4`).

LOCAL-MEASURED — Sequential pytest with TMPDIR=/tmp and mkdtemp redirects
for DATA/{build/tmp,instr4,instr5} gave 18 passed and 2 failed (INSTR-3),
30 passed plus 12 subtests (INSTR-4), 29 passed (INSTR-5). No skips.
All three determinism tests passed, including WEB-5 flags off, kerbs only
and rejection of format 2 without the required inputs. Both Serve tests
(test_br_objects_carry_the_encoding and test_no_br_switch) failed at
socket creation with EPERM, unchanged. Peak sampled tree RSS 2,101,334,016 B.
