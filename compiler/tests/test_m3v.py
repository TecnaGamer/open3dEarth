"""M3-V tests: vegetation/pole detection, instance placement, PHYSICAL proxies through the exact gate, the instance table
contract (o3e.instances v1), the asset store, the material table and the release check (compiler/real/DESIGN_M3V.md).
Synthetic only; delivered releases are checked by compiler/real/assets/check.py and measured by tools/m3v/.
Run: <venv python> -I -B -m unittest compiler.tests.test_m3v
"""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.observations import Kind, Provenance
from compiler.ownership_exact import validate
from compiler.real import materials as M
from compiler.real import products_real
from compiler.real.assets import canopy as C
from compiler.real.assets import check as CK
from compiler.real.assets import instances as I
from compiler.real.assets import library as L
from compiler.tests import fixtures_rca as F


# ---- detection ------------------------------------------------------------------------------------------------------
def _scene_chm():
    n, res = 120, 500
    g = C.Grid(0, n * res, res, n, n)
    yy, xx = np.mgrid[0:n, 0:n]
    cx = (xx + 0.5) * 0.5
    cy = (n - yy - 0.5) * 0.5
    chm = np.zeros((n, n))
    for (x0, y0, h, r) in ((12.0, 12.0, 12.0, 3.5), (26.0, 12.0, 9.0, 3.0)):
        d2 = (cx - x0) ** 2 + (cy - y0) ** 2
        chm = np.maximum(chm, np.where(d2 < r * r, h - 0.4 * d2 / r, 0))
    chm[(cx > 35) & (cx < 47) & (cy > 35) & (cy < 47)] = 6.0           # flat block 144 m^2 (structure)
    pr, pc = int(n - 1 - (30.0 // 0.5)), int(10.0 // 0.5)               # pole at (10.25, 30.25), 8 m
    chm[pr, pc] = 8.0
    return np.rint(chm * 1000).astype(np.int64), g


class TestDetect(unittest.TestCase):
    def test_trees_pole_flat(self):
        chm, g = _scene_chm()
        out = C.detect(chm, np.ones_like(chm, bool), g, C.DetectParams(), poles=True, flat_filter=True)
        trees = [t for t in out["trees"] if t["class"] == "tree"]
        poles = [t for t in out["trees"] if t["class"] == "pole"]
        self.assertEqual(len(trees), 2, out)
        self.assertEqual(len(poles), 1)
        self.assertEqual(out["stats"]["rejected_flat"], 1)
        got = sorted((t["x_mm"], t["y_mm"], t["height_mm"]) for t in trees)
        for (x, y, h), (x0, y0, h0) in zip(got, ((12000, 12000, 12000), (26000, 12000, 9000))):
            self.assertLessEqual(abs(x - x0), 500)
            self.assertLessEqual(abs(y - y0), 500)
            self.assertLessEqual(abs(h - h0), 100)
        self.assertEqual((poles[0]["x_mm"], poles[0]["y_mm"], poles[0]["height_mm"]), (10250, 30250, 8000))

    def test_flat_filter_off_keeps_block(self):
        """Fail-first: without the DOM flat-structure rule the block becomes a 'tree' (the rule is what removes it)."""
        chm, g = _scene_chm()
        out = C.detect(chm, np.ones_like(chm, bool), g, C.DetectParams(), poles=True, flat_filter=False)
        self.assertEqual(sum(t["class"] == "tree" for t in out["trees"]), 3)

    def test_deterministic_and_invalid_cells(self):
        chm, g = _scene_chm()
        v = np.ones_like(chm, bool)
        a = C.detect(chm, v, g, C.DetectParams(), True, True)
        b = C.detect(chm.copy(), v.copy(), g, C.DetectParams(), True, True)
        self.assertEqual(canon.canonical_bytes(a), canon.canonical_bytes(b))
        v[:, :60] = False                                     # no data on the west half: nothing detected there
        c = C.detect(chm, v, g, C.DetectParams(), True, True)
        self.assertTrue(all(t["x_mm"] >= 30000 for t in c["trees"]))

    def test_void_fill_bounded(self):
        z = np.zeros((10, 10), np.int64)
        v = np.zeros((10, 10), bool)
        v[:, 0] = True
        z[:, 0] = 1000
        f, fv = C.fill_voids(z, v, 3)
        self.assertTrue(fv[:, :4].all() and not fv[:, 4:].any())
        self.assertTrue((f[:, :4] == 1000).all())


# ---- placement ------------------------------------------------------------------------------------------------------
def _rect(x0, y0, x1, y1, z):
    v = np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], float)
    return v, np.array([(0, 1, 2), (0, 2, 3)], np.int64)


