"""R2-3a M1. Run the existing CPU simulation with an instrumented fake GL, entirely in memory."""
import json
import os
import re
import sys
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SIM = ROOT / "research/places/r1/tools/sim.cjs"
READER = ROOT / "compiler/web/static/reader.js"
TOOLS = ROOT / "research/places/r2/tools"
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
THREE = Path(os.environ.get("O3E_THREE") or DATA / "instr5/site/vendor/three.min.js")
pytestmark = pytest.mark.skipif(not shutil.which("node") or not THREE.is_file(), reason="needs node and three r147")

# The renderer calls all methods outside units, and calls upload/draw inside warm units.
GL = """
const gl={}, originals={}, seen={}, other={}, assert=require('node:assert/strict'), token={}, thrown={};
const names='bufferData bufferSubData texImage2D texSubImage2D texStorage2D generateMipmap createBuffer deleteBuffer createVertexArray deleteVertexArray vertexAttribPointer drawElements'.split(' ');
for(const name of names) originals[name]=gl[name]=function(...args){
  seen[name]=(seen[name]||0)+1;
  assert.ok(this===(args[0]===thrown?other:gl),'wrong receiver');
  if(args[0]===thrown)throw thrown;
  assert.equal(args[0],token);T+=0.001;return token;
};
let checked=false;
function probe(sc){
  if(!checked){
    checked=true;
    if(!O.enabled){
      for(const name of names)assert.ok(gl[name]===originals[name],'leaked wrapper');
      assert.equal(G.O3E_STATS.prof,undefined);
    }else{
      assert.equal(G.O3E_STATS.r2,G.O3E_STATS.prof);
      assert.throws(()=>gl.createBuffer.call(other,thrown),e=>e===thrown);
    }
  }
  if(!sc){
    gl.bufferData(token,new Float32Array(9),0,2,3);
    gl.bufferSubData(token,0,new Uint16Array(7),3,0);
    gl.bufferSubData(token,0,new DataView(new ArrayBuffer(12)),1,5);
    for(const name of names)assert.ok(gl[name](token,new Uint8Array(3),new Uint16Array(2))===token,'changed result');
  }
}
"""


