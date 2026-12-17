# o3e-reader-host

## DEDUCED — Contract

This workspace binary reads one format-2 instruction object from a C-4a
site per invocation. A separate crate keeps the three Brotli packages out
of the reader library. The executable uses the same Rust tile transaction
and ABI 4 writer as wasm. No JavaScript runtime, network or Python is
needed by the host.

From the repository root on the R2-8 machine, with a writable scratch
directory and a fresh output filename outside the site, run

```sh
export TMPDIR=/tmp/claude-1000/r28
export CARGO_TARGET_DIR="$TMPDIR/target"
nice -n 19 taskset -c 15 cargo build --offline --locked --release -j1 \
    --manifest-path native/Cargo.toml -p o3e-reader-host
nice -n 19 taskset -c 15 "$CARGO_TARGET_DIR/release/o3e-reader-host" \
    "$SITE" fellspoint 2_-1_-1 0 "$TMPDIR/example.o3to" \
    --manifest "$MANIFEST_SHA256" --frame "$FRAME"
```

```text
o3e-reader-host SITE AREA L_X_Y 0|2 OUT [--manifest HEX] [--frame sha256:HEX]
```

- SITE is the directory containing tiles, objects and instr. AREA uses
  ASCII letters, digits, underscores and hyphens. Use canonical signed
  decimal cell indices. Layout 0 is classic, 2 baked, with the browser
  defaults of 524288 bytes and 24 groups for baked. The host never
  silently switches layouts. A caller may retry 208 with layout 0.
- Each request reads latest.json and the matching release pin.json.
  Pass the **full** expected 64-character lowercase manifest SHA-256 and
  the manifest frame string from the caller's trusted selection to prevent
  reuse across builds or frames. Without them the local pointer is trusted.
  Digests alone cannot authenticate a publisher or detect wholesale rollback.
- OUT must be a new file on a filesystem with hard links. The host writes
  and syncs a private sibling, rechecks latest, then links the complete blob
  without replacing another result. Accept only exit 0 with stdout equal to
  the lowercase SHA-256 of OUT plus newline. After interruption or broken
  stdout, a complete output or a temporary sibling may remain. Use a fresh
  destination for another request. Assume stable local directories and
  cooperating publishers. No lock is held after checking latest.
- Blobs carry tile-local vertices and optional FEAT. For placement, retain
  the same verified index. Apply the part origin in glTF axes (east, up,
  minus north), then the optional column-major fac.frame for facades.
  As in the browser this last transform belongs to the scene graph.
  GLB/pack data and material textures are outside the instruction blob.
- Every file read is capped at 64 MiB, including the decoded O3I. Manifest
  JSON is limited to depth 64 and 2^23 values. The implementation verifies
  materials, the selected object and required facade tables. It never
  executes site code, consults the logical o/ alias or scans unrelated
  stored bodies. Archived pre-manifest sites cannot be used directly.

| Exit | stderr prefix | Meaning |
| --- | --- | --- |
| 2 | USAGE | Invalid arguments or unsafe output location |
| 3 | TRANSIENT | Local I/O or allocation failure, including missing input and existing output |
| 4 | INTEGRITY | Invalid metadata, stale pin, stored digest, stream, root, key or decode |
| 5 | UNSUPPORTED | Unsupported format, rules, requirements or layout capability |

DEDUCED — Core errors also include the enum name and decimal code.
The host has no persistent state or retry loop. Retry transient input faults
with bounded attempts in the caller. Treat integrity failures as terminal
for the pinned request.

## DEDUCED — Shared reader interface

`Tile::read_at(bytes, root, opts, tables, (x,y))` and the additive export
`o3e_tile_begin_at(obj,len,root,opts,info,x,y)` check all chunk keys against
the requested signed i32 coordinates and opts.level (byte 3). Error 120
means ChunkKey. Existing ABI 4 opts, Info, handles and finish/free calls
are unchanged. Older unkeyed calls still require caller placement checks.
A shipped module without the new export cannot call it.

## LOCAL-MEASURED — Replay inputs

See handoffs/R2-8-1.md for results. From the repository root, set TMPDIR
and CARGO_TARGET_DIR as above, and pass C-4a Fells sites in R2-6e index
order to the serial test driver. The fault generator and ABI probe use
the already available Python Brotli module. No tests need JavaScript.

```sh
bash native/o3e-reader-host/tests/check.sh "$SITE" "$STREAMED_SITE"
```

DEDUCED — The driver compares each stored blob with the checked-in wasm/Node
SHA-256 map and both ordered map hashes. It also tests forged fixtures
against independently recomputed Python manifest pins. Mutations compile
in an isolated source copy under TMPDIR and share the designated Cargo
target serially. Run with exclusive use of that target.
