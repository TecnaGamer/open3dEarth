// INSTR-2: fidelity and cost of the JS facade expander against the generator's own output (facade_dump.py truth).
//
//   node facade_check.mjs <truth dir> [--mode exact|format] [--json out.json] [--inject none|record|table] [--limit N]
//
// mode exact : segments exactly as the generator had them (float n, d, released triangles): checks the PORT.
// mode format: what an instruction file carries: plane n (1e-7) and d (0.1 mm) from the layout record, released
//              triangles quantised to integer millimetres: checks the PORT + the FORMAT's quantisation.
// inject     : deliberately wrong input (fail-first): "record" moves one window of the first building with windows by
//              2 mm; "table" changes every wall repeat by 1 %. The check must then report failures.
// Per building and material: vertex / triangle counts, triangle indices (exact), max |dP| (mm), max |dN|, max |dUV|.
// Tolerances (pass): counts and indices equal, dP <= 1e-3 mm (exact) or <= 1.0 mm (format), dN <= 1e-6 (exact) / 1e-3,
// dUV <= 1e-6 (exact) / 1e-3 (format; 1 mm on a >= 1 m repeat).
import { readFileSync, writeFileSync } from "node:fs";
import zlib from "node:zlib";
import { createHash } from "node:crypto";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { setTables, expandBuilding, makeSegments } from "./facade_expand.mjs";
import { decodeRecords, decodeShell } from "./o3i_facade.mjs";
import { readTable, payload } from "../decode.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const dir = args[0];
const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const FILE = opt("--file", null);
const mode = FILE ? "format" : opt("--mode", "exact"), inject = opt("--inject", "none"), limit = Number(opt("--limit", "0"));
const tablesRaw = readFileSync(opt("--tables", join(HERE, "facade_tables.json")));
const tables = JSON.parse(tablesRaw);
if (inject === "table") for (const k of Object.keys(tables.wall_repeat)) tables.wall_repeat[k] = tables.wall_repeat[k].map((x) => x * 1.01);
const truth = JSON.parse(readFileSync(join(dir, "truth.json"), "utf8"));
tables.stone_repeat = truth.stone_repeat;          // a library property (FMAT chunk in a file), not a facade table
setTables(tables);
const TB_DETAIL = tables.const.MAT_DETAIL;
const f64 = (n) => { const b = readFileSync(join(dir, n)); return new Float64Array(b.buffer, b.byteOffset, b.length / 8); };
const IN = f64("in.f64"), OP = f64("outP.f64"), ON = f64("outN.f64"), OUV = f64("outUV.f64");
const tb = readFileSync(join(dir, "outT.u32")), OT = new Uint32Array(tb.buffer, tb.byteOffset, tb.length / 4);

const QS = Number(opt("--quant", "0.001")), PLANE = opt("--plane", "record");
const Q = (x) => Math.round(x / QS) * QS;                      // integer quanta (default mm), as the BSHL decoder returns them
function prepare(b, inOff, md = mode) {
  const mode = md;
  const segs = [];
  let o = inOff;
  b.segs.forEach((s, i) => {
    let src = IN.subarray(o, o + 9 * s.ntri);
    o += 9 * s.ntri;
    let n = s.n, d = s.d;
    if (mode === "format") {
      src = Float64Array.from(src, Q);
      if (PLANE === "record") { n = b.layout.walls[i].plane.n; d = b.layout.walls[i].plane.d; }
    }
    segs.push({ n, d, src });
  });
  let rw = IN.subarray(o, o + 9 * b.nrw); o += 9 * b.nrw;
  let rr = IN.subarray(o, o + 9 * b.nrr); o += 9 * b.nrr;
  if (mode === "format") { rw = Float64Array.from(rw, Q); rr = Float64Array.from(rr, Q); }
  return { segs, rw, rr, next: o };
}