def simulate(query, reader=None):
    enabled = "prof=1" in query
    src = SIM.read_text().replace("function makeRenderer()", GL + "function makeRenderer()")
    src = src.replace("return {getExtension:function(){return null;}};", "return gl;")
    src = src.replace("const sc=this._sc;", "const sc=this._sc;probe(sc);")
    src = src.replace("g.__up=true;", "g.__up=true;gl.bufferData(token,{byteLength:gbytes(g)});")
    src = src.replace("calls++;const g=", "calls++;if(sc)gl.drawElements(token);const g=")
    src = src.replace("T+=COST.texUpload", "gl.texImage2D(token);gl.generateMipmap(token);T+=COST.texUpload")
    src = src.replace("const src=fs.readFileSync(O.reader||path.join(STATIC,'reader.js'),'utf8');",
                      "const src=" + json.dumps(reader if reader is not None else READER.read_text()) + ";")
    src = src.replace("out={fix:", "out={seen,requests:SIM.requests,coreOn:S.core?.on,fix:")
    src = src.replace("console.log(JSON.stringify(out));process.exit(0);", "console.log(JSON.stringify(out));")
    result = subprocess.run(["node", "-", json.dumps(dict(q=query, enabled=enabled, trace=1))],
                            input="(function(){"+src+"\n})();delete globalThis.module;", cwd=SIM.parent, text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr[-1200:]
    data = json.loads(result.stdout)
    assert not data["errors"] and data["result"]
    return data


Q = "fly=street&speed=30&dur=2&sms=1.5&core=0"


def check(data):
    r = data["result"]
    p = r["prof"]
    assert data["coreOn"] is False and r["core"]["on"] is False
    methods = p["methods"]
    assert data["seen"] == {k: v["calls"] for k, v in methods.items()}, "actual calls"
    assert not p["dropped"]
    assert methods["bufferData"]["bytes"] + methods["bufferSubData"]["bytes"] == sum(
        u[8] for u in p["units"] + p["frames"]), "method bytes"
    assert methods["bufferData"]["bytes"] == r["r0"]["warmBytes"] + 15 * len(p["frames"])
    assert methods["bufferSubData"]["bytes"] == 17 * len(p["frames"])
    assert len(p["units"]) == sum(v["n"] for v in r["r1"]["units"].values())
    warm = [u for u in p["units"] if u[0] == "warm"]
    assert sum(u[7] for u in warm) == r["r0"]["warmMeshes"] > 0, "dropped calls"
    assert sum(u[8] for u in warm) == r["r0"]["warmBytes"]
    assert all(u[2] != "empty" for u in warm), "empty tile"
    assert all(u[5] == u[7] == u[12] and u[9] > 0 and u[13] > 0 for u in warm)
    assert all(len(u) == 18 and u[6] == 0 for u in p["units"])
    assert all(u[2] and u[3] == int(u[2][0]) for u in p["units"] if u[0] != "tex")
    assert sum(u[5] for u in p["units"] if u[0] == "build") == r["r0"]["warmMeshes"]
    tex = [u for u in p["units"] if u[0] == "tex"]
    assert tex and all(u[14] == 1 and u[15] > 0 and u[16] > 0 for u in tex)
    assert len(p["frames"]) == data["inv"]["frames"] > 0
    for f in p["frames"]:
        assert [f[i] for i in (7, 8, 10, 11, 12, 14, 17)] == [5, 32, 1, 1, 1, 3, 2]
    assert p["methods"]["createBuffer"]["calls"] == len(p["frames"]) + 1


def test_profile():
    check(simulate(Q + "&prof=1"))


def test_frame_limit():
    src = READER.read_text().replace("p.frames.length<20000", "p.frames.length<2")
    data = simulate(Q + "&prof=1", src)
    p = data["result"]["prof"]
    assert len(p["frames"]) == 2
    assert p["dropped"] == data["inv"]["frames"] - 2 > 0
    assert p["methods"]["createBuffer"]["calls"] == data["inv"]["frames"] + 1


def test_disabled():
    a = simulate(Q)
    assert "prof" not in a["result"]
    requested = simulate(Q.replace("core=0", "core=1"))
    assert requested["result"].pop("core")["on"] is False
    assert a == simulate(Q + "&prof=0") == requested


@pytest.mark.parametrize("old,new,flag,message", [
    ("return original.apply(this,arguments)", "original.apply(this,arguments)", "1", "changed result"),
    ("if(PROF)installProfile", "if(true)installProfile", "0", "leaked wrapper"),
    ("return original.apply(this,arguments)", "if(row!==outside&&name==='drawElements')return;return original.apply(this,arguments)", "1", "actual calls"),
    ("total.bytes+=bytes", "total.bytes+=2*bytes", "1", "method bytes"),
    ("original.apply(this,arguments)", "original.apply(gl,arguments)", "1", "wrong receiver"),
    ("warmTiles.find(tile=>tile.warmM.includes(warmSel[0]))", "warmTiles[0]", "1", "empty tile"),
    ("row[7]++", "row[7]+=0", "1", "dropped calls"),
])
def test_mutants(old, new, flag, message):
    src = READER.read_text()
    assert src.count(old) == 1
    if message == "empty tile":
        src = src.replace("const d=unit(U.warm,t)", "warmTiles.unshift({id:'empty',lvl:0,warmM:[]});const d=unit(U.warm,t)")
        assert "unshift({id:'empty'" in src
        check(simulate(Q + "&prof=1", src))
    with pytest.raises(AssertionError, match=message):
        check(simulate(Q + "&prof=" + flag, src.replace(old, new)))


@pytest.mark.skipif(not (DATA / "instr5/site/index.html").exists(), reason="needs local INSTR-5 site")
def test_early_window(tmp_path):
    """Exercise the suite.html file contract without starting the server or a browser."""
    plans = tmp_path / "r0/plans"
    site = tmp_path / "r2/site"
    (tmp_path / "instr5").symlink_to(DATA / "instr5", target_is_directory=True)
    setup = ["sh", str(TOOLS / "make_site_r2.sh"), str(site)]
    env = dict(os.environ, O3E_DATA_ROOT=str(tmp_path))
    for bad in (tmp_path / "outside", tmp_path / "r2/../escape"):
        assert subprocess.run([*setup[:-1], bad], env=env).returncode != 0
    assert not (tmp_path / "escape").exists()
    subprocess.run(setup, env=env, check=True)
    log = (tmp_path / "r2/run.log").read_text()
    for f in (READER, READER.with_name("fly.js"), ROOT / "compiler/instr/js/tile_worker.mjs"):
        assert subprocess.check_output(["sha256sum", f], text=True).split()[0] in log
    assert subprocess.run(setup, env=env).returncode != 0
    assert (site / "reader.js").resolve() == READER
    assert all(f.exists() for f in site.rglob("*"))
    subprocess.run([sys.executable, "-I", "-B", TOOLS / "gen_plans_r2.py", plans], check=True)
    for plan, args in [("r2_smoke", ["r2smoke"]), ("r2_failfirst", ["r2ff"]), ("r2_m1_js", ["r2m1", "js"])]:
        runs = json.loads((site / "plans" / (plan + ".json")).read_text())
        for entry in runs:
            result = simulate(entry["q"])["result"]
            result.update(id=entry["id"], entry=entry)
            (tmp_path / (entry["id"] + ".json")).write_text(json.dumps(result))
        marker = tmp_path / (plan + "__done.json")
        marker.write_text(json.dumps(dict(plan=plan, finished=True, done=len(runs), total=len(runs), errors=[])))
        command = ["node", TOOLS / "analyse_r2.mjs", tmp_path, *args]
        out = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout
        if plan == "r2_m1_js":
            assert out.count("residualP95") == 4 and "pooled" in out and "NaN" not in out
            # Inject a known linear model and independently varying buffer/VAO counts.
            for entry in runs:
                file = tmp_path / (entry["id"] + ".json")
                r = json.loads(file.read_text())
                assert r["prof"]["multi"]
                for i, u in enumerate(r["prof"]["units"]):
                    if u[0] == "warm":
                        u[7], u[10] = 1 + i % 7, 1 + i % 11
                        u[4] = 2 * u[8] / 1e6 + .03 * u[5] + .5
                file.write_text(json.dumps(r))
            out = subprocess.run(command, check=True, text=True, stdout=subprocess.PIPE).stdout
            out = re.sub(r"separate GL costs \{[^}]*\}", "", out)
            for key, expected in [("msPerMB", 2), ("msPerMesh", .03), ("msPerUnit", .5)]:
                values = re.findall(key + r": ([0-9.e+-]+)", out)
                assert len(values) == 8 and all(float(v) == pytest.approx(expected) for v in values)
            marker.unlink()
            assert subprocess.run(command, capture_output=True).returncode != 0


def test_site_failure(tmp_path):
    env = dict(os.environ, O3E_DATA_ROOT=str(tmp_path))
    site = tmp_path / "r2/site"
    setup = ["sh", str(TOOLS / "make_site_r2.sh"), str(site)]
    (tmp_path / "instr5/site/tiles").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    site.parent.symlink_to(outside)
    assert subprocess.run(setup, env=env).returncode != 0
    assert not list(outside.iterdir())
    site.parent.unlink()
    failure = subprocess.run(setup, env=env, capture_output=True)
    assert failure.returncode and b"missing " in failure.stderr and not site.exists()
