// INSTR-3: the browser reader's facade worker (module worker). One message per L2 tile:
//   in : {type: "init", tablesUrl, tablesSha256}  -> {type: "ready"} | {type: "error", error}
//        {type: "tile", id, buf (ArrayBuffer, the decoded O3I object; transferred), root (hex, from index.json),
//         origin [east, north, up] level metres, quant (bool), half (bool: WebGL2 half-float uvs allowed)}
//   out: {type: "tile", id, meshes: [...], stats} with every typed array transferred | {type: "error", id, error}
// Fail closed: the container is fully checked (CRC, raw sha256 per chunk, root digest against the index) and the
// expander tables against their pinned sha256 before anything is expanded.
import { readO3I, O3IError } from "./o3i_read.mjs";
import { facadeMeshes } from "./reader_hook.mjs";
import { quantise } from "./facade_quant.mjs";

const KNOWN = new Set(["FACD", "BSHL", "FMAT"]);          // IDS (stable ids) is ancillary: skipped by the reader
let tables = null;

async function sha256hex(u8) {
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", u8));
  return Array.from(d, (b) => b.toString(16).padStart(2, "0")).join("");
}

async function init(msg) {
  const r = await fetch(msg.tablesUrl);
  if (!r.ok) throw new Error("facade tables " + r.status);
  const raw = new Uint8Array(await r.arrayBuffer());
  if (await sha256hex(raw) !== msg.tablesSha256) throw new O3IError("facade tables are not the pinned ones");
  tables = JSON.parse(new TextDecoder().decode(raw));
}

async function tile(msg) {
  if (!tables) throw new Error("facade worker not initialised");
  const t0 = performance.now();
  const f = await readO3I(new Uint8Array(msg.buf), KNOWN, msg.root);
  const by = {};
  for (const e of f.chunks) {
    if (!e.known) continue;
    if (by[e.type]) throw new O3IError("two " + e.type + " chunks in one tile object");
    by[e.type] = e.payload;
  }
  if (!by.FACD || !by.BSHL || !by.FMAT) throw new O3IError("FACD, BSHL and FMAT must come together");
  const t1 = performance.now();
  const r = facadeMeshes(by.FACD, by.BSHL, by.FMAT, tables, msg.origin);
  const t2 = performance.now();
  const stats = { buildings: r.buildings, triangles: r.triangles, ms_check: t1 - t0, ms_expand: t2 - t1 };
  let meshes, transfer = [];
  if (msg.quant) {
    const q = quantise(r.meshes, { half: msg.half });
    meshes = q.meshes.map((m) => ({ material: m.material, lo: m.lo, step: m.step, pos: m.pos, nrm: m.nrm, uv: m.uv,
      uvHalf: m.uvHalf, index: m.index, bytes: m.bytes }));
    Object.assign(stats, { quant: q.totals });
  } else {
    meshes = r.meshes.map((m) => ({ material: m.material, position: m.position, normal: m.normal, uv: m.uv, index: m.index,
      bytes: m.position.byteLength + m.normal.byteLength + m.uv.byteLength + m.index.byteLength }));
  }
  for (const m of meshes) for (const k of ["pos", "nrm", "uv", "index", "position", "normal"]) if (m[k]) transfer.push(m[k].buffer);
  stats.ms_quant = performance.now() - t2;
  stats.ms_total = performance.now() - t0;
  stats.gpu_bytes = meshes.reduce((s, m) => s + m.bytes, 0);
  return [{ type: "tile", id: msg.id, meshes, stats }, [...new Set(transfer)]];
}

self.onmessage = async (ev) => {
  const msg = ev.data;
  try {
    if (msg.type === "init") { await init(msg); self.postMessage({ type: "ready" }); return; }
    const [out, tr] = await tile(msg);
    self.postMessage(out, tr);
  } catch (e) {
    self.postMessage({ type: "error", id: msg.id, error: String(e && e.message || e) });
  }
};