def _sf(cls, key, rect, attrs):
    from compiler.real.scene import SceneFeature
    v, t = _rect(*rect)
    prov = Provenance("test.src", "v", "v", "r", "CC0-1.0", "a", ("x@1",), ("o3e.synthetic-fixture@1",))
    return SceneFeature("test.src", key, cls, Kind.OBSERVED, v, t, attrs, prov)


def _ground_scene():
    return [_sf("terrain", "t", (0, 0, 60, 60, 2.0), {"material": "grass"}),
            _sf("road", "r", (10, 0, 16, 60, 2.0), {"material": "asphalt", "bgt_level": 0}),
            _sf("road", "deck", (20, 0, 25, 60, 8.0), {"material": "asphalt", "bgt_level": 1}),
            _sf("road", "tun", (40, 0, 45, 25, -6.0), {"material": "asphalt", "bgt_level": -1}),
            _sf("building", "b", (30, 30, 40, 40, 12.0), {"material": "building"}),
            _sf("water", "w", (0, 30, 5, 40, 0.0), {"material": "water"})]


class TestPlacement(unittest.TestCase):
    def test_site_reasons(self):
        # toy: the terrain square underlies everything in plan, so the road is listed first (scene order decides)
        G = I.Ground([_ground_scene()[i] for i in (1, 2, 3, 4, 5, 0)])
        cases = {(5, 5): None, (13, 5): "on_carriageway", (35, 35): "on_or_near_building",
                 (29.6, 35): "on_or_near_building", (22, 10): "on_or_near_road", (2, 35): "on_water",
                 (42, 10): None, (70, 70): "no_level0_ground"}
        for (x, y), want in cases.items():
            gf, z, why = I._site(G, x, y, 0.2)
            self.assertEqual(why, want, (x, y))
            if want is None:
                self.assertAlmostEqual(z, 2.0)

    def test_prism_orientation(self):
        v, t = I.prism_xyz(1.0, 2.0, -0.5, 3.0, 0.2)
        tri = v[t]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        c = tri.mean(1)
        walls, cap = slice(0, 16), slice(16, 24)
        out = (c[walls, :2] - [1.0, 2.0])
        self.assertTrue((np.einsum("ij,ij->i", n[walls, :2], out) > 0).all())
        self.assertTrue((n[cap, 2] > 0).all())


class TestProxyGate(unittest.TestCase):
    """PHYSICAL proxies are judged by the unchanged exact gate on integer quanta."""
    def _claims(self, z1):
        ground = F.claim_m("g", "terrain", F.cells(0, 0, 10, 10, 4))
        v, t = I.prism_xyz(5.1, 4.9, -0.5, z1, 0.18)
        return [ground, F.claim_m("tree", "tree", v[t])]

    def test_trunk_on_ground_ok(self):
        self.assertEqual(validate(self._claims(3.0), [], F.FRAME)["status"], "OK")

    def test_cap_coincident_with_ground_fails(self):
        """Deliberately invalid fixture: a proxy cap 20 mm above the ground (< T = 50 mm) is DOUBLE_OWNERSHIP."""
        rep = validate(self._claims(0.02), [], F.FRAME)
        self.assertNotEqual(rep["status"], "OK")


