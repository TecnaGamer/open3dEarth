"""VIEW-1: look at a built BeamNG level in a web browser: one index.html opened from file://, no server, no network.

  $PY -I -B tools/beamng/web_view.py --out <build out dir> --release <release dir the level was built from>
        [--spot name:x,y,z,heading ...] [--dest <dir>] [--screens <png dir> --shots cam:o3e_cam03,spot:name,orbit]

x, y, z are the EYE position in level metres (x east, y north, z up); heading is a compass bearing in degrees
(0 = north, 90 = east). The page shows the current x, y, z, heading so that new spots can be read off it.

Reads (as data only; nothing from the package is executed): package/levels/<level>/art/o3e/ (tile .dae files,
main.materials.json, textures), main/MissionGroup/{O3E_Tiles,Sky} items, and cameras.json, route.json,
build_report.json next to the package. The release's provenance.json supplies the map and elevation attribution,
which the level output does not carry.

Writes <dest> (default <data root>/viewer/<level>/, never inside the repository): index.html, scene.js, textures.js,
tile_NN.js (gzip + base64 geometry), three.min.js, OrbitControls.js, THREE_LICENSE.txt, ATTRIBUTION.txt.

This is NOT the game's renderer: light, sky, shadows and tone mapping are the viewer's own.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import io
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
NS = "{http://www.collada.org/2005/11/COLLADASchema}"
THREE_FILES = {"three.min.js": "build/three.min.js", "OrbitControls.js": "examples/js/controls/OrbitControls.js",
               "THREE_LICENSE.txt": "LICENSE"}
GROUND_NZ = 0.5                       # collision faces at least this much up-facing carry the walker
MAP_KEYS = ("baseColorMap", "normalMap", "roughnessMap", "ambientOcclusionMap")


# ---- input -----------------------------------------------------------------------------------------------------------
def _json(path: Path):
    return json.loads(path.read_text())


def _ndjson(path: Path) -> list:
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()] if path.is_file() else []


def parse_spot(text: str) -> dict:
    name, sep, rest = text.rpartition(":")
    try:
        v = [float(s) for s in rest.split(",")]
    except ValueError:
        v = []
    if not sep or not name.strip() or len(v) != 4 or not all(math.isfinite(a) for a in v):
        raise ValueError(f"spot {text!r}: want name:x,y,z,heading (four finite numbers)")
    return {"name": name.strip(), "position": v[:3], "heading": v[3] % 360.0}


def package_file(pkg: Path, ref: str) -> Path:
    """A package-absolute reference ("/levels/...") -> a file that really lies inside the package, or ValueError."""
    p = (pkg / ref.lstrip("/")).resolve()
    if not p.is_relative_to(pkg.resolve()) or not p.is_file():
        raise ValueError(f"texture reference {ref!r} is not a file inside the package")
    return p


def read_tile(path: Path) -> tuple:
    """-> ({material: [(pos (v,3), nrm (v,3), uv (v,2), idx (m*3,))]}, [collision triangles (m,3,3)]), tile-relative.
    Reads only what the adapter's writer emits (one <triangles> per geometry); anything else fails closed."""
    root = ET.parse(path).getroot()
    geoms = {}
    for g in root.iter(f"{NS}geometry"):
        mesh = g.find(f"{NS}mesh")
        src = {}
        for s in mesh.findall(f"{NS}source"):
            stride = int(s.find(f"{NS}technique_common/{NS}accessor").get("stride"))
            text = s.find(f"{NS}float_array").text or ""
            src["#" + s.get("id")] = np.array(text.split(), np.float64).reshape(-1, stride)
        vtx = mesh.find(f"{NS}vertices")
        tri = mesh.findall(f"{NS}triangles")
        if len(tri) != 1:
            raise ValueError(f"{path}: geometry {g.get('id')} is not one <triangles> block")
        inputs = {i.get("semantic"): (int(i.get("offset")), i.get("source")) for i in tri[0].findall(f"{NS}input")}
        stride = max(o for o, _ in inputs.values()) + 1
        p = np.array((tri[0].find(f"{NS}p").text or "").split(), np.int64).reshape(-1, stride)
        if len(p) != 3 * int(tri[0].get("count")) or (len(p) and p.min() < 0):
            raise ValueError(f"{path}: geometry {g.get('id')} index list does not match its count")
        src["#" + vtx.get("id")] = src[vtx.find(f"{NS}input").get("source")]
        geoms["#" + g.get("id")] = (src, inputs, p)
    visual, collision = {}, []
    for nd in root.iter(f"{NS}node"):
        ig = nd.find(f"{NS}instance_geometry")
        if ig is None:
            continue
        src, inputs, p = geoms[ig.get("url")]
        mat = ig.find(f".//{NS}instance_material").get("target").lstrip("#")
        if not len(p):
            continue
        off, s = inputs["VERTEX"]
        if mat.startswith("o3e_col_"):
            collision.append(src[s][p[:, off]].reshape(-1, 3, 3))
            continue
        tup, idx = np.unique(p, axis=0, return_inverse=True)
        pos = src[s][tup[:, off]]
        nrm = src[inputs["NORMAL"][1]][tup[:, inputs["NORMAL"][0]]]
        uv = src[inputs["TEXCOORD"][1]][tup[:, inputs["TEXCOORD"][0]]]
        visual.setdefault(mat, []).append((pos, nrm, uv, idx.ravel()))
    return visual, collision


