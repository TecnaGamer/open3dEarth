# GEO2 (GEOM v2) and the format-2 tile object: byte layout (INSTR-5)

Status: specification of what compiler/instr/geom2.py writes and compiler/instr/js/geo2_decode.mjs reads. A Rust/WASM
port must reproduce these steps exactly; test vectors: research/places/instr5/test_vectors.json (checked by
compiler/tests/test_instr5.py, Python writer + Python and JS decoders).

## 1. Tile object (format 2)
- File `o/<lvl>_<x>_<y>.o3i.br` = brotli (quality 11, window 2^24) of ONE O3I v0.1 container
  (compiler/instr/container.py: 64-byte header, 64-byte chunk entries, 8-aligned raw chunks, CRC32, sha256 root digest).
- Chunks, all keyed (level, x, y) of the tile, table sorted (level, y, x, type), each type at most once:
  `BSHL FACD FMAT` (critical, INSTR-3 facade records; L2 only, all three or none), `IDS ` (ancillary, stable ids),
  `GEO2` + `GMAT` (critical, together), `HGRD` (critical, L0 heightfield, INSTR-4). A reader refuses `GEOM` (v1) in a
  format-2 object and any unknown critical chunk.
- index.json: `"requires": ["o3e-tile-o3i@2"]`, `"objects": {"format": 2, "worker", "files" {path: sha256}, "tables",
  "tables_sha256", ...}`; per node `"obj": {"file", "root" (hex), "bytes" (served), "raw" (container)}`, `"fac": {"origin",
  "gpu"}` when it holds facades, `"geo": {"origin", "gpu"}` when it holds geometry. The root digest in the index pins
  the object.

## 2. Primitive encodings
- uvarint: LEB128, little-endian groups of 7 bits, high bit = continue; canonical (no trailing zero group); value < 2^53;
  at most 8 bytes.
- svarint: zigzag then uvarint: z = 2v for v >= 0, z = -2v - 1 for v < 0.
- stream set: uvarint n; n x (uvarint tag, uvarint count, uvarint nbytes); then the n stream bodies concatenated in that
  order. Exact length: trailing bytes are an error.

## 3. GEO2 chunk payload
One stream set per tile; streams grouped by kind across the tile's meshes (mesh m's values follow mesh m-1's):
| tag | count | values | type |
|---|---|---|---|
| 1 | 4 | version = 2, n_mesh (>= 1), q_um (position quantum, micrometres; 1000), uv_units (per repeat; 10000) | uvarint |
| 2 | 4 n_mesh | per mesh: nv (output vertices), nt (triangles, >= 1), flags (bit0 normals, bit1 uv), npos (<= nv) | uvarint |
| 3 | 3 sum(nt) | index code per triangle corner (3.2 step 1) | uvarint |
| 4 | sum(nv) | position reference code per output vertex (step 2) | uvarint |
| 5, 6, 7 | sum(npos) | position residual x (east), y (north), z (up), quanta, in WALK order (step 4) | svarint |
| 8, 9 | sum(nv of meshes with uv) | uv residual u, v (units), in walk order (step 5) | svarint |
| 10, 11, 12 | sum(nv of meshes with normals) | normal residual x, y, z (int8 values, level frame), walk order | svarint |
All twelve streams are always present (empty ones have count 0). GMAT (canonical JSON list of n_mesh material names,
UTF-8) names mesh m's material. Counts are checked exactly against the mesh headers.

### 3.2 Decode of one mesh (each step uses only earlier steps or earlier items of the same step)
1. Index codes -> T (3 nt output vertex ids), with a most-recently-used list L (at most 32 ids, most recent first) and
   h = -1: code 0 -> id = h + 1, h += 1; code 1..32 -> id = L[code - 1] (the slot must exist), removed from L;
   code >= 33 -> id = h - (code - 33) (must be >= 0; removed from L if present). Then id is inserted at the front of L,
   and L is cut to 32. At the end h + 1 == nv.