# ---- instance table / assets / materials / release check -------------------------------------------------------------
def _tree_record(fid, x, y, h=12000, crown=6000, kind="INFERRED", ev=None):
    frame = F.FRAME
    v, t = I.prism_xyz(x, y, -0.5, I.proxy_height_mm(h) / 1000, I.trunk_diameter_mm(h, crown) / 2000)
    pq = frame.local_to_ecef_q(v)
    aq = frame.local_to_ecef_q(np.array([[x, y, 0.0]]))[0]
    form = I.crown_form(h, crown)
    ev = ev or {"existence": "OBSERVED", "position": "OBSERVED", "height": "OBSERVED", "crown_diameter": "OBSERVED",
                "crown_form": "INFERRED", "trunk_diameter": "INFERRED", "species_class": "UNKNOWN",
                "leaf_type": "UNKNOWN", "seasonal_trait": "UNKNOWN", "yaw": "PROCEDURAL", "seed": "PROCEDURAL"}
    attrs = {"asset": "tree_broadleaf_" + form, "asset_id": L.library()["tree_broadleaf_" + form][0],
             "anchor_qx": int(aq[0]), "anchor_qy": int(aq[1]), "anchor_qz": int(aq[2]), "height_mm": h,
             "crown_diameter_mm": crown, "seed": 12345, "yaw_mdeg": 9000, "evidence": I.evidence_str(ev),
             "material": "bark", "content_class": "PHYSICAL"}       # M3-V2 contract: content class is explicit
    return {"schema": "o3e.feature", "schema_version": 1, "feature_id": fid, "class": "tree", "kind": kind,
            "frame": canon.digest_obj(frame.to_record()), "observations": ["obs:" + fid],
            "external_keys": [["test.src", fid]], "attributes": sorted([k, v] for k, v in attrs.items()),
            "assertions": [["footprint", "OBSERVED"], ["height", "OBSERVED"], ["surface", "INFERRED"]],
            "positions_q": pq.ravel().tolist(), "triangles": t.ravel().tolist()}


def _parsed(r):
    d = dict(r)
    d["positions_q"] = np.array(r["positions_q"], np.int64).reshape(-1, 3)
    d["triangles"] = np.array(r["triangles"], np.int64).reshape(-1, 3)
    return d


class TestInstanceTable(unittest.TestCase):
    def setUp(self):
        self.recs = [_parsed(_tree_record("F2", 3.0, 4.0)), _parsed(_tree_record("F1", 8.0, 1.0, 9000, 2500))]
        self.fr = F.FRAME.to_record()

    def test_roundtrip_deterministic(self):
        rows = I.instance_rows(self.recs)
        self.assertEqual([r["feature_id"] for r in rows], ["F1", "F2"])
        self.assertEqual(rows[0]["asset_id"], L.library()["tree_broadleaf_columnar"][0])
        b1 = pf.instances_arrow(rows, self.fr, L.asset_index())
        b2 = pf.instances_arrow(list(reversed(rows)), self.fr, L.asset_index())
        self.assertEqual(b1, b2)
        back = pf.read_instances_arrow(b1)
        self.assertEqual(back["rows"], rows)
        self.assertEqual(back["frame_record"], self.fr)

    def test_fail_closed(self):
        rows = I.instance_rows(self.recs)
        b = pf.instances_arrow(rows, self.fr, L.asset_index())
        for bad in (b[:-10], b"XRROW1" + b[6:], b + b"\0"):
            with self.assertRaises(pf.ProductFormatError):
                pf.read_instances_arrow(bad)
        with self.assertRaises(pf.ProductFormatError):
            pf.instances_arrow(rows + [dict(rows[0])], self.fr, L.asset_index())
        with self.assertRaises(pf.ProductFormatError):
            pf.instances_arrow([dict(rows[0], asset_id="sha256:00")], self.fr, L.asset_index())
        old = pf.INSTANCES_VERSION
        try:
            pf.INSTANCES_VERSION = 2
            b2 = pf.instances_arrow(rows, self.fr, L.asset_index())
        finally:
            pf.INSTANCES_VERSION = old
        with self.assertRaises(pf.ProductFormatError):
            pf.read_instances_arrow(b2)


