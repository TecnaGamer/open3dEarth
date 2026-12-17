"""R0-hitch: the reader's fly harness and the hitch-fix plumbing (research/places/r0/HITCH_NOTES.md).

Node-side (fly.js, pure): the named paths are deterministic and continuous; the street path is the Fells route lane; the
flight path flies at 300 m; percentiles are nearest-rank; the REVIEW 8.4 analysis passes a clean streaming run and
FLAGS (fail-first) an injected 40 ms stall and a forced late tile, and fails a p99 regression. No randomness in the harness.
Tile worker (needs <data>/instr5/site): an L0-only object decodes without requesting the facade decoders (lazy import);
an L2 object with facades still decodes (decoders and tables loaded on first use); a cancelled job never answers a tile.
Reader source: every fix is behind ?fix=, the old eviction and selection code paths stay, the format-2 object block is
read from n.ob (the eviction/reload bug), S.netBytes counts a URL once.
Browser runs (real Chrome) are recorded in research/places/r0/; the optional headless check is
compiler/tests/browser/r0_fly_drive.mjs (O3E_R0_BROWSER=1).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATIC = REPO / "compiler" / "web" / "static"
JS = REPO / "compiler" / "instr" / "js"
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
SITE = DATA / "instr5" / "site"
NODE = shutil.which("node")
HAVE_SITE = (SITE / "tiles" / "fellspoint" / "latest.json").is_file()


def _node_eval(code: str) -> dict:
    """run a CommonJS snippet that prints one JSON line"""
    r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=120, cwd=REPO)
    if r.returncode:
        raise AssertionError(r.stderr[-2000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def _node_mjs(src: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="o3e_t_r0_") as td:
        p = Path(td) / "t.mjs"
        p.write_text(src)
        r = subprocess.run([NODE, str(p)], capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise AssertionError(r.stderr[-2000:])
        return json.loads(r.stdout.strip().splitlines()[-1])


FAKE = r"""
const F=require('./compiler/web/static/fly.js');
function run(n,o){o=o||{};const dt=[],work=[],sw=[],sin=[],late=[];
  for(let i=0;i<n;i++){dt.push(16.7+((i*7)%5)*0.1);work.push(4+((i*3)%4)*0.2);sw.push(0.1);sin.push(0);late.push(0);}
  if(o.stall!=null){dt[o.stall]+=40;work[o.stall]+=40;}
  if(o.late!=null)for(let i=o.late;i<o.late+60;i++)late[i]=1;
  if(o.slow)for(let i=0;i<n;i+=20)dt[i]+=6;
  return {path:'street',speed:o.speed||30,fixes:[],t:{dt,work,sw,sin,late},pop:null};}
const oracle=run(1800),clean=run(1800),stall=run(1800,{stall:900}),late=run(1800,{late:600}),slow=run(1800,{slow:true});
const lateFast=run(1800,{late:600,speed:82});
const out={clean:F.analyse(oracle,clean),stall:F.analyse(oracle,stall),late:F.analyse(oracle,late),slow:F.analyse(oracle,slow),
  lateFast:F.analyse(oracle,lateFast),flagsStall:F.flags(stall),flagsClean:F.flags(clean),
  pct:[F.pct([5,1,4,2,3],0.5),F.pct([1,2,3,4,5,6,7,8,9,10],0.99),F.pct([1,2,3,4,5,6,7,8,9,10],0.9)]};
