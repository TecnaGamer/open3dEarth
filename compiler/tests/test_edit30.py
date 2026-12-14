"""EDIT-30: core in its own files (loader), keyboard walk and nudge, revert of an arbitrary saved change, coach card, Reload after a refused
answer (review EDIT-23 finding 7), WCAG AA contrast of the dark and light tokens. Node for the pure parts; ONE headless Chromium run with
real key and pointer events for the page (skipped when chromium, node or the vendored three.js is missing).
Run: TMPDIR=/tmp <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit30.py"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from compiler.tests.test_editor3d import STATIC, editor_bundle, editor_scripts
from compiler.tests.test_ui1 import Base, THREE

NODE = shutil.which("node")
CHROMIUM = shutil.which("chromium")
DRIVER = Path(__file__).resolve().parent / "browser" / "edit30_drive.mjs"
STUB = "global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};"


def text(name):
    return (STATIC / name).read_text()


def node(prog):
    return json.loads(subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout)


def core(body):
    src = "\n;".join(text(n) for n in editor_scripts()[:-1])
    return node(src + ";const C=globalThis.O3E_CORE,O=C.ops,D=C.derive,SS=C.session;const out={};" + body + ";console.log(JSON.stringify(out))")


def canon(o):
    return json.dumps(o, sort_keys=True)


# a log with every revertible op kind, two authors, parts that share a feature, and ops without a feature key
LOG = [
    {"id": "a1", "op": "building.set", "author": "me", "target": {"key": "way/1"}, "set": {"height_mm": 18000}, "intent": "style", "why": "taller"},
    {"id": "a2", "op": "building.set", "author": "me", "target": {"key": "way/1"}, "set": {"roof_colour": "#aa5522", "roof": {"shape": "gable", "pitch_deg": 30}}},
    {"id": "a3", "op": "material.set", "author": "me", "target": {"key": "way/1"}, "part": "all", "set": {"material": "o3e.mat.timber"}},
    {"id": "a4", "op": "material.set", "author": "me", "target": {"key": "way/1"}, "part": "walls", "set": {"tint_srgb": "#112233"}, "why": "darker walls"},
    {"id": "b1", "op": "building.set", "author": "me", "target": {"key": "way/2"}, "set": {"levels": 4}},
    {"id": "b2", "op": "material.set", "author": "other", "target": {"key": "way/2"}, "part": "roof", "set": {"material": "o3e.mat.slate"}},
    {"id": "t1", "op": "tree.move", "author": "me", "target": {"key": "tree/5", "fp": [1000, 2000]}, "at": [3000, 4000]},
    {"id": "t2", "op": "tree.set", "author": "me", "target": {"key": "tree/5", "fp": [1000, 2000]}, "set": {"height_mm": 12000, "crown_diameter_mm": 7000}},
    {"id": "t3", "op": "tree.delete", "author": "me", "target": {"key": "tree/6", "fp": [5000, 5000]}},
    {"id": "s1", "op": "material.set", "author": "me", "kind": "road", "target": {"key": "way/9"}, "part": "all", "set": {"material": "o3e.mat.asphalt", "tint_srgb": "#888888"}},
    {"id": "r1", "op": "review-mark", "author": "me", "area": {"bbox": [0, 0, 10, 10]}},
    {"id": "n1", "op": "tree.add", "author": "me", "at": [9, 9], "set": {"height_mm": 9000, "crown_diameter_mm": 6000}},
]
BYKEY = {"way/1": {"class": "building", "key": "way/1", "geom": {"fp": [1, 2]}}, "way/2": {"class": "building", "key": "way/2", "geom": {"fp": [3, 4]}},
         "tree/5": {"class": "tree", "veg_key": "tree/5", "at": [1000, 2000]}, "tree/6": {"class": "tree", "veg_key": "tree/6", "at": [5000, 5000]},
         "way/9": {"class": "road", "key": "way/9"}}


@unittest.skipUnless(NODE, "node missing")
class TestRevert(unittest.TestCase):
    """the whole invariant, for EVERY op of the log: after the ordinary save of the revert, the log says for that feature exactly what it
    would say without the op; no other feature and no other author's op is touched; before the save nothing is written at all"""

    def run_all(self):
        return core("const LOG=" + json.dumps(LOG) + ",BYKEY=" + json.dumps(BYKEY) + ";out.rows=LOG.map(function(x){"
                    "const can=O.canRevert(x,'me');if(!can)return {id:x.id,can:false};"
                    "const k=x.target.key,patch=O.revertPatch(x,LOG),pend={};pend[k]=O.applyPatch(undefined,patch);"
                    "const plan=O.planSave(pend,LOG,'me',{intent:'correct',confidence:'observed'},BYKEY);"
                    "const after=LOG.filter(function(o){return plan.remove.indexOf(o.id)<0;}).concat(plan.ops);"
                    "const without=LOG.filter(function(o){return o.id!==x.id;});"
                    "return {id:x.id,can:true,key:k,patch:patch,remove:plan.remove,added:plan.ops,"
                    "after:D.entriesFromOps(after),want:D.entriesFromOps(without),"
                    "preview:D.mergeEntry(D.entriesFromOps(LOG)[k],pend[k]),wantK:D.entriesFromOps(without)[k]||{},"
                    "words:SS.entryWords(pend[k],undefined)};});")["rows"]

    def test_every_saved_change_of_this_author_can_be_taken_back_exactly(self):
        rows = self.run_all()
        by_id = {o["id"]: o for o in LOG}
        self.assertEqual([r["id"] for r in rows if not r["can"]], ["b2", "r1", "n1"])        # another author's op; ops without a feature key
        for r in rows:
            if not r["can"]:
                continue
            self.assertEqual(canon(r["after"]), canon(r["want"]), r["id"])                   # the saved result IS the log without that op
            self.assertEqual(canon(r["preview"]), canon(r["wantK"]), r["id"])                # the pending preview already shows that result
            self.assertIn(r["id"], r["remove"])
            for i in r["remove"]:                                                            # only this author's ops on this very feature
                self.assertEqual((by_id[i]["author"], by_id[i]["target"]["key"]), ("me", r["key"]), (r["id"], i))
            for o in r["added"]:                                                             # what a superseded neighbour op kept is written back
                self.assertEqual(o["target"]["key"], r["key"])
                self.assertNotIn(None, list((o.get("set") or {}).values()), "a taken-back field became an op")
            self.assertTrue(r["words"], r["id"])                                             # the pending chip says what was taken back

    def test_height_revert_touches_one_op_and_keeps_the_metadata_of_the_rest(self):
        rows = {r["id"]: r for r in self.run_all()}
        self.assertEqual((rows["a1"]["patch"], rows["a1"]["remove"], rows["a1"]["added"]), ({"height_mm": None}, ["a1"], []))
        self.assertEqual(rows["a1"]["words"], ["height reverted"])
        self.assertEqual(rows["t3"]["patch"], {"del": None})
        self.assertEqual(rows["t1"]["patch"], {"at": None})
        a3 = rows["a3"]                                    # the walls tint of a4 shares the part: it is re-written, with its own "why"
        self.assertEqual(sorted(a3["remove"]), ["a3", "a4"])
        self.assertEqual([(o["part"], o["set"], o.get("why")) for o in a3["added"]], [("walls", {"tint_srgb": "#112233"}, None)])

    def test_null_is_never_written_and_never_breaks_a_non_null_merge(self):
        o = core("out.ops=O.opsFromEntry('k',{height_mm:null,roof_colour:null,walls:{material:null}},{},[1,2],'building');"
                 "out.tree=O.opsFromEntry('t',{del:null,at:null,height_mm:null,crown_diameter_mm:null},{},[1,2],'tree');"
                 "out.merge=D.mergeEntry({height_mm:9000,roof_colour:'#111111',del:true},{height_mm:null,del:null});"
                 "out.plain=D.mergeEntry({height_mm:9000},{levels:4,walls:{tint_srgb:'#ffeedd'}});"
                 "out.over=O.applyPatch({levels:3,walls:{tint_srgb:'#000000'}},{height_mm:null,walls:{material:null}});")
        self.assertEqual((o["ops"], o["tree"]), ([], []))
        self.assertEqual(o["merge"], {"roof_colour": "#111111"})
        self.assertEqual(o["plain"], {"levels": 4, "walls": {"tint_srgb": "#ffeedd"}})
        self.assertEqual(o["over"], {"height_mm": None, "walls": {"tint_srgb": "#000000", "material": None}})

    def test_a_revert_is_one_pending_step_shown_after_the_saved_chip(self):
        o = core("const LOG=" + json.dumps(LOG[:2]) + ";const s=SS.create();"
                 "s.commit(function(p){p['way/1']=O.applyPatch(p['way/1'],O.revertPatch(LOG[0],LOG));});"
                 "out.tl=SS.timeline(LOG,s.undo,s.pending,{sha:'S',compiledSha:'S'});out.undo=s.undo.length;s.undoStep();out.back=[Object.keys(s.pending).length,SS.timeline(LOG,s.undo,s.pending,{}).length];")
        self.assertEqual([(c["state"], c["text"]) for c in o["tl"]],
                         [("compiled", "way/1: height 18.0 m"), ("compiled", "way/1: roof colour #aa5522, roof gable 30 deg"), ("pending", "way/1: height reverted")])
        self.assertEqual((o["undo"], o["back"]), (1, [0, 2]))

    def test_the_view_reverts_through_the_pending_set_and_the_one_write_path(self):
        js = text("editor3d.js")
        i = js.index("E.revert=function"); body = js[i:js.index("\n", js.index("return true;};", i))]
        self.assertIn("commit(function(p){p[k]=next;})", body)
        self.assertNotRegex(body, r"H\.mutate|H\.api|fetch\(|/api/")                      # a revert writes nothing by itself
        self.assertEqual(sorted(set(re.findall(r"H\.mutate\('([^']+)'", js))), ["/api/batch"])
        self.assertNotIn("/api/remove", js)
        self.assertIn("id:'ed-pop-revert'", js)


