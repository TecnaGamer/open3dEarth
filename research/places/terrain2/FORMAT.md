# Terrain heights of the instruction files: one pyramid of corrections

Labels per AGENTS.md. Code: `native/o3e-terrain` (writer and reader), `compiler/instr/terrain.py` (reference, slow on purpose),
`compiler/instr/terrain_site.py` (the layer in a site folder).
Owner directive: `requirements/USER_DIRECTIVE_2026-12-27_instruction_files_earth.md`. Why terrain first: `../bne1/STORAGE.md`, it is
96 % of the estimated whole-Earth size today.

**Status: writer, reader, tests and a layer for a site folder exist. No app reads it yet**, and no published site changes. A test site of
13 places from US laser surveys is written and read back within its tolerance. Section 7 lists what is missing.

## 1. Idea
Each level is stored as the correction of the level above. A reader has the coarse ground first and refines it where it needs to; the
coarser levels need no copy of their own. A tile that would correct nothing visible is not stored.

## 2. Invariants
| # | Invariant | Checked by |
|---|---|---|
| T1 | Every post a tile codes is within half the step of its halving of its source, rounded up to a whole millimetre | both test files |
| T2 | `set::build`: every source height is within the tolerance of the ground drawn from the finest tiles kept, bilinear between posts | `heights.rs` |
| T3 | Two tiles that meet draw the same edge, whatever their levels, to 1-2 mm of rounding | `heights.rs`, `test_instr_terrain.py` |
| T4 | The same input gives the same bytes on every machine. Integers only | shared `vectors.txt`, Rust = Python |
| T5 | Damaged bytes give an error or wrong heights, never a crash or more than 257 x 257 posts of work | 40,000 damaged tiles |
| T6 | A child never waits for anything but its parent | by construction |

A decoder cannot notice every damaged byte. The container's digests do that, as for every other chunk.
24 deliberately wrong versions all fail (`native/o3e-terrain/tests/mutants.py`, about a minute).

## 3. A tile
2^k cells a side, k from 1 to 8, so 2^k + 1 posts; row by row, rows from edge 0 to edge 1. Heights are whole millimetres below 2^24 in
size, exact in a 32-bit float. A child covers a quarter of its parent at half the spacing: the parent's posts are every second post of the child.

| Byte | Field |
|---|---|
| 0 | version, 1 |
| 1 | k |
| 2 | start: the tile begins from 2^start cells a side. 0 without a parent, else 1 to k - 1 (k - 1 for a normal child) |
| 3 | bit 0 child, bit 1 restate, bits 2 and 3 must be 0, bits 4 to 7 finer |
| 4 | step in mm of the last halving, u16 LE, not 0 |
| 6 | one step for each edge, 4 x u16 LE: row 0, last row, column 0, last column. 0 = locked |
| 14 | without a parent, or with restate: the four corners, 4 x i32 LE, true heights |
| then | range coder bytes. Zero bytes at the end are left out |

- **restate** corrects the parent's posts as well: another source, or a finer step than the parent had.
- **finer**: where posts are 2^d cells apart the step is `step >> min(d, finer)`, at least 1 mm. It holds for the edges too. With tiles over
  several levels, `set::build` counts from the finest level, so a coarse tile carries a smaller step in its header.
- **locked**: the neighbour has no tile on this level, so the edge stays the straight line its parent's patch draws. The line's posts are not stored.
- An unlocked edge must have the same step and the same source posts on both sides. Then both sides decode the same heights, since edges
  are predicted from their own posts only. The writer has to see to this; the reader cannot check it from one tile.

## 4. Coding
Order: with restate, the edges and then the inner posts of the parent grid. Then, for each halving from spacing w to s = w/2: edge posts,
centres of the w-squares, posts between them row by row.

