// R0-wasm-browser driver: runs the R0-bench kernels (bench_kernels.mjs and the o3e-bench wasm builds) in headless
// browser workers, one browser at a time, a fresh profile per restart, and aggregates the results.
// It must run at nice 19 inside a network namespace that has only loopback (it refuses otherwise), e.g.
//   unshare --map-current-user --keep-caps --net sh -c 'ip link set lo up && exec setpriv --inh-caps=-all \
//     --ambient-caps=-all nice -n 19 node bench_browser_run.mjs --browser chromium --wasm DIR --site SITE --out DIR'
// Browsers run without GPU (Chromium --disable-gpu; Firefox software WebRender, WebGL off). The local server binds
// 127.0.0.1 only, serves a fixed whitelist (no-store, COOP/COEP for fine timers) and the site read-only.
// HOLD files (bench_kernels.checkHold) and ~/bnge-tests/gpu-hold are polled every second: the browser is killed and
// the run stops (exit 3). Any output digest that differs from the pinned R0-bench digests voids the run (exit 2).
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { fixture, checkHold } from "./bench_kernels.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const DIGESTS = ["14f57579b121a4435245a1bea8dd23c61121fb1e413ca6fd0a5514999c817f44",
  "ae8c57fc5706d57da50fa515fb27b384967a720328f5b76f71f983f21fd2d23b",
  "876a2a2e05f09a30490ff4875b95e4404ccba3241d0ab343d622b1b507ea4203"];
const BUILDS = ["scalar-on", "scalar-off", "simd-on", "simd-off"];
const GPU_HOLD = path.join(os.homedir(), "bnge-tests/gpu-hold");
const NODE_FS = 'import { existsSync } from "node:fs";';

