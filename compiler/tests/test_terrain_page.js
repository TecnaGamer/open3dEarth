// The terrain page in a browser: node test_terrain_page.js URL SITE (test_terrain_view.py starts it).
const { chromium } = require("playwright"), assert = require("node:assert/strict"), fs = require("node:fs"), path = require("node:path");
(async () => {
  const [url, site] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 480 } }), bad = [], outside = [];
    page.on("pageerror", (e) => bad.push(e.message));
    page.on("response", (r) => { if (r.status() >= 400 && !r.url().endsWith("favicon.ico")) bad.push(r.status() + " " + r.url()); });
    page.on("request", (r) => { if (!r.url().startsWith(url)) outside.push(r.url()); });
    const settled = () => page.waitForFunction(() => window.O3E_TERRAIN?.ground.settled || O3E_STATS.errors.length, null, { timeout: 30000 });
    await page.goto(url + "?px=6"); await settled();                       // the page itself names the first area
    assert.deepEqual(await page.evaluate(() => O3E_STATS.errors), []);
    assert.match(await page.title(), /Rough ground/);
    assert.deepEqual(await page.$$eval("#areas option", (o) => o.map((v) => v.value)), ["rough", "smooth"]);
    // Straight down on the ground, nothing but ground may be seen. Sky is told by a magenta background.
    const holes = (wall) => page.evaluate((wall) => {
      const { ground, camera, renderer, look } = O3E_TERRAIN, gl = renderer.getContext(), had = ground.skirt.value;
      look.scene.background = new THREE.Color(1, 0, 1); look.sky.visible = false; look.scene.fog.density = 0; renderer.toneMapping = THREE.NoToneMapping;
      const cam = camera.clone(); let n = 0;
      if (!wall) ground.skirt.value = 0;
      for (const x of [-150, -60, 0, 60, 150]) {                          // low and slanted, so that a gap opens to the eye
        cam.position.set(x, 160, 120); cam.up.set(0, 0, -1); cam.lookAt(x, 0, 40); cam.fov = 40; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        renderer.render(look.scene, cam);
        const w = renderer.domElement.width, h = renderer.domElement.height, p = new Uint8Array(4 * w * h);
        gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, p);
        for (let i = 0; i < p.length; i += 4) if (p[i] > 200 && p[i + 1] < 60 && p[i + 2] > 200) n++;
      }
      ground.skirt.value = had;
      return n;
    }, wall);
    const levels = await page.evaluate(() => new Set(O3E_TERRAIN.ground.shown.map((q) => q.level)).size);
    assert.ok(levels > 1, "one level only");
    const open = await holes(false), closed = await holes(true);
    assert.ok(open > 0, "the test cannot see a gap"); assert.equal(closed, 0, "holes in the ground");
    // The ground under the eye, and going below it.
    const h = await page.evaluate(() => { const { ground, camera, control } = O3E_TERRAIN; camera.position.set(100, -300, 50); control.target.set(120, 0, 40); control.update(); return ground.heightAt(-1, 5); });
    assert.equal(h, null);
    await page.waitForTimeout(500); await settled();
    assert.ok(await page.evaluate(() => { const { ground, camera } = O3E_TERRAIN, [w, d] = ground.size; const g = ground.heightAt(camera.position.x + w / 2, d / 2 - camera.position.z); return camera.position.y > g + ground.group.position.y + 1; }), "the eye is under the ground");
    // A small memory budget gives old pieces back and still draws the whole ground.
    await page.goto(url + "?terrain=rough&px=3&budget=3"); await settled();
    for (const x of [-400, 400, -400]) { await page.evaluate((x) => { const { camera, control } = O3E_TERRAIN; camera.position.set(x, 90, 0); control.target.set(x, 0, -20); control.update(); }, x); await page.waitForTimeout(700); }
    const s = await page.evaluate(() => { const { ground } = O3E_TERRAIN; return { ...ground.stats, area: ground.shown.reduce((a, q) => a + q.side ** 2, 0), all: ground.size[0] * ground.size[1] }; });
    assert.ok(s.evicted > 0, "nothing was given back"); assert.equal(s.area, s.all);
    assert.deepEqual(bad, []); assert.deepEqual(outside, [], "a request to another server");
    // Less memory than the picture needs: what is shown stays.
    await page.goto(url + "?terrain=rough&budget=0.01"); await settled(); await page.waitForTimeout(500);
    assert.ok(await page.evaluate(() => { const { shown, group } = O3E_TERRAIN.ground; return shown.length && shown.every((q) => q.mesh.parent === group); }), "shown ground was given back");
    // An address without a ground area keeps the ordinary viewer.
    const asked = []; page.on("request", (r) => asked.push(new URL(r.url()).pathname));
    await page.goto(url + "?area=fellspoint"); await page.waitForFunction(() => O3E_STATS.errors.length);
    assert.ok(asked.includes("/tiles/fellspoint/latest.json") && !asked.some((p) => p.includes("terrain"))); bad.length = 0;
    // A changed object is reported, not drawn.
    const file = fs.readdirSync(path.join(site, "terrain/objects"), { recursive: true }).map((f) => path.join(site, "terrain/objects", f)).filter((f) => f.endsWith(".o3i"));
    for (const f of file) { const b = fs.readFileSync(f); b[b.length - 9] ^= 1; fs.writeFileSync(f, b); }
    await page.goto(url + "?terrain=smooth"); await settled();
    assert.match(await page.textContent("#status"), /could not be loaded.*differs from the index/);
    assert.equal(await page.evaluate(() => O3E_TERRAIN.ground.shown.length), 0);
    console.log(JSON.stringify({ levels, open, closed, evicted: s.evicted }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
