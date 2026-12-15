"""EDIT-32: the Sculpt ground tool of the editor (research/places/edit32/DESIGN_NOTES.md).
Run: TMPDIR=/tmp nice -n 19 <venv python> -m pytest -p no:cacheprovider -q compiler/tests/test_edit32.py
  Parity   the JS integer evaluator (static/core/terrain.js) against compiler/ops/sculpt.py, node by node, on fixed vectors (no server)
  Core     stroke ids, path simplification, brush -> op, save planner, timeline, availability, pre-flight (node only)
  Cards    every code the server or the compile can emit on the sculpt path has a plain-words card (text scan + node)
  Served   the server: closed-world request, region opt-in, /api/terrain, the sealed window, a verified compile and a refused one (toy region)"""
import copy
import inspect
import json
import random
import re
import shutil
import subprocess
import time
import unittest
from pathlib import Path

import numpy as np

from compiler.ops import api, merge, sculpt as SC, toy
from compiler.ops import schema as S
from compiler.ops.ui import privacy, server
from compiler.real import pipeline_real as PR
from compiler.tests import test_ui1 as U
from compiler.tests.test_ui_contract import CORE_FORBIDDEN

STATIC = Path(server.__file__).resolve().parent / "static"
NODE = shutil.which("node")
CORE = ["core/derive.js", "core/ops.js", "core/frame.js", "core/session.js", "core/refusals.js", "core/terrain.js"]
X0, Y0 = toy.X0 * 1000, toy.Y0 * 1000
A = {"author": "tester", "author_class": "owner"}


def core(body, data=None):
    """the core ALONE under node (no page object, no 3D library); `data` is available as D"""
    src = "\n;".join((STATIC / n).read_text() for n in CORE)
    prog = src + ";const C=globalThis.O3E_CORE,T=C.terrain;const D=JSON.parse(require('fs').readFileSync(0,'utf8'));const out={};" + body + ";console.log(JSON.stringify(out))"
    return json.loads(run_node(prog, json.dumps(data if data is not None else {})))


def run_node(prog, stdin=""):
    """node on a program FILE (one argument may not hold a whole script: the kernel limits a single argument to 128 KiB)"""
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", dir="/tmp", delete=True) as f:
        f.write(prog)
        f.flush()
        r = subprocess.run([NODE, f.name], input=stdin, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stderr[-2000:])
    return r.stdout


def op(i, mode="offset", **kw):
    d = {"id": i, "op": "terrain.sculpt", "mode": mode, "path": [[X0 + 80000, Y0 + 80000]], "radius_mm": 12000}
    d.update(kw)
    return d


# ---- fixed vectors: a 2 m grid at UTM-sized coordinates, integer base heights with relief, strokes of every mode ------------------------
NX = NY = 90
CELL = 2000


def base_mm():
    rng = random.Random(32)
    return [[10000 + 3 * i + 2 * j + rng.randrange(-400, 401) for i in range(NX)] for j in range(NY)]


def vectors():
    P = lambda x, y: [X0 + x, Y0 + y]
    v = [
        ("dab", [op("a1", dz_mm=1000)]),
        ("dab-neg-hard0", [op("a1", dz_mm=-1777, hardness_permille=0, radius_mm=9999)]),
        ("dab-hard1000", [op("a1", dz_mm=333, hardness_permille=1000)]),
        ("pythagoras", [op("a1", dz_mm=977, path=[P(60000, 60000)], radius_mm=10000, hardness_permille=0),         # node (+6 m, +8 m) is at exactly 10000 mm: the radius
                        op("a2", dz_mm=977, path=[P(60000, 120000)], radius_mm=20000, hardness_permille=500)]),   # the same node offset is at exactly the core edge
        ("path", [op("a1", dz_mm=1500, path=[P(40000, 40000), P(70000, 52000), P(90000, 51000), P(120000, 90000)], radius_mm=8000)]),
        ("path-axis", [op("a1", dz_mm=-640, path=[P(40000, 40000), P(120000, 40000), P(120000, 100000)], radius_mm=7000, hardness_permille=120)]),
        ("path-offgrid", [op("a1", dz_mm=50000, path=[P(40001, 40777), P(70123, 52999), P(41000, 90050)], radius_mm=13337, hardness_permille=999)]),
        ("level", [op("a1", "level", z_mm=10250, radius_mm=20000, path=[P(80000, 80000), P(100000, 95000)])]),
        ("level-low", [op("a1", "level", z_mm=-500000, radius_mm=6000, hardness_permille=0)]),
        ("smooth1", [op("a1", "smooth", radius_mm=15000)]),
        ("smooth8", [op("a1", "smooth", passes=8, radius_mm=15000, path=[P(60000, 60000), P(110000, 100000)], hardness_permille=700)]),
        ("ramp-up", [op("a1", "ramp", z0_mm=9000, z1_mm=13001, path=[P(50000, 50000), P(120000, 111000)], radius_mm=9000)]),
        ("ramp-down", [op("a1", "ramp", z0_mm=13001, z1_mm=9000, path=[P(120000, 60000), P(50000, 61000)], radius_mm=9000, hardness_permille=0)]),
        ("order", [op("b2", "level", z_mm=11000, radius_mm=15000), op("a1", dz_mm=2000, radius_mm=15000), op("c3", "smooth", passes=3, radius_mm=18000)]),
        ("overlap", [op("s%02d" % k, ["offset", "level", "smooth"][k % 3], radius_mm=6000 + 700 * k, path=[P(40000 + 5000 * k, 50000 + 3000 * k), P(60000 + 4000 * k, 45000 + 6000 * k)],
                        **({"dz_mm": (-1) ** k * 300 * (k + 1)} if k % 3 == 0 else {"z_mm": 10000 + 100 * k} if k % 3 == 1 else {"passes": 1 + k % 8})) for k in range(12)]),
        ("edge", [op("a1", dz_mm=500, path=[P(2000 + 10000, 2000 + 10000)], radius_mm=10000)]),                       # the window touches node 1: the last accepted position
    ]
    rng = random.Random(3214)
    ops = []
    for k in range(30):
        mode = rng.choice(["offset", "offset", "level", "smooth", "ramp"])
        n = 2 if mode == "ramp" else rng.randrange(1, 6)
        path = [P(rng.randrange(45000, 130000), rng.randrange(45000, 130000)) for _ in range(n)]
        extra = {"offset": {"dz_mm": rng.randrange(-5000, 5001)}, "level": {"z_mm": rng.randrange(9000, 12000)}, "smooth": {"passes": rng.randrange(1, 9)},
                 "ramp": {"z0_mm": rng.randrange(9000, 12000), "z1_mm": rng.randrange(9000, 12000)}}[mode]
        ops.append(op("r%03d" % k, mode, path=path, radius_mm=rng.randrange(1000, 20001), hardness_permille=rng.randrange(0, 1001), **extra))
    v.append(("random30", ops))
    return v