// --file: the reader's inputs come from a written O3I file (FACD + BSHL + FMAT per tile), matched by feature id
const fromFile = new Map();
// INSTR-3: --file may name several files (comma-separated); a name ending in .br is brotli-decoded first (the site's
// one-object-per-tile facade objects). A feature id met twice is an error.
if (FILE) {
  const tl = new Map();
  for (const fpath of FILE.split(",")) {
    let fb = readFileSync(fpath);
    if (fpath.endsWith(".br")) fb = zlib.brotliDecompressSync(fb);
    const tab = readTable(fb, new Set(["FACD", "BSHL", "FMAT"]));
    for (const e of tab.chunks) { if (!e.known) continue; const k = `${e.x},${e.y}`; if (!tl.has(k)) tl.set(k, {}); if (tl.get(k)[e.type]) throw new Error(`tile ${k}: two ${e.type} chunks`); tl.get(k)[e.type] = payload(fb, e); }
  }
  for (const t of tl.values()) {
    const lay = decodeRecords(t.FACD).layouts, sh = decodeShell(t.BSHL, lay), fm = decodeRecords(t.FMAT);
    lay.forEach((L, i) => { if (fromFile.has(L.feature_id)) throw new Error("a building is in two tiles"); }) || lay.forEach((L, i) => fromFile.set(L.feature_id, { layout: L, segs: sh[i].segs, restWall: sh[i].restWall, restRoof: sh[i].restRoof,
      mats: fm.b[i].mats, roof: Object.prototype.hasOwnProperty.call(fm.b[i], "roof") ? fm.b[i].roof : undefined }));
  }
}
// pass 1: decode inputs (not timed), and inject
const items = [];
let inOff = 0, outV = 0, outT = 0, injected = false;
for (const b of truth.buildings) {
  const start = inOff, p = prepare(b, start);
  inOff = p.next;
  let layout = b.layout;
  if (inject === "record" && !injected && layout.walls.some((w) => w.elements.some((e) => e.type === "window"))) {
    layout = JSON.parse(JSON.stringify(layout));
    const e = layout.walls.find((w) => w.elements.some((x) => x.type === "window")).elements.find((x) => x.type === "window");
    e.u = [e.u[0] + 0.002, e.u[1] + 0.002];
    injected = true;
  }
  const outs = b.out.map((o) => { const r = { ...o, v0: outV, t0: outT }; outV += o.nv; outT += o.nt; return r; });
  b._outs = outs;
  const pe = mode === "format" ? prepare(b, start, "exact") : null;
  if (FILE && !fromFile.has(b.fid)) continue;
  items.push({ b, layout, inp: FILE ? fromFile.get(b.fid) : { layout, segs: p.segs, restWall: p.rw, restRoof: p.rr, mats: b.mats, roof: b.roof_seen ? b.roof : undefined },
    ref: pe && { layout, segs: pe.segs, restWall: pe.rw, restRoof: pe.rr, mats: b.mats, roof: b.roof_seen ? b.roof : undefined }, outs });
  if (limit && items.length >= limit) break;
}
if (inOff !== IN.length && !limit) throw new Error(`input stream not consumed: ${inOff} of ${IN.length}`);

// pass 2: expand, timed
const times = [];
let results;
const rounds = Number(opt("--rounds", "3"));
const mem0 = process.memoryUsage().heapUsed;
let bestTotal = Infinity;
for (let r = 0; r < rounds; r++) {
  const res = [], tt = [];
  const t0 = performance.now();
  for (const it of items) {
    const s = performance.now();
    res.push(expandBuilding(it.inp));
    tt.push(performance.now() - s);
  }
  const tot = performance.now() - t0;
  if (tot < bestTotal) { bestTotal = tot; times.length = 0; times.push(...tt); }
  results = res;
}
const mem1 = process.memoryUsage().heapUsed;