@unittest.skipUnless(NODE, "node missing")
class TestKeyboardCore(unittest.TestCase):
    def test_walk_order_is_stable_and_never_wraps(self):
        feats = [{"id": "f5", "class": "terrain", "key": "tile/0/1"}, {"id": "f2", "class": "tree", "veg_key": "tree/10"}, {"id": "f1", "class": "tree", "veg_key": "tree/9"},
                 {"id": "f3", "class": "building", "key": "way/101"}, {"id": "f4", "class": "building", "key": "way/20"}, {"id": "f6", "class": "kerb", "key": "k/1"},
                 {"id": "f7", "class": "road", "key": "way/7"}, {"id": "f8", "class": "building"}]
        o = core("const F=" + json.dumps(feats) + ";const w=D.walkOrder(F),ids=function(l){return l.map(function(f){return f.id;});};out.order=ids(w);out.again=ids(D.walkOrder(F.slice().reverse()));"
                 "out.first=D.walkNext(w,null,1).id;out.last=D.walkNext(w,null,-1).id;out.next=D.walkNext(w,'f4',1).id;out.prev=D.walkNext(w,'f4',-1);"
                 "out.end=D.walkNext(w,'f5',1);out.gone=D.walkNext(w,'zz',1).id;out.empty=D.walkNext([],null,1);")
        self.assertEqual(o["order"], ["f4", "f3", "f1", "f2", "f7", "f5"])                   # buildings, trees, surfaces; way/20 before way/101; no kerb, no keyless
        self.assertEqual(o["again"], o["order"])
        self.assertEqual((o["first"], o["last"], o["next"], o["prev"], o["end"], o["gone"], o["empty"]), ("f4", "f5", "f3", None, None, "f4", None))

    def test_nudge_steps_are_the_drag_grid_and_the_large_step_is_one_metre(self):
        o = core("out.h=[O.nudgeHeight(15000,1,false),O.nudgeHeight(15000,-1,false),O.nudgeHeight(15030,1,false),O.nudgeHeight(15300,1,true),O.nudgeHeight(15300,-1,true),"
                 "O.nudgeHeight(500,-1,true),O.nudgeHeight(500000,1,false)];"
                 "out.at=[O.nudgeAt([5000,5000],0,1,false,[0,0,10000,10000]),O.nudgeAt([5000,5000],1,-1,true,[0,0,10000,10000]),O.nudgeAt([8950,5000],0,1,true,[0,0,10000,10000]),O.nudgeAt([5000,1000],1,-1,false,[0,0,10000,10000])];"
                 "out.steps=[O.NUDGE_MM.small,O.NUDGE_MM.large,O.SNAP_MM];")
        self.assertEqual(o["h"], [15100, 14900, 15100, 16000, 15000, 500, 500000])           # next grid line: 15.03 -> 15.1, 15.3 -> 16 / 15 with Shift
        self.assertEqual(o["at"], [[5100, 5000], [5000, 4000], [9000, 5000], [5000, 1000]])  # stays 1 m inside the window, as a drag does
        self.assertEqual(o["steps"], [100, 1000, 100])

    def test_page_has_the_keyboard_path_and_a_visible_focus_ring(self):
        js, css, html = text("editor3d.js"), text("app.css"), text("index.html")
        for needle in ("dom.tabIndex=0", "onViewKey", "ARROW[k]", "walkNext(", "E.nudgeHeight(", "E.nudgeAt(", "P.walkOut=true"):
            self.assertIn(needle, js, needle)
        self.assertRegex(css, r"button:focus-visible[^{]*canvas:focus-visible\{outline:2px solid var\(--text\)")
        self.assertRegex(css, r"#three canvas:focus-visible\{outline:3px solid #fff")
        self.assertNotRegex(css, r"outline:\s*(none|0)\b")                                  # no rule removes a focus ring
        self.assertIn("<kbd>Tab</kbd>", html)


