// The ground of an instruction-file site in the browser viewer (research/places/terrain2/FORMAT.md section 7).
// reader.js loads this for ?terrain=<area>, or when the page names an area itself (<html data-terrain>).
// Terrain draws one layer into any three.js scene; start() is the page around it. Files: terrain/<area>/latest.json (the
// pin), its index.json, and the objects the index names, each checked against its digest. No other request is made.
import { quarterIndex, keyOf, GROUP } from "./instr/terrain_mesh.mjs";

const JOBS = 4, HEX = /^[0-9a-f]{64}$/;
const hex = (b) => Array.from(new Uint8Array(b), (v) => v.toString(16).padStart(2, "0")).join("");
async function bytes(url, cache) { const r = await fetch(url, { cache }); if (!r.ok) throw Error(url + " " + r.status); return r.arrayBuffer(); }
const json = (b) => JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(b));

export async function openIndex(area, base = "terrain/") {
  if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(area)) throw Error("invalid terrain area");
  const pin = json(await bytes(base + area + "/latest.json", "no-store")), sha = pin.manifest_sha256;
  if (!HEX.test(sha) || pin.build !== sha.slice(0, 16)) throw Error("invalid terrain pin");
  const data = await bytes(base + area + "/" + pin.build + "/index.json", "no-cache");
  if (hex(await crypto.subtle.digest("SHA-256", data)) !== sha) throw Error("the terrain index differs from its pin");
  const index = json(data), p = index.plan;
  if (index.format !== "o3e-terrain-layer@1") throw Error("this terrain needs a newer viewer");
  if (!(p.k >= 1 && p.k <= 8 && p.levels >= 0 && p.levels <= 16 && p.roots_x >= 1 && p.roots_y >= 1) || !index.objects.every((o) => HEX.test(o[3])))
    throw Error("invalid terrain index");
  return index;
}

// Steepness decides the colour: nothing here knows what grows or lies on the ground.
function material(skirt) {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.95, metalness: 0, envMapIntensity: 0.2 });
  m.onBeforeCompile = (s) => {
    s.uniforms.skirt = skirt;
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float drop; uniform float skirt; varying float upward;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nupward = normal.y; transformed.y -= drop * skirt;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying float upward;")
      .replace("#include <color_fragment>", "#include <color_fragment>\ndiffuseColor.rgb *= mix(vec3(0.200, 0.150, 0.105), vec3(0.150, 0.165, 0.080), smoothstep(0.72, 0.94, upward));");
  };
  return m;
}

export class Terrain {
  // changed: called when a new picture is needed. error: called with a message; what was drawn stays.
  constructor(index, { base = "terrain/", changed = () => {}, error = console.error, budgetMB = 400, pixels = 3 } = {}) {
    Object.assign(this, { index, base, changed, error, pixels, budget: budgetMB * 1048576 });
    const { plan, grid } = index;
    this.cells = 1 << plan.k; this.spacing = grid.spacing_mm / 1000;
    const root = this.cells * this.spacing * 2 ** plan.levels;
    this.size = [plan.roots_x * root, plan.roots_y * root];
    this.group = new THREE.Group();                 // origin: the south-west post at height 0
    this.exists = new Set(); this.tiles = new Map(); this.objects = new Map(); this.waiting = new Set(); this.failed = new Set();
    for (const o of index.objects) this.objects.set(keyOf(o[0], o[1], o[2]), o);
    this.stats = { objects: 0, bytes: 0, tiles: 0, shown: 0, triangles: 0, gpuBytes: 0, meshMs: [], evicted: 0 };
    this.skirt = { value: 1 }; this.material = material(this.skirt); this.shown = []; this.frame = 0; this.jobs = 0; this.settled = false; this.queue = [];
    const m = this.cells / 2, w = m + 1;
    this.triangles = new THREE.BufferAttribute(quarterIndex(m), 1);
    this.drop = Array.from({ length: 16 }, (_, outer) => {      // 1 where a wall hangs down; none on the outer border
      const a = new Uint8Array(w * w + 4 * w);
      for (let e = 0; e < 4; e++) if (!(outer >> e & 1)) a.fill(1, w * w + e * w, w * w + e * w + w);
      return new THREE.BufferAttribute(a, 1);
    });
    this.worker = new Worker(new URL("./instr/terrain_worker.mjs", import.meta.url), { type: "module" });
    this.worker.onmessage = (e) => this.got(e.data);
    this.worker.onerror = (e) => this.error(e.message || "the terrain worker did not start");
    this.worker.postMessage({ open: { wasm: new URL("./instr/o3e_terrain.wasm", import.meta.url).href, plan, spacing: this.spacing } });
  }

