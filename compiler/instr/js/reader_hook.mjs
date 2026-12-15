// INSTR-2 reader hook: one tile's facade chunks (FACD + BSHL + FMAT raw payloads, already verified and decompressed by
// the O3I container reader) -> GPU-ready arrays per material, in the reader's three.js frame. Pure ES module; meant to
// run in a Web Worker (postMessage the arrays with their buffers as transferables). Not wired into compiler/web yet:
// see handoffs/INSTR-2-reader-hook.patch for the proposed call site in compiler/web/static/reader.js.
//
//   facadeMeshes(facd, bshl, fmat, tables, origin=[0,0,0]) -> [{material, position Float32Array (x, y, z three frame,
//        relative to origin given in level metres), normal Float32Array, uv Float32Array (library uv_scale applied,
//        as matlib.LibOut.arrays does), index Uint32Array}], plus {buildings, triangles, ms}
// Level frame (east, north, up) -> three (x = east, y = up, z = -north), as reader.js L(p).
import { expandTile } from "./o3i_facade.mjs";

export function facadeMeshes(facd, bshl, fmat, tables, origin = [0, 0, 0]) {
  const t0 = (typeof performance !== "undefined" ? performance.now() : 0);
  const res = expandTile(facd, bshl, fmat, tables);
  const acc = new Map();
  let tris = 0;
  for (const b of res) {
    for (const [name, d] of b.mats) {
      if (!d.nv) continue;
      let a = acc.get(name);
      if (!a) { a = { parts: [], nv: 0, ni: 0 }; acc.set(name, a); }
      a.parts.push(d); a.nv += d.nv; a.ni += d.T.length;
      tris += d.T.length / 3;
    }
  }
  const scaleOf = res.length ? res[0].uvScale : {};
  const out = [];
  for (const [name, a] of acc) {
    const P = new Float32Array(3 * a.nv), N = new Float32Array(3 * a.nv), UV = new Float32Array(2 * a.nv), I = new Uint32Array(a.ni);
    const sc = scaleOf[name] || [1, 1];
    let v = 0, k = 0;
    for (const d of a.parts) {
      for (let i = 0; i < d.nv; i++) {
        const x = d.P[3 * i] - origin[0], y = d.P[3 * i + 1] - origin[1], z = d.P[3 * i + 2] - origin[2];
        P[3 * (v + i)] = x; P[3 * (v + i) + 1] = z; P[3 * (v + i) + 2] = -y;
        N[3 * (v + i)] = d.N[3 * i]; N[3 * (v + i) + 1] = d.N[3 * i + 2]; N[3 * (v + i) + 2] = -d.N[3 * i + 1];
        UV[2 * (v + i)] = d.UV[2 * i] * sc[0]; UV[2 * (v + i) + 1] = d.UV[2 * i + 1] * sc[1];
      }
      for (const t of d.T) I[k++] = t + v;
      v += d.nv;
    }
    out.push({ material: name, position: P, normal: N, uv: UV, index: I });
  }
  return { meshes: out, buildings: res.length, triangles: tris, ms: (typeof performance !== "undefined" ? performance.now() : 0) - t0 };
}