@unittest.skipUnless(NODE, "node missing")
class TestCoach(unittest.TestCase):
    def test_three_steps_each_advances_only_on_its_own_action(self):
        o = core("const c=SS.coach(false);out.s=[c.card().n];out.r=[c.event('save'),c.event('paint')];out.s.push(c.card().n);out.r.push(c.event('change'));out.s.push(c.card().n);"
                 "out.r.push(c.event('change'),c.event('paint'));out.s.push(c.card().n);out.r.push(c.event('save'));out.end=[c.card(),c.done(),c.event('change')];"
                 "const d=SS.coach(true);out.done=[d.card(),d.done()];const k=SS.coach(false);k.event('change');out.skip=[k.event('skip'),k.card(),k.done()];"
                 "out.texts=SS.COACH.map(function(x){return x.title+' '+x.body;});out.of=SS.coach(false).card().of;")
        self.assertEqual((o["s"], o["r"]), ([1, 1, 2, 3], [False, False, True, False, True, True]))
        self.assertEqual((o["end"], o["done"], o["skip"], o["of"]), ([None, True, False], [None, True], [True, None, True], 3))
        self.assertNotRegex(" ".join(o["texts"]), r"(?i)sculpt|zone|brush|press B\b")       # the card names no tool that is switched off

    def test_only_the_finished_flag_is_stored_and_only_by_the_page_shell(self):
        app = text("app.js")
        self.assertIn("const COACH_KEY='o3e.coach';", app)
        self.assertEqual(re.findall(r"localStorage\.(\w+)\(([^)]*)\)", app), [("getItem", "COACH_KEY"), ("setItem", "COACH_KEY,'done'")])
        for n in editor_scripts():
            self.assertNotIn("localStorage", text(n), n)
        self.assertIn('id="ed-coach"', text("index.html"))
        self.assertRegex(text("editor3d.js"), r"if\(COACH\.done\(\)&&H\.coachStore\)H\.coachStore\.set\(\)")