- **Prediction**: edge posts, the mean of the two neighbours on the edge. Others, the mean of two curves through four posts in line
  (weights -1, 9, 9, -1 over 16; next to an edge through three, 3, 6, -1 over 8): the two diagonals for centres, row and column for the rest.
- **Correction**: height = prediction + n x step. The prediction is NOT rounded to a multiple of the step. Rounding it turns a gentle
  slope into a staircase that then has to be corrected: it cost 1.4 to 3 times the bytes (LOCAL-MEASURED, first version of this crate).
- **Bits**: adaptive binary range coder; a probability is the mean of a fast (1/16) and a slow (1/128) estimate. The size of n is coded in
  unary up to 14, then Exp-Golomb, then the sign. The contexts are the kind of post and the size to expect: from corrections of
  neighbours already known, and from how far the two curves disagree.

The reference code is the exact definition of rounding and contexts.

## 5. Coarse levels must be more exact than the last one
With one step for all levels every height kept its tolerance and the ground was still wrong for driving: on gentle country lone
posts stood up to a whole step (20 cm) above or below their neighbours. The limit on heights does not see that; a shaded picture did.
A small error of a coarse post spreads over the posts between, some of them pass the limit by a millimetre and are then moved by a full step.

1 m laser ground, tolerance 10 cm, mean KB per km2 of 6 places. A bump here is a post that sticks out by more than 6 cm in both directions
where the source is smooth (LOCAL-MEASURED):

| step, finer | KB per km2 | San Francisco: rms error, bumps per 1000 posts | Long Island |
|---|---|---|---|
| 20 cm, 0 | 33.3 | 43 mm, 3.0 | 43 mm, 3.4 |
| **20 cm, 1** | **42.3** | **26 mm, 0.2** | **26 mm, 0.1** |
| 20 cm, 2 | 46.8 | 22 mm, 0.1 | 23 mm, 0.1 |
| 10 cm, 0 | 67.2 | 23 mm, 2.0 | 24 mm, 3.5 |
| 10 cm, 2, correct only beyond 10 cm | 42.9 | 39 mm, 0.5 | 41 mm, 0.6 |

So finer = 1 is the default. Faint specks of a few centimetres remain on very flat fields. Roads do not depend on it: their surface
comes from the road recipe. Where cars leave the road on flat country, use a tolerance of 5 cm.

## 6. Measured sizes (LOCAL-MEASURED)
Finer = 1, step twice the tolerance, 256 cells. KB per km2, mean, including 64 bytes of container table per tile. "Today" is
`compiler/instr/grid.py` at the same largest error with brotli 11. The new figures hold every coarser level as well, the old ones one level.

**Laser ground**: 13 places in 12 US states, 1.05 km2 each, USGS 3DEP 1 m elevation (US public domain), the centre of the middle file of
a survey chosen by its name before looking at it. A 14th had holes. 2 m posts are the weighted mean of the 1 m posts.

| Tolerance | 2 m: today | 2 m: new | flattest to steepest place | 1 m: today | 1 m: new | flattest to steepest place |
|---|---|---|---|---|---|---|
| 5 cm | 55.4 | **43.6** | 2.3 to 157 | 177.8 | **118.7** | 9.5 to 451 |
| 10 cm | 42.6 | **28.1** | 1.2 to 120 | 132.8 | **70.6** | 4.4 to 325 |
| 25 cm | 29.8 | **14.7** | 0.5 to 78 | 89.3 | **34.0** | 1.6 to 194 |
| 50 cm | 21.5 | **8.7** | 0.2 to 54 | 63.1 | **18.7** | 0.2 to 125 |

**Map heights** (27 windows beside roads in Europe, North America and Australia, kept as BNE test fixtures), 2 m posts: 32.1, 20.0, 10.0 and
5.8 KB at the same tolerances. They are smoother than real ground, slopes carry next to nothing finer than 8 to 10 m, and so 1.4 to 1.5 times too small.

