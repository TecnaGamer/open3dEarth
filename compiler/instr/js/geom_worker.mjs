// INSTR-4: the browser reader's geometry worker (module worker; research/places/instr4/DESIGN_NOTES.md). One message per tile:
//   in : {type: "tile", id, buf (ArrayBuffer, the decoded O3I object; transferred), root (hex, from index.json)}
//   out: {type: "tile", id, meshes: [{material, lo, step, pos, nrm|null, uv|null, index, bytes}], stats} (arrays transferred)
//        | {type: "error", id, error}
// Fail closed: container fully checked (CRC, raw sha256 per chunk, root digest against the index) before decoding; GMAT
// and GEOM come together and name the same number of meshes; HGRD (L0 heightfield) is expanded by geom_l0.mjs.
import { readO3I, O3IError } from "./o3i_read.mjs";
import { decodeGeom, decodeNames, gpuMesh } from "./geom_decode.mjs";
import { hgrdMeshes } from "./geom_l0.mjs";

const KNOWN = new Set(["GEOM", "GMAT", "HGRD"]);

export async function decodeTile(u8, root) {
  const t0 = performance.now();
  const f = await readO3I(u8, KNOWN, root);
  const by = {};
  for (const e of f.chunks) {
    if (!e.known) continue;
    if (by[e.type]) throw new O3IError("two " + e.type + " chunks in one tile object");
    by[e.type] = e;
  }
  const out = [];
  let tris = 0;
  if (by.GEOM || by.GMAT) {
    if (!by.GEOM || !by.GMAT) throw new O3IError("GEOM and GMAT must come together");
    const names = decodeNames(by.GMAT.payload), g = decodeGeom(by.GEOM.payload);
    if (names.length !== g.meshes.length) throw new O3IError("GMAT and GEOM name different mesh counts");
    g.meshes.forEach((m, k) => { const q = gpuMesh(m, g.qUm, g.uvUnits); q.material = names[k]; out.push(q); tris += m.nt; });
  }
  if (by.HGRD) for (const q of hgrdMeshes(by.HGRD.payload, by.HGRD)) { out.push(q); tris += q.nt; }
  if (!out.length) throw new O3IError("tile object without geometry");
  return { meshes: out, stats: { triangles: tris, ms: performance.now() - t0 } };
}

if (typeof self !== "undefined" && typeof self.postMessage === "function" && typeof window === "undefined") {
  self.onmessage = async (ev) => {
    const msg = ev.data;
    try {
      const r = await decodeTile(new Uint8Array(msg.buf), msg.root);
      const meshes = r.meshes.map((m) => ({ material: m.material, lo: m.lo, step: m.step, pos: m.pos, nrm: m.nrm, uv: m.uv,
        index: m.index, bytes: m.bytes }));
      const tr = [];
      for (const m of meshes) for (const k of ["pos", "nrm", "uv", "index"]) if (m[k]) tr.push(m[k].buffer);
      r.stats.gpu_bytes = meshes.reduce((s, m) => s + m.bytes, 0);
      self.postMessage({ type: "tile", id: msg.id, meshes, stats: r.stats }, [...new Set(tr)]);
    } catch (e) {
      self.postMessage({ type: "error", id: msg.id, error: String(e && e.message || e) });
    }
  };
  self.postMessage({ type: "ready" });
}