# ---- review EDIT-23 finding 7: a refused / unknown answer is never installed as the page's snapshot
GOOD = {"/api/session": {"_http": 200, "region": "o3e_toy", "release": "ab" * 32, "author": "tester", "author_class": "owner", "bbox_mm": [0, 0, 1000, 1000],
                         "layer": {"layer": "ui"}, "footprint": {"notice": "n"}, "intents": [], "confidence": ["observed"], "problems": []},
        "/api/features": {"_http": 200, "features": [{"id": "f1", "class": "building", "key": "way/1"}], "sha256": "c" * 64},
        "/api/ops": {"_http": 200, "ops": [{"id": "x"}], "sha256": "c" * 64, "problems": []}}
BAD = [("/api/session", {"_http": 403, "status": "ERROR", "code": "BAD_TOKEN"}), ("/api/session", {"_http": 200, "region": "x"}),
       ("/api/session", dict(GOOD["/api/session"], status="ERROR")), ("/api/session", dict(GOOD["/api/session"], bbox_mm=[0, 0, "1", 1])),
       ("/api/features", {"_http": 403, "status": "ERROR", "code": "BAD_TOKEN"}), ("/api/features", {"_http": 200}),
       ("/api/features", {"_http": 200, "features": [None]}), ("/api/features", {"_http": 500, "status": "ERROR", "features": []}),
       ("/api/ops", {"_http": 500, "status": "ERROR", "code": "INTERNAL"}), ("/api/ops", {"_http": 200, "ops": [], "sha256": "short"}),
       ("/api/ops", {"_http": 200, "status": "ERROR", "ops": [], "sha256": "b" * 64}), ("/api/ops", "THROW")]