console.log(JSON.stringify(out));
"""

PATHS = r"""
const F=require('./compiler/web/static/fly.js');const out={};
for(const name of F.names){const P=F.path(name),a=[],b=[];let maxStep=0,prev=null,minZ=1e9,maxZ=-1e9;
  for(let s=0;s<=Math.min(P.length,3000);s+=0.5){const p=F.pose(P,s);a.push(p);b.push(F.pose(P,s));
    if(prev)maxStep=Math.max(maxStep,Math.hypot(p.eye[0]-prev.eye[0],p.eye[1]-prev.eye[1],p.eye[2]-prev.eye[2]));
    minZ=Math.min(minZ,p.eye[2]);maxZ=Math.max(maxZ,p.eye[2]);prev=p;}
  out[name]={length:P.length,closed:P.closed,same:JSON.stringify(a)===JSON.stringify(b),maxStep,minZ,maxZ,
    start:F.pose(P,0),dur30:F.duration(P,30,0),dur250:F.duration(P,250,0)};}
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, "node not found")
class FlyHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fake = _node_eval(FAKE)
        cls.paths = _node_eval(PATHS)

    def test_paths_deterministic_and_continuous(self):
        st, fl = self.paths["street"], self.paths["flight"]
        for p in (st, fl):
            self.assertTrue(p["same"])
            self.assertLessEqual(p["maxStep"], 0.5 + 1e-6)          # eye moves no more than the arc-length step
        self.assertAlmostEqual(st["length"], 942.0, delta=10)         # the route lane (route.json length_m 942.06)
        self.assertFalse(st["closed"])
        self.assertLess(st["maxZ"], 12)                               # street level (lane z 1.4..6.3 m + 1.7 m)
        self.assertTrue(fl["closed"])
        self.assertEqual((fl["minZ"], fl["maxZ"]), (300, 300))
        self.assertAlmostEqual(st["dur30"], st["length"] / 30, places=6)
        self.assertEqual(fl["dur250"], 40)

    def test_no_randomness_in_harness(self):
        for f in (STATIC / "fly.js", STATIC / "reader.js"):
            self.assertNotIn("Math.random", f.read_text())

    def test_percentile_nearest_rank(self):
        self.assertEqual(self.fake["pct"], [3, 10, 9])

    def test_clean_run_passes(self):
        a = self.fake["clean"]
        self.assertTrue(a["pass"], a)
        self.assertEqual(a["flags"], {"stall": False, "late": False})
        self.assertFalse(self.fake["flagsClean"]["stall"])

    def test_fail_first_injected_40ms_stall_is_flagged(self):
        a = self.fake["stall"]
        self.assertTrue(a["flags"]["stall"])
        self.assertFalse(a["worst"]["pass"])
        self.assertEqual(a["worst"]["framesOver"], 1)
        self.assertFalse(a["pass"])
        self.assertEqual(self.fake["flagsStall"]["stallFrames"], [900])

    def test_fail_first_forced_late_tile_is_flagged(self):
        a = self.fake["late"]
        self.assertTrue(a["flags"]["late"])
        self.assertEqual(a["late"]["frames"], 60)
        self.assertFalse(a["late"]["pass"])                         # 30 m/s: zero late frames allowed
        b = self.fake["lateFast"]                                   # 82 m/s: 60 / 1,800 = 3.3 % > 0.5 %
        self.assertFalse(b["late"]["pass"])

    def test_p99_regression_fails(self):
        a = self.fake["slow"]
        self.assertFalse(a["p99"]["pass"])
        self.assertTrue(a["worst"]["pass"])


class ReaderSource(unittest.TestCase):
    """the fixes are flagged and the default code paths are still there (behaviour unchanged by default)"""
    @classmethod
    def setUpClass(cls):
        cls.src = (STATIC / "reader.js").read_text()

    def test_every_fix_behind_a_flag(self):
        for k in range(1, 10):
            self.assertRegex(self.src, rf"FX\[{k}\]")
        self.assertIn("f==='all'?FIXES", self.src)
        self.assertRegex(self.src, r"const FIXES=\[1,2,3,4,5,6,7,8,9\],FX=\{\}")

    def test_default_paths_kept(self):
        self.assertIn("sort(function(a,b){return a.used-b.used;})", self.src)        # old eviction order
        self.assertIn("if(FX[5])select5();else select();", self.src)
        self.assertIn("new THREE.TextureLoader().load(url", self.src)

    def test_object_block_not_shadowed_by_loaded_object(self):
        # fail-first for the eviction/reload bug: the loader must read the index object block from n.ob
        self.assertIn("n.ob=n.obj||null;n.obj=null;", self.src)
        self.assertIn("const op=n.ob?loadObject(n)", self.src)
        self.assertNotRegex(self.src, r"base\+n\.obj\.file")

    def test_netbytes_counts_each_url_once(self):
        self.assertIn("const dup=seen.has(e.name)", self.src)

    def test_fly_js_shipped_with_the_site(self):
        from compiler.web import build
        self.assertIn("fly.js", build.STATIC)


