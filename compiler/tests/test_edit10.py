"""EDIT-10: opt-in painting of material.set attributes in the visual export + the /api/compile job route (toy region only).
Run: <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit10.py   (heavy: compiles; under nice, one at a time)"""
import json
import struct
import time
import unittest
from pathlib import Path

from compiler.ops import api, cli
from compiler.real import pipeline_real as PR
from compiler.tests.test_edit9 import M, mop
from compiler.tests.test_ops import A
from compiler.tests.test_ui1 import Base as UIBase


def load_glb(p):
    b = Path(p).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    return json.loads(b[20:20 + n]), b[28 + n:]


def semantic(g, bn):
    """node name -> (extras without paint, [(material json, mode, attribute bytes, index bytes)]): independent of accessor numbering"""
    def acc(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        return (a["count"], a["type"], bn[v["byteOffset"]:v["byteOffset"] + v["byteLength"]])
    out = {}
    for n in g["nodes"]:
        ex = {k: v for k, v in n["extras"].items() if k != "paint"}
        prims = [(json.dumps(g["materials"][p["material"]], sort_keys=True), p["mode"],
                  {k: acc(v) for k, v in p["attributes"].items()}, acc(p["indices"]) if "indices" in p else None)
                 for p in g["meshes"][n["mesh"]]["primitives"]]
        out[n["name"]] = (json.dumps(ex, sort_keys=True), prims)
    return out


class TestPaint(UIBase):
    def compile_with(self, ops, paint, tag):
        lay = self.layer()
        for o in ops:
            api.append_op(lay, o)
        region, side, _ = cli.pin_region(json.loads(self.region_path.read_bytes()), lay, self.root)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        if paint:
            region["visual"] = {"paint_materials": True}
        rp = self.root / "toy" / f"{tag}.region.json"
        rp.write_text(json.dumps(region, sort_keys=True))
        res = PR.compile_region(rp, self.root / f"out_{tag}", self.root)
        return Path(res["release_dir"]) / "visual.glb"

    def test_paint_is_opt_in_and_touches_only_targeted_buildings(self):
        ops = [mop("m1", part="walls", set={"material": "o3e.mat.masonry", "tint_srgb": "#ffcc99"}), mop("m2", part="roof", set={"tint_srgb": "#334455"})]
        off = self.compile_with(ops, False, "poff")
        on = self.compile_with(ops, True, "pon")
        base = load_glb(off)
        # flag off: attributes are carried but nothing is painted (every primitive uses a release palette material)
        self.assertTrue(all(not m["name"].startswith("paint|") for m in base[0]["materials"]))
        a, b = semantic(*base), semantic(*load_glb(on))
        self.assertEqual(list(a), list(b))
        diff = [k for k in a if a[k] != b[k]]
        self.assertEqual(len(diff), 1, diff)                    # only way/101
        g, _ = load_glb(on)
        node = next(n for n in g["nodes"] if n["name"] == diff[0])
        self.assertEqual(node["extras"]["key"], "way/101")
        mats = [g["materials"][p["material"]] for p in g["meshes"][node["mesh"]]["primitives"]]
        self.assertEqual(len(mats), 2)
        self.assertEqual({m["extras"]["o3e_material"] for m in mats}, {"o3e.mat.masonry", ""})
        walls = next(m for m in mats if m["extras"]["o3e_material"])
        # palette factor x tint, linear
        pm = cli.S.palette()["o3e.mat.masonry"]["pbr"]["base_color_factor_ppm"]
        lin = lambda h: ((int(h, 16) / 255.0 + 0.055) / 1.055) ** 2.4
        self.assertAlmostEqual(walls["pbrMetallicRoughness"]["baseColorFactor"][0], pm[0] / 1e6 * lin("ff"), places=5)
        self.assertAlmostEqual(walls["pbrMetallicRoughness"]["baseColorFactor"][1], pm[1] / 1e6 * lin("cc"), places=5)

    def test_no_edits_means_paint_flag_changes_nothing(self):
        a = semantic(*load_glb(self.compile_with([], False, "pn0")))
        b = semantic(*load_glb(self.compile_with([], True, "pn1")))
        self.assertEqual(a, b)


class TestCompileRoute(UIBase):
    def wait(self, s, secs=300):
        t0 = time.time()
        while time.time() - t0 < secs:
            st, j, *_ = self.req(s, "GET", "/api/compile")
            if j["job"] and j["job"]["status"] != "running":
                return j["job"]
            time.sleep(0.5)
        self.fail("compile job did not finish")

    def test_job_lifecycle_and_writes_only_inside_out(self):
        lay = self.layer()
        s = self.start(lay)
        sess_before = self.req(s, "GET", "/api/session")[1]
        self.assertTrue(sess_before["compile"]["enabled"])
        self.assertIsNone(sess_before["compiled_sha"])
        self.assertEqual(self.req(s, "GET", "/api/compiled-glb")[0], 404)
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(M, id="m1", target={"key": "way/101"}, intent="style")]})
        self.assertEqual(st, 200, j)
        outside = lambda: sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                                 if not str(p.relative_to(self.root)).startswith(("out_base", "private")) and p != lay
                                 and not str(p.relative_to(self.root)).startswith("toy/l"))
        before = outside()
        sha = self.req(s, "GET", "/api/ops")[1]["sha256"]
        st, j, *_ = self.req(s, "POST", "/api/compile", {})
        self.assertEqual((st, j["job"]["status"], j["job"]["layer_sha"]), (200, "running", sha))
        st2, j2, *_ = self.req(s, "POST", "/api/compile", {})         # one job at a time
        self.assertEqual(st2, 409, j2)
        self.assertEqual(self.req(s, "GET", "/api/session")[0], 200)  # the UI is not blocked while it runs
        job = self.wait(s)
        self.assertEqual(job["status"], "done", job)
        self.assertEqual(job["layer_sha"], sha)
        self.assertEqual(self.req(s, "GET", "/api/compiled-glb")[0], 404)                 # EDIT-15 13: only for the job the page names
        self.assertEqual(self.req(s, "GET", "/api/compiled-glb?job=" + "0" * 16)[0], 404)
        st, _, raw, r = self.req(s, "GET", "/api/compiled-glb?job=" + job["id"])
        self.assertEqual((st, raw[:4], r.getheader("X-O3E-Layer-Sha")), (200, b"glTF", sha))
        g = json.loads(raw[20:20 + struct.unpack("<I", raw[12:16])[0]])
        self.assertTrue(any(m["name"].startswith("paint|") for m in g["materials"]))
        self.assertEqual(self.req(s, "GET", "/api/session")[1]["compiled_sha"], sha)
        # nothing written outside --out (and the layer itself)
        self.assertEqual(outside(), before)
        # a later edit makes the compiled state stale: compiled_sha no longer equals the layer sha
        self.req(s, "POST", "/api/batch", {"ops": [dict(M, id="m2", target={"key": "way/102"}, intent="style")]})
        self.assertNotEqual(self.req(s, "GET", "/api/ops")[1]["sha256"], self.req(s, "GET", "/api/session")[1]["compiled_sha"])

    def test_bad_requests(self):
        s = self.start()
        self.assertEqual(self.req(s, "POST", "/api/compile", {"x": 1})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/compile", {}, token=False)[0], 403)
        self.assertEqual(self.req(s, "GET", "/api/compile", token=False)[0], 403)

    def test_failed_compile_is_reported_not_raised(self):
        lay = self.layer()
        s = self.start(lay)
        s.jobs.region = dict(s.region, inputs=dict(s.region["inputs"], broken={"path": "nope.bin", "source_id": "x", "kind": "osm", "sha256": "sha256:0"}))
        st, j, *_ = self.req(s, "POST", "/api/compile", {})
        self.assertEqual(st, 200, j)
        job = self.wait(s)
        self.assertEqual(job["status"], "failed")
        self.assertTrue(job["message"])
        st, j, *_ = self.req(s, "POST", "/api/compile", {})           # a failed job does not block the next
        self.assertEqual(st, 200)
        self.wait(s)


if __name__ == "__main__":
    unittest.main()

