// Offline test and compiler oracle only. Never include in a site.
// INSTR-5: the browser reader's ONE tile worker (module worker; research/places/instr5/DESIGN_NOTES.md). One object per
// tile (o/<lvl>_<x>_<y>.o3i.br): facade chunks (FACD + BSHL + FMAT, IDS ancillary) and geometry chunks (GEO2 + GMAT,
// HGRD on L0) in ONE container: one fetch, one brotli frame, one root digest, one container check.
//   in : {type: "init", tablesUrl|null, tablesSha256|null}  -> {type: "ready"} | {type: "error", error}
//        {type: "tile", id, buf (ArrayBuffer, the decoded O3I object; transferred), root (hex, from index.json),
//         facOrigin [east, north, up] | null, quant (bool), half (bool)}
//   out: {type: "tile", id, fac: {meshes, stats} | null, geo: {meshes, stats} | null} (typed arrays transferred)
//        | {type: "error", id, error}
// Fail closed: the whole container is checked (CRC, raw sha256 per chunk, root digest against the index) before anything
// is expanded; facade chunks come as a set of three, GEO2 and GMAT together; an object with neither is refused.
// R0-hitch (research/places/r0/HITCH_NOTES.md): the facade decoders (reader_hook -> o3i_facade + facade_expand, and
// facade_quant) and the expander tables load on the first facade chunk, not at worker start, so L0/L1-only views fetch
// none of them. init {lazy: false} (or no lazy key) loads both at init as before. {type: "warmfac"} starts both now
// (the reader sends it when the first view will need facades). {type: "cancel", id} drops a queued or running job: the
// job answers {type: "cancelled", id} instead of a tile at its next check point.
import { readO3I, O3IError } from "./o3i_read.mjs";
import { decodeGeo2 } from "./geo2_decode.mjs";
import { decodeNames, gpuMesh } from "./geom_decode.mjs";
import { hgrdMeshes } from "./geom_l0.mjs";

const KNOWN = new Set(["FACD", "BSHL", "FMAT", "GEO2", "GMAT", "HGRD"]);
let tables = null, facMods = null, tablesSrc = null, tablesP = null;
const cancelled = new Set();

export function facadeModules() {
  if (!facMods) facMods = Promise.all([import("./reader_hook.mjs"), import("./facade_quant.mjs")])
    .then(([h, q]) => ({ facadeMeshes: h.facadeMeshes, quantise: q.quantise }));
  return facMods;
}
export function facadeModulesRequested() { return facMods !== null; }

// tables named at init but not fetched yet: fetch and check them once (a failed check fails every later facade tile)
async function ensureTables() {
  if (tables || !tablesSrc) return;
  if (!tablesP) tablesP = (async () => {
    const r = await fetch(tablesSrc.url);
    if (!r.ok) throw new Error("facade tables " + r.status);
    await loadTables(new Uint8Array(await r.arrayBuffer()), tablesSrc.sha);
  })();
  await tablesP;
}

function checkCancel(id) {
  if (!cancelled.has(id)) return;
  cancelled.delete(id);
  const e = new Error("cancelled");
  e.cancelled = true;
  throw e;
}

async function sha256hex(u8) {
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", u8));
  return Array.from(d, (b) => b.toString(16).padStart(2, "0")).join("");
}

export async function loadTables(raw, sha) {
  if (await sha256hex(raw) !== sha) throw new O3IError("facade tables are not the pinned ones");
  tables = JSON.parse(new TextDecoder().decode(raw));
}

// -> {fac: {meshes (expander output, unquantised), buildings, triangles} | null, geo: {meshes (GPU layout), triangles} | null, ms}
export async function decodeTileObject(u8, root, facOrigin) {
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
    const { facadeMeshes } = await facadeModules();
    await ensureTables();
    if (!tables) throw new O3IError("facade chunks but no expander tables");
    if (!facOrigin) throw new O3IError("facade chunks but the index names no facade origin");
    const r = facadeMeshes(by.FACD.payload, by.BSHL.payload, by.FMAT.payload, tables, facOrigin);
    fac = { meshes: r.meshes, buildings: r.buildings, triangles: r.triangles };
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

async function tile(msg) {
  const t0 = performance.now();
  checkCancel(msg.id);
  const r = await decodeTileObject(new Uint8Array(msg.buf), msg.root, msg.facOrigin);
  checkCancel(msg.id);
  const tr = [];
  let fac = null, geo = null;
  if (r.fac) {
    const t2 = performance.now(), stats = { buildings: r.fac.buildings, triangles: r.fac.triangles, ms_check: r.ms.check, ms_expand: r.ms.facades };
    let meshes;
    if (msg.quant) {
      const { quantise } = await facadeModules();
      const q = quantise(r.fac.meshes, { half: msg.half });
      meshes = q.meshes.map((m) => ({ material: m.material, lo: m.lo, step: m.step, pos: m.pos, nrm: m.nrm, uv: m.uv,
        uvHalf: m.uvHalf, index: m.index, bytes: m.bytes }));
      stats.quant = q.totals;
    } else {
      meshes = r.fac.meshes.map((m) => ({ material: m.material, position: m.position, normal: m.normal, uv: m.uv, index: m.index,
        bytes: m.position.byteLength + m.normal.byteLength + m.uv.byteLength + m.index.byteLength }));
    }
    stats.ms_quant = performance.now() - t2;
    stats.gpu_bytes = meshes.reduce((s, m) => s + m.bytes, 0);
    for (const m of meshes) for (const k of ["pos", "nrm", "uv", "index", "position", "normal"]) if (m[k]) tr.push(m[k].buffer);
    fac = { meshes, stats };
  }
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
      if (msg.type === "warmfac") { facadeModules().catch(() => {}); ensureTables().catch(() => {}); return; }
      if (msg.type === "init") {
        if (msg.tablesUrl) tablesSrc = { url: msg.tablesUrl, sha: msg.tablesSha256 };
        if (!msg.lazy) {                        // as before R0: decoders and tables before "ready"
          await facadeModules();
          await ensureTables();
        }
        self.postMessage({ type: "ready" });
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
export { tile, tables };