class TestLibraryMaterials(unittest.TestCase):
    def test_library_content_addressed(self):
        a = L._build()
        b = L._build()
        self.assertEqual({k: v[0] for k, v in a.items()}, {k: v[0] for k, v in b.items()})
        self.assertEqual(len({v[0] for v in a.values()}), len(a))
        for _, (aid, rec, raw) in a.items():
            self.assertEqual(aid, "sha256:" + hashlib.sha256(raw).hexdigest())
            self.assertEqual(rec["content_class"], "VISUAL-ONLY")
        self.assertEqual(L.assets_glb(), L.assets_glb())
        g = CK._glb_json(L.assets_glb())
        self.assertEqual(sorted(n["name"] for n in g["nodes"]), sorted(v[0] for v in a.values()))

    def test_palette_physics_consistent_with_table(self):
        tab = {m["id"]: m for m in M.table()}
        for k in products_real.PALETTE:
            mid, rule, ev = M.assign("x", k)
            self.assertIn(mid, tab, k)
            if k in products_real.PHYSICS:
                self.assertEqual(products_real.PHYSICS[k], tab[mid]["physics_class"], k)
        with self.assertRaises(KeyError):
            M.assign("road", "unobtainium")
        self.assertEqual(M.assign("road", "")[2], "DEFAULT")
        self.assertEqual(M.assign("mystery", "")[0], None)


class TestBuildGroup(unittest.TestCase):
    def test_optional_group_all_or_none(self):
        from compiler.build import OPTIONAL_RELEASE_FILES, RELEASE_FILES, _problems_manifest

        def man(names):
            return {"schema": "o3e.manifest", "products": {n: {"digest": "sha256:0", "size": 1} for n in names},
                    "identity": {"ledger": {"digest": "sha256:0", "size": 1}}}
        self.assertEqual(_problems_manifest(man(RELEASE_FILES)), [])
        self.assertEqual(_problems_manifest(man(RELEASE_FILES + OPTIONAL_RELEASE_FILES)), [])
        self.assertTrue(_problems_manifest(man(RELEASE_FILES + OPTIONAL_RELEASE_FILES[:1])))


class TestReleaseCheck(unittest.TestCase):
    """The M3-V check accepts a consistent mini release and detects deliberately invalid ones."""
    def _release(self, d: Path, tamper=None):
        recs = [_tree_record("F1", 3.0, 4.0), _tree_record("F2", 8.0, 1.0, 9000, 2500)]
        if tamper == "evidence":
            recs[1] = _tree_record("F2", 8.0, 1.0, 9000, 2500, ev={"height": "OBSERVED"})
        if tamper == "kind":
            recs[1] = _tree_record("F2", 8.0, 1.0, 9000, 2500, kind="PROCEDURAL")
        blobs = [canon.canonical_bytes(r) for r in recs]
        fr = F.FRAME.to_record()
        parsed = [_parsed(r) for r in recs]
        rows = I.instance_rows(parsed)
        if tamper == "anchor":
            rows[0] = dict(rows[0], anchor_q=[rows[0]["anchor_q"][0] + 4096] + rows[0]["anchor_q"][1:])
        files = {"features.arrow": pf.features_arrow(blobs, fr),
                 "collision.o3col": products_real.collision_o3col(parsed, F.FRAME),
                 "instances.arrow": pf.instances_arrow(rows, fr, L.asset_index()),
                 "assets.glb": L.assets_glb(), "materials.json": M.materials_doc(parsed)}
        for n, b in files.items():
            (d / n).write_bytes(b)
        man = {"frame": {"record": fr}, "products": {n: {"digest": "sha256:" + hashlib.sha256(b).hexdigest(),
                                                         "size": len(b)} for n, b in files.items()}}
        (d / "manifest.json").write_text(json.dumps(man))
        return d

    def test_consistent_passes_and_tampering_detected(self):
        import os
        base = os.environ.get("O3E_TEST_TMP")
        with tempfile.TemporaryDirectory(dir=base) as td:
            for tamper, want in ((None, "PASS"), ("anchor", "FAIL"), ("evidence", "FAIL"), ("kind", "FAIL")):
                d = Path(td) / str(tamper)
                d.mkdir()
                res = CK.check_release(self._release(d, tamper))
                self.assertEqual(res["status"], want, (tamper, res))


if __name__ == "__main__":
    unittest.main()