  got(m) {
    if (m.ready) { this.ready = true; this.changed(); return; }
    this.jobs--;
    const key = keyOf(...(m.object || m.mesh));
    this.waiting.delete((m.object ? "o" : "m") + key);
    if (m.error) { this.failed.add((m.object ? "o" : "m") + key); this.error(m.error); this.pump(); this.changed(); return; }
    if (m.object) {
      for (const k of m.keys) this.exists.add(keyOf(...k));
      this.stats.objects++; this.stats.bytes += m.bytes;
    } else {
      const [level, x, y] = m.mesh, side = this.cells / 2 * this.spacing * 2 ** (this.index.plan.levels - level);
      const quarters = m.quarters.map((q, i) => {
        const g = new THREE.BufferGeometry(), e = (2 * x + i % 2) * side, n = (2 * y + (i >> 1)) * side;
        g.setIndex(this.triangles); g.setAttribute("drop", this.drop[q.outer]);
        g.setAttribute("position", new THREE.BufferAttribute(q.position, 3));
        g.setAttribute("normal", new THREE.BufferAttribute(q.normal, 4, true));
        g.boundingBox = new THREE.Box3(new THREE.Vector3(0, q.low, -side), new THREE.Vector3(side, q.high, 0));
        g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
        const mesh = new THREE.Mesh(g, this.material);
        mesh.position.set(e, 0, -n); mesh.castShadow = mesh.receiveShadow = true; mesh.visible = false;
        this.group.add(mesh);
        return { mesh, level, gaps: q.gaps, side, e, n, box: g.boundingBox.clone().translate(mesh.position) };
      });
      const size = m.quarters.reduce((a, q) => a + q.position.byteLength + q.normal.byteLength, 0);
      this.tiles.set(key, { quarters, size, used: this.frame });
      this.stats.tiles++; this.stats.gpuBytes += size; this.stats.meshMs.push(m.ms);
    }
    this.pump(); this.changed();
  }

  want(level, x, y, near) {
    const down = level % GROUP, head = [level - down, x >> down, y >> down], object = keyOf(...head), key = keyOf(level, x, y);
    const place = this.objects.get(object);
    if (!place) return;                             // the parent is good enough
    const job = this.exists.has(key) ? "m" + key : this.exists.has(object) ? null : "o" + object;
    if (!job || this.failed.has(job)) return;
    this.pending = true;
    if (this.waiting.has(job)) return;
    this.queue.push({ job, near, message: job[0] === "m" ? { mesh: [level, x, y] }
      : { object: place, url: new URL(this.base + `objects/${place[3].slice(0, 2)}/${place[3]}.o3i`, document.baseURI).href } });
  }

  // Chooses what to draw for a camera and asks for what is missing. Until a finer tile is ready its parent stays.
  update(camera, height) {
    if (!this.ready) return;
    this.frame++; this.queue = []; this.pending = false;
    const eye = this.group.worldToLocal(camera.position.clone()), look = new THREE.Frustum().setFromProjectionMatrix(
      new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(this.group.matrixWorld));
    const scale = height / (2 * Math.tan(camera.fov * Math.PI / 360)), shown = [];
    const visit = (level, x, y) => {
      const t = this.tiles.get(keyOf(level, x, y)), gap = this.spacing * 2 ** (this.index.plan.levels - level);
      t.used = this.frame;
      t.quarters.forEach((q, i) => {
        const c = [level + 1, 2 * x + i % 2, 2 * y + (i >> 1)], d = Math.max(0.5, q.box.distanceToPoint(eye));
        if (level < this.index.plan.levels && gap * scale / d > this.pixels) {
          // Ground outside the picture is refined as well once the rest is there: its shadow and a turn of the head need it.
          if (this.tiles.has(keyOf(...c))) return visit(...c);
          this.want(...c, look.intersectsBox(q.box) ? d : d + 1e6);
        }
        shown.push(q);
      });
    };
    for (let y = 0; y < this.index.plan.roots_y; y++) for (let x = 0; x < this.index.plan.roots_x; x++)
      if (this.tiles.has(keyOf(0, x, y))) visit(0, x, y); else this.want(0, x, y, 0);
    for (const q of this.shown) q.mesh.visible = false;
    for (const q of shown) q.mesh.visible = true;
    const same = shown.length === this.shown.length && shown.every((q, i) => q === this.shown[i]);
    this.shown = shown;
    const levels = shown.map((q) => q.level), apart = Math.max(...levels) - Math.min(...levels);
    this.skirt.value = shown.reduce((a, q) => Math.max(a, q.gaps[Math.min(apart, q.gaps.length - 1)]), 0) + 0.01;
    this.stats.shown = shown.length; this.stats.triangles = shown.length * this.triangles.count / 3;
    this.queue.sort((a, b) => a.near - b.near);
    this.pump();
    if (this.stats.gpuBytes > this.budget) this.evict();
    this.settled = !this.pending && shown.length > 0;
    return !same;
  }