def pack_tile(visual: dict) -> tuple:
    """-> (mesh table, bytes). Per mesh, 4-byte aligned: float32 pos, float32 uv, int8 normal (padded), uint32 idx."""
    table, out = [], io.BytesIO()
    for mat in sorted(visual):
        parts = visual[mat]
        base = np.cumsum([0] + [len(p[0]) for p in parts])
        pos, nrm, uv = (np.concatenate([p[k] for p in parts]) for k in range(3))
        idx = np.concatenate([p[3] + b for p, b in zip(parts, base)])
        out.write(pos.astype("<f4").tobytes())
        out.write(uv.astype("<f4").tobytes())
        n8 = np.clip(np.round(nrm * 127), -127, 127).astype(np.int8).tobytes()
        out.write(n8 + b"\0" * (-len(n8) % 4))
        out.write(idx.astype("<u4").tobytes())
        table.append({"mat": mat, "nv": len(pos), "ni": len(idx)})
    return table, out.getvalue()


def ground_triangles(tris: np.ndarray) -> np.ndarray:
    if not len(tris):
        return tris
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    return tris[n[:, 2] > GROUND_NZ * np.maximum(np.linalg.norm(n, axis=1), 1e-12)]


def _b64gz(data: bytes) -> str:
    return base64.b64encode(gzip.compress(data, 6, mtime=0)).decode("ascii")


def encode_texture(path: Path, max_px: int, alpha: bool) -> tuple:
    """-> (data URI, (w, h)). JPEG unless the material alpha-tests; longest edge at most max_px."""
    with Image.open(path) as im:
        im = im.convert("RGBA" if alpha else ("L" if im.mode == "L" else "RGB"))
        if max(im.size) > max_px:
            f = max_px / max(im.size)
            im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
        buf = io.BytesIO()
        if alpha:
            im.save(buf, "PNG", optimize=True)
        else:
            im.save(buf, "JPEG", quality=86)
        mime = "image/png" if alpha else "image/jpeg"
        return f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode("ascii"), im.size


def attribution_lines(report: dict, release: Path | None, extra: list) -> list:
    lines = []
    if release is not None:
        if release.name != report.get("release"):
            raise ValueError(f"release {release.name[:12]} is not the one the level was built from "
                             f"({str(report.get('release'))[:12]})")
        prov = _json(release / "provenance.json")
        lines += sorted({t.strip() for a in prov["attribution"] for t in a["attribution"].split(" | ")})
    elif not extra:
        raise ValueError("no map attribution: give --release (preferred) or --attribution")
    lines += extra
    for c in (report.get("facades", {}).get("observations") or {}).get("credits", []):
        note = " [terms NOT cleared: private use only]" if c.get("licence_class") == "PRIVATE" else ""
        lines.append(f"Facade facts: {c['source']}, {', '.join(c.get('attribution', []))}{note}")
    if "ortho" in report:
        lines.append(f"Aerial photo: {report['ortho'].get('attribution')} ({report['ortho'].get('licence')})")
    sets = report.get("texture_sets_used", {})
    if sets:
        lines.append("Textures: " + ", ".join(sorted(
            f"{v.get('asset_id') or k} ({v.get('licence')})" for k, v in sets.items())))
    leaf = report.get("trees", {}).get("atlas", {})
    if leaf:
        lines.append(f"Leaf texture: {leaf.get('source')} ({leaf.get('licence')})")
    lines.append("Viewer: three.js (MIT). Approximate scene with made-up facade detail. Local test view, not for "
                 "publication.")
    return lines


def _script_json(obj) -> str:
    return json.dumps(obj, separators=(",", ":")).replace("<", "\\u003c")