2. Position references -> pid (nv): cnt = 0; code 0 -> pid = cnt, cnt += 1; else pid = cnt - code (code <= cnt).
   At the end cnt == npos. Tp = pid[T] (position triangles).
3. Walk (from Tp only): edge lists: for t = 0..nt-1 and its directed edges (t0,t1), (t1,t2), (t2,t0) with p != q, append
   t to the list of the unordered pair {p, q}. Visited flags all false. For seed = 0..nt-1 in order: if not visited, mark
   it and push (seed, s = -1, -, -) to a FIFO queue; while the queue is not empty: pop (t, s, ea, eb) and append it to the
   walk; for k = 0..2 with p = Tp[t][k], q = Tp[t][(k+1)%3], p != q: for every triangle t2 in the list of {p, q} (ascending)
   not yet visited: mark it, push (t2, t, p, q).
4. Positions, per walk entry (t, s, ea, eb), corners k = 0..2 of t whose position x = Tp[t][k] is not yet known:
   prediction = s >= 0: with c = the first corner position of s (corner order) that is neither ea nor eb:
   P[ea] + P[eb] - P[c] (P[ea] if there is no such corner); s = -1: P of the first corner of t (corner order) whose
   position is known at this moment, else the last decoded position, else (0, 0, 0). P[x] = prediction + next residual.
   Output vertex positions = P[pid[v]].
5. Uv and normals, per walk entry (t, s, ...), corners k = 0..2 of t whose output vertex w is not yet decoded:
   sw = (s >= 0) the output vertex of the first corner of s whose position equals Tp[t][k], else none.
   - Uv (flag bit1): sw exists -> UV[sw]; else s >= 0 -> barycentric rule over s's corners (a, b, c) = T[s] (below), and
     UV[a] if it gives no value; s = -1 -> UV of the first corner of t already decoded, else of the last decoded vertex,
     else (0, 0). UV[w] = prediction + next residual.
   - Normal (flag bit0), after w's uv: sw exists, uv present and UV[w] != UV[sw] -> N[sw]; else the face prediction of t:
     with corner positions a, b, c (as doubles), e1 = b - a, e2 = c - a, (cx, cy, cz) = e1 x e2 (cx = e1y e2z - e1z e2y,
     cy = e1z e2x - e1x e2z, cz = e1x e2y - e1y e2x), ln = sqrt(cx^2 + cy^2 + cz^2); ln > 0 -> floor(127 (ci / ln) + 0.5)
     per axis, else 0. N[w] = prediction + next residual, each in [-127, 127].
   Barycentric rule (IEEE float64, this order): pa, pb, pc, pv = positions of a, b, c, w; e1 = pb - pa, e2 = pc - pa;
   n = |e1 x e2| per component; m = 0 if n0 >= n1 and n0 >= n2, else 1 if n1 >= n2, else 2; (i0, i1) = (1, 2) for m = 0,
   (0, 2) for m = 1, (0, 1) for m = 2; bx = pb[i0]-pa[i0], by = pb[i1]-pa[i1], cx, cy, px, py likewise (from pc, pv);
   den = bx cy - cx by; den == 0 -> no value; lb = (px cy - cx py) / den; lc = (bx py - px by) / den; |lb| > 1000 or
   |lc| > 1000 (or NaN) -> no value; value[k] = floor(UV[a][k] + lb (UV[b][k] - UV[a][k]) + lc (UV[c][k] - UV[a][k]) + 0.5).

### 3.3 Writer (canonical form)
Output vertices = exact weld of identical (position, normal, uv) integer tuples, first-use order over the triangles;
triangles kept in the generator's order and corner order, degenerate and duplicate ones included. Positions welded on
their own in first-use order over the output vertices (so pid is first-use ordered and step 2 codes are canonical).
Index codes: 0 for the next new id, else the MRU slot if present, else 33 + (h - id).

## 4. GPU layout (unchanged from INSTR-4)
compiler/instr/js/geom_decode.mjs gpuMesh: Uint16 x4 positions on one uniform step per mesh, int8 x4 normals (the
decoded values), Float32 uv = units / uv_units, Uint16 index when nv <= 65535.