JS_EVAL = ("out.r=D.vec.map(function(v){try{const r=T.evaluate(v[1],Int32Array.from(D.z),D.x0,D.y0,D.cell,D.nx,D.ny);"
           "Object.keys(r.stats.per_op).forEach(function(k){delete r.stats.per_op[k].window;});return {delta:Array.from(r.delta),stats:r.stats};}catch(e){return {error:e.message};}});")


@unittest.skipUnless(NODE, "node missing")
class Parity(unittest.TestCase):
    """the preview's arithmetic IS the compile's: every node of every vector, and the statistics, are equal"""

    @classmethod
    def setUpClass(cls):
        cls.z = base_mm()
        cls.vec = vectors()
        cls.js = core(JS_EVAL, {"vec": cls.vec, "z": [v for row in cls.z for v in row], "x0": X0, "y0": Y0, "cell": CELL, "nx": NX, "ny": NY})["r"]

    def py(self, ops):
        return SC.evaluate(copy.deepcopy(ops), np.asarray(self.z, np.float64) / 1000.0, X0, Y0, CELL)

    def test_every_node_of_every_vector_is_equal(self):
        nodes = changed = 0
        for (name, ops), got in zip(self.vec, self.js):
            with self.subTest(name):
                self.assertEqual(SC.check_op(ops[0]), [], name)
                delta, stats = self.py(ops)
                self.assertNotIn("error", got, name)
                self.assertEqual(got["delta"], [int(v) for v in delta.ravel()], name)
                self.assertEqual(got["stats"], json.loads(json.dumps(stats)), name)
                nodes += delta.size
                changed += int(np.count_nonzero(delta))
                self.assertGreater(int(np.count_nonzero(delta)), 0, name)          # a vector that changes nothing would prove nothing
        self.assertEqual(nodes, len(self.vec) * NX * NY)
        self.assertGreater(changed, 5000)

    def test_the_vectors_reach_the_exact_integer_boundaries(self):
        """control on the fixture: 'pythagoras' has a node at EXACTLY the radius (weight 0) and one at exactly the core edge (weight 1)"""
        self.assertEqual(self.vec[3][0], "pythagoras")
        delta, _ = self.py(self.vec[3][1])
        d = SC._distance_um(np.array([[X0 + 66000]]), np.array([[Y0 + 68000]]), [[X0 + 60000, Y0 + 60000]])
        self.assertEqual(int(d[0, 0]), 10000000)
        self.assertEqual([int(delta[30, 30]), int(delta[34, 33]), int(delta[34, 32]) > 0], [977, 0, True])       # centre, exactly on the radius, just inside
        self.assertEqual([int(delta[60, 30]), int(delta[64, 33]), 0 < int(delta[64, 34]) < 977], [977, 977, True])  # centre, exactly on the core edge, just outside it
        got = self.js[3]["delta"]
        self.assertEqual([got[34 * NX + 33], got[64 * NX + 33]], [0, 977])

    def test_limits_and_refused_sets_are_the_same(self):
        out = core("out.c={MODES:T.MODES,FIELDS:T.FIELDS.slice().sort(),DEFAULT_HARDNESS:T.DEFAULT_HARDNESS,MAX_PATH_POINTS:T.MAX_PATH_POINTS,RADIUS_MM:T.RADIUS_MM,MAX_DZ_MM:T.MAX_DZ_MM,"
                   "Z_MM:T.Z_MM,MAX_PASSES:T.MAX_PASSES,MAX_STROKES:T.MAX_STROKES,MAX_TOUCHED_NODES:T.MAX_TOUCHED_NODES,MAX_EVALUATIONS:T.MAX_EVALUATIONS,MAX_GRID_NODES:T.MAX_GRID_NODES,"
                   "MAX_EXTENT_MM:T.MAX_EXTENT_MM,DEFAULT_CELL_MM:T.DEFAULT_CELL_MM,PPM:T.PPM,COORD_LIMIT:T.COORD_LIMIT,QUAD_SEGS:T.QUAD_SEGS,CIRC:T.CIRC,MF:T.MODE_FIELDS,MR:T.MODE_REQUIRED};"
                   "out.chk=D.bad.map(function(o){return T.checkOp(o).map(function(p){return p[0];});});"
                   "out.plan=D.plan.map(function(o){try{T.planWindows([o],D.x0,D.y0,D.cell,D.nx,D.ny);return 'ok';}catch(e){return e.message;}});"
                   "out.m=[T.marginMmUp(2000,0),T.marginMmUp(2000,4500),T.marginMmUp(1500,1)];out.box=D.plan.map(function(o){return T.privateBoxMm(o,D.cell,4500);});"
                   "out.outside=D.plan.map(function(o){return T.outsideRegion(o,D.bbox,D.cell);});",
                   {"bad": self.bad(), "plan": self.plans(), "x0": X0, "y0": Y0, "cell": CELL, "nx": NX, "ny": NY, "bbox": [X0, Y0, X0 + (NX - 1) * CELL, Y0 + (NY - 1) * CELL]})
        c = out["c"]
        for k in ("DEFAULT_HARDNESS", "MAX_PATH_POINTS", "MAX_DZ_MM", "MAX_PASSES", "MAX_STROKES", "MAX_TOUCHED_NODES", "MAX_EVALUATIONS", "MAX_GRID_NODES", "MAX_EXTENT_MM",
                  "DEFAULT_CELL_MM", "PPM", "COORD_LIMIT", "QUAD_SEGS"):
            self.assertEqual(c[k], getattr(SC, k), k)
        self.assertEqual((c["MODES"], c["FIELDS"], c["RADIUS_MM"], c["Z_MM"]), (list(SC.MODES), sorted(SC.FIELDS), list(SC.RADIUS_MM), list(SC.Z_MM)))
        self.assertEqual({k: sorted(v) for k, v in c["MF"].items()}, {k: sorted(v) for k, v in SC.MODE_FIELDS.items()})
        self.assertEqual({k: sorted(v) for k, v in c["MR"].items()}, {k: sorted(v) for k, v in SC.MODE_REQUIRED.items()})
        self.assertEqual(c["CIRC"], SC._CIRC)
        self.assertEqual(out["chk"], [[code for code, _ in SC.check_op(o)] for o in self.bad()])
        self.assertTrue(all(out["chk"][1:]))                                       # every bad op is refused by both (the first is the valid control)
        want = []
        for o in self.plans():
            try:
                SC.plan_windows([o], X0, Y0, CELL, NX, NY)
                want.append("ok")
            except ValueError as e:
                want.append("OUT_OF_REGION" if str(e) == "OUT_OF_REGION" else "BUDGET")
        self.assertEqual(out["plan"], want)
        self.assertEqual(sorted(set(want)), ["OUT_OF_REGION", "ok"])
        self.assertEqual(out["m"], [SC.margin_mm_up(2000, 0), SC.margin_mm_up(2000, 4500), SC.margin_mm_up(1500, 1)])
        self.assertEqual(out["box"], [list(SC.private_box_mm(o, CELL, 4500)) for o in self.plans()])
        bb = [X0, Y0, X0 + (NX - 1) * CELL, Y0 + (NY - 1) * CELL]
        self.assertEqual(out["outside"], [SC.outside_region(o, bb, CELL) for o in self.plans()])

    @staticmethod
    def bad():
        g = op("a")
        return [dict(g, dz_mm=1), dict(g, mode="dig", dz_mm=1), dict(g, mode=["offset"], dz_mm=1), g, dict(g, dz_mm=1, z_mm=3), dict(g, dz_mm=50001), dict(g, dz_mm=1.5),
                dict(g, dz_mm=1, radius_mm=999), dict(g, dz_mm=1, radius_mm=100001), dict(g, dz_mm=1, radius_mm="8000"), dict(g, dz_mm=1, hardness_permille=1001),
                dict(g, dz_mm=1, hardness_permille=-1), dict(g, dz_mm=1, path=[]), dict(g, dz_mm=1, path=[[1, 2]] * 65), dict(g, dz_mm=1, path=[[1.5, 2]]), dict(g, dz_mm=1, path="x"),
                dict(g, dz_mm=1, path=[[0, 0], [1 << 26, 0]]), dict(g, dz_mm=1, path=[[1 << 36, 0]]), dict(g, mode="level"), dict(g, mode="level", z_mm=9000001),
                dict(g, mode="smooth", passes=0), dict(g, mode="smooth", passes=9), dict(g, mode="smooth", dz_mm=3), dict(g, mode="ramp", z0_mm=1, z1_mm=2),
                dict(g, mode="ramp", z0_mm=1, z1_mm=2, path=[[5, 5], [5, 5]]), dict(g, mode="ramp", z0_mm=1, path=[[5, 5], [9, 5]]), dict(g, dz_mm=True)]

    @staticmethod
    def plans():
        P = lambda x, y: [X0 + x, Y0 + y]
        return [op("a", dz_mm=1, path=[P(12000, 12000)], radius_mm=10000), op("a", dz_mm=1, path=[P(11999, 12000)], radius_mm=10000),
                op("a", dz_mm=1, path=[P(166000, 166000)], radius_mm=10000), op("a", dz_mm=1, path=[P(166001, 166000)], radius_mm=10000),
                op("a", "smooth", passes=8, path=[P(90000, 90000)], radius_mm=20000), op("a", dz_mm=1, path=[P(-5000, 90000)], radius_mm=2000)]

    def test_a_stroke_evaluated_on_top_of_the_others_equals_all_at_once(self):
        """the drag preview evaluates only the newest stroke on the cached delta of the older ones; that is the same number as one full run"""
        ops = self.vec[14][1]
        out = core("const z=Int32Array.from(D.z);const all=T.evaluate(D.ops,z,D.x0,D.y0,D.cell,D.nx,D.ny).delta;let d=null;"
                   "D.ops.forEach(function(o){d=T.evaluate([o],z,D.x0,D.y0,D.cell,D.nx,D.ny,d).delta;});out.same=Array.from(all).every(function(v,i){return v===d[i];});out.n=all.filter(function(v){return v!==0;}).length;",
                   {"ops": ops, "z": [v for row in self.z for v in row], "x0": X0, "y0": Y0, "cell": CELL, "nx": NX, "ny": NY})
        self.assertEqual((out["same"], out["n"] > 300), (True, True), out)