# ---- build -----------------------------------------------------------------------------------------------------------
def build(out: Path, dest: Path | None, three: Path, release: Path | None = None, spots: list = (),
          attribution: list = (), color_px: int = 1024, data_px: int = 512) -> dict:
    t0 = time.time()
    pkg = out / "package"
    levels = [p for p in (pkg / "levels").iterdir() if p.is_dir()]
    if len(levels) != 1:
        raise ValueError(f"{pkg}: expected exactly one level, found {len(levels)}")
    lvl = levels[0]
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", lvl.name):
        raise ValueError(f"unsafe level name {lvl.name!r}")
    dest = Path(dest or DATA / "viewer" / lvl.name).resolve()
    if dest.is_relative_to(ROOT):
        raise ValueError(f"viewer output {dest} is inside the repository")
    for f in THREE_FILES.values():
        if not (three / f).is_file():
            raise ValueError(f"vendored three.js missing: {three / f}")
    spots = [parse_spot(s) for s in spots]
    report = _json(out / "build_report.json")
    credits = attribution_lines(report, release, list(attribution))
    cameras = [{"name": str(c["name"]), "position": [float(v) for v in c["position"]],
                "heading": math.degrees(math.atan2(c["direction"][0], c["direction"][1])) % 360.0}
               for c in _json(out / "cameras.json")["cameras"]]
    lane = _json(out / "route.json").get("lane", [])
    mats = _json(lvl / "art/o3e/main.materials.json")
    tiles = _ndjson(lvl / "main/MissionGroup/O3E_Tiles/items.level.json")
    sky = next((o for o in _ndjson(lvl / "main/MissionGroup/Sky/items.level.json")
                if o.get("class") == "ScatterSky"), {})

    dest.mkdir(parents=True, exist_ok=True)
    for old in list(dest.glob("tile_*.js")) + [dest / "index.html"]:
        old.unlink(missing_ok=True)              # a failed rebuild must not leave an openable mix of old and new
    used, ground, tile_files, tris = set(), [], [], 0
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for i, t in enumerate(sorted(tiles, key=lambda t: t["name"])):
        offset = np.array(t["position"], np.float64)
        visual, collision = read_tile(package_file(pkg, t["shapeName"]))
        for mat, parts in visual.items():
            if mat not in mats:
                raise ValueError(f"{t['name']}: material {mat} is not in main.materials.json")
            for pos, _, _, idx in parts:
                tris += len(idx) // 3
                lo, hi = np.minimum(lo, pos.min(axis=0) + offset), np.maximum(hi, pos.max(axis=0) + offset)
        used |= set(visual)
        ground += [ground_triangles(c) + offset for c in collision]
        table, blob = pack_tile(visual)
        name = f"tile_{i:02d}.js"
        (dest / name).write_text("O3E_TILES.push(" + _script_json(
            {"offset": offset.tolist(), "meshes": table, "gz": _b64gz(blob)}) + ");\n")
        tile_files.append(name)
    if not tris:
        raise ValueError("the level has no visual triangles")

    textures, materials, tex_ids = [], {}, {}
    for name in sorted(used):
        m = mats[name]
        st = m["Stages"][0]
        alpha = bool(m.get("alphaTest"))
        rec = {"color": st.get("baseColorFactor", [1, 1, 1, 1])[:3], "roughness": st.get("roughnessFactor", 1.0),
               "metalness": st.get("metallicFactor", 0.0), "double": bool(m.get("doubleSided")) or alpha,
               "alphaTest": m.get("alphaRef", 128) / 255.0 if alpha else 0, "emissive": bool(st.get("emissive")),
               "overlay": bool(re.search(r"road_surface|road_mark|marking", name))}
        for key in MAP_KEYS:
            if key in st:
                px = color_px if key == "baseColorMap" else data_px
                k = (st[key], px, alpha and key == "baseColorMap")
                if k not in tex_ids:
                    uri, _ = encode_texture(package_file(pkg, st[key]), px, k[2])
                    tex_ids[k] = len(textures)
                    textures.append({"uri": uri, "srgb": key == "baseColorMap"})
                rec[key] = tex_ids[k]
        materials[name] = rec
    (dest / "textures.js").write_text("window.O3E_TEXTURES=" + _script_json(textures) + ";\n")

    g = np.concatenate(ground) if ground else np.zeros((0, 3, 3))
    scene = {"level": lvl.name, "materials": materials, "cameras": cameras, "spots": spots,
             "lane": [[float(v) for v in p[:3]] for p in lane], "attribution": credits, "triangles": tris,
             "bounds": [lo.tolist(), hi.tolist()],
             "sun": {"elevation": float(sky.get("elevation", 45.0)), "azimuth": float(sky.get("azimuth", 200.0))},
             "ground": _b64gz(g.astype("<f4").tobytes())}
    (dest / "scene.js").write_text("window.O3E_SCENE=" + _script_json(scene) + ";\n")
    for name, src in THREE_FILES.items():
        shutil.copyfile(three / src, dest / name)
    (dest / "ATTRIBUTION.txt").write_text("\n".join(credits) + "\n")
    scripts = ["three.min.js", "OrbitControls.js", "scene.js", "textures.js"] + tile_files
    html = HTML.replace("__SCRIPTS__", "\n".join(f'<script src="{s}"></script>' for s in scripts))
    (dest / "index.html").write_text(html.replace("__LAST__", '<script>' + JS + '</script>'))
    files = ["index.html", "ATTRIBUTION.txt"] + scripts + ["THREE_LICENSE.txt"]
    return {"status": "OK", "viewer": str(dest / "index.html"), "level": lvl.name, "triangles": tris,
            "ground_triangles": len(g), "materials": len(materials), "textures": len(textures), "spots": len(spots),
            "bytes": sum((dest / f).stat().st_size for f in files), "build_s": round(time.time() - t0, 1)}


