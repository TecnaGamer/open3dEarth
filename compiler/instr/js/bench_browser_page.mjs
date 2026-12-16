// R0-wasm-browser: main-thread orchestrator, served by bench_browser_run.mjs. Runs one browser session (one restart):
//   A  process-first cold units, each in a fresh module worker: the tile proxy (K1+K2+K3 in one worker, one module
//      load, WASM outputs copied out) for JS and two builds, order rotated by restart; then the real reader path on two
//      real objects of the deployed site (first root object, first facade object).
//   B  per-kernel cold samples: `rounds` rounds, each a fresh worker per implementation, order rotated by round.
//   C  warm interleaved pairs per kernel, one worker.
// Posts everything to /result; the driver checks digests and aggregates.
const info = await (await fetch("/info.json")).json();
const inputs = {};
for (const k of [1, 2, 3]) inputs[k] = await (await fetch("/fix/" + k + ".bin")).arrayBuffer();
let seq = 0;
const nonce = () => info.restart + "-" + (++seq) + "-" + Math.random().toString(36).slice(2);

function unit(msg, ks) {
  return new Promise((resolve, reject) => {
    const w = new Worker("./bench_browser_worker.mjs?n=" + nonce(), { type: "module" });
    const ins = {};
    for (const k of ks || []) ins[k] = inputs[k].slice(0);
    w.onmessage = (ev) => { w.terminate(); ev.data.ok ? resolve(ev.data.r) : reject(Error(ev.data.error)); };
    w.onerror = (e) => { w.terminate(); reject(Error("worker error: " + (e.message || "?"))); };
    w.postMessage({ ...msg, inputs: ins, nonce: nonce() });
  });
}
const rot = (a, n) => a.map((_, i) => a[(i + n) % a.length]);

function timerStep() {
  let best = Infinity;
  for (let i = 0; i < 2000; i++) { const a = performance.now(); let b; while ((b = performance.now()) === a); best = Math.min(best, b - a); }
  return best;
}

const out = { restart: info.restart, ua: navigator.userAgent, isolated: self.crossOriginIsolated, cores: navigator.hardwareConcurrency,
  timerStepMs: timerStep(), A: [], tiles: [], B: [], C: [], errors: [] };
try {
  const order = rot(info.tileImpls, info.restart);
  for (const impl of order) {
    const r = await unit({ mode: "cold", impl, ks: [1, 2, 3], copyOut: true }, [1, 2, 3]);
    out.A.push({ impl, pos: out.A.length, ...r });
  }
  for (const t of info.tiles) {
    const r = await unit({ mode: "tile", site: "/site/", file: t.file, root: t.root, facOrigin: t.facOrigin,
      tables: info.tables, tablesSha: info.tablesSha, warm: info.tileWarm });
    out.tiles.push({ id: t.id, ...r });
  }
  const impls = ["js", ...info.builds];
  for (const k of [1, 2, 3]) {
    for (let round = 0; round < info.rounds; round++) {
      for (const impl of rot(impls, round + info.restart)) {
        const r = await unit({ mode: "cold", impl, ks: [k], copyOut: false }, [k]);
        out.B.push({ k, round, impl, ms: r.ms, loadMs: r.loadMs, hash: r.hashes[0] });
      }
    }
  }
  for (const k of [1, 2, 3]) {
    const r = await unit({ mode: "warm", k, builds: rot(info.builds, info.restart), pairs: info.pairs, warmups: info.warmups }, [k]);
    out.C.push({ k, ...r });
  }
} catch (e) {
  out.errors.push(String(e && e.stack || e));
}
await fetch("/result", { method: "POST", body: JSON.stringify(out) });
document.title = "done";
