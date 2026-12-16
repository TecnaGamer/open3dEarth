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