- The country decides more than the format: a canyon costs 100 times a river delta.
- Reading: about 85 to 105 MB/s of heights on one core here, about 3 ms for a tile of 256 cells.
- To repeat: `cargo run --release -p o3e-terrain --example measure`.

Scaled to 134 M km2 of ice-free land with the plain mean of the 13 places (ESTIMATE; they are not a fair sample of the Earth, steep ones are over-represented):

| Posts everywhere | 5 cm | 10 cm | 50 cm |
|---|---|---|---|
| 2 m | 5.8 TB | 3.8 TB | 1.2 TB |
| 1 m | 15.9 TB | 9.5 TB | 2.5 TB |

## 7. The layer in a site
`compiler/instr/terrain_site.py` writes `terrain/<area>/<build>/index.json` with its pin `latest.json`, and objects by digest in
`terrain/objects/`. An object is an ordinary container file; chunk type `HPYR` (critical) is one tile, its level, x and y are its place. An object
holds a tile and up to two levels below it, at most 21 tiles. The index says where post (0, 0) is, coordinate system, spacing, vertical datum,
source, licence, and whether the ground is measured, a surface model, derived or invented. Rows run from south to north.
A missing tile below a present one means its parent is good enough. A listed object that cannot be read is an error.

Not decided, not done:
1. **In the page together with a site's buildings**: section 8 shows the ground alone. (BeamNG.Earth reads the layer: its
   `server/o3iground.py` and `docs/INSTRUCTION_FILES.md`. Off by default; not tested in the game. LOCAL-MEASURED 2026-12-28:
   its height tiles at zoom 15 and 16 stay within 0.10 m of the thirteen USGS samples.)
2. **Publishing**: the next publish of a site drops folders it does not know (`compiler/web/object_store.py`, `_retain`), and the site scanner does
   not know the layer. Those files are being changed elsewhere now, so the layer is written on its own.
3. **Global grid**: the test layers lie in the survey's own flat grid. Owner decision before anything is distributed (`../bne1/STORAGE.md`).
4. **One index per area** does not scale to the Earth; it needs a tree of indexes.
5. **Holes** (water without a bed, no data): refused by the writer. A separate mask or the water layer.
6. **Kerbs, walls and cuts**: a height grid cannot hold them; they come from the road and building recipes.

## 9. Rejected
Storing each level by itself (today): pays for the same ground again at every level. Multiples of the step as heights: staircases, more
bytes. Straight-line prediction: 5 to 11 % more bytes at steps of 5 to 25 cm. Choosing the smoother of the two curves: 1 % fewer bytes, more
rules (both measured with the rounded prediction).

## 8. The ground in the browser viewer
Show the layers of a site that holds only ground:

    <venv python> -m compiler.web.terrain_view SITE --three <three-0.147.0 dir>
    python3 -I -B compiler/web/serve.py --dir SITE

`reader.js` starts `terrain.mjs` for `?terrain=<area>`, or when the page itself names an area. Without either, nothing changes. `?px=` is the
size on screen, in pixels, above which a cell is split (3); `?budget=` the graphics memory in MB (400); `?stats` shows counts.

What must stay true:
- The page draws from the instruction file: pin, index, objects, each checked against its SHA-256. No baked mesh or picture is served.
- One decoder: `compiler/instr/js/o3e_terrain.wasm` is `native/o3e-terrain` built by `native/o3e-terrain-wasm`
  (`cargo build --release -p o3e-terrain-wasm --target wasm32-unknown-unknown`). Rebuild and commit it when that code changes.
- A parent quarter stays until its finer tile is ready, so loading never opens a hole. Pieces of different detail do not meet exactly; walls hang
  from their edges, as deep as the widest gap that the shown levels can have (`gaps`). There is none on the outer border.
- Colours come from steepness alone and the page says so. Nothing in the file knows the ground cover.

Tests: `compiler/tests/test_terrain_view.py` (pieces against the native program, edges, page in a browser).