function args() {
  const a = { browser: "chromium", restarts: 6, rounds: 3, pairs: 30, warmups: 4, tileWarm: 5, expect: DIGESTS.join(",") };
  const v = process.argv.slice(2);
  for (let i = 0; i < v.length; i += 2) a[v[i].replace(/^--/, "").replace(/-(\w)/g, (_, c) => c.toUpperCase())] = v[i + 1];
  for (const k of ["restarts", "rounds", "pairs", "warmups", "tileWarm"]) a[k] = +a[k];
  a.expect = a.expect.split(",");
  return a;
}
const held = () => { try { checkHold(); } catch { return "HOLD"; } return fs.existsSync(GPU_HOLD) ? "gpu-hold" : null; };
const median = (a) => { const s = a.slice().sort((x, y) => x - y), n = s.length; return n ? (s[(n - 1) >> 1] + s[n >> 1]) / 2 : NaN; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function siteInfo(site) {
  const tiles = path.join(site, "tiles");
  const area = fs.readdirSync(tiles)[0], build = fs.readdirSync(path.join(tiles, area))[0];
  const rel = "tiles/" + area + "/" + build + "/";
  const ix = JSON.parse(fs.readFileSync(path.join(site, rel, "index.json"), "utf8"));
  const pick = (pred) => ix.nodes.find(pred);
  const root = pick((n) => n.id === ix.roots.slice().sort().reverse()[0] && n.obj);   // 0_0_0 when present
  const fac = pick((n) => n.fac && n.obj && n.id === "2_0_0") || pick((n) => n.fac && n.obj);
  const t = (n) => ({ id: n.id, file: rel + n.obj.file, root: n.obj.root, facOrigin: n.fac ? n.fac.origin : null, bytes: n.obj.bytes, raw: n.obj.raw });
  return { tiles: [t(root), t(fac)], tables: ix.objects.tables, tablesSha: ix.objects.tables_sha256, build };
}

function server(a, info, onResult) {
  const kernels = fs.readFileSync(path.join(HERE, "bench_kernels.mjs"), "utf8");
  if (kernels.split(NODE_FS).length !== 2) throw Error("bench_kernels.mjs: expected exactly one node:fs import line");
  // Only the Node-only HOLD helper import is replaced (checkHold is never called in the browser); kernels are byte-identical.
  const files = {
    "/js/bench_kernels.mjs": Buffer.from(kernels.replace(NODE_FS, "const existsSync = () => false;")),
    "/js/bench_browser_page.mjs": fs.readFileSync(path.join(HERE, "bench_browser_page.mjs")),
    "/js/bench_browser_worker.mjs": fs.readFileSync(path.join(HERE, "bench_browser_worker.mjs")),
    "/js/index.html": Buffer.from('<!doctype html><meta charset="utf-8"><title>bench</title><script type="module" src="./bench_browser_page.mjs"></script>'),
  };
  for (const b of BUILDS) files["/js/wasm/" + b + ".wasm"] = fs.readFileSync(path.join(a.wasm, b + ".wasm"));
  for (const k of [1, 2, 3]) { const f = fixture(k); files["/fix/" + k + ".bin"] = Buffer.from(f.buffer, f.byteOffset, f.byteLength); }
  const type = (p) => p.endsWith(".mjs") || p.endsWith(".js") ? "text/javascript" : p.endsWith(".wasm") ? "application/wasm"
    : p.endsWith(".json") ? "application/json" : p.endsWith(".html") ? "text/html" : "application/octet-stream";
  const siteRoot = fs.realpathSync(a.site);
  return http.createServer((req, res) => {
    const p = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const h = { "Cache-Control": "no-store", "Cross-Origin-Opener-Policy": "same-origin",
      "Cross-Origin-Embedder-Policy": "require-corp", "Cross-Origin-Resource-Policy": "same-origin" };
    if (req.method === "POST" && p === "/result") {
      const chunks = [];
      req.on("data", (c) => chunks.push(c));
      req.on("end", () => { res.writeHead(204, h); res.end(); onResult(JSON.parse(Buffer.concat(chunks).toString())); });
      return;
    }
    let body = p === "/info.json" ? Buffer.from(JSON.stringify(info())) : files[p];
    if (!body && p.startsWith("/site/") && !p.includes("..")) {
      const f = path.join(siteRoot, p.slice(6));
      if (f.startsWith(siteRoot + path.sep) && fs.existsSync(f) && fs.statSync(f).isFile()) {
        body = fs.readFileSync(f);
        if (f.endsWith(".br")) h["Content-Encoding"] = "br";
      }
    }
    if (!body || req.method !== "GET") { res.writeHead(404, h); res.end(); return; }
    h["Content-Type"] = p.endsWith(".br") ? "application/octet-stream" : type(p);
    res.writeHead(200, h);
    res.end(body);
  }).listen(0, "127.0.0.1");
}

function launch(browser, prof, url) {
  if (browser === "chromium") return spawn("chromium", ["--headless=new", "--disable-gpu", "--disable-software-rasterizer",
    "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-component-update",
    "--disable-sync", "--disable-extensions", "--disable-default-apps", "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding", "--proxy-server=127.0.0.1:9", "--user-data-dir=" + prof, url],
  { stdio: ["ignore", "ignore", process.env.O3E_BROWSER_LOG ? "inherit" : "ignore"],
    // Chromium puts its singleton socket under TMPDIR; a long TMPDIR overflows sun_path (108 B) and aborts it.
    env: { ...process.env, TMPDIR: (process.env.TMPDIR || "/tmp").length > 60 ? "/tmp" : process.env.TMPDIR || "/tmp" } });
  const prefs = {
    "layers.acceleration.disabled": true, "gfx.webrender.software": true, "webgl.disabled": true,
    "media.hardware-video-decoding.enabled": false, "network.proxy.type": 1, "network.proxy.http": "127.0.0.1",
    "network.proxy.http_port": 9, "network.proxy.ssl": "127.0.0.1", "network.proxy.ssl_port": 9,
    "network.proxy.socks": "127.0.0.1", "network.proxy.socks_port": 9, "network.proxy.allow_hijacking_localhost": false,
    "app.update.auto": false, "app.update.enabled": false, "browser.shell.checkDefaultBrowser": false,
    "browser.startup.homepage_override.mstone": "ignore", "datareporting.healthreport.uploadEnabled": false,
    "datareporting.policy.dataSubmissionEnabled": false, "toolkit.telemetry.enabled": false,
    "browser.safebrowsing.malware.enabled": false, "browser.safebrowsing.phishing.enabled": false,
    "browser.safebrowsing.downloads.enabled": false, "network.captive-portal-service.enabled": false,
    "network.connectivity-service.enabled": false, "extensions.update.enabled": false, "browser.aboutwelcome.enabled": false,
    "services.settings.server": "http://127.0.0.1:9/", "browser.region.update.enabled": false,
    "network.dns.disablePrefetch": true, "network.prefetch-next": false,
  };
  fs.writeFileSync(path.join(prof, "user.js"),
    Object.entries(prefs).map(([k, v]) => `user_pref(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join("\n") + "\n");
  return spawn("firefox", ["--headless", "--no-remote", "--profile", prof, url],
    { stdio: "ignore", env: { ...process.env, MOZ_HEADLESS: "1" } });
}

async function stopBrowser(ch, prof) {
  if (ch.exitCode === null) ch.kill("SIGTERM");
  for (let i = 0; i < 50 && ch.exitCode === null && ch.signalCode === null; i++) await sleep(100);
  if (ch.exitCode === null && ch.signalCode === null) ch.kill("SIGKILL");
  spawnSync("pkill", ["-KILL", "-f", "-u", String(process.getuid()), prof]);   // own profile path only: own children
  await sleep(300);
  fs.rmSync(prof, { recursive: true, force: true });
}

// ---- aggregation -------------------------------------------------------------------------------------------------
export function verifyRestart(r, expect) {
  const bad = [];
  if (r.errors.length) bad.push("page errors: " + r.errors.join(" | "));
  for (const u of r.A) if (u.hashes.join() !== expect.join()) bad.push("tile proxy " + u.impl);
  for (const u of r.B) if (u.hash !== expect[u.k - 1]) bad.push("cold k" + u.k + " " + u.impl);
  for (const u of r.C) for (const [n, h] of Object.entries(u.hashes)) if (h !== expect[u.k - 1]) bad.push("warm k" + u.k + " " + n);
  if (r.A.length === 0 || r.B.length === 0 || r.C.length === 0) bad.push("missing phases");
  return bad;
}

export function summarise(restarts) {
  const ks = [1, 2, 3], rows = [], per = [];
  for (const r of restarts) {
    const pr = { restart: r.restart, load1: r.load1, first: r.A[0] && { impl: r.A[0].impl, ms: r.A[0].ms }, cold: {}, warm: {} };
    for (const k of ks) {
      const js = median(r.B.filter((u) => u.k === k && u.impl === "js").map((u) => u.ms));
      pr.cold[k] = { js };
      for (const b of BUILDS) {
        const w = median(r.B.filter((u) => u.k === k && u.impl === b).map((u) => u.ms));
        pr.cold[k][b] = { ms: w, ratio: js / w };
      }
      const c = r.C.find((u) => u.k === k);
      pr.warm[k] = {};
      for (const b of c.builds) pr.warm[k][b.name] = { js: median(b.js), wasm: median(b.wasm), ratio: median(b.js.map((x, i) => x / b.wasm[i])) };
    }
    per.push(pr);
  }
  const stat = (a) => ({ median: median(a), min: Math.min(...a), max: Math.max(...a) });
  for (const k of ks) for (const b of BUILDS) {
    rows.push({ k, build: b,
      coldRatio: stat(per.map((p) => p.cold[k][b].ratio)), coldJsMs: per.map((p) => p.cold[k].js), coldWasmMs: per.map((p) => p.cold[k][b].ms),
      warmRatio: stat(per.map((p) => p.warm[k][b].ratio)), warmJsMs: per.map((p) => p.warm[k][b].js), warmWasmMs: per.map((p) => p.warm[k][b].wasm) });
  }
  const overflow = [];
  for (const k of ks) for (const m of ["scalar", "simd"]) {
    overflow.push({ k, mode: m,
      warmPercent: stat(per.map((p) => 100 * (p.warm[k][m + "-on"].wasm / p.warm[k][m + "-off"].wasm - 1))),
      coldPercent: stat(per.map((p) => 100 * (p.cold[k][m + "-on"].ms / p.cold[k][m + "-off"].ms - 1))) });
  }
  const proxy = {}, tiles = {};
  for (const r of restarts) {
    for (const u of r.A) (proxy[u.impl] ||= []).push({ restart: r.restart, pos: u.pos, ms: u.ms, loadMs: u.loadMs });
    for (const t of r.tiles) (tiles[t.id] ||= []).push({ restart: r.restart, ms: t.ms, modulesMs: t.modulesMs,
      tablesAndFetchMs: t.tablesAndFetchMs, decodeMs: t.decodeMs, warmMedianMs: median(t.warmMs), firstParts: t.firstParts,
      warmParts: Object.fromEntries(Object.keys(t.firstParts).map((key) => [key, median(t.warmParts.map((w) => w[key]))])), facTris: t.facTris,
      geoTris: t.geoTris, buildings: t.buildings, hash: t.hash });
  }
  const proxyRatio = {};
  for (const b of Object.keys(proxy).filter((x) => x !== "js"))
    proxyRatio[b] = stat(proxy[b].map((u) => proxy.js.find((j) => j.restart === u.restart).ms / u.ms));
  return { rows, overflow, proxy, proxyRatio, tiles, per };
}

function text(s, meta) {
  const f = (x) => x.toFixed(3), L = [];
  L.push(`${meta.browser} ${meta.version} | ${meta.cpu} | node ${process.version} | restarts ${meta.restarts} | isolated ${meta.isolated} timer step ${meta.timerStepMs} ms`);
  L.push("K build       cold ratio med [min max]     warm ratio med [min max]     cold JS/WASM ms (median of restarts)  warm JS/WASM ms");
  for (const r of s.rows) L.push(`${r.k} ${r.build.padEnd(10)}  ${f(r.coldRatio.median)} [${f(r.coldRatio.min)} ${f(r.coldRatio.max)}]   ` +
    `${f(r.warmRatio.median)} [${f(r.warmRatio.min)} ${f(r.warmRatio.max)}]   ${f(median(r.coldJsMs))}/${f(median(r.coldWasmMs))}   ${f(median(r.warmJsMs))}/${f(median(r.warmWasmMs))}`);
  L.push("raw cold ms per restart (median of rounds): K build: JS | WASM");
  for (const r of s.rows) L.push(`${r.k} ${r.build.padEnd(10)} ${r.coldJsMs.map(f).join(" ")} | ${r.coldWasmMs.map(f).join(" ")}`);
  L.push("raw warm ms per restart (median of pairs): K build: JS | WASM");
  for (const r of s.rows) L.push(`${r.k} ${r.build.padEnd(10)} ${r.warmJsMs.map(f).join(" ")} | ${r.warmWasmMs.map(f).join(" ")}`);
  L.push("overflow checks cost, percent (on/off - 1): K mode warm med [min max] | cold med [min max]");
  for (const o of s.overflow) L.push(`${o.k} ${o.mode.padEnd(6)} ${o.warmPercent.median.toFixed(1)} [${o.warmPercent.min.toFixed(1)} ${o.warmPercent.max.toFixed(1)}] | ${o.coldPercent.median.toFixed(1)} [${o.coldPercent.min.toFixed(1)} ${o.coldPercent.max.toFixed(1)}]`);
  L.push("tile proxy K1+K2+K3, process-first cold, ms per restart (pos = order in the fresh browser, 0 = first unit):");
  for (const [impl, a] of Object.entries(s.proxy)) L.push(`${impl.padEnd(10)} ` + a.map((u) => `${f(u.ms)}@${u.pos}`).join(" "));
  for (const [b, r] of Object.entries(s.proxyRatio)) L.push(`proxy ratio JS/${b}: ${f(r.median)} [${f(r.min)} ${f(r.max)}]`);
  L.push("real reader path (JS), cold per restart: total = modules + tables&fetch + decode/expand/quantise; warm = median of repeats");
  for (const [id, a] of Object.entries(s.tiles)) {
    L.push(`${id} fac tris ${a[0].facTris} geo tris ${a[0].geoTris} buildings ${a[0].buildings} hash ${a[0].hash.slice(0, 16)} same ${a.every((u) => u.hash === a[0].hash)}`);
    const parts = (p) => Object.entries(p).map(([key, v]) => key + " " + v.toFixed(1)).join(", ");
    for (const u of a) L.push(`  r${u.restart} ${f(u.ms)} = ${f(u.modulesMs)} + ${f(u.tablesAndFetchMs)} + ${f(u.decodeMs)} (${parts(u.firstParts)}); warm ${f(u.warmMedianMs)} (${parts(u.warmParts)})`);
  }
  return L.join("\n") + "\n";
}

async function main() {
  const a = args();
  if (os.getPriority(process.pid) < 19) os.setPriority(19);   // only ever lowers priority (the shell may start at -4)
  if (os.getPriority(process.pid) !== 19) throw Error("could not reach nice 19");
  const ifs = Object.keys(os.networkInterfaces());
  if (ifs.length !== 1 || ifs[0] !== "lo") throw Error("run inside a loopback-only network namespace, saw " + ifs.join(","));
  if (held()) throw Error("HOLD present");
  const version = spawnSync(a.browser, ["--version"], { encoding: "utf8" }).stdout.trim();
  const cpu = (fs.readFileSync("/proc/cpuinfo", "utf8").match(/model name\s*:\s*(.*)/) || [])[1];
  const site = siteInfo(a.site);
  const outDir = path.join(a.out, a.browser);
  fs.mkdirSync(outDir, { recursive: true });
  let restart = 0, resolveResult;
  const srv = server(a, () => ({ restart, builds: BUILDS, tileImpls: ["js", "scalar-on", "scalar-off"], rounds: a.rounds,
    pairs: a.pairs, warmups: a.warmups, tileWarm: a.tileWarm, tiles: site.tiles, tables: site.tables, tablesSha: site.tablesSha }),
  (r) => resolveResult(r));
  await new Promise((r) => srv.once("listening", r));
  const url = `http://127.0.0.1:${srv.address().port}/js/index.html`;
  const restarts = [];
  let code = 0;
  try {
    for (restart = 0; restart < a.restarts; restart++) {
      if (held()) { code = 3; console.log("STOP " + held()); break; }
      const load1 = os.loadavg()[0];
      const prof = fs.mkdtempSync(path.join(a.profiles || os.tmpdir(), "o3e-wasmb-"));
      const result = new Promise((r) => { resolveResult = r; });
      const t0 = Date.now(), ch = launch(a.browser, prof, url);
      let r = null, stop = null;
      while (!r && !stop) {
        r = await Promise.race([result, sleep(1000).then(() => null)]);
        if (!r && (stop = held())) break;
        if (!r && Date.now() - t0 > 600000) stop = "timeout";
        if (!r && (ch.exitCode !== null || ch.signalCode !== null)) stop = "browser exited " + (ch.exitCode ?? ch.signalCode);
      }
      await stopBrowser(ch, prof);
      if (stop) { console.log("STOP " + stop); code = stop === "HOLD" || stop === "gpu-hold" ? 3 : 4; break; }
      r.load1 = load1; r.wallMs = Date.now() - t0;
      fs.writeFileSync(path.join(outDir, `restart${restart}.json`), JSON.stringify(r));
      const bad = verifyRestart(r, a.expect);
      console.log(`restart ${restart} ${r.wallMs} ms load ${load1.toFixed(2)} ${bad.length ? "VOID " + bad.slice(0, 3).join("; ") : "ok"}`);
      if (bad.length) { code = 2; break; }
      restarts.push(r);
    }
  } finally {
    srv.close();
  }
  if (restarts.length && code === 0) {
    const s = summarise(restarts);
    const meta = { browser: a.browser, version, cpu, restarts: restarts.length, isolated: restarts.every((r) => r.isolated),
      timerStepMs: Math.max(...restarts.map((r) => r.timerStepMs)), ua: restarts[0].ua, siteBuild: site.build,
      settings: { rounds: a.rounds, pairs: a.pairs, warmups: a.warmups, tileWarm: a.tileWarm } };
    fs.writeFileSync(path.join(outDir, "summary.json"), JSON.stringify({ meta, ...s }, null, 1));
    fs.writeFileSync(path.join(outDir, "summary.txt"), text(s, meta));
    console.log(text(s, meta));
  }
  process.exitCode = code;
}
if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) await main();
