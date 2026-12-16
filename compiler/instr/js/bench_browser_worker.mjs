// R0-wasm-browser: module worker for the browser run of the R0-bench kernels (bench_kernels.mjs, o3e-bench wasm).
// One message per worker. The clock starts when the message arrives, so worker startup is excluded on both sides.
//   {mode:"cold", impl:"js"|"<build>", ks:[k...], nonce, inputs:{k:ArrayBuffer}, copyOut}
//      JS: dynamic import of bench_kernels.mjs?c=<nonce> over HTTP (fetch + parse + compile), then construct and run.
//      WASM: WebAssembly.compileStreaming(fetch(<build>.wasm?c=<nonce>)), instantiate, copy input in, run.
//      ks has several kernels for the tile proxy (K1+K2+K3 in one worker, one module load); copyOut then also copies
//      each WASM output out of the shared arena (the arena is reused, so a real reader must copy); JS outputs are
//      already separate arrays.
//   {mode:"warm", builds:[...], k, inputs, pairs, warmups}: one JS module and every build instantiated once, warm-ups,
//      then interleaved JS/WASM pairs with alternating order and rotating builds (as bench_run.mjs in Node).
//   {mode:"tile", site, file, root, facOrigin, tables, tablesSha, warm}: the real reader path of the deployed site's
//      instr/tile_worker.mjs (JavaScript; no WASM expander exists): fetch the object (browser-native brotli), import the
//      worker module graph and the facade modules, fetch and check the tables, decodeTileObject, quantise (half floats).
// Every result carries SHA-256 digests of the outputs; hashing is outside the timed span.
const hex = async (u8) => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", u8)),
  (b) => b.toString(16).padStart(2, "0")).join("");
const typed = (k, buf) => k === 1 ? new Uint8Array(buf) : k === 2 ? new Float64Array(buf) : new Int32Array(buf);
const CELLS = 172000 * 4;

function wasmImpl(instance, k, a) {
  const e = instance.exports;
  new Uint8Array(e.memory.buffer, e.arena(), a.byteLength).set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength));
  const out = new Int32Array(e.memory.buffer, e.output(), CELLS);
  return { run: () => e.run(k, a.byteLength), out };
}

async function cold(m) {
  const outs = [], t0 = performance.now();
  if (m.impl === "js") {
    const mod = await import("./bench_kernels.mjs?c=" + m.nonce);
    const t1 = performance.now();
    for (const k of m.ks) { const j = mod.javascript(k, typed(k, m.inputs[k])); j.run(); outs.push(j.out); }
    const ms = performance.now() - t0;
    return { ms, loadMs: t1 - t0, hashes: await Promise.all(outs.map((o) => hex(o))) };
  }
  const module = await WebAssembly.compileStreaming(fetch("./wasm/" + m.impl + ".wasm?c=" + m.nonce));
  const t1 = performance.now();
  const instance = new WebAssembly.Instance(module);
  for (const k of m.ks) {
    const w = wasmImpl(instance, k, typed(k, m.inputs[k]));
    w.run();
    outs.push(m.copyOut ? w.out.slice() : w.out);
    if (!m.copyOut && m.ks.length > 1) throw Error("several kernels share one arena: copyOut required");
  }
  const ms = performance.now() - t0;
  return { ms, loadMs: t1 - t0, hashes: await Promise.all(outs.map((o) => hex(o))) };
}

const time = (fn) => { const s = performance.now(); fn(); return performance.now() - s; };

async function warm(m) {
  const mod = await import("./bench_kernels.mjs?w=" + m.nonce);
  const a = typed(m.k, m.inputs[m.k]), js = mod.javascript(m.k, a);
  const impls = [];
  for (const b of m.builds) {
    const module = await WebAssembly.compileStreaming(fetch("./wasm/" + b + ".wasm?w=" + m.nonce));
    impls.push({ name: b, impl: wasmImpl(new WebAssembly.Instance(module), m.k, a), j: [], w: [] });
  }
  for (let i = 0; i < m.warmups; i++) { js.run(); for (const p of impls) p.impl.run(); }
  for (let r = 0; r < m.pairs; r++) {
    for (let i = 0; i < impls.length; i++) {
      const p = impls[(i + r) % impls.length];
      if (r % 2 === 0) p.j.push(time(js.run));
      p.w.push(time(p.impl.run));
      if (r % 2 === 1) p.j.push(time(js.run));
    }
  }
  const hashes = { js: await hex(js.out) };
  for (const p of impls) hashes[p.name] = await hex(p.impl.out);
  return { builds: impls.map((p) => ({ name: p.name, js: p.j, wasm: p.w })), hashes };
}

async function tile(m) {
  const t0 = performance.now();
  const objP = fetch(m.site + m.file).then((r) => { if (!r.ok) throw Error("object " + r.status); return r.arrayBuffer(); });
  const own = self.onmessage;                       // tile_worker.mjs installs its own handler on import in a worker
  const tw = await import(m.site + "instr/tile_worker.mjs?c=" + m.nonce);
  self.onmessage = own;
  const { quantise } = await tw.facadeModules();
  const t1 = performance.now();
  const raw = new Uint8Array(await (await fetch(m.site + m.tables + "?c=" + m.nonce)).arrayBuffer());
  await tw.loadTables(raw, m.tablesSha);
  const buf = new Uint8Array(await objP);
  const t2 = performance.now();
  const run = async () => {
    const s = performance.now();
    const r = await tw.decodeTileObject(buf, m.root, m.facOrigin);
    const sq = performance.now();
    const q = r.fac ? quantise(r.fac.meshes, { half: true }) : null;
    const e = performance.now();
    return { r, q, ms: e - s, parts: { ...r.ms, quant: e - sq } };
  };
  const first = await run();
  const total = performance.now() - t0;
  const warmMs = [];
  const warmParts = [];
  for (let i = 0; i < m.warm; i++) { const w = await run(); warmMs.push(w.ms); warmParts.push(w.parts); }
  const facTris = first.r.fac ? first.r.fac.triangles : 0, geoTris = first.r.geo ? first.r.geo.triangles : 0;
  const parts = [];
  if (first.q) for (const x of first.q.meshes) for (const key of ["pos", "nrm", "uv", "index"]) if (x[key]) parts.push(x[key]);
  if (first.r.geo) for (const x of first.r.geo.meshes) for (const key of ["pos", "nrm", "uv", "index"]) if (x[key]) parts.push(x[key]);
  const n = parts.reduce((s, p) => s + p.byteLength, 0), all = new Uint8Array(n);
  let o = 0;
  for (const p of parts) { all.set(new Uint8Array(p.buffer, p.byteOffset, p.byteLength), o); o += p.byteLength; }
  return { ms: total, modulesMs: t1 - t0, tablesAndFetchMs: t2 - t1, decodeMs: first.ms, firstParts: first.parts, warmMs, warmParts,
    facTris, geoTris, buildings: first.r.fac ? first.r.fac.buildings : 0, outBytes: n, hash: await hex(all) };
}

self.onmessage = async (ev) => {
  const m = ev.data;
  try {
    const r = m.mode === "cold" ? await cold(m) : m.mode === "warm" ? await warm(m) : await tile(m);
    self.postMessage({ ok: true, r });
  } catch (e) {
    self.postMessage({ ok: false, error: String(e && e.stack || e) });
  }
};