  // Also called when an answer comes, so that a slow picture does not hold up the loading.
  pump() {
    while (this.jobs < JOBS && this.queue.length) {
      const q = this.queue.shift();
      this.jobs++; this.waiting.add(q.job); this.worker.postMessage(q.message);
    }
  }

  evict() {
    const old = [...this.tiles].filter(([, t]) => t.used < this.frame).sort((a, b) => a[1].used - b[1].used);
    for (const [key, t] of old) {
      if (this.stats.gpuBytes <= this.budget) break;
      // The index and the drop flags are shared by all pieces, so only this piece's own arrays are given back.
      for (const q of t.quarters) { this.group.remove(q.mesh); q.mesh.geometry.index = null; q.mesh.geometry.deleteAttribute("drop"); q.mesh.geometry.dispose(); }
      this.tiles.delete(key); this.stats.gpuBytes -= t.size; this.stats.evicted++;
    }
  }

  // Height in metres of the drawn ground, or null outside the layer.
  heightAt(east, north) {
    const q = this.shown.find((p) => east >= p.e && east <= p.e + p.side && north >= p.n && north <= p.n + p.side);
    if (!q) return null;
    const m = this.cells / 2, P = q.mesh.geometry.attributes.position.array, u = (east - q.e) / q.side * m, v = (north - q.n) / q.side * m;
    const c = Math.min(Math.floor(u), m - 1), r = Math.min(Math.floor(v), m - 1), a = u - c, b = v - r, z = (i, j) => P[3 * (j * (m + 1) + i) + 1];
    return a > b ? z(c, r) * (1 - a) + z(c + 1, r) * (a - b) + z(c + 1, r + 1) * b       // the two triangles of the index buffer
      : z(c, r) * (1 - b) + z(c, r + 1) * (b - a) + z(c + 1, r + 1) * a;
  }
}