@unittest.skipUnless(NODE, "node missing")
class Core(unittest.TestCase):
    def test_terrain_core_is_dom_free_and_listed(self):
        src = (STATIC / "core/terrain.js").read_text()
        self.assertIsNone(CORE_FORBIDDEN.search(src))
        self.assertEqual(server.STATIC_ROUTES["/core/terrain.js"], ("core/terrain.js", "text/javascript; charset=utf-8"))
        self.assertIn('<script src="/core/terrain.js?t=__T__">', (STATIC / "index.html").read_text())

    def test_brush_ops_are_valid_for_the_compiler_and_ids_sort_in_stroke_order(self):
        out = core("const pts=[];for(let k=0;k<900;k++)pts.push([D.x0+50000+k*37.3,D.y0+60000+3000*Math.sin(k/20)+k*11.1]);const path=T.simplifyPath(pts,150);out.n=path.length;"
                   "out.ops=['raise','lower','level','smooth'].map(function(m){return T.strokeOp({mode:m,radius_mm:8040,strength_mm:1234,hardness_permille:333,passes:3,z_mm:10250.4},path,'ui-s0000000000001-000');});"
                   "out.clamp=T.clampBrush({mode:'dig',radius_mm:5,strength_mm:9e9,hardness_permille:-3,passes:99});"
                   "const ids=[];let t=1765730000000;for(let k=0;k<1500;k++){ids.push(T.strokeId(t,ids));if(k%7===0)t+=1;if(k===700)t-=5000;}out.sorted=ids.every(function(v,i){return i===0||ids[i-1]<v;});"
                   "out.uniq=new Set(ids).size;out.re=ids.every(function(i){return /^[a-z0-9][a-z0-9._-]{0,63}$/.test(i);});out.first=ids[0];"
                   "out.dedupe=T.simplifyPath([[1,1],[1,1],[1.2,1.3]],100);out.dev=(function(){let w=0;pts.forEach(function(p){let b=1e18;for(let s=0;s<path.length-1;s++){const a=path[s],c=path[s+1],vx=c[0]-a[0],vy=c[1]-a[1];"
                   "let u=((p[0]-a[0])*vx+(p[1]-a[1])*vy)/(vx*vx+vy*vy);u=Math.max(0,Math.min(1,u));b=Math.min(b,Math.hypot(a[0]+u*vx-p[0],a[1]+u*vy-p[1]));}w=Math.max(w,b);});return w;})();",
                   {"x0": X0, "y0": Y0})
        self.assertLessEqual(out["n"], SC.MAX_PATH_POINTS)
        self.assertGreater(out["n"], 8)
        self.assertLess(out["dev"], 2000)                                           # the saved path stays within 2 m of every pointer sample of a 34 m long wavy drag
        for o in out["ops"]:
            self.assertEqual(SC.check_op(o), [], o)
            self.assertEqual(S.check_static(S.parse(S.canonical_bytes(S.Document({"schema": S.OPS_SCHEMA, "schema_version": 2, "layer": "t", "region": "o3e_toy", "coords": "region_mm",
                             "created": "2026-12-14", "terms": S.TERMS_REF, "authors": ["tester"]}, [dict(o, **A)])))), [])
        self.assertEqual([(o["mode"], o.get("dz_mm"), o.get("z_mm"), o.get("passes")) for o in out["ops"]],
                         [("offset", 1230, None, None), ("offset", -1230, None, None), ("level", None, 10250, None), ("smooth", None, None, 3)])
        self.assertEqual(out["clamp"], {"mode": "raise", "radius_mm": 1000, "hardness_permille": 0, "strength_mm": 50000, "passes": 8, "z_mm": None})
        self.assertEqual((out["sorted"], out["uniq"], out["re"], out["first"], out["dedupe"]), (True, 1500, True, "ui-s1765730000000-000", [[1, 1]]))

    def test_one_stroke_is_one_pending_change_one_chip_and_one_saved_op(self):
        out = core("const s=C.session.create(),K=T.KEY,a=D.a,b=D.b;"
                   "s.beginGesture();s.pending[K]={strokes:[a]};s.endGesture(true);s.beginGesture();s.pending[K].strokes.push(b);s.endGesture(true);"
                   "out.undo=s.undo.length;out.tl=C.session.timeline([],s.undo,s.pending,{}).map(function(c){return [c.state,c.text];});"
                   "out.plan=C.ops.planSave(s.pending,[],'tester',{intent:'correct',confidence:'observed'},{});out.fromPending=C.ops.opsFromPending(s.pending,{},{});"
                   "out.counts=C.derive.counts(s.pending,{},{});s.undoStep();out.after=T.pendingStrokes(s.pending).length;s.undoStep();out.none=T.pendingStrokes(s.pending).length;out.keys=Object.keys(s.pending);"
                   "s.redoStep();s.redoStep();out.redo=T.pendingStrokes(s.pending).map(function(o){return o.id;});"
                   "s.beginGesture();s.pending[K].strokes.push(a);s.cancelGesture();out.cancel=T.pendingStrokes(s.pending).length;"
                   "out.saved=C.session.timeline([Object.assign({author:'tester'},a)],[],{},{sha:'x',compiledSha:'x'}).map(function(c){return [c.state,c.text];});",
                   {"a": op("ui-s0000000000001-000", dz_mm=500), "b": op("ui-s0000000000002-000", "smooth", passes=2)})
        self.assertEqual(out["undo"], 2)
        self.assertEqual(out["tl"], [["pending", "Ground: raise 0.5 m, radius 12 m"], ["pending", "Ground: smooth, 2 passes, radius 12 m"]])
        self.assertEqual([o["id"] for o in out["plan"]["ops"]], ["ui-s0000000000001-000", "ui-s0000000000002-000"])
        self.assertEqual((out["plan"]["remove"], out["fromPending"], out["counts"]["pending"]), ([], [], 1))
        self.assertEqual((out["after"], out["none"], out["keys"], out["redo"], out["cancel"]), (1, 0, [], ["ui-s0000000000001-000", "ui-s0000000000002-000"], 2))
        self.assertEqual(out["saved"], [["compiled", "Ground: raise 0.5 m, radius 12 m"]])

    def test_the_tool_says_why_it_is_off(self):
        out = core("const s=D.s,b={op:'building.set',target:{key:'way/1'},set:{}};out.r=[T.availability({enabled:false,why:'SCULPT_OFF'},[],{}),T.availability({enabled:false,why:'SCULPT_MODE'},[],{}),"
                   "T.availability({enabled:false,why:'SCULPT_NO_SURVEY'},[],{}),T.availability(undefined,[],{}),T.availability({enabled:false,why:'x'},[],{}),T.availability({enabled:true},[b],{}),"
                   "T.availability({enabled:true},[],{'way/1':{height_mm:1}}),T.availability({enabled:true},[s,{op:'note'},{op:'review-mark'}],{'@terrain':{strokes:[s]}},true),"
                   "T.availability({enabled:true},[],{},false)];out.why=Object.keys(T.WHY);out.v=[T.verifiedText({status:'ACCEPT',records:120,changed:4,covered_changed:4}),T.verifiedText(null),T.verifiedText({status:'REJECT'})];",
                   {"s": op("a", dz_mm=1)})
        self.assertEqual([(r["ok"], r["code"]) for r in out["r"]], [(False, "SCULPT_OFF"), (False, "SCULPT_MODE"), (False, "SCULPT_NO_SURVEY"), (False, "SCULPT_OFF"), (False, "SCULPT_OFF"),
                                                                    (False, "SCULPT_MIXED"), (False, "SCULPT_MIXED"), (True, None), (False, "SCULPT_LOADING")])
        for r in out["r"][:-2] + out["r"][-1:]:
            self.assertGreater(len(r["text"]), 20)
            self.assertNotIn("\n", r["text"])
        for c in server.SCULPT_WHY:
            self.assertIn(c, out["why"])
        self.assertEqual(out["v"][1:], ["", ""])
        self.assertEqual(out["v"][0], "Verified: only ground inside the strokes changed. 4 of 120 released records changed, 4 of them inside the stroke area.")

    def test_preflight_is_red_before_the_gesture_and_never_greener_than_the_compile(self):
        """structures as the server sends them (survey buffered by clearance + margin): wherever sculpt.refusals refuses a dab, the pre-flight does too"""
        import shapely
        cell, reach, clear = 2000, 4500, 20000
        bridge = shapely.LineString([(toy.X0 + 60, toy.Y0 + 150), (toy.X0 + 120, toy.Y0 + 170)])
        zone = shapely.simplify(shapely.buffer(bridge, clear / 1000 + SC.locality_margin_m(cell, reach) + 0.2, quad_segs=8), 0.1)
        info = {"x0_mm": X0, "y0_mm": Y0, "cell_mm": cell, "nx": 151, "ny": 151, "reach_mm": reach, "clear_mm": clear, "coverage_mm": [X0 - 30000, Y0 - 30000, X0 + 330000, Y0 + 330000],
                "no_sculpt": [[[[int(round(x * 1000)), int(round(y * 1000))] for x, y in list(zone.exterior.coords)[:-1]]]]}
        rng = random.Random(7)
        dabs = [op("d%03d" % k, rng.choice(["offset", "smooth"]), path=[[X0 + rng.randrange(0, 300000), Y0 + rng.randrange(0, 300000)] for _ in range(rng.choice([1, 1, 2, 3]))],
                   radius_mm=rng.randrange(1000, 30000)) for k in range(400)]
        for d in dabs:
            d.update({"dz_mm": 100} if d["mode"] == "offset" else {"passes": rng.randrange(1, 9)})
        out = core("out.r=D.dabs.map(function(o){return T.preflight(o,D.info,D.bbox);});out.nocov=T.preflight(D.dabs[0],Object.assign({},D.info,{coverage_mm:null,no_sculpt:[]}),[-1e12,-1e12,1e12,1e12]);"
                   "out.bad=T.preflight({mode:'offset',path:[[1,2]],radius_mm:5},D.info,D.bbox);", {"dabs": dabs, "info": info, "bbox": [X0, Y0, X0 + 300000, Y0 + 300000]})
        n = {"refused": 0, "outside": 0, "free": 0, "extra": 0}
        for d, got in zip(dabs, out["r"]):
            try:
                SC.plan_windows([d], X0, Y0, cell, 151, 151)
                outside = SC.outside_region(d, [X0, Y0, X0 + 300000, Y0 + 300000], cell)
            except ValueError:
                outside = True
            if outside:
                self.assertEqual(got, "OPS_OUTSIDE_REGION", d)
                n["outside"] += 1
                continue
            py = SC.refusals([d], [bridge], clear, None, cell, reach, coverage_mm=tuple(info["coverage_mm"]))
            if py:
                self.assertEqual(got, "OPS_TERRAIN_REFUSED", d)
                n["refused"] += 1
            elif got is None:
                n["free"] += 1
            else:
                self.assertEqual(got, "OPS_TERRAIN_REFUSED")
                n["extra"] += 1                                                    # the hint may refuse a little more than the compile, never less
        self.assertGreater(min(n["refused"], n["outside"], n["free"]), 20, n)
        self.assertLess(n["extra"], 12, n)
        self.assertEqual((out["nocov"], out["bad"]), ("OPS_TERRAIN_REFUSED", "OPS_BAD_VALUE"))


