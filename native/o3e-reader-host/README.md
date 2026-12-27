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
export TMPDIR="$(mktemp -d)"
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

## DEDUCED — Library for hosts that draw single buildings

`o3e_reader_host` is the same code as a library. The instruction files stay
the only source. It writes no file and keeps no decoded form between calls.

- `store::Site::open(dir, area, pin)` checks one build once: pointer, pin,
  index, tables, materials and `frame.json`. With a pin it does not read
  latest.json, so a build stays usable after the next one is published.
  `Site` is plain data that threads can share. `near` lists the cells around
  a box and `object` returns one checked O3I.
- `frame::area_frame(record, digest)` reads the frame record that new builds
  store as `tiles/AREA/BUILD/frame.json`. Its SHA-256 must be the frame of
  the index. It gives latitude and longitude in degrees and the ellipsoidal
  height in metres (GRS 80). The axes must be east, north and up there.
  Sites without the file, or with cells more than 2 km from the origin, are
  refused.
- `buildings::Batch::load(site, cells)` decodes cells. `list` gives each
  building with its record id, outline, heights and a reason if it must not
  be drawn. `full` gives it as the browser draws it, in level metres. `plain`
  gives uncut walls, the roof and one flat picture for each element.
- Facades name their building. Roofs are merged by material, so each roof
  triangle goes to the outline below its centre, moved 5 cm inwards. The
  search covers the neighbouring cells. The smallest outline wins, so a house
  inside the outline of another keeps its roof. A building is drawn only if
  its outline closes within 1 cm and its main roof covers 0.97 to 1.10 of it.
  Chimneys, parapets and dormers are drawn too, but do not count for that.
- For a coarse form of the roof, `flat` says that nine tenths of the main roof
  are no steeper than 10 degrees, at one height or at several. Otherwise
  `down` is the direction most of it falls to, and `one_way` marks a lean-to.
- A record that cannot be read refuses its own building only (`rules`). Work
  is limited for each cell: outlines of more than 1024 edges stay open
  (`ring`), and walls with too many openings times faces are refused
  (`caps`). A cell of more than 4 MiB is skipped. A call that would keep more
  than 1 GiB fails, whatever the machine has.
- `Error::transient` tells which errors are worth another try.

`o3e-audit SITE [--json]` reports how much of a site can be drawn that way.
It prints counts, areas and shares, and no id, name or coordinate.

## DEDUCED — Shared reader interface

`Tile::read_at(bytes, root, opts, tables, (x,y))` and the additive export
`o3e_tile_begin_at(obj,len,root,opts,info,x,y)` check all chunk keys against
the requested signed i32 coordinates and opts.level (byte 3). Error 120
means ChunkKey. Existing ABI 4 opts, Info, handles and finish/free calls
are unchanged. Older unkeyed calls still require caller placement checks.
A shipped module without the new export cannot call it.

DEDUCED — Both format-2 readers require the declared glTF level axes,
`br` encoding and `o` directory. For cell widths 2048, 512 and 128 m,
each geo and fac origin must equal [x × width, y × width, 0] before
applying any facade frame. Each bbox has six finite numbers with minima
≤ maxima, err is finite and nonnegative, and object bytes and raw are
integers in [1, 67108864]. All chunk keys must match, even for unknown
ancillary chunks. Both Rust entry points skip those chunks and refuse
unknown critical chunks. The keyed path still requires critical flags
on recognized geometry and facade parts.

## DEDUCED — Offline replay

From the repository root on Linux with cached locked crates, Clippy,
Python 3 and Node (built-in zlib), run

```sh
bash native/o3e-reader-host/tests/check.sh
```

DEDUCED — The runner reconstructs the two host inputs from the read-only
`$O3E_DATA_ROOT/instr5/site_r24c2` archive (default data root
`$HOME/open3dearth-data`). Set `O3E_FELLS_ARCHIVE` to override the archive
directory, or pass district and streamed C-4a site directories as two
arguments. Reconstruction checks both original full pins. It omits browser
assets. The runner uses `PYTHON` (default python3), `O3E_TEST_CPU` (default
15) and a fresh directory under `TMPDIR`. If setting `CARGO_TARGET_DIR`,
reserve it for this run. Mutants compile serially in a scratch source copy.

Without the archive, `check.sh --synthetic` runs everything except the ABI
probe and the frozen Fells digests on the made-up site.

DEDUCED — Both forms first write two made-up sites with
`compiler/tests/synthetic_site.py`, so `PYTHON` needs the packages of
`compiler/requirements.lock`. The library tests compare every building with
what the compiler was given. `cargo test` alone skips them and says so,
unless `O3E_SYNTHETIC` lists folders with `site` and `truth.json`.

DEDUCED — Coverage includes the ABI probe, typed refusals, shared
`compiler/tests/manifest_vectors.json` cases, executed mutants and
132 complete outputs checked against the frozen R2-6e map and ordered
digests. The profile rows give the edit path, value, JS error and host
error. Null errors mean acceptance. `node` selects the first facade tile.