@unittest.skipUnless(NODE, "node missing")
class TestReloadNode(unittest.TestCase):
    def run_load(self, src, answers):
        """runs the page's real load() with stub DOM; returns [result, S as JSON, what the page was told to show]"""
        a, b = src.index("function validOps"), src.index("const S={session:null")
        la, lb = src.index("async function load(){"), src.index("function fit(){")
        prog = ("const seen={card:null,els:{}};const $=function(i){return seen.els[i]=seen.els[i]||{textContent:''};};"
                "const window={O3E_EDITOR:{showRefusal:function(c){seen.card=c;},state:{}}};"
                "const ANS=" + json.dumps(answers) + ";async function api(p){const r=ANS[p];if(r==='THROW')throw new Error('net');return JSON.parse(JSON.stringify(r));}"
                "function renderOps(){seen.rendered=1;}function draw(){}function fit(){}function select(){}function showError(j){seen.err=j;}\n"
                + src[a:b] + "\nconst S={session:{region:'OLD',release:'r',bbox_mm:[0,0,1,1]},feats:['keep'],byId:{k:1},ops:['keep'],sha:'" + "a" * 64 + "',sel:null,view:{},three:null};\n"
                + src[la:lb] + "\nload().then(function(r){console.log(JSON.stringify([r,S,seen.card,!!seen.rendered,seen.els.place?seen.els.place.textContent:'']));}"
                ",function(e){console.log(JSON.stringify(['THREW '+e,S,seen.card,!!seen.rendered,'']));});")
        return json.loads(subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout)

    def test_f7_no_bad_answer_changes_page_state(self):
        src = text("app.js")
        keep = None
        for path, body in BAD:
            r, s, card, rendered, place = self.run_load(src, dict(GOOD, **{path: body}))
            keep = keep or s
            self.assertIs(r, False, (path, body))
            self.assertEqual(s, keep, (path, body))                                         # session, features, ops, sha: all as before
            self.assertEqual((s["session"]["region"], s["feats"], s["ops"], s["sha"]), ("OLD", ["keep"], ["keep"], "a" * 64))
            self.assertEqual((card, rendered, place), ("READ_REFUSED", False, ""), (path, body))
        r, s, card, rendered, place = self.run_load(src, GOOD)
        self.assertEqual((r, s["session"]["region"], s["sha"], s["ops"], card, rendered, place), (True, "o3e_toy", "c" * 64, [{"id": "x"}], None, True, "o3e_toy"))

    def test_f7_the_fixture_detects_the_old_load(self):
        """fail-first: the load() of HEAD eabc726 (before EDIT-30) installs the refused answer; this fixture sees it"""
        old = ("function validOps(o){return false;}\nconst S={session:null};\nasync function load(){\n  S.session=await api('/api/session');\n"
               "  const f=await api('/api/features');S.feats=f.features;S.byId={};S.feats.forEach(function(x){S.byId[x.id]=x;});S.sha=f.sha256;\n"
               "  const o=await api('/api/ops');S.ops=o.ops;S.sha=o.sha256;\n  renderOps();draw();\n}\nfunction fit(){")
        r, s, card, rendered, place = self.run_load(old, dict(GOOD, **{"/api/ops": {"_http": 403, "status": "ERROR", "code": "BAD_TOKEN"}}))
        self.assertNotEqual((s["session"]["region"], s.get("ops"), s.get("sha")), ("OLD", ["keep"], "a" * 64))

    def test_f7_load_reads_through_the_one_validated_reader(self):
        src = text("app.js")
        load = src[src.index("async function load(){"):src.index("function fit(){")]
        self.assertLess(load.index("if(!n.ok)"), load.index("S.session="))                 # nothing is committed before the check
        self.assertEqual(re.findall(r"api\('/api/(?:session|features)'\)", src), ["api('/api/session')", "api('/api/features')"])     # read in ONE place
        self.assertEqual(len(re.findall(r"S\.session\s*=[^=]", src)), 1)
        for m in re.finditer(r"S\.ops\s*=\s*([\w.]+)", src):                                # every assignment of the log comes from a validated answer
            self.assertIn(m.group(1), ("o.ops", "n.ops"))
        self.assertEqual(len(re.findall(r"validOps\(o\)", src)), 4)                         # its definition + mutate, readAll, reloadOps