def path_codes():
    """every refusal code the write path, the ops check and the compile can raise for a terrain.sculpt layer, read from the code itself"""
    src = (inspect.getsource(SC) + inspect.getsource(merge.Ctx.apply_terrain) + inspect.getsource(PR._sculpt_gate) + inspect.getsource(PR._sculpt_private_gate)
           + inspect.getsource(server.Session.build_op) + inspect.getsource(server.Session.gate))
    codes = set(re.findall(r'"(OPS_[A-Z_]+)"', src)) | {PR.SCULPT_CODE} | {c for f, c, *_ in S.EXPERIMENTAL_FAMILIES if f == "terrain"}
    return codes


@unittest.skipUnless(NODE, "node missing")
class Cards(unittest.TestCase):
    def test_every_code_of_the_sculpt_path_has_a_plain_words_card(self):
        codes = sorted(path_codes())
        for must in ("OPS_BAD_VALUE", "OPS_UNKNOWN_FIELD", "OPS_OUTSIDE_REGION", "OPS_NOT_ENABLED", "OPS_TERRAIN_REFUSED", "OPS_TERRAIN_NEIGHBOUR_CHANGED", "OPS_TERRAIN_NOT_ENABLED",
                     "OPS_FOOTPRINT_DEFERRED"):
            self.assertIn(must, codes)                                             # control: the scan really reads the path
        client = ["SCULPT_MIXED", "SCULPT_STROKES_FIRST", "SCULPT_BUDGET"]
        out = core("out.m=D.codes.map(function(c){return C.refusals.model(c);});out.unknown=C.refusals.model('OPS_NO_SUCH_CODE');out.generic=C.refusals.GENERIC;", {"codes": codes + client})
        self.assertEqual(out["unknown"]["title"], "That change was refused")
        for c, m in zip(codes + client, out["m"]):
            with self.subTest(c):
                self.assertEqual(m["code"], c)
                self.assertNotEqual(m["title"], out["unknown"]["title"], c)
                if c == "OPS_NOT_ENABLED":                                         # the privacy sentence: generic, no reason, no advice
                    self.assertEqual((m["title"], m["body"], m["action"]), (out["generic"], "", None))
                    continue
                self.assertGreater(len(m["body"]), 20, c)
                self.assertNotRegex(m["title"] + m["body"], r"OPS_|VERIFY|\bop\b|layer\b|delta|locality", c)   # plain words: the code is shown small, apart
        # the two codes the ops check and the compile job pass to the page are vetted, with static text
        for c in ("OPS_TERRAIN_REFUSED", "OPS_TERRAIN_NEIGHBOUR_CHANGED"):
            self.assertIn(c, privacy.SAFE_COMPILE_CODES)
            self.assertEqual(privacy.safe_problems([{"code": c, "op": "a", "message": "way/999 secret"}])[0], {"code": c, "op": "a", "message": privacy.SAFE_MSG[c]})

    def test_no_verify_code_is_invented(self):
        """LOCAL-MEASURED fact this suite pins: the compiler has no VERIFY_* refusal code; a verifier refusal is OPS_TERRAIN_NEIGHBOUR_CHANGED"""
        root = Path(PR.__file__).resolve().parents[1]
        hits = [p.name for p in list((root / "real").glob("*.py")) + list((root / "ops").rglob("*.py")) + [root / "cli.py"] if re.search(r"[\"']VERIFY_[A-Z]", p.read_text())]
        self.assertEqual(hits, [])
        self.assertEqual(PR.SCULPT_CODE, "OPS_TERRAIN_NEIGHBOUR_CHANGED")

    def test_the_page_has_the_tool_the_layer_and_the_authored_label(self):
        js, html = (STATIC / "editor3d.js").read_text(), (STATIC / "index.html").read_text()
        self.assertIn('id="sc-pane"', html)
        self.assertNotIn("the sculpt brush is the next step", html)
        for needle in ("id:'sc-opts'", "'Hand sculpting ('", "text:'authored'", "id:'sc-verified'", "id:'sc-off'", "['sculpt','B','Sculpt ground'", "TR.verifiedText(", "TR.preflight(",
                       "aria-disabled", "E.showRefusal(refused)", "SES.cancelGesture()"):
            self.assertIn(needle, js, needle)
        self.assertEqual(len(re.findall(r"\bfetch\(", js)), 1)                      # the brush added no network call of its own (it uses the host's api())
        out = run_node("global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};"
                       + "\n;".join((STATIC / n).read_text() for n in CORE + ["editor3d.js"])
                       + ";const E=window.O3E_EDITOR;console.log(JSON.stringify([E.TOOLS.map(function(t){return t[0];}),typeof E.setBrush,typeof E.groundScreen,E.sculpt.brush.mode]))")
        self.assertEqual(json.loads(out), [["select", "height", "tree", "material", "sculpt"], "function", "function", "raise"])