// The offline integration gate pipes actual Rust material arrays in truth
// order. Skip the JS candidate and its timing in that mode.
if (args.includes("--rust-arrays")) {
  if (mode !== "format" || FILE || limit || inject !== "none" || rounds !== 0) throw Error("Rust comparison options");
  results = (await import("../../tests/r26d_truth.mjs")).results(readFileSync(0), items.length);
}
// pass 3: compare
const tolP = mode === "exact" ? 1e-6 : 1.0e-3, tolN = mode === "exact" ? 1e-6 : 1e-3, tolUV = mode === "exact" ? 1e-6 : 1e-3;
let nOk = 0, nTris = 0, maxP = 0, maxN = 0, maxUV = 0, hashEq = 0, nFailCount = 0, nFailGeom = 0;
const fails = [], perMatP = {};
const hq = (arr, s) => { const h = createHash("sha256"); const a = new Int32Array(arr.length); for (let i = 0; i < arr.length; i++) a[i] = Math.round(arr[i] * s); h.update(Buffer.from(a.buffer)); return h.digest("hex"); };
items.forEach((it, k) => {
  const got = results[k].mats;
  let ok = true, why = "", bP = 0, bN = 0, bUV = 0, heq = true;
  const want = new Map(it.outs.map((o) => [o.mat, o]));
  const gotNonEmpty = [...got.entries()].filter(([, d]) => d.nv > 0 || d.T.length > 0);
  if (gotNonEmpty.length !== want.size) { ok = false; why = `materials ${gotNonEmpty.map((x) => x[0]).sort()} vs ${[...want.keys()].sort()}`; }
  for (const [mat, d] of gotNonEmpty) {
    const w = want.get(mat);
    if (!w) { ok = false; why = why || `extra material ${mat}`; continue; }
    if (d.nv !== w.nv || d.T.length / 3 !== w.nt) { ok = false; why = why || `${mat}: counts ${d.nv}/${d.T.length / 3} vs ${w.nv}/${w.nt}`; nFailCount++; continue; }
    for (let i = 0; i < 3 * w.nt; i++) if (d.T[i] !== OT[3 * w.t0 + i]) { ok = false; why = why || `${mat}: index ${i}`; break; }
    let mp = 0, mn = 0, mu = 0;
    for (let i = 0; i < 3 * w.nv; i++) { mp = Math.max(mp, Math.abs(d.P[i] - OP[3 * w.v0 + i])); mn = Math.max(mn, Math.abs(d.N[i] - ON[3 * w.v0 + i])); }
    for (let i = 0; i < 2 * w.nv; i++) mu = Math.max(mu, Math.abs(d.UV[i] - OUV[2 * w.v0 + i]));
    bP = Math.max(bP, mp); bN = Math.max(bN, mn); bUV = Math.max(bUV, mu);
    const fam = mat.replace(/_[a-z0-9]+$/, "");
    perMatP[fam] = Math.max(perMatP[fam] || 0, mp);
    if (hq(d.P, 1e4) !== hq(OP.subarray(3 * w.v0, 3 * (w.v0 + w.nv)), 1e4)) heq = false;
    nTris += w.nt;
  }
  if (bP > tolP || bN > tolN || bUV > tolUV) { ok = false; why = why || `dev P ${(bP * 1000).toFixed(4)} mm N ${bN.toExponential(2)} UV ${bUV.toExponential(2)}`; nFailGeom++; }
  maxP = Math.max(maxP, bP); maxN = Math.max(maxN, bN); maxUV = Math.max(maxUV, bUV);
  if (ok) nOk++; else fails.push({ fid: it.b.fid, why });
  if (ok && heq) hashEq++;
});
// format mode: equivalence (decisions, detail geometry, wall area); wall pieces are re-triangulated by sliver-level
// changes (clip / merge tolerances), so their vertex order and count are not compared there
// wall area tolerance: an outline edge moves by <= q/2, so |dA| <= q/2 * outline length; for a wall >= 4 m on each
// side that is <= 5e-4 of its area at q = 1 mm (DEDUCED), scaled with q
const AREA_REL = 5e-4 * (QS / 0.001);
let equiv = null;
if (mode === "format") {
  const isDetail = (m) => m === TB_DETAIL || m.startsWith("o3e_v_lib_stone_");
  let decis = 0, detCount = 0, detMax = 0, wallAreaMax = 0, wallRelMax = 0, matSet = 0, nWallMat = 0, retri = 0;
  const bad = [];
  const triArea = (P, T, t0, nt, v0) => { let a = 0; for (let i = 0; i < nt; i++) { const k = 3 * (t0 + i); const A = 3 * (v0 + T[k]), B = 3 * (v0 + T[k + 1]), C = 3 * (v0 + T[k + 2]);
    const ux = P[B] - P[A], uy = P[B + 1] - P[A + 1], uz = P[B + 2] - P[A + 2], vx = P[C] - P[A], vy = P[C + 1] - P[A + 1], vz = P[C + 2] - P[A + 2];
    a += 0.5 * Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx); } return a; };
  items.forEach((it, k) => {
    const ref = expandBuilding(it.ref), got = results[k];
    let okb = true;
    if (ref.rejected !== got.rejected) { decis++; okb = false; }
    const gm = new Map([...got.mats.entries()].filter(([, d]) => d.nv > 0));
    const want = new Map(it.outs.map((o) => [o.mat, o]));
    if (gm.size !== want.size || [...want.keys()].some((m) => !gm.has(m))) { matSet++; okb = false; }
    for (const [m, w] of want) {
      const d = gm.get(m);
      if (!d) continue;
      if (isDetail(m)) {
        if (d.nv !== w.nv || d.T.length / 3 !== w.nt) { detCount++; okb = false; continue; }
        for (let i = 0; i < 3 * w.nv; i++) detMax = Math.max(detMax, Math.abs(d.P[i] - OP[3 * w.v0 + i]));
      } else {
        nWallMat++;
        const aw = triArea(OP, OT, w.t0, w.nt, w.v0), ag = triArea(d.P, d.T, 0, d.T.length / 3, 0);
        if (d.nv !== w.nv || d.T.length / 3 !== w.nt) retri++;
        wallAreaMax = Math.max(wallAreaMax, Math.abs(ag - aw)); wallRelMax = Math.max(wallRelMax, Math.abs(ag - aw) / Math.max(aw, 1e-9));
        if (Math.abs(ag - aw) > Math.max(0.01, AREA_REL * aw)) { okb = false; if (process.env.DIAG) console.error(it.b.fid, m, aw.toFixed(4), ag.toFixed(4), w.nt, d.T.length / 3); }
      }
    }
    if (!okb) bad.push(it.b.fid);
  });
  equiv = { area_rel_tol: AREA_REL, pass: bad.length === 0 && detMax <= 1e-3, buildings_not_equivalent: bad.length, decision_differences: decis,
    material_set_differences: matSet, detail_count_differences: detCount, detail_max_dP_mm: detMax * 1000,
    wall_materials: nWallMat, wall_materials_retriangulated: retri, wall_area_max_abs_m2: wallAreaMax, wall_area_max_rel: wallRelMax,
    first_bad: bad.slice(0, 10) };
}
const sorted = times.slice().sort((a, b) => a - b), q = (p) => sorted[Math.min(sorted.length - 1, Math.floor(p * sorted.length))];
const outBytes = results.reduce((s, r) => s + [...r.mats.values()].reduce((t, d) => t + d.P.length * 4 + d.N.length * 4 + d.UV.length * 4 + d.T.length * 4, 0), 0);
const rep = {
  mode, quant_m: mode === "format" ? QS : 0, plane: mode === "format" ? PLANE : "float", inject, buildings: items.length, ok: nOk, failed: fails.length, count_failures: nFailCount, geom_failures: nFailGeom,
  hash_equal_0p1mm: hashEq, triangles_compared: nTris, max_dP_mm: maxP * 1000, max_dN: maxN, max_dUV: maxUV,
  max_dP_mm_by_material_family: Object.fromEntries(Object.entries(perMatP).map(([k, v]) => [k, +(v * 1000).toFixed(4)])),
  time_ms: args.includes("--rust-arrays") ? null : { total_best_of: rounds, total: +bestTotal.toFixed(1), median: +q(0.5).toFixed(3), p95: +q(0.95).toFixed(3), max: +sorted[sorted.length - 1].toFixed(2) },
  t_python_build_ms_total: +truth.buildings.slice(0, items.length).reduce((s, b) => s + b.t_build_ms, 0).toFixed(1),
  heap_delta_mb: +((mem1 - mem0) / 1e6).toFixed(1), output_typed_mb_f32: +(outBytes / 1e6).toFixed(1),
  tables_sha256: createHash("sha256").update(tablesRaw.subarray(0, tablesRaw.length - 1)).digest("hex"),
  fails: fails.slice(0, 20), node: process.version, equivalence: equiv,
};
if (args.includes("--rust-arrays")) {
  delete rep.fails;
  delete rep.equivalence.first_bad;
}
const s = JSON.stringify(rep, null, 1);
if (opt("--json", null)) writeFileSync(opt("--json"), s + "\n");
console.log(s);
process.exitCode = mode === "format" ? (equiv.pass ? 0 : 1) : (fails.length ? 1 : 0);