# ---- headless verification (Chromium DevTools protocol over a pipe; standard library only) -------------------------
def screenshots(index: Path, screens: Path, shots: list, size=(1600, 900), timeout_s=600) -> dict:
    """shots: "cam:<name>", "spot:<name>", "orbit", "pose:x,y,z,heading[,pitch]",
    "ui" (show the panel), each optionally "+walk" (hold W for
    a moment, then report where the walker ended up). Software WebGL (SwiftShader): timings are not GPU timings."""
    from urllib.parse import quote
    exe = shutil.which("chromium") or shutil.which("google-chrome")
    if not exe:
        raise ValueError("no chromium found")
    screens.mkdir(parents=True, exist_ok=True)
    out = {}
    with tempfile.TemporaryDirectory(dir=screens, ignore_cleanup_errors=True) as profile:   # helpers may still write
        r_in, w_in = os.pipe()
        r_out, w_out = os.pipe()

        # Chromium reads commands on fd 3 and writes replies on fd 4; bash only does that renumbering
        argv = [exe, "--headless=new", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
                "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
                "--remote-debugging-pipe", f"--user-data-dir={profile}", f"--window-size={size[0]},{size[1]}",
                "about:blank"]
        proc = subprocess.Popen(["bash", "-c", f'exec 3<&{r_in} 4>&{w_out}; exec "$0" "$@"', *argv],
                                pass_fds=(r_in, w_out), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(r_in)
        os.close(w_out)
        buf, seq, console = bytearray(), [0], []

        def recv(deadline):
            import select
            while b"\0" not in buf:
                if not select.select([r_out], [], [], max(0.0, deadline - time.time()))[0]:
                    raise TimeoutError("chromium did not answer")
                chunk = os.read(r_out, 1 << 20)
                if not chunk:
                    raise RuntimeError("chromium closed the pipe")
                buf.extend(chunk)
            i = buf.index(0)
            msg = json.loads(bytes(buf[:i]))
            del buf[:i + 1]
            if msg.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled", "Log.entryAdded"):
                console.append(json.dumps(msg["params"])[:400])
            return msg

        def call(method, params=None, session=None):
            seq[0] += 1
            msg = {"id": seq[0], "method": method, "params": params or {}}
            if session:
                msg["sessionId"] = session
            os.write(w_in, json.dumps(msg).encode() + b"\0")
            deadline = time.time() + timeout_s
            while True:
                m = recv(deadline)
                if m.get("id") == msg["id"]:
                    if "error" in m:
                        raise RuntimeError(f"{method}: {m['error']}")
                    return m.get("result", {})

        def js(expr, s):
            return call("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True},
                        s)["result"].get("value")

        try:
            tid = call("Target.createTarget", {"url": "about:blank"})["targetId"]
            s = call("Target.attachToTarget", {"targetId": tid, "flatten": True})["sessionId"]
            for m in ("Runtime.enable", "Page.enable", "Log.enable"):
                call(m, session=s)
            call("Emulation.setDeviceMetricsOverride",
                 {"width": size[0], "height": size[1], "deviceScaleFactor": 1, "mobile": False}, s)
            t0 = time.time()
            call("Page.navigate", {"url": index.resolve().as_uri() + "?shot=1"}, s)
            while True:
                state = js("document.title", s)
                if state in ("READY", "ERROR"):
                    break
                if time.time() - t0 > timeout_s:
                    raise TimeoutError("page did not become ready")
                time.sleep(0.5)
            if state != "READY":
                raise RuntimeError("page error: " + str(js("document.getElementById('status').textContent", s)))
            out["load"] = js("O3E.stats", s)
            out["load"]["wall_s"] = round(time.time() - t0, 1)
            for n, shot in enumerate(shots):
                what, walk = (shot[:-5], True) if shot.endswith("+walk") else (shot, False)
                t = time.time()
                js(f"O3E.show({json.dumps(what)})", s)
                rec = {}
                if walk:
                    rec["before"] = js("O3E.state()", s)
                    js("O3E.simulate('KeyW', 6.0)", s)
                    rec["after"] = js("O3E.state()", s)
                js("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))", s)
                png = screens / (f"{n:02d}_" + re.sub(r"[^A-Za-z0-9_.-]+", "_", shot) + ".png")
                png.write_bytes(base64.b64decode(call("Page.captureScreenshot", {"format": "png"}, s)["data"]))
                rec.update(png=str(png), render_s=round(time.time() - t, 1), state=js("O3E.state()", s))
                out[shot] = rec
        finally:
            out["console"] = console[:20]
            proc.terminate()                              # our own child only
            try:
                proc.wait(30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            os.close(w_in)
            os.close(r_out)
    return out


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>loading</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
html,body{margin:0;height:100%;overflow:hidden;background:#9fbbd6;font:13px/1.4 system-ui,sans-serif;color:#16202b}
canvas{display:block;touch-action:none}
.box{position:absolute;background:rgba(255,255,255,.88);border-radius:6px;padding:8px 10px}
#ui{top:8px;left:8px;width:230px;max-height:calc(100vh - 120px);overflow:auto}
#ui h1{font-size:14px;margin:0 0 6px;word-break:break-all}
#ui h2{font-size:11px;margin:8px 0 3px;text-transform:uppercase;color:#556}
button{font:12px system-ui,sans-serif;margin:0 3px 3px 0;padding:3px 7px;border:1px solid #9aa7b5;border-radius:4px;
background:#fff;cursor:pointer}
button.on{background:#1f5f99;color:#fff;border-color:#1f5f99}
#hud{font:11px monospace;margin-top:6px}
#help{font-size:11px;color:#445;margin-top:4px}
#attr{right:8px;bottom:8px;max-width:48vw;font-size:10px;text-align:right;cursor:pointer}
#attr.c>div{display:none}
#attr.c::before{content:'Credits (click to expand)';opacity:.7}
#status{left:50%;top:50%;transform:translate(-50%,-50%);font-size:15px}
body.shot #ui{display:none}
</style></head><body>
<div id="ui" class="box"><h1 id="title"></h1>
<div id="modes"></div>
<label><input type="checkbox" id="shadows" checked> shadows</label>
<label><input type="checkbox" id="lane"> route line</label>
<h2 id="spoth">Spots</h2><div id="spots"></div>
<h2>Route cameras</h2><div id="cams"></div>
<div id="hud"></div>
<div id="help"></div></div>
<div id="attr" class="box"></div>
<div id="status" class="box">loading</div>
<script>window.O3E_TILES=[];</script>
__SCRIPTS__
__LAST__
</body></html>
"""

JS = r"""
(async function(){
'use strict';
const t0=performance.now(), S=window.O3E_SCENE, q=new URLSearchParams(location.search), shot=q.has('shot');
const $=id=>document.getElementById(id), status=$('status');
const fail=e=>{ status.style.display='block'; status.textContent='load error: '+(e&&e.message||e); document.title='ERROR'; };
try{
if(shot) document.body.classList.add('shot');
$('title').textContent=S.level;
S.attribution.forEach(t=>{ const d=document.createElement('div'); d.textContent=t; $('attr').appendChild(d); });
$('attr').classList.add('c'); $('attr').onclick=()=>$('attr').classList.toggle('c');
const gunzip=async b64=>{ const bin=atob(b64), a=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) a[i]=bin.charCodeAt(i);
  return new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(); };

const renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
renderer.setPixelRatio(shot?1:Math.min(devicePixelRatio,1.5)); renderer.setSize(innerWidth,innerHeight);
renderer.outputEncoding=THREE.sRGBEncoding; renderer.toneMapping=THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure=0.9;
renderer.shadowMap.enabled=true; renderer.shadowMap.type=THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate=false;
document.body.appendChild(renderer.domElement);
const scene=new THREE.Scene();
scene.fog=new THREE.FogExp2(0xb9cadb,0.0009);

/* level frame: x east, y north, z up. world (three): x east, y up, z south. */
const W=p=>new THREE.Vector3(p[0],p[2],-p[1]);
const root=new THREE.Group(); root.rotation.x=-Math.PI/2; scene.add(root);

const el=S.sun.elevation*Math.PI/180, az=S.sun.azimuth*Math.PI/180;
const sunDir=new THREE.Vector3(Math.sin(az)*Math.cos(el), Math.sin(el), -Math.cos(az)*Math.cos(el)).normalize();
scene.add(new THREE.HemisphereLight(0xcfe0f5,0x8a7d6c,0.95));
const sun=new THREE.DirectionalLight(0xfff0dc,1.9); sun.castShadow=true;
const shadowPx=Math.min(4096,renderer.capabilities.maxTextureSize);
sun.shadow.mapSize.set(shadowPx,shadowPx);
scene.add(sun, sun.target);

const sky=new THREE.Mesh(new THREE.SphereGeometry(1500,32,16), new THREE.ShaderMaterial({
  side:THREE.BackSide, depthWrite:false, fog:false, uniforms:{sunDir:{value:sunDir}},
  vertexShader:'varying vec3 d; void main(){ d=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
  fragmentShader:'uniform vec3 sunDir; varying vec3 d; void main(){ vec3 v=normalize(d); float h=max(v.y,0.0);'+
   'vec3 c=mix(vec3(0.76,0.83,0.89),vec3(0.30,0.52,0.82),pow(h,0.5)); float s=max(dot(v,sunDir),0.0);'+
   'c+=vec3(1.0,0.92,0.76)*(0.20*pow(s,24.0)+step(0.9998,s)); gl_FragColor=vec4(c,1.0); }'}));
sky.frustumCulled=false; sky.renderOrder=-1; scene.add(sky);

/* textures and materials */
status.textContent='decoding textures';
const aniso=Math.min(8,renderer.capabilities.getMaxAnisotropy());
const textures=await Promise.all(window.O3E_TEXTURES.map(async r=>{ const im=new Image(); im.src=r.uri; await im.decode();
  const t=new THREE.Texture(im); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.anisotropy=aniso;
  if(r.srgb) t.encoding=THREE.sRGBEncoding; t.needsUpdate=true; r.uri=null; return t; }));
const materials={};
for(const name in S.materials){ const r=S.materials[name];
  const m=new THREE.MeshStandardMaterial({roughness:r.roughness, metalness:r.metalness,
    side:r.double?THREE.DoubleSide:THREE.FrontSide, alphaTest:r.alphaTest});
  m.color.setRGB(r.color[0],r.color[1],r.color[2]);
  if(r.baseColorMap!==undefined) m.map=textures[r.baseColorMap];
  if(r.normalMap!==undefined){ m.normalMap=textures[r.normalMap]; m.normalScale.set(1,-1); } /* package: DirectX green */
  if(r.roughnessMap!==undefined) m.roughnessMap=textures[r.roughnessMap];
  if(r.ambientOcclusionMap!==undefined) m.aoMap=textures[r.ambientOcclusionMap];
  if(r.emissive){ m.emissive.copy(m.color); m.emissiveIntensity=0.5; }
  if(r.overlay){ m.polygonOffset=true; m.polygonOffsetFactor=-1; m.polygonOffsetUnits=-4; }
  m.shadowSide=THREE.DoubleSide; materials[name]=m; }

/* geometry */
for(let k=0;k<window.O3E_TILES.length;k++){
  status.textContent='building tile '+(k+1)+' of '+window.O3E_TILES.length;
  const T=window.O3E_TILES[k], buf=await gunzip(T.gz); T.gz=null; let o=0;
  for(const m of T.meshes){
    const g=new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(buf,o,m.nv*3),3)); o+=m.nv*12;
    const uv=new THREE.BufferAttribute(new Float32Array(buf,o,m.nv*2),2); o+=m.nv*8;
    g.setAttribute('uv',uv); g.setAttribute('uv2',uv);
    g.setAttribute('normal',new THREE.BufferAttribute(new Int8Array(buf,o,m.nv*3),3,true)); o+=Math.ceil(m.nv*3/4)*4;
    g.setIndex(new THREE.BufferAttribute(new Uint32Array(buf,o,m.ni),1)); o+=m.ni*4;
    const mesh=new THREE.Mesh(g,materials[m.mat]); mesh.position.fromArray(T.offset);
    mesh.castShadow=mesh.receiveShadow=true; mesh.matrixAutoUpdate=false; mesh.updateMatrix(); root.add(mesh);
  }
}

/* walkable ground: up-facing collision triangles in a 4 m grid */
const G=new Float32Array(await gunzip(S.ground)), CELL=4, grid=new Map(); S.ground=null;
for(let t=0;t<G.length;t+=9){
  const x0=Math.floor(Math.min(G[t],G[t+3],G[t+6])/CELL), x1=Math.floor(Math.max(G[t],G[t+3],G[t+6])/CELL);
  const y0=Math.floor(Math.min(G[t+1],G[t+4],G[t+7])/CELL), y1=Math.floor(Math.max(G[t+1],G[t+4],G[t+7])/CELL);
  for(let i=x0;i<=x1;i++) for(let j=y0;j<=y1;j++){ const key=i+','+j; let a=grid.get(key); if(!a) grid.set(key,a=[]); a.push(t); }
}
/* highest ground at (x,y) not above zmax; null where there is none (off the map or water) */
function ground(x,y,zmax){
  let best=null; const a=grid.get(Math.floor(x/CELL)+','+Math.floor(y/CELL)); if(!a) return null;
  for(const t of a){
    const ax=G[t],ay=G[t+1],bx=G[t+3],by=G[t+4],cx=G[t+6],cy=G[t+7];
    const d=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy); if(!d) continue;
    const u=((by-cy)*(x-cx)+(cx-bx)*(y-cy))/d, v=((cy-ay)*(x-cx)+(ax-cx)*(y-cy))/d, w=1-u-v;
    if(u<-1e-5||v<-1e-5||w<-1e-5) continue;
    const z=u*G[t+2]+v*G[t+5]+w*G[t+8];
    if(z<=zmax && (best===null||z>best)) best=z;
  }
  return best;
}

/* camera state, in level coordinates */
const EYE=1.65, STEP=0.7;
const camera=new THREE.PerspectiveCamera(55,innerWidth/innerHeight,0.3,3200);
const pose={p:[0,0,0], heading:0, pitch:0}; let mode='walk', feet=null, dirty=true, flySpeed=15, shadowAt=null;
const orbit=new THREE.OrbitControls(camera,renderer.domElement); orbit.enabled=false; orbit.maxDistance=1400;
orbit.addEventListener('change',()=>{ dirty=true; });
const lo=S.bounds[0], hi=S.bounds[1], mid=[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]];

function applyPose(){
  camera.position.copy(W(pose.p));
  camera.rotation.set(pose.pitch,-pose.heading*Math.PI/180,0,'YXZ'); dirty=true;
}
function poseFromCamera(){
  const d=new THREE.Vector3(); camera.getWorldDirection(d); const c=camera.position;
  pose.p=[c.x,-c.z,c.y]; pose.heading=(Math.atan2(d.x,-d.z)*180/Math.PI+360)%360; pose.pitch=Math.asin(Math.max(-1,Math.min(1,d.y)));
}
function setMode(m){
  if(m===mode) { applyButtons(); return; }
  if(mode==='orbit') poseFromCamera();
  const from=mode; mode=m; orbit.enabled=(m==='orbit');
  if(m==='orbit'){
    if(document.pointerLockElement) document.exitPointerLock();
    const h=pose.heading*Math.PI/180;
    const tgt=[pose.p[0]+Math.sin(h)*40, pose.p[1]+Math.cos(h)*40, pose.p[2]];
    orbit.target.copy(W(tgt)); camera.position.copy(W([tgt[0]-Math.sin(h)*160, tgt[1]-Math.cos(h)*160, tgt[2]+130])); orbit.update();
  } else if(m==='walk'){
    if(from==='orbit'){ pose.p=[orbit.target.x,-orbit.target.z,orbit.target.y]; } /* land where you were looking */
    /* land: on the highest surface under a street-level limit, else keep the height */
    const near=ground(pose.p[0],pose.p[1],(from==='walk'?pose.p[2]:lo[2]+12));
    const any=near!==null?near:ground(pose.p[0],pose.p[1],1e9);
    if(any!==null){ feet=any; pose.p[2]=any+EYE; } else feet=pose.p[2]-EYE;
    pose.pitch=Math.max(-0.5,Math.min(0.5,pose.pitch)); applyPose();
  } else applyPose();
  applyButtons(); dirty=true;
}
function goTo(c){ /* exact given eye position; walking afterwards settles to the walker's eye height */
  if(mode==='orbit'){ mode='walk'; orbit.enabled=false; }
  pose.p=c.position.slice(); pose.heading=c.heading; pose.pitch=0;
  const g=ground(pose.p[0],pose.p[1],pose.p[2]+0.1); feet=g!==null?g:pose.p[2]-EYE;
  applyPose(); applyButtons();
}
const keys=new Set();
function move(dt){
  if(mode==='orbit') return;
  const k=n=>keys.has(n)?1:0;
  let f=k('KeyW')+k('ArrowUp')-k('KeyS')-k('ArrowDown'), r=k('KeyD')-k('KeyA'), turn=k('ArrowRight')-k('ArrowLeft');
  const up=mode==='fly'?k('Space')+k('KeyE')-k('KeyQ')-k('KeyC'):0;
  if(!f&&!r&&!turn&&!up) return;
  pose.heading=(pose.heading+turn*80*dt+360)%360;
  const fast=(keys.has('ShiftLeft')||keys.has('ShiftRight'))?3:1, v=(mode==='walk'?3.0:flySpeed)*fast*dt;
  const h=pose.heading*Math.PI/180, cp=mode==='fly'?Math.cos(pose.pitch):1, n=Math.hypot(f,r)||1;
  const x=pose.p[0]+(Math.sin(h)*cp*f+Math.cos(h)*r)/n*v, y=pose.p[1]+(Math.cos(h)*cp*f-Math.sin(h)*r)/n*v;
  if(mode==='walk'){
    if(f||r){
      const g=ground(x,y,(feet===null?pose.p[2]-EYE:feet)+STEP);
      pose.p[0]=x; pose.p[1]=y; if(g!==null) feet=g;
      pose.p[2]=feet+EYE;
    }
  } else {
    pose.p[0]=x; pose.p[1]=y; pose.p[2]+=(Math.sin(pose.pitch)*f/n+up)*v;
  }
  applyPose();
}
function look(dx,dy){
  pose.heading=(pose.heading+dx*0.15+360)%360; pose.pitch=Math.max(-1.5,Math.min(1.5,pose.pitch-dy*0.0026)); applyPose();
}
addEventListener('keydown',e=>{
  if(/^(Arrow|Space)/.test(e.code)) e.preventDefault();
  if(e.code==='Digit1') setMode('walk'); else if(e.code==='Digit2') setMode('fly'); else if(e.code==='Digit3') setMode('orbit');
  else if(e.code==='KeyH') $('ui').style.display=$('ui').style.display==='none'?'':'none';
  keys.add(e.code); });
addEventListener('keyup',e=>keys.delete(e.code)); addEventListener('blur',()=>keys.clear());
let drag=null;
const cv=renderer.domElement;
cv.addEventListener('pointerdown',e=>{ if(mode!=='orbit') drag=[e.clientX,e.clientY,0]; });
cv.addEventListener('pointerup',()=>{ if(drag&&drag[2]<4&&mode!=='orbit'&&!document.pointerLockElement&&cv.requestPointerLock){
  const p=cv.requestPointerLock(); if(p&&p.catch) p.catch(()=>{}); } drag=null; });
addEventListener('mousemove',e=>{
  if(mode==='orbit') return;
  if(document.pointerLockElement===cv) look(e.movementX,e.movementY);
  else if(drag){ const dx=e.clientX-drag[0], dy=e.clientY-drag[1]; drag=[e.clientX,e.clientY,drag[2]+Math.abs(dx)+Math.abs(dy)]; look(dx,dy); }
});
cv.addEventListener('wheel',e=>{ if(mode==='fly') flySpeed=Math.max(2,Math.min(120,flySpeed*(e.deltaY<0?1.2:1/1.2))); },{passive:true});

/* interface */
function button(parent,label,fn){ const b=document.createElement('button'); b.textContent=label;
  b.onclick=()=>{ fn(); b.blur(); }; $(parent).appendChild(b); return b; }
const modeButtons={walk:button('modes','1 Walk',()=>setMode('walk')), fly:button('modes','2 Fly',()=>setMode('fly')),
  orbit:button('modes','3 Orbit',()=>setMode('orbit'))};
const HELP={walk:'Click the view for mouse look (Esc releases), or drag. WASD move, arrows move and turn, Shift run. H hides this panel.',
  fly:'Mouse look as in walk. WASD move, Space/E up, Q/C down, Shift fast, wheel sets speed.',
  orbit:'Drag to rotate, right-drag to pan, wheel to zoom.'};
function applyButtons(){ for(const k in modeButtons) modeButtons[k].classList.toggle('on',k===mode); $('help').textContent=HELP[mode]; }
S.spots.forEach(c=>button('spots',c.name,()=>goTo(c))); if(!S.spots.length) $('spoth').style.display='none';
S.cameras.forEach(c=>button('cams',c.name.replace(/^o3e_/,''),()=>goTo(c)));
let laneLine=null;
if(S.lane.length>1){ const g=new THREE.BufferGeometry().setFromPoints(S.lane.map(p=>new THREE.Vector3(p[0],p[1],p[2]+0.15)));
  laneLine=new THREE.Line(g,new THREE.LineBasicMaterial({color:0xe02020})); laneLine.visible=false; root.add(laneLine); }
$('lane').onchange=e=>{ if(laneLine) laneLine.visible=e.target.checked; dirty=true; };
$('shadows').onchange=e=>{ sun.castShadow=e.target.checked; shadowAt=null; dirty=true; };

/* shadow box follows the view: fine near the walker, wide when seen from above */
function placeShadow(){
  const focus=mode==='orbit'?orbit.target:camera.position;
  const height=mode==='orbit'?camera.position.distanceTo(orbit.target):Math.max(0,pose.p[2]-lo[2]-3);
  const half=height<25?90:(height<90?180:400);
  const d=new THREE.Vector3(); camera.getWorldDirection(d); d.y=0; d.normalize();
  const c=new THREE.Vector3(focus.x,lo[2],focus.z); if(mode!=='orbit') c.addScaledVector(d,half*0.55);
  const stepM=half/6; c.x=Math.round(c.x/stepM)*stepM; c.z=Math.round(c.z/stepM)*stepM;
  const key=c.x+','+c.z+','+half; if(key===shadowAt) return; shadowAt=key;
  sun.target.position.copy(c); sun.position.copy(c).addScaledVector(sunDir,700); sun.target.updateMatrixWorld();
  const s=sun.shadow.camera; s.left=s.bottom=-half; s.right=s.top=half; s.near=300; s.far=1100; s.updateProjectionMatrix();
  /* the offset against self-shadow speckle grows with the texel size */
  sun.shadow.normalBias=Math.max(0.05,2*half/shadowPx*1.5); sun.shadow.bias=-0.0002*half/90;
  renderer.shadowMap.needsUpdate=true;
}
function hfov(){ /* about 75 degrees across, whatever the window shape */
  camera.aspect=innerWidth/innerHeight;
  camera.fov=Math.max(35,Math.min(75,2*Math.atan(Math.tan(37.5*Math.PI/180)/camera.aspect)*180/Math.PI));
  camera.updateProjectionMatrix(); renderer.setSize(innerWidth,innerHeight); dirty=true;
}
addEventListener('resize',hfov); hfov();
function draw(){
  placeShadow(); sky.position.copy(camera.position); renderer.render(scene,camera);
  const p=mode==='orbit'?[camera.position.x,-camera.position.z,camera.position.y]:pose.p;
  $('hud').textContent='x '+p[0].toFixed(1)+'  y '+p[1].toFixed(1)+'  z '+p[2].toFixed(2)+(mode==='orbit'?'':'  heading '+pose.heading.toFixed(0));
}
let last=performance.now();
function loop(now){ requestAnimationFrame(loop); const dt=Math.min(0.1,Math.max(0,(now-last)/1000)); last=now;
  move(dt); if(dirty){ dirty=false; draw(); } }

function show(what){
  const i=what.indexOf(':'), kind=i<0?what:what.slice(0,i), arg=i<0?'':what.slice(i+1);
  if(kind==='cam'){ const c=S.cameras.find(c=>c.name===arg); if(!c) throw new Error('no camera '+arg); goTo(c); }
  else if(kind==='spot'){ const c=S.spots.find(c=>c.name===arg); if(!c) throw new Error('no spot '+arg); goTo(c); }
  else if(kind==='pose'){ const v=arg.split(',').map(Number); goTo({position:v.slice(0,3),heading:v[3]}); if(v.length>4){ pose.pitch=v[4]*Math.PI/180; applyPose(); } }
  else if(kind==='orbit'){ goTo({position:[mid[0],mid[1],mid[2]+10],heading:20}); setMode('orbit');
    orbit.target.copy(W(mid)); camera.position.copy(W([mid[0]-170,mid[1]-330,mid[2]+260])); orbit.update(); }
  else if(kind==='ui') document.body.classList.remove('shot');
  draw(); return true;
}
window.O3E={show:show,
  state:()=>({mode:mode, position:pose.p.map(v=>Math.round(v*1000)/1000), heading:Math.round(pose.heading*10)/10, ground:feet}),
  simulate:(code,seconds)=>{ keys.add(code); for(let t=0;t<seconds;t+=0.05) move(0.05); keys.delete(code); draw(); return true; }};

applyButtons();
if(S.spots.length) goTo(S.spots[0]); else if(S.cameras.length) goTo(S.cameras[0]); else show('orbit');
for(const k of ['cam','spot','pose']) if(q.has(k)) show(k+':'+q.get(k));
status.textContent='first frame';
await new Promise(r=>requestAnimationFrame(()=>r()));
draw(); renderer.getContext().finish();
status.style.display='none';
window.O3E.stats={load_s:Math.round(performance.now())/1000, script_s:Math.round(performance.now()-t0)/1000,
  triangles:S.triangles, draw_calls:renderer.info.render.calls, textures:textures.length};
document.title='READY';
requestAnimationFrame(loop);
}catch(e){ console.error(e); fail(e); }
})();
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="built level output directory (package/, route.json, cameras.json)")
    ap.add_argument("--release", help="release directory the level was built from (map attribution)")
    ap.add_argument("--attribution", action="append", default=[], help="extra attribution line (repeatable)")
    ap.add_argument("--spot", action="append", default=[], help="name:x,y,z,heading (repeatable)")
    ap.add_argument("--dest", help="output directory (default <data root>/viewer/<level>)")
    ap.add_argument("--three", default=str(DATA / "cache/three-0.147.0"))
    ap.add_argument("--color-px", type=int, default=1024)
    ap.add_argument("--data-px", type=int, default=512, help="edge of normal, roughness and occlusion maps")
    ap.add_argument("--screens", help="also take headless Chromium screenshots into this directory")
    ap.add_argument("--shots", default="orbit", help="with --screens: cam:<n>,spot:<n>,orbit[+walk], ';' separated")
    a = ap.parse_args(argv)
    res = build(Path(a.out), Path(a.dest) if a.dest else None, Path(a.three),
                Path(a.release).resolve() if a.release else None, a.spot, a.attribution, a.color_px, a.data_px)
    if a.screens:
        res["screens"] = screenshots(Path(res["viewer"]), Path(a.screens), [s for s in a.shots.split(";") if s])
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