# ---- the server, on the toy region with a (synthetic) bridge ------------------------------------------------------------------------------------
BRIDGE = ((20, 250), (80, 250))            # metres relative to the toy origin: open ground in the north-west, far from the test strokes


class Served(U.Base):
    @classmethod
    def setUpClass(cls):
        import pyproj
        import tempfile
        U.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=U.SCRATCH, prefix="t_e32_"))
        cls.region_plain = toy.make_toy(cls.root)
        osm = cls.root / "toy" / "o3e_toy" / "overpass.json"
        doc = json.loads(osm.read_text())
        ll = pyproj.Transformer.from_crs(f"EPSG:{toy.EPSG}", "EPSG:4326", always_xy=True)
        geom = [dict(zip(("lon", "lat"), (round(v, 9) for v in ll.transform(toy.X0 + x, toy.Y0 + y)))) for x, y in BRIDGE]
        doc["elements"].append({"type": "way", "id": 950, "tags": {"man_made": "bridge"}, "geometry": geom})
        osm.write_text(json.dumps(doc, sort_keys=True, indent=0))
        side = Path(str(osm) + ".provenance.json")
        sd = json.loads(side.read_text())
        sd["sha256"] = toy.sha(osm.read_bytes())
        side.write_text(json.dumps(sd, sort_keys=True, indent=1))
        cls.out = cls.root / "out_base"
        PR.compile_region(cls.region_plain, cls.out, cls.root)
        reg = json.loads(cls.region_plain.read_text())
        assert "terrain_sculpt" not in reg["params"]
        reg["params"]["terrain_sculpt"] = "ops"
        cls.region_path = cls.root / "toy" / "o3e_toy.sculpt.region.json"
        cls.region_path.write_text(json.dumps(reg, sort_keys=True, indent=1))
        reg["params"]["terrain_sculpt"] = "off"                                    # TERRAIN-ON: sculpting is on by default; only an explicit "off" refuses
        cls.region_off = cls.root / "toy" / "o3e_toy.off.region.json"
        cls.region_off.write_text(json.dumps(reg, sort_keys=True, indent=1))
        U.write_deny(cls.root, discs=[U.FAR_DISC], keys=["way/999"])
        cls.n = 0

    def start_off(self, region=None):
        sess = server.Session(region or self.region_off, self.layer(), self.out, self.root, "tester", "owner", None, U.THREE)
        import threading
        threading.Thread(target=sess.httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (sess.httpd.shutdown(), sess.httpd.server_close()))
        return sess

    def stroke(self, i="s1", **kw):
        d = {"id": i, "op": "terrain.sculpt", "mode": "offset", "path": [[X0 + 250000, Y0 + 130000]], "radius_mm": 15000, "hardness_permille": 300, "dz_mm": 600, "intent": "style"}
        d.update(kw)
        return d

    def test_region_without_the_switch_accepts_the_stroke(self):
        """TERRAIN-ON (fail-first: before it, a region file without params.terrain_sculpt refused with OPS_TERRAIN_NOT_ENABLED / SCULPT_OFF)"""
        self.assertNotIn("terrain_sculpt", json.loads(self.region_plain.read_text())["params"])
        s = self.start_off(self.region_plain)
        self.assertEqual(self.req(s, "GET", "/api/session")[1]["sculpt"], {"enabled": True, "why": None})
        t = self.req(s, "GET", "/api/terrain")[1]
        self.assertEqual((t["enabled"], t["why"]), (True, None))
        for path in ("/api/validate", "/api/append"):
            st, j, *_ = self.req(s, "POST", path, self.stroke())
            self.assertEqual(st, 200, (path, j))
        self.assertIn('"op":"terrain.sculpt"', Path(s.layer).read_text())

    def test_region_that_switched_sculpting_off_refuses_the_stroke_and_says_so(self):
        s = self.start_off()
        raw0 = Path(s.layer).read_bytes()
        j = self.req(s, "GET", "/api/session")[1]
        self.assertEqual(j["sculpt"], {"enabled": False, "why": "SCULPT_OFF"})
        t = self.req(s, "GET", "/api/terrain")[1]
        self.assertEqual((t["enabled"], t["why"], t["no_sculpt"], t["coverage_mm"]), (False, "SCULPT_OFF", [], None))
        for path, body in (("/api/append", self.stroke()), ("/api/batch", {"ops": [self.stroke()]}), ("/api/validate", self.stroke())):
            st, j, *_ = self.req(s, "POST", path, body)
            self.assertEqual((st, j["code"]), (400, "OPS_TERRAIN_NOT_ENABLED"), path)
        self.assertEqual(Path(s.layer).read_bytes(), raw0)

    def test_request_is_closed_world_and_validated_like_the_ops_validator(self):
        s = self.start()
        raw0 = Path(s.layer).read_bytes()
        self.assertEqual(self.req(s, "GET", "/api/session")[1]["sculpt"], {"enabled": True, "why": None})
        self.assertEqual(server.REQ_KEYS & set(SC.FIELDS), set(SC.FIELDS))
        bad = [(dict(self.stroke(), target={"key": "way/101"}), "OPS_UNKNOWN_FIELD"), (dict(self.stroke(), set={"height_mm": 9000}), "OPS_UNKNOWN_FIELD"),
               (dict(self.stroke(), at=[X0 + 1, Y0 + 1]), "OPS_UNKNOWN_FIELD"), (dict(self.stroke(), geom={"ring": []}), "OPS_UNKNOWN_FIELD"), (dict(self.stroke(), bogus=1), "OPS_UNKNOWN_FIELD"),
               (dict(self.stroke(), z_mm=5), "OPS_UNKNOWN_FIELD"), (dict(self.stroke(), radius_mm=999), "OPS_BAD_VALUE"), (dict(self.stroke(), radius_mm="15000"), "OPS_BAD_VALUE"),
               (dict(self.stroke(), dz_mm=50001), "OPS_BAD_VALUE"), (dict(self.stroke(), path=[[X0 + 1.5, Y0]]), "OPS_BAD_VALUE"), (dict(self.stroke(), mode="dig"), "OPS_BAD_VALUE"),
               (dict(self.stroke(), path=[[X0 + 250000, Y0 + 130000]] * 65), "OPS_BAD_VALUE"), (dict(self.stroke(), author="mallory"), "OPS_BAD_VALUE"),
               ({"op": "building.set", "target": {"key": "way/101"}, "set": {"height_mm": 9000}, "radius_mm": 5000}, "OPS_UNKNOWN_FIELD"),
               ({"op": "tree.add", "at": [X0 + 9000, Y0 + 9000], "set": {"height_mm": 5000, "crown_diameter_mm": 3000}, "mode": "offset"}, "OPS_UNKNOWN_FIELD"),
               (dict(self.stroke(), path=[[X0 + 5000, Y0 + 130000]]), "OPS_OUTSIDE_REGION"), (dict(self.stroke(), path=[[X0 - 5000, Y0 + 130000]]), "OPS_OUTSIDE_REGION"),
               (dict(self.stroke(), why="near way/999"), "OPS_NOT_ENABLED")]
        for body, code in bad:
            for path, b in (("/api/append", body), ("/api/batch", {"ops": [body]})):
                st, j, raw, _ = self.req(s, "POST", path, b)
                self.assertEqual((st, j["code"]), (400, code), (path, body))
                self.assertNotIn(b"way/999", raw)
        # zone and rule ops stay out of the editor channel: the request allowlist cannot say them, and the writer refuses them behind a gate
        for body in ({"op": "zone.set", "geom": {"ring": [[X0 + 1000, Y0 + 1000], [X0 + 9000, Y0 + 1000], [X0 + 9000, Y0 + 9000]]}},
                     {"op": "rule.set", "knob": "x", "value": 1}, {"op": "rule.set", "scope": {}, "index": 1}):
            st, j, *_ = self.req(s, "POST", "/api/append", body)
            self.assertEqual(st, 400)
            self.assertIn(j["code"], ("OPS_UNKNOWN_FIELD", "OPS_NOT_EDITABLE"))
        self.assertFalse({"knob", "value", "scope", "index", "order", "zone"} & server.REQ_KEYS)
        with self.assertRaises(S.OpsError) as cm:
            api._editor_channel([{"op": "zone.set", "id": "z1"}], s.gate)
        self.assertEqual(cm.exception.code, "OPS_NOT_EDITABLE")
        api._editor_channel([self.stroke()], s.gate)                               # terrain.sculpt was never behind that gate (it is not a /3 op)
        self.assertEqual(Path(s.layer).read_bytes(), raw0)
        # the valid stroke: written once, by the session's author, exactly as the ops validator sees it
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [self.stroke("ui-s0000000000001-000"), self.stroke("ui-s0000000000002-000", mode="smooth", dz_mm=None, passes=2)]})
        self.assertEqual(st, 400)                                                  # dz_mm null on a smooth stroke is not a number the schema accepts
        sm = {k: v for k, v in self.stroke("ui-s0000000000002-000", mode="smooth", passes=2).items() if k != "dz_mm"}
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [self.stroke("ui-s0000000000001-000"), sm]})
        self.assertEqual((st, j["status"], j["ids"]), (200, "OK", ["ui-s0000000000001-000", "ui-s0000000000002-000"]))
        ops = self.req(s, "GET", "/api/ops")[1]["ops"]
        self.assertEqual([(o["op"], o["author"], o["author_class"]) for o in ops], [("terrain.sculpt", "tester", "owner")] * 2)
        self.assertEqual(api.load_layer(s.layer, s.region)["problems"], [])

    def test_terrain_endpoint_is_read_only_inside_the_window_and_matches_the_compile(self):
        s = self.start()
        raw0 = Path(s.layer).read_bytes()
        self.assertEqual(self.req(s, "GET", "/api/terrain", token=False)[0], 403)
        self.assertEqual(self.req(s, "POST", "/api/terrain", {})[0], 404)
        st, t, raw, _ = self.req(s, "GET", "/api/terrain")
        self.assertEqual((st, t["status"], t["enabled"], t["why"]), (200, "OK", True, None))
        bb = s.region["bbox_mm"]
        P = s.region["params"]
        cell = int(P["drape_cell_mm"])
        self.assertEqual((t["x0_mm"], t["y0_mm"], t["cell_mm"], t["nx"], t["ny"]), (bb[0], bb[1], cell, (bb[2] - bb[0]) // cell + 1, (bb[3] - bb[1]) // cell + 1))
        from compiler.real import terrain as T
        self.assertEqual((t["clear_mm"], t["reach_mm"]), (T.sculpt_clear_mm(P), T.sculpt_reach_mm(P)))
        self.assertEqual(t["limits"]["radius_mm"], list(SC.RADIUS_MM))
        # the fit places a region point in the release frame to well under a millimetre
        f, w = t["fit"], s.seal.window
        rng = random.Random(5)
        pts = np.array([[rng.uniform(bb[0], bb[2]) / 1000, rng.uniform(bb[1], bb[3]) / 1000, 0.0] for _ in range(200)])
        loc = np.asarray(w.frame.ecef_q_to_local(w.conv.to_ecef_q(pts)), np.float64)
        dx, dy = pts[:, 0] - f["cx_mm"] / 1000, pts[:, 1] - f["cy_mm"] / 1000
        e = f["e"][0] * dx + f["e"][1] * dy + f["e"][2]
        n = f["n"][0] * dx + f["n"][1] * dy + f["n"][2]
        u = f["u"][0] + f["u"][1] * dx + f["u"][2] * dy + f["u"][3] * dx * dx + f["u"][4] * dx * dy + f["u"][5] * dy * dy
        self.assertLess(float(np.max(np.abs(np.column_stack([e, n, u]) - loc))), 0.002)
        self.assertLess(f["rms_mm"], 2.0)
        # the no-sculpt ground: inside the window, around the bridge, never smaller than the compile's refusal zone
        import shapely
        self.assertTrue(t["no_sculpt"])
        for poly in t["no_sculpt"]:
            for ring in poly:
                self.assertTrue(all(bb[0] <= x <= bb[2] and bb[1] <= y <= bb[3] for x, y in ring))
        need = t["clear_mm"] + SC.margin_mm_up(cell, t["reach_mm"]) + 1000
        self.assertTrue(bb[0] - need <= t["coverage_mm"][0] and t["coverage_mm"][2] <= bb[2] + need)
        zone = shapely.union_all([shapely.Polygon([(x / 1000, y / 1000) for x, y in p[0]]) for p in t["no_sculpt"]])
        bridge = shapely.LineString([(toy.X0 + x, toy.Y0 + y) for x, y in BRIDGE])
        self.assertTrue(zone.contains(shapely.LineString([(toy.X0 + 25, toy.Y0 + 250), (toy.X0 + 80, toy.Y0 + 250)])))
        refused = free = 0
        for k in range(300):
            d = self.stroke("d%d" % k, path=[[X0 + rng.randrange(40000, 260000), Y0 + rng.randrange(160000, 262000)]], radius_mm=rng.randrange(1000, 30000))
            if SC.refusals([d], [bridge], t["clear_mm"], None, cell, t["reach_mm"]):
                refused += 1
                sp = SC.support_polygon([d], cell, outer=True)
                self.assertTrue(zone.intersects(sp), d)                           # every stroke the compile refuses meets the hatched ground
            else:
                free += 1
        self.assertGreater(min(refused, free), 30)
        self.assertNotIn(b"way/999", raw)
        self.assertEqual(Path(s.layer).read_bytes(), raw0)

    def wait(self, s, jid, limit=900):
        t0 = time.time()
        while time.time() - t0 < limit:
            j = self.req(s, "GET", "/api/compile")[1]["job"]
            if j["id"] == jid and j["status"] != "running":
                return j
            time.sleep(1.0)
        self.fail("compile job did not finish")

    def test_save_compiles_verified_and_a_bump_on_a_building_is_refused_with_its_code(self):
        s = self.start()
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [self.stroke("ui-s0000000000001-000")]})[0], 200)
        self.assertEqual(self.req(s, "POST", "/api/check", {})[1]["status"], "OK")
        st, j, *_ = self.req(s, "POST", "/api/compile", {})
        self.assertEqual(st, 200, j)
        job = self.wait(s, j["job"]["id"])
        self.assertEqual((job["status"], job["code"]), ("done", None), job)
        v = job["verification"]
        self.assertEqual((v["status"], sorted(v)), ("ACCEPT", ["changed", "covered_changed", "records", "status"]))
        self.assertTrue(0 < v["changed"] == v["covered_changed"] <= v["records"], v)
        self.assertEqual(self.req(s, "GET", "/api/compiled-glb?job=" + job["id"])[0], 200)
        self.assertEqual(sorted(p.name for p in (self.out / "_ui_compile").iterdir()), [])      # the job store (and the verifier's workspace in it) is gone
        # a bump under a building: the released products change outside the stroke's allowance; nothing is published, the page gets the code
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [self.stroke("ui-s0000000000002-000", path=[[X0 + 158000, Y0 + 168000]], dz_mm=3000)]})[0], 200)
        chk = self.req(s, "POST", "/api/check", {})[1]
        if chk["status"] == "OK":
            job2 = self.wait(s, self.req(s, "POST", "/api/compile", {})[1]["job"]["id"])
            self.assertEqual((job2["status"], job2["code"], job2["verification"]), ("failed", "OPS_TERRAIN_NEIGHBOUR_CHANGED", None), job2)
            self.assertNotIn("Traceback", job2["message"])
            self.assertEqual(self.req(s, "GET", "/api/compiled-glb?job=" + job2["id"])[0], 404)
        else:
            self.assertEqual(chk["code"], "OPS_TERRAIN_REFUSED", chk)
        # strokes and another kind of edit in one log: the ops check names it with the terrain code (before EDIT-32: OPS_BAD_VALUE)
        self.assertEqual(self.req(s, "POST", "/api/append", dict(U.Base.OP, id="b1"))[0], 200)
        st, chk, *_ = self.req(s, "POST", "/api/check", {})
        self.assertEqual((st, chk["code"]), (400, "OPS_TERRAIN_REFUSED"), chk)


if __name__ == "__main__":
    unittest.main()
