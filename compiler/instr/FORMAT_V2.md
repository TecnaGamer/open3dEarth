# Format 2 geometry conformance

DEDUCED — This supplements the [byte layout and prediction rules](../../research/places/instr5/FORMAT_V2.md).
The Python writers raise `InstrError` before returning an invalid body. Numeric codes below belong
to the Rust reader. Some historical decoders accept a wider input range than writers may emit.

## Reader limits

DEDUCED — Bounds are inclusive unless stated otherwise. The object cap is 64 MiB (2^26 bytes).
Ordered stream tags start at 1. Counts and lengths fit u32 (0..4,294,967,295), counts cannot
exceed byte extents, and each stream must be consumed exactly. Canonical unsigned LEB128 values
use at most 8 bytes and are at most 2^53 − 1. Signed values use zigzag. The Python signed
encoder limits magnitude to 2^52 − 1. Reconstructed UV, HGRD coordinates and heights must
have magnitude at most 2^53 − 1, including heights at masked corners.

- GEO2 has 12 streams, version 2, a 4-value header and 4 fields per mesh. Both position
  quantum and UV units must be positive. Each chunk has 1..65,536 meshes, at most 2^20
  (1,048,576) output vertices after tuple welding and 3 × 2^20 (3,145,728) corners, hence
  at most 1,048,576 triangles. Each mesh has nt ≥ 1, 1 ≤ npos ≤ nv ≤ 3 × nt and flags
  0..3. Normals are in −127..127. Index code 0 introduces a vertex, 1..32 select recent
  slots and 33 or higher encode distance below the high-water mark.
- Each emitted position component satisfies **|P| ≤ 2^51** in integer quanta. Thus
  |a + b| ≤ 2^52 and |a + b − c| ≤ 3 × 2^51. Both operations are exact in binary64.
  Signed residual limits still apply independently. The writer enforces this narrower
  domain even though older readers accept some larger positions.
  For UV prediction, coordinate spans through 2^26 guarantee exact cross-product
  components. Above that span the writer checks that integer and binary64 projection
  choices predict the same UV. A mismatch would invalidate the stored residual.
- Per mesh, count every occurrence of each welded position in the triangle corners as
  its valence. For every triangle (x,y,z), visit (x,y), (y,z), (z,x). Each (a,b) with
  a ≠ b costs valence(a), even if the neighbour was already visited. Loops cost zero.
  The sum must be ≤ 768 × nt (256 per corner on average). UV and normal seams do not
  split position valence. This is a work limit, not a maximum individual valence.
- GMAT and HGRD each allow at most 65,536 names. GMAT has one per GEO2 mesh in order.
  A table is a UTF-8 JSON array. A single leading UTF-8 BOM is stripped before JSON
  parsing. Each entry is a nonempty string of 1..199 UTF-16 code units with no lone
  surrogate. HGRD material codes are 0 for absent or 1..number of names.
- HGRD requires positive nx, ny and step, with (nx + 1)(ny + 1) ≤ 2^18 (262,144)
  grid corners. Exactly 5 streams have counts [4, 2, 1, nx × ny, number of names].
  The nested grid has 3 streams with counts [4, number of runs, number of corners],
  matching dimensions and step. Alternating valid/invalid runs cover every corner
  exactly. Only the first run may be zero. Coordinates are checked for emitted quads.
  Heights reconstruct in binary64 as ((residual + up) + left) − diagonal.
  The writer verifies exact reconstruction when height magnitudes exceed
  floor((2^53 − 1) / 3), where intermediate sums could round.

DEDUCED — Geometry failures use these stable stream codes from
[error.rs](../../native/o3e-reader/src/error.rs).

| Code | Meaning |
|---|---|
| 300 ShortStream | Truncated stream or varint |
| 301 NonCanonical | Overlong varint |
| 302 Range | Varint, u32 field or reconstructed value out of range |
| 303 Streams | Wrong stream set, version, tag order or trailing bytes |
| 304 Count | Inconsistent counts, count arithmetic overflow or invalid GEO2 units |
| 305 Mesh | Invalid mesh descriptor or flags |
| 306 Vertex | Invalid index code, recent slot or vertex count |
| 307 Position | Invalid position reference or count |
| 308 Normal | Normal outside −127..127 |
| 309 Grid | Invalid grid header, shape, step or grid/name stream metadata |
| 310 Mask | Zero run after the first or wrong mask coverage |
| 311 Material | Invalid name table, name count or material reference |
| 312 Budget | Mesh, vertex, corner, name, incidence work or grid corner budget exceeded |