export async function start(V, area) {
  const $ = (id) => document.getElementById(id), Q = new URLSearchParams(location.search), S = window.O3E_STATS;
  const status = (t) => { $("status").textContent = t || ""; $("status").style.display = t ? "block" : "none"; };
  const index = await openIndex(area), { source, grid } = index, metres = (mm) => (mm / 1000).toLocaleString("en", { maximumFractionDigits: 2 });
  const title = index.source.title || area;
  document.title = "open3dearth: " + title; $("title").replaceChildren("open3dearth ", Object.assign(document.createElement("small"), { textContent: title + " (ground only)" }));
  $("attr-text").textContent = [source.name, source.licence, "heights: " + index.vertical, index.evidence, `points every ${metres(grid.spacing_mm)} m, error at most ${metres(index.plan.tolerance_mm)} m`].filter(Boolean).join(" · ");
  $("attr-text").onclick = () => $("attr").classList.toggle("open");
  $("attr").querySelector("a")?.remove();
  $("disclaimer").textContent = "The colours show steepness, not what covers the ground. Not for navigation.";
  const renderer = V.renderer($("view")), L = V.scene({ azimuth_deg: 235, elevation_deg: 32 });
  L.scene.fog.density = 0.00012; L.scene.children.forEach((l) => { if (l.isHemisphereLight) l.intensity = 0.5; });
  const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.5, 12000), control = new THREE.OrbitControls(camera, renderer.domElement);
  Object.assign(control, { enableDamping: true, dampingFactor: 0.12, maxPolarAngle: Math.PI * 0.495, minDistance: 3, maxDistance: 5000, screenSpacePanning: false });
  let dirty = true, shadow = true, timer = 0;
  const ground = new Terrain(index, { pixels: +Q.get("px") || 3, budgetMB: +Q.get("budget") || 400, changed: () => { dirty = true; },
    error: (m) => { S.errors.push(m); status("Part of the ground could not be loaded: " + m); } });
  S.terrain = ground.stats; L.scene.add(ground.group); window.O3E_TERRAIN = { ground, camera, control, renderer, look: L };
  // Heights above sea level would put a mountain far from the origin; the picture is built around the middle of the area.
  const [width, depth] = ground.size, eastOf = (x) => x + width / 2, northOf = (z) => depth / 2 - z;
  let floor = null;
  const under = (p) => { const h = ground.heightAt(eastOf(p.x), northOf(p.z)); return h === null ? null : h + ground.group.position.y; };
  const go = (eye, target) => { camera.position.set(...eye); control.target.set(...target); control.update(); dirty = shadow = true; };
  const overview = () => go([-0.45 * width, 0.62 * width, 0.8 * depth], [0, -0.04 * width, 0.05 * depth]);
  // Eye height above the ground, where the view is open the farthest.
  const walk = () => {
    let best = null;
    for (let i = -3; i <= 3; i++) for (let j = -3; j <= 3; j++) {
      const at = { x: i * width / 10, z: j * depth / 10 }, eye = (under(at) ?? 0) + 2;
      for (let a = 0; a < 16; a++) {
        const dx = Math.sin(a * Math.PI / 8), dz = Math.cos(a * Math.PI / 8);
        let far = 0;
        for (let d = 5; d < width; d += 10) { const h = under({ x: at.x + dx * d, z: at.z + dz * d }); if (h === null || h > eye) break; far = d; }
        if (!best || far > best.far) best = { far, at, eye, dx, dz };
      }
    }
    go([best.at.x, best.eye, best.at.z], [best.at.x + 40 * best.dx, best.eye - 3, best.at.z + 40 * best.dz]);
  };
  for (const [name, run] of [["Overview", overview], ["On the ground", walk]]) $("views").append(Object.assign(document.createElement("button"), { textContent: name, onclick: run }));
  fetch("terrain/areas.json").then((r) => r.ok ? r.json() : []).then((list) => {
    if (list.length < 2) return;
    const pick = document.createElement("select"); pick.id = "areas"; pick.ariaLabel = "Place";
    for (const a of list) pick.append(new Option(a.title, a.area, false, a.area === area));
    pick.onchange = () => { const u = new URL(location.href); u.searchParams.set("terrain", pick.value); u.hash = ""; location.href = u; };
    $("views").prepend(pick);
  }).catch(() => {});
  $("share").onclick = () => navigator.clipboard?.writeText(location.href).then(() => { $("share").textContent = "Link copied"; setTimeout(() => { $("share").textContent = "Copy view link"; }, 1500); }, () => prompt("View link", location.href));
  if (Q.has("stats")) $("hud").style.display = "block";
  addEventListener("keydown", (e) => { if (e.key === "f" || e.key === "F") { $("hud").style.display = $("hud").style.display === "none" ? "block" : "none"; dirty = true; } });
  addEventListener("resize", () => { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); dirty = true; });
  control.addEventListener("change", () => { dirty = shadow = true; clearTimeout(timer);
    timer = setTimeout(() => history.replaceState(null, "", "#v=" + [...camera.position.toArray(), ...control.target.toArray()].map((v) => v.toFixed(1)).join(",")), 300); });
  const saved = /^#v=([-0-9.,]+)$/.exec(location.hash)?.[1].split(",").map(Number);
  if (saved?.length === 6 && saved.every(Number.isFinite)) go(saved.slice(0, 3), saved.slice(3)); else overview();
  status("Loading");
  const frame = (now) => {
    requestAnimationFrame(frame); control.update();
    if (!dirty) return;
    dirty = false; camera.updateMatrixWorld(); ground.group.updateMatrixWorld();
    if (ground.update(camera, renderer.domElement.height)) shadow = true;
    if (floor === null) {
      if (!ground.shown.length) return;
      floor = ground.heightAt(width / 2, depth / 2);
      ground.group.position.set(-width / 2, -floor, depth / 2); ground.settled = false; dirty = true; S.firstFrameMs = Math.round(now - S.t0);
      return;
    }
    if (!S.errors.length) status("");
    const h = under(camera.position);               // the eye stays above the ground
    if (h !== null && camera.position.y < h + 1.5) { camera.position.y = h + 1.5; camera.updateMatrixWorld(); }
    if (shadow) { shadow = false; const d = camera.position.distanceTo(control.target); V.placeShadow(L, control.target, Math.min(900, Math.max(60, d * 0.9))); renderer.shadowMap.needsUpdate = true; }
    L.sky.position.copy(camera.position); renderer.render(L.scene, camera);
    if (ground.settled && S.viewCompleteMs === null) S.viewCompleteMs = Math.round(now - S.t0);
    const t = under(control.target);
    $("hud").textContent = `${ground.stats.shown} pieces, ${(ground.stats.triangles / 1e6).toFixed(2)} M triangles, ${(ground.stats.bytes / 1000).toFixed(0)} KB of terrain` + (t === null ? "" : `, ground at the centre ${(t + floor).toFixed(1)} m`);
  };
  requestAnimationFrame(frame);
}
