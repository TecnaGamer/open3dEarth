"""Static viewer for a compiled region release (no source data, no network, works from file://).

Layout: <viewer_dir>/index.html + scene_data.js (base64 of the release's visual.glb + metadata + attribution).
three.js r147 (MIT; UMD build, the last release with non-module examples/js) is referenced by RELATIVE path from the
vendored copy under the data cache, so nothing is fetched at view time. Optional headless-Chromium screenshots
(SwiftShader software WebGL) are written to <screens>/.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
from pathlib import Path

from ..build import current_release, verify_release

VIEWS = {"top": "view=top", "oblique": "view=oblique", "bridge": "view=bridge", "inferred": "view=oblique&inferred=1"}

HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>open3dearth M1 viewer</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
html,body{margin:0;height:100%;overflow:hidden;background:#cfd8de;font:13px/1.35 system-ui,sans-serif}
#ui{position:absolute;top:8px;left:8px;background:rgba(255,255,255,.88);padding:8px 10px;border-radius:6px;max-height:92vh;overflow:auto;min-width:210px}
#ui h1{font-size:14px;margin:0 0 4px} #ui .sw{display:inline-block;width:12px;height:12px;margin-right:5px;vertical-align:-2px;border:1px solid #0003}
#info{position:absolute;bottom:8px;left:8px;right:8px;background:rgba(255,255,255,.9);padding:6px 10px;border-radius:6px;white-space:pre-wrap;font:12px monospace;max-height:30vh;overflow:auto}
#attr{position:absolute;bottom:8px;right:8px;max-width:45%;font-size:10px;color:#333;text-align:right}
body.shot #ui,body.shot #info{display:none}
</style></head><body>
<div id="ui"><h1>open3dearth M1</h1><div id="meta"></div>
<label><input type="checkbox" id="inf"> tint INFERRED features</label><label id="mklab" style="display:none"><input type="checkbox" id="mk" checked> road markings (INFERRED, visual-only)</label><div id="legend"></div>
<div style="margin-top:6px;color:#555">drag: orbit, right-drag: pan, wheel: zoom, click: inspect</div></div>
<div id="info">loading...</div><div id="attr"></div>
<script src="__THREE__/build/three.min.js"></script>
<script src="__THREE__/examples/js/loaders/GLTFLoader.js"></script>
<script src="__THREE__/examples/js/controls/OrbitControls.js"></script>
<script src="scene_data.js"></script>
<script src="scene_mark.js"></script>
<script>
(function(){
const q=new URLSearchParams(location.search), shot=q.has('shot'); if(shot) document.body.classList.add('shot');
const info=document.getElementById('info'), M=window.O3E_META;
document.getElementById('meta').textContent=M.region+' | release '+M.release.slice(0,12)+' | '+M.features+' features';
document.getElementById('attr').textContent=M.attribution;
const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
renderer.setPixelRatio(shot?1:window.devicePixelRatio); renderer.setSize(innerWidth,innerHeight);
renderer.outputEncoding=THREE.LinearEncoding; document.body.appendChild(renderer.domElement);
const scene=new THREE.Scene(); scene.background=new THREE.Color(0xcfd8de);
scene.add(new THREE.HemisphereLight(0xffffff,0x6b6355,0.75));
const sun=new THREE.DirectionalLight(0xffffff,0.55); sun.position.set(-300,700,400); scene.add(sun);
const camera=new THREE.PerspectiveCamera(45,innerWidth/innerHeight,1,20000);
const controls=new THREE.OrbitControls(camera,renderer.domElement);
const views={top:[[0,1500,1],[0,0,0]],oblique:[[-650,520,780],[0,0,0]],bridge:[[-90,120,140],[210,8,-170]]};
if(M.views) Object.keys(M.views).forEach(function(k){ views[k]=[M.views[k].cam,M.views[k].target]; });
const vname=q.get('view')||'oblique', v=views[vname]||views.oblique; camera.position.set(...v[0]); controls.target.set(...v[1]); controls.update();
camera.near=Math.max(0.2,camera.position.distanceTo(controls.target)/2000); camera.updateProjectionMatrix();
const xray=q.has('xray')||!!(M.views&&M.views[vname]&&M.views[vname].xray);
const XRAY_CLASSES={terrain:1,road:1,water:1,bank_wall:1,building:1,road_verge:1,ground_unclassified:1,footway:1,kerb:1};
const bin=atob(window.O3E_GLB_B64), buf=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++) buf[i]=bin.charCodeAt(i);
const byMat={}, nodes=[]; const tint=new THREE.MeshBasicMaterial({color:0xff7a1a,side:THREE.DoubleSide});
new THREE.GLTFLoader().parse(buf.buffer,'',function(g){
  g.scene.traverse(function(o){ if(!o.userData||!o.userData.feature_id) return; nodes.push(o);
    const m=o.userData.material; (byMat[m]=byMat[m]||[]).push(o);
    o.traverse(function(c){ if(c.isMesh){ c.userData.base=c.material; } }); });
  scene.add(g.scene);
  if(xray){ nodes.forEach(function(n){ if(!XRAY_CLASSES[n.userData.class]) return;
    n.traverse(function(c){ if(c.isMesh){ c.material=c.material.clone(); c.material.transparent=true; c.material.opacity=0.28;
      c.material.depthWrite=false; c.userData.base=c.material; c.renderOrder=2; } }); }); }
  const lg=document.getElementById('legend');
  Object.keys(byMat).sort().forEach(function(m){ const o=byMat[m][0]; let col='#888';
    o.traverse(function(c){ if(c.material&&c.material.color) col='#'+c.material.color.getHexString(); });
    const l=document.createElement('label'); l.style.display='block';
    l.innerHTML='<input type="checkbox" checked> <span class="sw" style="background:'+col+'"></span>'+m+' ('+byMat[m].length+')';
    l.firstChild.onchange=function(e){ byMat[m].forEach(function(n){ n.visible=e.target.checked; }); };
    lg.appendChild(l); });
  const setTint=function(on){ nodes.forEach(function(n){ if(n.userData.kind!=='INFERRED') return;
    n.traverse(function(c){ if(c.isMesh) c.material=on?tint:c.userData.base; }); }); };
  const cb=document.getElementById('inf'); cb.onchange=function(){ setTint(cb.checked); };
  if(q.get('inferred')){ cb.checked=true; setTint(true); }
  info.textContent='click a surface to inspect its feature record (visual product extras)';
  if(window.O3E_MARK&&window.O3E_MARK.parts&&window.O3E_MARK.parts.length){ const mg=new THREE.Group();
    window.O3E_MARK.parts.forEach(function(p){ const b1=atob(p.pos), a1=new Uint8Array(b1.length); for(let i=0;i<b1.length;i++) a1[i]=b1.charCodeAt(i);
      const b2=atob(p.idx), a2=new Uint8Array(b2.length); for(let i=0;i<b2.length;i++) a2[i]=b2.charCodeAt(i);
      const geo=new THREE.BufferGeometry(); geo.setAttribute('position',new THREE.BufferAttribute(new Float32Array(a1.buffer),3));
      geo.setIndex(new THREE.BufferAttribute(new Uint32Array(a2.buffer),1));
      mg.add(new THREE.Mesh(geo,new THREE.MeshBasicMaterial({color:p.color,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:-4,polygonOffsetUnits:-4}))); });
    scene.add(mg); const mk=document.getElementById('mk'); document.getElementById('mklab').style.display='block';
    mk.onchange=function(){ mg.visible=mk.checked; }; if(q.has('nomark')){ mk.checked=false; mg.visible=false; } }
  window.O3E_READY=true; document.title='READY';
}, function(e){ info.textContent='load error: '+e; document.title='ERROR'; });
const ray=new THREE.Raycaster(); ray.params.Line.threshold=1.5;
renderer.domElement.addEventListener('click',function(ev){
  const p=new THREE.Vector2(ev.clientX/innerWidth*2-1,-(ev.clientY/innerHeight)*2+1); ray.setFromCamera(p,camera);
  const hit=ray.intersectObjects(scene.children,true).find(function(h){ return h.object.visible; });
  if(!hit){ info.textContent='(nothing)'; return; } let o=hit.object; while(o&&!(o.userData&&o.userData.feature_id)) o=o.parent;
  if(o) info.textContent=JSON.stringify(o.userData,null,1)+'\nhit ENU (m): e='+hit.point.x.toFixed(2)+' n='+(-hit.point.z).toFixed(2)+' u='+hit.point.y.toFixed(2);
});
addEventListener('resize',function(){ camera.aspect=innerWidth/innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth,innerHeight); });
(function loop(){ requestAnimationFrame(loop); renderer.render(scene,camera); })();
})();
</script></body></html>
"""


