# Terrain heights of the instruction files: one pyramid of corrections

Labels per AGENTS.md. Code: `native/o3e-terrain` (writer and reader), `compiler/instr/terrain.py` (reference, slow on purpose).
Owner directive: `requirements/USER_DIRECTIVE_2026-12-27_instruction_files_earth.md`. Why terrain first: `../bne1/STORAGE.md`, it is
96 % of the estimated whole-Earth size today.

**Status: writer, reader and tests exist. Nothing uses them yet:** no site is built with it, no chunk type is registered, no published
file changes. Section 6 lists what is missing.

## 1. Idea
Each level is stored as the correction of the level above. A reader has the coarse ground first and refines it where it needs to; the
coarser levels need no copy of their own. A tile that would correct nothing visible is not stored.

## 2. Invariants
| # | Invariant | Checked by |
|---|---|---|
| T1 | Every post a tile codes is within half a step of its source, rounded up to a whole millimetre | both test files |
| T2 | `set::build`: every source height is within the tolerance of the ground drawn from the finest tiles kept, bilinear between posts | `heights.rs` |
| T3 | Two tiles that meet draw the same edge, whatever their levels, to 1-2 mm of rounding | `heights.rs`, `test_instr_terrain.py` |
| T4 | The same input gives the same bytes on every machine. Integers only | shared `vectors.txt`, Rust = Python |
| T5 | Damaged bytes give an error or wrong heights, never a crash or more than 257 x 257 posts of work | 40,000 damaged tiles |
| T6 | A child never waits for anything but its parent | by construction |

A decoder cannot notice every damaged byte. The container's digests do that, as for every other chunk.
19 deliberately wrong versions all fail (`native/o3e-terrain/tests/mutants.py`, 45 s).

## 3. A tile
2^k cells a side, k from 1 to 8, so 2^k + 1 posts; row by row, rows from edge 0 to edge 1. Heights are whole millimetres below 2^24 in
size, exact in a 32-bit float. A child covers a quarter of its parent at half the spacing: the parent's posts are every second post of the child.

| Byte | Field |
|---|---|
| 0 | version, 1 |
| 1 | k |
| 2 | start: the tile begins from 2^start cells a side. 0 without a parent, else 1 to k - 1 (k - 1 for a normal child) |
| 3 | flags: 1 child, 2 restate. Other bits must be 0 |
| 4 | step in mm, u16 LE, not 0 |
| 6 | one step for each edge, 4 x u16 LE: row 0, last row, column 0, last column. 0 = locked |
| 14 | without a parent, or with restate: the four corners, 4 x i32 LE, true heights |
| then | range coder bytes. Zero bytes at the end are left out |

- **restate** corrects the parent's posts as well: another source, or a finer step than the parent had.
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

## 5. Measured (LOCAL-MEASURED)
27 windows of real ground beside roads in Europe, North America and Australia (map heights kept as BNE test fixtures), 0.26 km2 each at 2 m posts, and 16.8 km2 at 32 m posts. KB per km2, mean, including 64 bytes
of container table per tile. "Today" is `compiler/instr/grid.py` at the same step with brotli 11, without a table entry. "Tolerance" is the largest error.

| Tolerance | Step | 2 m: today | new, 128 cells | new, 256 cells | 32 m: today | new, 128 cells |
|---|---|---|---|---|---|---|
| 5 cm | 10 cm | 48.7 | 29.7 | **27.4** | 0.63 | 0.64 |
| 10 cm | 20 cm | 37.4 | 18.3 | **16.3** | 0.51 | 0.50 |
| 25 cm | 50 cm | 24.4 | 9.4 | **7.6** | 0.38 | 0.33 |
| 50 cm | 1 m | 16.8 | 5.8 | **4.2** | 0.29 | 0.23 |
| 1 m | 2 m | 12.0 | 3.6 | **2.3** | 0.22 | 0.15 |

- The new figures hold every coarser level as well. The old ones hold one level.
- A step of twice the tolerance is the smallest choice everywhere. 256 cells beat 128, 128 beat 64.
- Typical error is well below the limit: 46 mm rms at a tolerance of 100 mm. The height difference between neighbouring posts is off by 43 mm rms.
- Reading: about 80 to 120 MB/s of heights on one core here, about 3 ms for a tile of 256 cells.
- On rough country at 32 m posts and fine steps there is no gain: that data is close to noise.

**Read these sizes with care.** Most of the "2 m" windows are smoother than true 2 m ground: their slopes carry next to nothing finer than 8 to 10 m.
Real lidar ground will cost more, how much more is not known. To repeat: `cargo run --release -p o3e-terrain --example measure`.

Scaled to 134 M km2 of ice-free land at 2 m posts everywhere (ESTIMATE, smooth-data caveat): 3.7 TB at 5 cm, 2.2 TB at 10 cm, 0.6 TB at 50 cm.
A coarser finest level where the source is coarser makes the real total smaller; true lidar makes it larger.

## 6. Not decided, not done
1. **Chunk type and meaning**: a tile says nothing about where it is. Its key, vertical datum and epoch, source, and whether the ground
   is measured, derived or invented belong to a record beside it.
2. **Global grid**: the format does not depend on it. Owner decision before anything is distributed (`../bne1/STORAGE.md`).
3. **Holes** (water without a bed, no data): not in the tile. A separate mask or the water layer.
4. **Kerbs, walls and cuts**: a height grid cannot hold them; they come from the road and building recipes.
5. **Building it into a site**, and reading it in the page and in BeamNG.Earth. The city build's files are being changed elsewhere, so this crate stands alone.
6. **A true lidar sample** to size it honestly.

## 7. Rejected
Storing each level by itself (today): pays for the same ground again at every level. Multiples of the step as heights: staircases, more
bytes. Straight-line prediction: 5 to 11 % more bytes at steps of 5 to 25 cm. Choosing the smoother of the two curves: 1 % fewer bytes, more
rules (both measured with the rounded prediction).