@unittest.skipUnless(NODE and HAVE_SITE, "needs node and <data>/instr5/site")
class TileWorkerLazy(unittest.TestCase):
    def _objects(self):
        latest = json.loads((SITE / "tiles/fellspoint/latest.json").read_text())["build"]
        base = SITE / "tiles/fellspoint" / latest
        ix = json.loads((base / "index.json").read_text())
        l0 = next(n for n in ix["nodes"] if n["lvl"] == 0 and "fac" not in n)
        l2 = next(n for n in ix["nodes"] if n["lvl"] == 2 and "fac" in n)
        return base, ix, l0, l2

    def test_oracle_geometry_only_object_needs_no_facade_decoders_and_l2_still_decodes(self):
        base, ix, l0, l2 = self._objects()
        tables = SITE / ix["objects"]["tables"]
        wasm = Path(os.environ.get("O3E_READER_WASM", JS / "o3e_reader.wasm"))
        src = f"""
import {{ readFileSync }} from "node:fs"; import zlib from "node:zlib";
let last,requests=[];
globalThis.self={{postMessage:m=>last=m}};
globalThis.fetch=async url=>{{
  requests.push(url==="tables"?"tables":"wasm");
  return new Response(readFileSync(url==="tables"?{json.dumps(str(tables))}:{json.dumps(str(wasm))}));
}};
await import("{JS.as_posix()}/legacy_tile_worker.mjs");
const send=async data=>{{await self.onmessage({{data}});return last;}};
const init=tablesUrl=>send({{type:"init",lazy:true,tablesUrl,tablesSha256:{json.dumps(ix["objects"]["tables_sha256"])}}});
const job=(path,root,facOrigin)=>send({{type:"tile",id:1,buf:Uint8Array.from(zlib.brotliDecompressSync(readFileSync(path))).buffer,
  root,facOrigin,quant:true,half:true}});
const l2=()=>job({json.dumps(str(base / l2["obj"]["file"]))},{json.dumps(l2["obj"]["root"])},{json.dumps(l2["fac"]["origin"])});
await init(null);
const a=await job({json.dumps(str(base / l0["obj"]["file"]))},{json.dumps(l0["obj"]["root"])},null);
const out={{l0:{{geo:!!a.geo,fac:!!a.fac,facRequested:!!requests.length}},noTables:(await l2()).error}};
await init("tables");
if(requests.length)throw Error("eager request");
const b=await l2();
out.l2={{geo:!!b.geo,fac:!!b.fac,meshes:b.fac.meshes.length,facRequested:requests.sort().join()==="tables,wasm"}};
console.log(JSON.stringify(out));
"""
        r = _node_mjs(src)
        self.assertEqual(r["l0"], {"geo": True, "fac": False, "facRequested": False})
        self.assertIn("missing tables", r["noTables"])                  # fail closed without tables
        self.assertTrue(r["l2"]["fac"] and r["l2"]["geo"] and r["l2"]["facRequested"])
        self.assertGreater(r["l2"]["meshes"], 0)

    def test_no_static_facade_import_in_worker(self):
        s = (JS / "tile_worker.mjs").read_text()
        self.assertNotRegex(s, r'^import .*reader_hook', )
        self.assertNotRegex(s, re.compile(r'^import .*(reader_hook|facade_quant)', re.M))
        self.assertNotRegex(s, r"reader_hook|facade_quant|facade_expand|oracle_tile|o3i_facade")


@unittest.skipUnless(NODE and HAVE_SITE and shutil.which("chromium") and os.environ.get("O3E_R0_BROWSER") == "1",
                     "headless browser check: set O3E_R0_BROWSER=1 (needs chromium, node, <data>/instr5/site)")
class HeadlessFly(unittest.TestCase):
    """real reader in headless Chromium (software GL, tiny window): the injected stall and the forced late tile must be
    flagged by the harness itself, and the clean oracle run must have no late frame"""
    def test_fail_first_in_browser(self):
        r = subprocess.run([NODE, str(REPO / "compiler/tests/browser/r0_fly_drive.mjs"), str(SITE)],
                           capture_output=True, text=True, timeout=900)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        log = json.loads(r.stdout.strip().splitlines()[-1])
        # software GL runs at about 1 fps, so slow frames are flagged in every run: the check is that the injected
        # frame is among them, with its 40 ms of work, and that only the forced late tile makes late frames
        self.assertEqual(log["clean"]["lateFrames"], 0, log)
        self.assertTrue(log["stall"]["injStallFlagged"], log)
        self.assertGreaterEqual(log["stall"]["injWork"], 40, log)
        self.assertTrue(log["late"]["late"], log)
        self.assertEqual(log["stall"]["lateFrames"], 0, log)
        self.assertEqual(log["errors"], [], log)


if __name__ == "__main__":
    unittest.main()