def build_viewer(out: Path, viewer_dir: Path, three_dir: Path, screens: Path | None = None, views: dict | None = None) -> dict:
    """views (optional): {name: {"cam": [x, y, z], "target": [x, y, z], "xray": bool}} in glTF viewer coordinates
    (x = east, y = up, z = -north, metres from the frame origin); they replace the default screenshot set."""
    rel = current_release(out)
    if rel is None or verify_release(rel)["status"] != "OK":
        return {"status": "ERROR", "detail": "no valid CURRENT release"}
    for f in ("build/three.min.js", "examples/js/loaders/GLTFLoader.js", "examples/js/controls/OrbitControls.js"):
        if not (three_dir / f).exists():
            return {"status": "ERROR", "detail": f"vendored three.js missing: {three_dir / f}"}
    manifest = json.loads((rel / "manifest.json").read_bytes())
    prov = json.loads((rel / "provenance.json").read_bytes())
    glb = (rel / "visual.glb").read_bytes()
    attribution = "Sources: " + "; ".join(sorted({t.strip() for a in prov["attribution"]
                                                  for t in a["attribution"].split(" | ")})) + \
        ". Viewer: three.js (MIT). Approximate scene: see provenance kind/z_rule."
    meta = {"region": manifest["region"], "release": rel.name, "features": len(prov["features"]),
            "attribution": attribution}
    if views:
        meta["views"] = views
    viewer_dir.mkdir(parents=True, exist_ok=True)
    rel_three = os.path.relpath(three_dir, viewer_dir)
    (viewer_dir / "index.html").write_text(HTML.replace("__THREE__", rel_three))
    (viewer_dir / "scene_data.js").write_text("window.O3E_META=" + json.dumps(meta, sort_keys=True) + ";\nwindow.O3E_GLB_B64=\"" +
                                              base64.b64encode(glb).decode("ascii") + "\";\n")
    from .markings.mesh import marking_mesh
    marks = marking_mesh(rel)
    if marks:
        parts = [{"color": c[0] << 16 | c[1] << 8 | c[2], "pos": base64.b64encode(vv.tobytes()).decode(),
                  "idx": base64.b64encode(ii.tobytes()).decode()} for c, (vv, ii) in sorted(marks.items())]
        (viewer_dir / "scene_mark.js").write_text("window.O3E_MARK=" + json.dumps({"parts": parts}) + ";\n")
    else:
        (viewer_dir / "scene_mark.js").write_text("window.O3E_MARK=null;\n")
    (viewer_dir / "ATTRIBUTION.txt").write_text(attribution + "\n")
    result = {"status": "OK", "viewer": str(viewer_dir / "index.html"), "release": rel.name,
              "scene_data_bytes": (viewer_dir / "scene_data.js").stat().st_size}
    if screens is not None:
        result["screens"] = screenshots(viewer_dir / "index.html", screens,
                                        {k: f"view={k}" for k in sorted(views)} if views else None)
    return result


def screenshots(index: Path, screens: Path, views: dict | None = None, size=(1600, 1000)) -> dict:
    exe = shutil.which("chromium") or shutil.which("google-chrome")
    if not exe:
        return {"error": "no chromium found"}
    screens.mkdir(parents=True, exist_ok=True)
    out = {}
    for name, qs in (views or VIEWS).items():
        png = screens / f"{name}.png"
        url = index.resolve().as_uri() + "?shot=1&" + qs
        cmd = [exe, "--headless=new", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
               "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
               f"--window-size={size[0]},{size[1]}", "--virtual-time-budget=60000",
               f"--user-data-dir={screens / '.chromium-profile'}", f"--screenshot={png}", url]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        out[name] = {"png": str(png), "ok": png.exists() and p.returncode == 0,
                     "bytes": png.stat().st_size if png.exists() else 0}
    shutil.rmtree(screens / ".chromium-profile", ignore_errors=True)
    return out