class TestServed(Base):
    """EDIT-30 (1): the core files reach the browser through the same exact-match, token-checked table as every other static file"""

    def test_core_routes_are_served_with_the_token_only(self):
        s = self.start()
        for n in editor_scripts()[:-1]:
            st, _, raw, _ = self.req(s, "GET", "/" + n)
            self.assertEqual((st, raw), (200, (STATIC / n).read_bytes()), n)
            self.assertEqual(self.req(s, "GET", "/" + n, token=False)[0], 403, n)
            self.assertEqual(self.req(s, "POST", "/" + n, {})[0], 404, n)
        for bad in ("/core/", "/core", "/core/ops.js/", "/core//ops.js", "/core/../app.js", "/core/keys.js", "/static/core/ops.js", "/CORE/ops.js"):
            self.assertEqual(self.req(s, "GET", bad)[0], 404, bad)
        st, _, raw, _ = self.req(s, "GET", "/")
        page = raw.decode()
        self.assertEqual(re.findall(r'<script src="/((?:core/)?[a-z0-9]+\.js)\?t=', page), editor_scripts() + ["app.js"])

    @unittest.skipUnless(NODE, "node missing")
    def test_facade_exposes_the_new_actions_and_reexports_the_core(self):
        out = node(STUB + editor_bundle() + ";const E=window.O3E_EDITOR,C=globalThis.O3E_CORE;console.log(JSON.stringify({f:[typeof E.revert,typeof E.coach],"
                   "same:[E.canRevert===C.ops.canRevert,E.revertPatch===C.ops.revertPatch,E.applyPatch===C.ops.applyPatch,E.nudgeHeight===C.ops.nudgeHeight,E.nudgeAt===C.ops.nudgeAt,"
                   "E.walkOrder===C.derive.walkOrder,E.walkNext===C.derive.walkNext]}))")
        self.assertEqual(out, {"f": ["function", "function"], "same": [True] * 7})


# ---- WCAG 2.1 AA contrast of the tokens (computed, both themes)
def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def tokens():
    css = text("app.css")

    def block(sel):
        return dict(re.findall(r"--([\w-]+):(#[0-9a-f]{6})\b", re.search(re.escape(sel) + r"\{([^}]*)\}", css).group(1)))
    root = block(":root")
    return {"dark": dict(root, **block("[data-theme=dark]")), "light": dict(root, **block("[data-theme=light]"))}


# (foreground, background, minimum, what it is). 4.5 = text (1.4.3); 3.0 = state marks, field boundary, focus ring (1.4.11)
PAIRS = [(fg, bg, 4.5, "text") for fg in ("text", "muted") for bg in ("bg", "panel", "panel2", "ctl", "ctl-h")] + \
        [("on-text", "on", 4.5, "active tool / pressed button"), ("bg", "text", 4.5, "primary button")] + \
        [(s, bg, 3.0, "state mark") for s in ("pending", "saved", "compiled", "refused") for bg in ("panel", "panel2", "ctl")] + \
        [("edge", bg, 3.0, "form field boundary") for bg in ("panel", "panel2")] + \
        [("text", bg, 3.0, "focus ring") for bg in ("bg", "panel", "panel2", "ctl", "surround")]


def contrast_table():
    rows = []
    for theme, t in tokens().items():
        for fg, bg, need, what in PAIRS:
            rows.append((theme, fg, bg, round(contrast(t[fg], t[bg]), 2), need, what))
    return rows


