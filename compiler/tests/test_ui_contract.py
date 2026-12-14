"""EDIT-24 S0-S3: the editor's explicit contract (what tests, headless drivers and other pages may rely on), the DOM-free core,
the session state machine, the refusal table. Text and node only; no server, no browser.
Run: <venv python> -B -m pytest -p no:cacheprovider compiler/tests/test_ui_contract.py

Why this file exists: older suites evaluate `editor3d.js` as ONE text and grep four named files. A later split into more files would keep
those suites green while silently dropping coverage. The checks here fail when (a) a static file exists that is not served or not scanned,
(b) a facade member or DOM id that a driver uses disappears, (c) the core stops being runnable without a page."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from compiler.ops.ui import server
from compiler.tests.test_editor3d import ENGINE_TOKENS, editor_bundle, editor_scripts

STATIC = Path(server.__file__).resolve().parent / "static"
NODE = shutil.which("node")
STUB = "global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};"

# window.O3E_EDITOR members that existed at HEAD 73b2a07 (tests and the headless drivers of research/places/edit12..19 call these)
FACADE = ["ROOF_LABEL", "ROOF_SHAPES", "STATUS_TEXT", "SURFACES", "TOOLS", "clampHeight", "clampTree", "clearOne", "compile", "deleteSelected",
          "entriesFromOps", "featureOfNode", "fitFrame", "focusOn", "fpOf", "hexRgb", "init", "isSurface", "isVisible", "levelsFromHeight", "look",
          "matOpFor", "mergeEntry", "metaOf", "notEditableReason", "onSelect", "opFor", "opsFromEntry", "opsFromPending", "paletteColour", "planSave",
          "redo", "refresh", "regionToWorldDelta", "roofClean", "rotateRoof", "save", "screenPos", "setHeight", "setMaterial", "setRoof",
          "setRoofField", "setRoofShape", "setTool", "snap", "srgbToLinear", "state", "statusOf", "stepLevels", "stepTree", "stripEntry",
          "syncSaved", "toggleBefore", "treeOpsFromEntry", "undo", "undoSave", "worldToRegionDelta"]
# pure helpers that must be the core's own functions (one source), re-exported by the facade
REEXPORT = {"ops": ["levelsFromHeight", "snap", "clampHeight", "srgbToLinear", "hexRgb", "paletteColour", "opFor", "matOpFor", "isSurface",
                    "treeOpsFromEntry", "clampTree", "roofClean", "metaOf", "opsFromEntry", "fpOf", "opsFromPending", "planSave"],
            "derive": ["entriesFromOps", "mergeEntry", "stripEntry", "statusOf"],
            "frame": ["fitFrame", "worldToRegionDelta", "regionToWorldDelta"]}
# ids in index.html at HEAD 73b2a07
HTML_IDS = ["hdr", "tab-plan", "tab-3d", "mode-select", "mode-box", "mode-tree", "fp-deferred", "stage", "plan", "three", "hint", "ed-status",
            "ed-selhdr", "ed-top", "sel", "editor", "forms", "sha", "ops", "btn-check", "btn-diff", "btn-reload", "result", "deferred", "error"]
# ids the editor builds at run time (HEAD 73b2a07); each must still be created by the editor or be present in index.html
BUILT_IDS = ["ed-bar", "ed-save", "ed-cert", "ed-undosave", "ed-badge", "ed-msg", "ed-result", "tool-", "ed-sel", "sec-select", "sec-height",
             "ed-hm", "ed-hp", "ed-lm", "ed-lp", "ed-rc", "ed-rshape", "ed-rpitch", "ed-rrise", "ed-rrm", "ed-rrp", "ed-roofnote", "sec-tree",
             "ed-tdel", "sec-mat", "ed-parts", "ed-part-", "ed-pal", "ed-tint", "ed-matclear", "ed-matnote", "ed-undo", "ed-redo", "ed-before",
             "ed-clear", "mat-"]
# EDIT-24 shell: the parts of the approved layout
SHELL_IDS = ["top", "rail", "stage", "insp", "bot", "ed-over", "ed-card", "ed-tl", "ed-counts", "sheet", "b-theme", "b-help"]
CORE_FORBIDDEN = re.compile(r"\bdocument\s*[.\[]|\bwindow\s*[.\[]|\bTHREE\b|\bfetch\(|localStorage|\bnavigator\.|\blocation\.|\$\(")


def text(name):
    return (STATIC / name).read_text()


CORE_FILES = ["core/derive.js", "core/ops.js", "core/frame.js", "core/session.js", "core/refusals.js", "core/terrain.js"]     # EDIT-30: the core in its own files


def core_text():
    """the core exactly as the page loads it (script order of index.html), without the facade"""
    return "\n;".join(text(n) for n in editor_scripts()[:-1])


def view_text():
    return text("editor3d.js") + text("app.js")


def node(prog):
    return json.loads(subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout)


def core(body):
    """runs the core ALONE: no page object, no document, no three.js"""
    return node(core_text() + ";const C=globalThis.O3E_CORE;const out={};" + body + ";console.log(JSON.stringify(out))")


class TestFilesAreServedAndScanned(unittest.TestCase):
    def test_every_static_file_is_served_and_every_script_tag_is_routed(self):
        on_disk = sorted(str(p.relative_to(STATIC)) for p in STATIC.rglob("*") if p.is_file())
        routed = sorted(n for n, _ in server.STATIC_ROUTES.values())
        self.assertEqual(on_disk, routed, "a static file that is not served (or a route without a file): extend the route table and the scans together")
        html = text("index.html")
        for src in re.findall(r'(?:src|href)="([^"?]+)', html):
            self.assertTrue(src in server.STATIC_ROUTES or src in server.THREE_FILES, src)

    def test_no_engine_name_in_any_static_file(self):
        for p in STATIC.rglob("*"):
            if p.is_file():
                self.assertIsNone(ENGINE_TOKENS.search(p.read_text()), p.name)

    def test_page_storage_and_network_calls_stay_where_they_are(self):
        for p in STATIC.rglob("*.js"):
            self.assertNotRegex(p.read_text(), r"sessionStorage|indexedDB|showSaveFilePicker|createObjectURL|document\.cookie", p.name)
            if p.name != "app.js":
                self.assertNotIn("localStorage", p.read_text(), p.name)
        # EDIT-30: ONE stored fact, in ONE file: that the getting-started card was finished. One key, one constant value, nothing computed.
        app = text("app.js")
        self.assertEqual(re.findall(r"localStorage\.\w+\([^)]*\)", app), ["localStorage.getItem(COACH_KEY)", "localStorage.setItem(COACH_KEY,'done')"])
        self.assertEqual(app.count("localStorage"), 2)
        self.assertEqual(re.findall(r"COACH_KEY\s*=\s*[^;]+;", app), ["COACH_KEY='o3e.coach';"])
        for n in CORE_FILES:
            self.assertEqual(len(re.findall(r"\bfetch\(", text(n))), 0, n)
        self.assertEqual(len(re.findall(r"\bfetch\(", text("app.js"))), 2)             # api() and the release GLB
        self.assertEqual(len(re.findall(r"\bfetch\(", text("editor3d.js"))), 1)        # the compiled GLB of a finished job
        self.assertNotRegex(text("index.html") + text("app.css"), r"https?://|@import|url\(")   # nothing is loaded from elsewhere


class TestContract(unittest.TestCase):
    def test_dom_ids_survive(self):
        html, js = text("index.html"), text("editor3d.js")
        for i in HTML_IDS + SHELL_IDS + ["ed-coach", "ed-pop"]:
            self.assertIn(f'id="{i}"', html, i)
        for i in BUILT_IDS:
            self.assertTrue(f"id:'{i}'" in js or f'id="{i}"' in html, i)
        self.assertRegex(html, r'id="fp-deferred" disabled')
        self.assertIn('data-theme="dark"', html)                                       # dark is the default (owner item 33b Q4)

    @unittest.skipUnless(NODE, "node missing")
    def test_facade_members_survive_and_reexport_the_core(self):
        checks = "".join(f"out.same['{ns}.{n}']=(E.{n}===C.{ns}.{n});" for ns, names in REEXPORT.items() for n in names)
        out = node(STUB + editor_bundle() + ";const E=window.O3E_EDITOR,C=globalThis.O3E_CORE;const out={keys:Object.keys(E),same:{}};"
                   + checks + "out.state=['pending','undo','redo','saves'].map(function(k){return k in E.state;});"
                   "out.live=(function(){const before=E.state.pending;E.state.pending={a:{height_mm:1}};return [E.state.pending.a.height_mm,before!==E.state.pending];})();"
                   "console.log(JSON.stringify(out))")
        self.assertEqual(sorted(set(FACADE) - set(out["keys"])), [])
        self.assertEqual([k for k, v in out["same"].items() if not v], [])
        self.assertEqual(out["state"], [True] * 4)
        self.assertEqual(out["live"], [1, True])

    def test_core_files_are_the_served_split_and_the_facade_holds_no_copy(self):
        """EDIT-30 (1): ops / derive / frame / session / refusals are files of their own, loaded by the page before the facade; the facade
        defines none of the core's functions itself (one source) and refuses to start without the core"""
        self.assertEqual(sorted(editor_scripts()[:-1]), sorted(CORE_FILES))
        self.assertEqual(editor_scripts()[0], "core/derive.js")                           # the others need C.derive / C.clone at load
        for n in CORE_FILES:
            self.assertIn("/" + n, server.STATIC_ROUTES)
            self.assertEqual(server.STATIC_ROUTES["/" + n], (n, "text/javascript; charset=utf-8"))
        js = text("editor3d.js")
        self.assertNotIn("O3E-CORE-BEGIN", js)
        self.assertNotRegex(js, r"\b(?:O|D|F|SS|R)\.\w+=function|O3E_CORE\s*=")
        for needle in ("planSave=function", "mergeEntry=function", "fitFrame=function", "SS.create=function", "R.TABLE="):
            self.assertNotIn(needle, js)
            self.assertEqual(core_text().count(needle), 1, needle)
        if NODE:
            r = subprocess.run(["node", "-"], input=STUB + js, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("core", r.stderr)

    def test_one_write_path_and_known_read_routes(self):
        t = text("editor3d.js")
        self.assertEqual(sorted(set(re.findall(r"H\.mutate\('([^']+)'", t))), ["/api/batch"])
        self.assertEqual(sorted(set(re.findall(r"H\.api\('([^']+)'", t))), ["/api/check", "/api/compile", "/api/materials", "/api/roof-preview", "/api/terrain"])
        app = text("app.js")
        for path in ("/api/batch", "/api/append", "/api/remove"):
            self.assertEqual(re.findall(r"(?<!mutate\()'" + path + "'", app), [], path)


class TestCore(unittest.TestCase):
    def test_core_names_no_page_object(self):
        c = core_text()
        self.assertGreater(len(c), 4000)
        self.assertEqual(CORE_FORBIDDEN.findall(c), [])
        for p in sorted((STATIC / "core").iterdir()):                                      # every file in core/, loaded by the page or not
            self.assertIn(str(p.relative_to(STATIC)), CORE_FILES)
            self.assertEqual(CORE_FORBIDDEN.findall(p.read_text()), [], p.name)

    def test_scan_detects_a_planted_page_call(self):
        self.assertTrue(CORE_FORBIDDEN.search("x=document.getElementById('a')"))
        self.assertTrue(CORE_FORBIDDEN.search("fetch('/api/ops')"))

    @unittest.skipUnless(NODE, "node missing")
    def test_core_runs_alone(self):
        o = core("out.ns=Object.keys(C).sort();out.op=C.ops.opFor('way/1',[1,2],{height_mm:9000},{confidence:'observed'});"
                 "out.merged=C.derive.mergeEntry({height_mm:9000},{levels:4});out.w=typeof globalThis.window;")
        self.assertEqual(o["w"], "undefined")
        for ns in ("derive", "frame", "ops", "refusals", "session"):
            self.assertIn(ns, o["ns"])
        self.assertEqual(o["op"], {"op": "building.set", "target": {"key": "way/1", "fp": [1, 2]}, "set": {"height_mm": 9000}, "confidence": "observed"})
        self.assertEqual(o["merged"], {"levels": 4})


@unittest.skipUnless(NODE, "node missing")
class TestSession(unittest.TestCase):
    def test_one_gesture_is_one_undo_step(self):
        o = core("const s=C.session.create();"
                 "s.commit(function(p){p.a={height_mm:1000};});s.commit(function(p){p.a.height_mm=2000;});"
                 "s.beginGesture();s.pending.a.height_mm=2100;s.pending.a.height_mm=2200;s.pending.a.height_mm=2300;s.endGesture(true);"   # a drag: many samples
                 "out.n=s.undo.length;out.v=[s.pending.a.height_mm];s.undoStep();out.v.push(s.pending.a.height_mm);s.undoStep();out.v.push(s.pending.a.height_mm);"
                 "s.undoStep();out.empty=Object.keys(s.pending).length;out.more=s.undoStep();s.redoStep();s.redoStep();s.redoStep();out.back=s.pending.a.height_mm;out.red=s.redoStep();")
        self.assertEqual((o["n"], o["v"], o["empty"], o["more"], o["back"], o["red"]), (3, [2300, 2000, 1000], 0, False, 2300, False))

    def test_a_click_without_movement_and_a_cancelled_drag_leave_no_step(self):
        o = core("const s=C.session.create();s.commit(function(p){p.a={height_mm:1000};});"
                 "s.beginGesture();s.endGesture(false);out.n1=s.undo.length;"
                 "s.beginGesture();s.pending.a.height_mm=5000;s.cancelGesture();out.n2=s.undo.length;out.v=s.pending.a.height_mm;"
                 "s.commit(function(p){p.b={del:true};});out.redoCleared=(s.undoStep(),s.redo.length===1)&&(s.commit(function(p){p.c={};}),s.redo.length===0);")
        self.assertEqual((o["n1"], o["n2"], o["v"], o["redoCleared"]), (1, 1, 1000, True))

    def test_save_freezes_pending(self):
        o = core("const s=C.session.create();s.commit(function(p){p.a={height_mm:1000};});"
                 "out.b1=s.beginSave();out.b2=s.beginSave();"
                 "out.during=[s.commit(function(p){p.a.height_mm=9;}),s.beginGesture(),s.undoStep(),s.redoStep()];out.v=s.pending.a.height_mm;"
                 "s.endSave(false);out.kept=[s.pending.a.height_mm,s.undo.length,s.saving];"
                 "s.beginSave();s.endSave(true);out.after=[Object.keys(s.pending).length,s.undo.length,s.redo.length,s.saving];")
        self.assertEqual((o["b1"], o["b2"], o["during"], o["v"]), (True, False, [False, False, False, False], 1000))
        self.assertEqual((o["kept"], o["after"]), ([1000, 1, False], [0, 0, 0, False]))

    def test_truth_is_final_only_for_a_shown_compile_of_this_very_log(self):
        """A1 / R5: every combination; 'final' needs: not before, nothing pending, compiled geometry shown, compiled sha == log sha"""
        o = core("out.rows=[];[true,false].forEach(function(before){[0,2].forEach(function(pending){[0,1].forEach(function(saved){[0,1].forEach(function(loose){"
                 "[true,false].forEach(function(shown){['S1','S0',null].forEach(function(csha){[true,false].forEach(function(empty){"
                 "const x={before:before,pending:pending,saved:saved,loose:loose,sha:'S1',compiledSha:csha,compiledShown:shown,logEmpty:empty};"
                 "out.rows.push([x,C.session.truth(x),C.session.truthText(C.session.truth(x),C.session.notCompiled(x),'abcdef0123456789')]);});});});});});});});")
        self.assertEqual(len(o["rows"]), 2 * 2 * 2 * 2 * 2 * 3 * 2)
        for x, kind, txt in o["rows"]:
            want_final = (not x["before"]) and x["pending"] == 0 and x["compiledShown"] and x["compiledSha"] == x["sha"]
            self.assertEqual(kind == "final", want_final, x)
            self.assertEqual("Final" in txt, want_final, (x, txt))
            if x["before"]:
                self.assertEqual(kind, "before")
            if want_final:
                self.assertNotIn("Approximate", txt)
            if kind == "approximate":
                self.assertRegex(txt, r"^Approximate preview\. [1-9]\d* changes? (is|are) not in the compiled world yet$")
            if kind == "base":                       # the release as loaded, an empty log: nothing to approximate, but never called final
                self.assertTrue(x["logEmpty"] and x["pending"] == 0 and not x["before"], x)
                self.assertNotRegex(txt, "Final|Approximate")

    def test_counts_follow_status_and_a_stale_compile_counts_as_saved(self):
        o = core("const saved={k1:{height_mm:1},k2:{walls:{material:'m'}}},pend={k2:{levels:3},k3:{del:true}};"
                 "out.fresh=C.derive.counts(pend,saved,{sha:'S2',compiledSha:'S2'});out.stale=C.derive.counts(pend,saved,{sha:'S3',compiledSha:'S2'});"
                 "out.none=C.derive.counts({},saved,{sha:'S2',compiledSha:'S2'});")
        self.assertEqual(o["fresh"], {"pending": 2, "saved": 0, "compiled": 1})
        self.assertEqual(o["stale"], {"pending": 2, "saved": 1, "compiled": 0})
        self.assertEqual(o["none"], {"pending": 0, "saved": 0, "compiled": 2})

    def test_compile_queue_one_job_and_the_newest_save_replaces_a_waiting_one(self):
        o = core("const q=C.session.queue();out.a=q.request('S1');out.b=q.request('S2');out.c=q.request('S3');out.mid=[q.running,q.waiting];"
                 "out.next=q.finished();out.mid2=[q.running,q.waiting];out.end=q.finished();out.idle=[q.running,q.waiting];out.again=q.request('S4');"
                 "const p=C.session.queue();p.request('S1');p.request('S1');out.same=p.finished();")
        self.assertEqual((o["a"], o["b"], o["c"], o["mid"]), ("S1", None, None, ["S1", "S3"]))          # S2 never runs: S3 replaced it
        self.assertEqual((o["next"], o["mid2"], o["end"], o["idle"], o["again"]), ("S3", ["S3", None], None, [None, None], "S4"))
        self.assertEqual(o["same"], "S1")       # the caller decides whether a waiting request for an already compiled log is still needed

    def test_timeline_is_one_chip_per_change_oldest_first(self):
        o = core("const s=C.session.create();s.commit(function(p){p['way/1']={height_mm:15000};});s.commit(function(p){p['way/1'].walls={material:'o3e.mat.timber'};});"
                 "s.commit(function(p){p['t/9']={del:true};});s.beginGesture();s.pending['way/1'].height_mm=18200;s.endGesture(true);"
                 "const ops=[{id:'a',op:'building.set',target:{key:'way/7'},set:{levels:3}},{id:'b',op:'review-mark',area:{bbox:[0,0,1,1]}}];"
                 "out.stale=C.session.timeline(ops,s.undo,s.pending,{sha:'S2',compiledSha:'S1'});out.fresh=C.session.timeline(ops,[],{},{sha:'S2',compiledSha:'S2'});"
                 "s.undoStep();out.afterUndo=C.session.timeline([],s.undo,s.pending,{}).length;")
        self.assertEqual([c["state"] for c in o["stale"]], ["saved", "saved", "pending", "pending", "pending", "pending"])
        self.assertEqual([c["state"] for c in o["fresh"]], ["compiled", "compiled"])
        self.assertEqual(o["stale"][0]["text"], "way/7: 3 storeys")
        self.assertEqual([c["text"] for c in o["stale"][2:]], ["way/1: height 15.0 m", "way/1: walls timber", "t/9: removed", "way/1: height 18.2 m"])
        self.assertEqual([c.get("key") for c in o["stale"]], ["way/7", None, "way/1", "way/1", "t/9", "way/1"])
        self.assertEqual(o["afterUndo"], 3)


@unittest.skipUnless(NODE, "node missing")
class TestRefusals(unittest.TestCase):
    def test_text_comes_from_the_client_table_by_code(self):
        o = core("out.codes=Object.keys(C.refusals.TABLE);out.m={};['OPS_NOT_EDITABLE','OPS_FOOTPRINT_DEFERRED','OPS_BAD_VALUE','OPS_STALE','OPS_CONFLICT',"
                 "'OPS_WRITE_UNCERTAIN','NETWORK','OPS_OUTSIDE_REGION','OPS_NEIGHBOUR_CHANGED','SOMETHING_NEW',undefined].forEach(function(c){out.m[String(c)]=C.refusals.model(c);});")
        for code, m in o["m"].items():
            self.assertEqual(sorted(m), ["action", "body", "code", "title"], code)
            self.assertTrue(m["title"])
        self.assertEqual(o["m"]["SOMETHING_NEW"]["title"], "That change was refused")
        self.assertEqual(o["m"]["SOMETHING_NEW"]["action"], "copy")
        self.assertEqual(o["m"]["OPS_STALE"]["action"], "reload")
        self.assertEqual(o["m"]["OPS_WRITE_UNCERTAIN"]["action"], "reload")
        self.assertNotEqual(o["m"]["OPS_NOT_EDITABLE"]["title"], o["m"]["SOMETHING_NEW"]["title"])

    def test_a4_privacy_refusal_is_the_generic_sentence_and_nothing_else(self):
        o = core("out.p=['OPS_NOT_ENABLED','UI_REFUSED'].map(function(c){return C.refusals.model(c);});out.g=C.refusals.GENERIC;"
                 "out.fields=Object.keys(C.refusals.model('OPS_NOT_ENABLED')).sort();out.other=Object.keys(C.refusals.model('OPS_BAD_VALUE')).sort();"
                 "out.model=C.refusals.model.toString();")
        from compiler.ops.ui import privacy
        self.assertEqual(o["g"].lower(), privacy.GENERIC_REFUSAL)                          # the same sentence the server uses
        for m in o["p"]:
            self.assertEqual((m["title"], m["body"], m["action"]), (o["g"], "", None))
        self.assertEqual(o["fields"], o["other"])                                          # no extra field a view could style by
        self.assertNotIn("family", o["model"])                                             # the model never hands the family to the view
        css, html = text("app.css"), text("index.html")
        view = view_text()
        self.assertNotRegex(view, r"\.family|GENERIC|OPS_NOT_ENABLED|UI_REFUSED")           # the view cannot branch on the privacy case
        self.assertNotRegex(css + html, r"(?i)priva|denied|deny|protected|locked")           # no style or markup hook for it either
        self.assertNotRegex(view, r"(?i)denylist|private zone|protected")


if __name__ == "__main__":
    unittest.main()
