"""EDIT-8 (3D editor M0/M1): batch write path, static scans, pure editor helpers (node). Toy region only.
Run: <venv python> -B -m unittest compiler.tests.test_editor3d"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from compiler.ops import api
from compiler.ops import schema as S
from compiler.ops.ui import server
from compiler.tests.test_ui1 import Base

STATIC = Path(server.__file__).resolve().parent / "static"


def editor_scripts():
    """the editor's own script files in the order the page loads them: every local <script> of index.html before app.js (EDIT-30: the
    DOM-free core is static/core/*.js, then the facade editor3d.js). Read from index.html, so tests evaluate what the page evaluates."""
    srcs = [s for s in re.findall(r'<script src="/([^"?]+)', (STATIC / "index.html").read_text()) if not s.startswith("vendor/")]
    assert srcs[-2:] == ["editor3d.js", "app.js"] and len(srcs) > 2 and all(s.startswith("core/") for s in srcs[:-2]), srcs
    return srcs[:-1]


def editor_bundle():
    return "\n;".join((STATIC / s).read_text() for s in editor_scripts())
ENGINE_TOKENS = re.compile(r"beamng|unreal|unity|godot|\.dae\b|\.material\.json|BeamNG", re.I)
OP1 = {"op": "building.set", "target": {"key": "way/101"}, "set": {"height_mm": 15000}, "intent": "correct", "confidence": "observed"}
OP2 = {"op": "building.set", "target": {"key": "way/103"}, "set": {"roof_colour": "#aa5522"}, "confidence": "observed"}


class TestBatch(Base):
    def test_batch_equals_sequential_bytes(self):
        a, b = self.layer(), self.layer()
        s1, s2 = self.start(a), self.start(b)
        st, j, *_ = self.req(s1, "POST", "/api/batch", {"ops": [dict(OP1, id="x1"), dict(OP2, id="x2")]})
        self.assertEqual((st, j["status"], j["added"]), (200, "OK", 2))
        for i, o in (("x1", OP1), ("x2", OP2)):
            self.assertEqual(self.req(s2, "POST", "/api/append", dict(o, id=i))[0], 200)
        self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_batch_is_all_or_none(self):
        lay = self.layer()
        s = self.start(lay)
        before = lay.read_bytes()
        bad = dict(OP2, id="x2", set={"height_mm": 1})          # below the schema minimum
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(OP1, id="x1"), bad]})
        self.assertEqual(st, 400)
        self.assertEqual(lay.read_bytes(), before)

    def test_batch_stale_and_limits_and_author(self):
        lay = self.layer()
        s = self.start(lay)
        before = lay.read_bytes()
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(OP1, id="x1")], "base_sha": "0" * 64})
        self.assertEqual((st, j["code"]), (409, "OPS_STALE"))
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": []})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [dict(OP1, id="x%d" % i) for i in range(51)]})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [dict(OP1, id="x1", author="mallory")]})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [dict(OP1, id="x1")]}, token=False)[0], 403)
        self.assertEqual(lay.read_bytes(), before)

    def test_batch_footprint_op_still_refused_and_no_stale_ticket_reference(self):
        s = self.start()
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [{"op": "building.delete", "target": {"key": "way/101"}}]})
        self.assertEqual((st, j["code"]), (400, "OPS_FOOTPRINT_DEFERRED"))
        self.assertNotIn("EDIT-6", json.dumps(self.req(s, "GET", "/api/session")[1]))

    def test_materials_route_and_static(self):
        s = self.start()
        st, j, *_ = self.req(s, "GET", "/api/materials")
        self.assertEqual(st, 200)
        self.assertNotIn("assignments", j)
        st, _, raw, _ = self.req(s, "GET", "/editor3d.js")
        self.assertEqual(st, 200)
        self.assertEqual(self.req(s, "GET", "/editor3d.js", token=False)[0], 403)


class TestStatic(unittest.TestCase):
    def test_no_engine_names_in_editor_files(self):
        for n in ("editor3d.js", "app.js", "index.html", "app.css"):
            self.assertIsNone(ENGINE_TOKENS.search((STATIC / n).read_text()), n)

    def test_editor_never_writes_files(self):
        t = (STATIC / "editor3d.js").read_text()
        self.assertNotRegex(t, r"localStorage|indexedDB|showSaveFilePicker|createObjectURL")
        self.assertEqual(sorted(set(re.findall(r"H\.api\('([^']+)'", t))), ["/api/check", "/api/compile", "/api/materials", "/api/roof-preview", "/api/terrain"])  # EDIT-32: read-only ground grid; EDIT-12: read-only roof preview route; EDIT-19: writes go only through H.mutate (the one reconciliation path)
        self.assertEqual(sorted(set(re.findall(r"H\.mutate\('([^']+)'", t))), ["/api/batch"])

    def test_footprint_button_stays_disabled(self):
        self.assertRegex((STATIC / "index.html").read_text(), r'id="fp-deferred" disabled')

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_pure_helpers(self):
        js = editor_bundle()
        prog = ("global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};"
                + js + ";const E=window.O3E_EDITOR;const r={l:E.levelsFromHeight(9000),s:E.snap(1234,100),c:[E.clampHeight(1),E.clampHeight(9e9)],"
                "o:E.opsFromPending({'way/2':{levels:3,roof_colour:'#aa5522'},'way/1':{height_mm:9000}},{confidence:'observed'},{'way/1':{geom:{fp:[1,2]}}})};"
                "console.log(JSON.stringify(r))")
        out = json.loads(subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout)
        self.assertEqual((out["l"], out["s"], out["c"]), (3, 1200, [500, 500000]))
        self.assertEqual([o["target"]["key"] for o in out["o"]], ["way/1", "way/2"])
        self.assertEqual(out["o"][0]["target"]["fp"], [1, 2])
        self.assertEqual(out["o"][1]["set"], {"levels": 3, "roof_colour": "#aa5522"})


if __name__ == "__main__":
    unittest.main()