class TestContrast(unittest.TestCase):
    def test_formula(self):
        self.assertAlmostEqual(contrast("#000000", "#ffffff"), 21.0, places=6)
        self.assertAlmostEqual(contrast("#777777", "#ffffff"), 4.478, places=2)             # the well-known just-failing grey

    def test_every_token_pair_meets_aa_in_both_themes(self):
        rows = contrast_table()
        self.assertEqual(len(rows), 2 * len(PAIRS))
        self.assertEqual([r for r in rows if r[3] < r[4]], [])

    def test_the_check_fails_on_the_tokens_before_edit30(self):
        """fail-first: the muted colours of HEAD eabc726 do not reach 4.5:1 on a hovered control"""
        self.assertLess(contrast("#9ba1a9", "#3a3f45"), 4.5)
        self.assertLess(contrast("#5d646d", "#d5d9dd"), 4.5)

    def test_no_translucent_text_and_fields_use_the_boundary_token(self):
        css = text("app.css")
        self.assertEqual([m.strip() for m in re.findall(r"[^{}]*\{[^}]*opacity:\.[0-9]+[^}]*\}", css)], ["button:disabled{opacity:.45;cursor:default}"])   # inactive controls only (exempt)
        for sel in ("input[type=text],input[type=number],select,textarea", "input[type=color]"):
            self.assertRegex(css, re.escape(sel) + r"\{[^}]*border:1px solid var\(--edge\)")
        self.assertNotRegex(re.sub(r"\[data-theme=\w+\]\{[^}]*\}|:root\{[^}]*\}", "", css), r"(?<!-)color:#(?!fff)")          # text colours come from tokens (white on the dark hud strip)


