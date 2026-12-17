// Test oracle only. Legacy transport. Geometry-only jobs can still run without WebAssembly.
import { readO3I, O3IError } from "./o3i_read.mjs";
import { decodeGeo2 } from "./geo2_decode.mjs";
import { decodeNames, gpuMesh } from "./geom_decode.mjs";
import { hgrdMeshes } from "./geom_l0.mjs";

const KNOWN = new Set(["FACD", "BSHL", "FMAT", "GEO2", "GMAT", "HGRD"]);
import {classic,reader} from "./classic.mjs";
import {checkPlacement} from "./core_glue.mjs";
let source,frame;
const cancelled = new Set();

function checkCancel(id) {
  if (!cancelled.has(id)) return;
  cancelled.delete(id);
  const e = new Error("cancelled");
  e.cancelled = true;
  throw e;
}

export async function decodeTileObject(u8, root) {
  const t0 = performance.now();
  const f = await readO3I(u8, KNOWN, root);
  const by = {};
  for (const e of f.chunks) {
    if (!e.known) continue;
    if (by[e.type]) throw new O3IError("two " + e.type + " chunks in one tile object");
    by[e.type] = e;
  }
  const t1 = performance.now();
  let fac = null, geo = null;
  if (by.FACD || by.BSHL || by.FMAT) {
    if (!by.FACD || !by.BSHL || !by.FMAT) throw new O3IError("FACD, BSHL and FMAT must come together");
    throw new O3IError("facade origin required");
  }
  const t2 = performance.now();
  if (by.GEOM) throw new O3IError("a v1 GEOM chunk in a format-2 tile object");
  if (by.GEO2 || by.GMAT || by.HGRD) {
    const out = [];
    let tris = 0;
    if (by.GEO2 || by.GMAT) {
      if (!by.GEO2 || !by.GMAT) throw new O3IError("GEO2 and GMAT must come together");
      const names = decodeNames(by.GMAT.payload), g = decodeGeo2(by.GEO2.payload);
      if (names.length !== g.meshes.length) throw new O3IError("GMAT and GEO2 name different mesh counts");
      g.meshes.forEach((m, k) => { const q = gpuMesh(m, g.qUm, g.uvUnits); q.material = names[k]; out.push(q); tris += m.nt; });
    }
    if (by.HGRD) for (const q of hgrdMeshes(by.HGRD.payload, by.HGRD)) { out.push(q); tris += q.nt; }
    geo = { meshes: out, triangles: tris };
  }
  if (!fac && !geo) throw new O3IError("tile object without facades or geometry");
  return { fac, geo, ms: { check: t1 - t0, facades: t2 - t1, geometry: performance.now() - t2 } };
}

async function tile(msg,core,pin=frame) {
  const t0 = performance.now();
  checkCancel(msg.id);
  checkPlacement(msg,pin);
  if(msg.facOrigin){
    const result=classic(core??await source(),msg);
    checkCancel(msg.id);
    return result;
  }
  const r = await decodeTileObject(new Uint8Array(msg.buf), msg.root);
  checkCancel(msg.id);
  const tr = [];
  let fac = null, geo = null;
  if (r.geo) {
    const meshes = r.geo.meshes.map((m) => ({ material: m.material, lo: m.lo, step: m.step, pos: m.pos, nrm: m.nrm, uv: m.uv,
      index: m.index, bytes: m.bytes }));
    for (const m of meshes) for (const k of ["pos", "nrm", "uv", "index"]) if (m[k]) tr.push(m[k].buffer);
    geo = { meshes, stats: { triangles: r.geo.triangles, ms: r.ms.geometry, gpu_bytes: meshes.reduce((s, m) => s + m.bytes, 0) } };
  }
  checkCancel(msg.id);
  return [{ type: "tile", id: msg.id, fac, geo, stats: { ms_total: performance.now() - t0, ms_check: r.ms.check } }, [...new Set(tr)]];
}

if (typeof self !== "undefined" && typeof self.postMessage === "function" && typeof window === "undefined") {
  self.onmessage = async (ev) => {
    const msg = ev.data;
    try {
      if (msg.type === "cancel") { cancelled.add(msg.id); return; }
      if (msg.type === "warmfac") { source?.().catch(()=>{}); return; }
      if (msg.type === "init") {
        frame=msg.frame;
        source=reader(msg);
        if (!msg.lazy && msg.tablesUrl) await source();
        self.postMessage({ type: "ready", frame });
        return;
      }
      const [out, tr] = await tile(msg);
      self.postMessage(out, tr);
    } catch (e) {
      if (e && e.cancelled) self.postMessage({ type: "cancelled", id: msg.id });
      else self.postMessage({ type: "error", id: msg.id, error: String(e && e.message || e) });
    } finally {
      if (msg.type === "tile") cancelled.delete(msg.id);
    }
  };
}
export { tile };
