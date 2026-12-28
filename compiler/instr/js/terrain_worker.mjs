// Worker of the terrain viewer: fetches the objects the index names, checks their digests, builds the drawn pieces.
//   {open: {wasm, plan, spacing}} -> {ready}   {object: [level, x, y, sha256, bytes], url} -> {object, keys}
//   {mesh: [level, x, y]} -> {mesh, quarters}  A failed request answers with {error, object or mesh}.
import { Tiles } from "./terrain_mesh.mjs";
let tiles = null;
const hex = (b) => Array.from(new Uint8Array(b), (v) => v.toString(16).padStart(2, "0")).join("");
async function answer(m) {
  if (m.open) {
    const r = await fetch(m.open.wasm);
    if (!r.ok) throw Error(m.open.wasm + " " + r.status);
    tiles = new Tiles(await WebAssembly.compile(await r.arrayBuffer()), m.open.plan, m.open.spacing);
    postMessage({ ready: true });
  } else if (m.object) {
    const [level, x, y, sha, bytes] = m.object, r = await fetch(m.url);
    if (!r.ok) throw Error("terrain object " + r.status);
    const data = new Uint8Array(await r.arrayBuffer());
    if (data.length !== bytes || hex(await crypto.subtle.digest("SHA-256", data)) !== sha) throw Error("a terrain object differs from the index");
    postMessage({ object: m.object, keys: await tiles.add([level, x, y], data), bytes });
  } else {
    const t = performance.now(), quarters = tiles.mesh(...m.mesh);
    postMessage({ mesh: m.mesh, quarters, ms: performance.now() - t }, quarters.flatMap((q) => [q.position.buffer, q.normal.buffer]));
  }
}
onmessage = (e) => answer(e.data).catch((x) => postMessage({ error: String(x?.message || x), object: e.data.object, mesh: e.data.mesh }));