# ---- the real page in headless Chromium: real key and pointer events (ONE run, shared by the tests below)
@unittest.skipUnless(NODE and CHROMIUM and (THREE / "build" / "three.min.js").is_file(), "chromium, node or the vendored three.js is missing")
class TestBrowser(Base):
    log = None

    def get(self):
        if type(self).log is None:
            s = self.start()
            r = subprocess.run(["node", str(DRIVER), s.url, "-"], capture_output=True, text=True, timeout=1500)
            type(self).log = json.loads(r.stdout.strip().splitlines()[-1])
            type(self).layer_text = Path(s.layer).read_text()
        log = type(self).log
        self.assertNotIn("error", log, log.get("error"))
        self.assertEqual((log["errors"], log["foreign"]), ([], []))
        return log

    def test_keyboard_tab_walk_arrow_nudge_and_focus_ring(self):
        g = self.get()
        self.assertEqual(g["tabToView"][-1], "CANVAS")
        for i in ("tab-3d", "b-theme", "b-help", "tool-select", "tool-material", "rail-place"):
            self.assertIn(i, g["tabToView"])                                               # header and every enabled tool come before the view
        self.assertNotIn("rail-sculpt", g["tabToView"])                                    # a switched-off tool is not a tab stop
        f = g["viewFocus"]
        self.assertTrue(f["visible"])
        self.assertEqual((f["tabIndex"], f["outline"].split(" rgb")[0], f["inner"].split(" rgb")[0]), (0, "solid 3px", "solid 2px"))
        self.assertIn("Tab", g["viewHint"])
        self.assertEqual((g["walk1"], g["walk2"], g["walkBack"]["feat"]), (g["walkHead"][0], g["walkHead"][1], g["walkHead"][0]))
        self.assertEqual((g["walk1"][0], g["walkBack"]["active"]), ("building", "CANVAS"))
        n = g["nudge"]
        self.assertEqual((n["undo3"] - n["undo0"], n["undoMidHold"], n["undoHold"], n["undoShift"], n["undoEsc"], n["undoLeft"]),
                         (3, n["undo3"], n["undo3"] + 1, n["undo3"] + 2, n["undo3"] + 2, n["undo3"] + 2))           # a hold is ONE step; Esc and a key without meaning add none
        self.assertEqual((n["hHold"] - n["h3"], n["h3"] % 100, n["hShift"] % 1000, n["hShift"] - n["hHold"] in range(100, 1001)), (500, 0, 0, True))     # Shift: the next whole metre
        self.assertEqual((n["hMidEsc"], n["hEsc"]), (n["hShift"] - 300, n["hShift"]))
        self.assertEqual(len([c for c in n["chips"] if c.startswith("pending:")]), n["undoEsc"])                     # one chip per change (A2)
        self.assertRegex(n["badge"], r"^Approximate")
        self.assertEqual(g["nudgeUndoRedo"], [n["hHold"], n["hShift"]])
        a = g["tabAll"]
        for i in ("tab-3d", "tab-plan", "ed-before", "b-theme", "b-help", "tool-select", "tool-material", "rail-place", "CANVAS", "tabi-inspect", "tabi-terrain", "tabi-rules", "tabi-look"):
            self.assertIn(i, a)
        self.assertTrue(any(x.startswith("feature:") and x != "feature:undefined" for x in a))
        i = a.index("CANVAS")                                                              # the view is left by the keyboard: no trap
        self.assertEqual((a[i + 1][:8], a[i + 2], a.count("CANVAS")), ("feature:", "tabi-inspect", 1))

    def test_coach_card_advances_by_doing_and_is_remembered_in_the_browser_only(self):
        g = self.get()
        self.assertIn("step 1 of 3", g["start"]["coach"])
        self.assertIsNone(g["start"]["stored"])
        self.assertIn("step 2 of 3", g["coachAfterChange"])
        self.assertIn("step 3 of 3", g["coachAfterPaint"])
        self.assertEqual((g["afterSave1"]["coach"], g["afterSave1"]["stored"], g["afterSave1"]["storedKeys"]), (None, "done", ["o3e.coach"]))
        self.assertIn("step 1 of 3", g["lightStart"]["coach"])
        self.assertEqual((g["skip"], g["afterSkipReload"]), ({"coach": None, "stored": "done"}, None))
        self.assertNotIn("o3e.coach", type(self).layer_text)                               # nothing of it reaches the change log

    def test_revert_of_an_older_saved_change_is_pending_until_saved(self):
        g = self.get()
        key1 = g["walk1"][1]
        self.assertEqual(g["victim"][1], "building.set")
        self.assertIn(g["victim"][0], [o[0] for o in g["ops1"]])                           # the reverted change is of the FIRST save ...
        self.assertEqual(len(g["ops2"]), len(g["ops1"]) + 1)                               # ... and another save came after it
        self.assertIn(["ed-pop-revert", "Revert", False], g["pop"]["buttons"])
        self.assertEqual(g["pop"]["active"], "ed-pop-revert")
        p = g["revertPending"]
        self.assertEqual((p["logUnchanged"], p["saysFinal"], p["pending"], p["pop"]), (True, False, {key1: {"height_mm": None}}, True))
        self.assertRegex(p["badge"], r"^Approximate")
        self.assertEqual(p["chips"][-1], f"pending: {key1}: height reverted")
        self.assertEqual(len([c for c in p["chips"] if not c.startswith("pending:")]), len(g["ops2"]))                 # the saved chips are all still there
        n = len(p["chips"])
        self.assertEqual(g["revertUndoRedo"], [0, n - 1, 1, n])
        s = g["revertSaved"]
        self.assertEqual((s["gone"], s["after"], s["othersIdentical"], s["removePosts"]), (True, s["before"] - 1, True, 0))
        self.assertEqual(s["keptOfFeature"], [o for o in s["wasOfFeature"] if o[0] != "building.set"])               # the paint of the same feature stays
        self.assertRegex(g["final3"], r"^Final")
        self.assertEqual(g["removePosts"], 0)

    def test_f7_reload_after_a_refused_or_unknown_answer_keeps_the_page(self):
        g = self.get()
        r = g["reload"]
        self.assertTrue(g["pendingBeforeReload"])
        self.assertEqual(sorted(r["cases"]), ["features_403", "features_unknown_200", "network_down", "ops_403_all", "ops_error_body_200", "session_500", "session_half_200"])
        for name, c in r["cases"].items():
            self.assertEqual((c["same"], c["diff"]), (True, []), name)
            self.assertRegex(c["card"], r"^The page could not read the session", name)
            self.assertTrue(c["error"], name)
        self.assertTrue(r["goodSame"])
        self.assertRegex(r["before"]["sha"], r"^[0-9a-f]{12}$")
        s = g["saveAfterReload"]                                                            # the base hash the page kept is still the real one
        self.assertEqual((s["after"] - s["before"], s["changed"], s["card"]), (1, True, None))


if __name__ == "__main__":
    unittest.main()
