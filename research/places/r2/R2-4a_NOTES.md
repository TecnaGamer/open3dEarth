# R2-4a design before implementation

LOCAL-MEASURED — The installed wasm32 target and native harness reproduced the
33-object R2-3b map cceaef73…b333 with r2_blob_dump.mjs on 5b04c17b6c86582b.
The frozen layout-0 header contains 2. The existing JS glue and r2_digest
require export version 2 and are outside this assignment.

DEDUCED — ABI 3 identifies the functions and Opts (version 3, layout 0,
old flags, zero reserved fields). Keep the blob version 2 for layout 0.
RawDesc is repr(C), wasm32 LE words name, name_len, nv, ni, pos, nrm, uv,
idx, run_lengths, n_runs. Runs are reserved null/zero until 4e. Use the
same live exact-allocation check as PackedDesc for arrays. Require a live
40-byte descriptor on wasm to reject dangling or truncated input before
reading. Caller owns inputs for one synchronous call on the worker thread.
No new production JS integration in this slice. The test host calls the
exports directly and uses readBlob for the frozen wire format.

DEDUCED — One Rust packer replaces JS quantise for raw calls. Borrow typed
rows, weld all eight bits-of-f32 words by first occurrence, union triangle
edges, shift by floor of component minima, classify the whole component
by reconstructed half error, partition stably half first, compact in corner
order and frame each part independently. Hash iteration cannot define output.
Use fallible bounded scratch arrays and direct LE encoding into owned Draw
arenas. Reusing add_packed would revalidate and copy each arena. Tile owns
source IDs and cumulative budgets across both calls, out.rs alone writes
chunks, bounds, names and rebased indices. No changes to instructions,
geometry, reader, scheduling, layout 2 or feature identity.

DEDUCED — Reject nonfinite rows including unused vertices, invalid indices,
counts and excess raw budgets with 209. Check reconstructed position and
float UV against 2 mm and 1/2048. Unit-vector rounding error is bounded by
sqrt(3)/254 in length, hence angle below one degree. Degenerates use +Y.
Use f64 JS rounding, explicit binary16 ties to even, f32 stores and strict
extrema comparisons for signed zero. An add failure poisons the ABI handle
before publication. Free/cancel discards state, generations prevent stale
reuse, no shared scratch or persisted state survives worker failure/restart.

DEDUCED — First substitute another draw at the raw boundary and require T-A1
to fail. Compare JS by src on all 1,790 draws (874 float), material, frame
bits, attribute bytes, format, index width and values. Match all 33 CSV
hashes, ordered map and native versus wasm. Require 209 fixtures without
traps, stale and failed handles inaccessible, at least eight single-change
mutants killed. Measure one paired pass over 25 L2 tiles on CPU 15 after
warm-up, sum wasm add_raw time / JS quantise time <= 0.4. Exclude expansion,
input staging, finish and validation from both timers. Record load.
