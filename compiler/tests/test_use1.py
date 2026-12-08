"""USE-1 tests: the `use` fact (building use as place-independent categories) and its BAG producer
(compiler/adapters/beamng/DESIGN.md 15.5). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_use1.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools" / "acquire")]

from beamng import facade as FA  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

FIDS = ("f-bld-gable", "f-bld-low", "f-bld-step", "f-bld-tall")
DRESSED = ("bare_curtain", "bare_net", "bare_net2")     # window dressing that reads as a home


def use(main, *also):
    return fact({"main": main, **({"also": list(also)} if also else {})}, "OPEN", "register (test)")


def eager():
    """Every family draws balconies and shops, and a non-modern wooden door: what a use fact must be able to undo."""
    return mock.patch.dict(FA.FAMILIES, {k: dict(v, balcony=1.0, shop=1.0) for k, v in FA.FAMILIES.items()})


def elements(fac, fid, *types):
    return [e for w in fac.layouts[fid]["walls"] for e in w["elements"] if e["type"] in types]


class Use1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="use1_", dir=base))
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        with eager():
            cls.base = run(cls.rel)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def obs(self, facts):
        with eager():
            return run(self.rel, obs_doc(self.frame, facts))

    def all_use(self, main, *also, **more):
        return self.obs({f: dict({"use": use(main, *also)}, **more) for f in FIDS})

    def total(self, fac, *types):
        return sum(len(elements(fac, f, *types)) for f in FIDS)

    def test_fixture_draws_what_use_removes(self):
        self.assertGreater(self.total(self.base, "balcony"), 0)
        self.assertGreater(self.total(self.base, "shop"), 0)
        dressed = [e for f in FIDS for e in elements(self.base, f, "window") if e["glass"] in DRESSED]
        self.assertTrue(dressed)

    def test_non_residential_use_alone(self):
        for main in ("office", "education", "healthcare", "industrial", "lodging", "sport", "other"):
            with self.subTest(main=main):
                fac = self.all_use(main)
                self.assertEqual(self.total(fac, "balcony", "balcony_door", "shop", "shop_door", "awning"), 0)
                self.assertGreater(self.total(fac, "window"), 0)
                self.assertGreater(self.total(fac, "door"), 0)
                self.assertFalse([e["glass"] for f in FIDS for e in elements(fac, f, "window")
                                  if e["glass"] in DRESSED])
                glazed = []
                for f in FIDS:
                    info = fac.report["buildings"][f]
                    self.assertEqual(info["observed"]["use"]["value"], {"main": main})
                    self.assertEqual(info["use"], {"value": "no shop", "source": "register (test)"})
                    if main not in ("industrial", "other") and info["family"]["value"] != "masonry_old":
                        glazed += [e["material"] for e in elements(fac, f, "door")]
                if main not in ("industrial", "other"):
                    self.assertTrue(glazed)
                    self.assertEqual(set(glazed), {"door_glass_alu"})
                self.assertEqual(T10.edge_violations(fac.elements), [])

    def test_residential_keeps_balconies_and_drops_unregistered_shops(self):
        fac = self.all_use("residential")
        self.assertGreater(self.total(fac, "balcony"), 0)
        self.assertEqual(self.total(fac, "shop", "shop_door", "awning"), 0)

    def test_retail_gets_a_shop_floor(self):
        fac = self.all_use("residential", "retail")
        self.assertGreater(self.total(fac, "shop"), 0)
        self.assertGreater(self.total(fac, "balcony"), 0)
        fac = self.all_use("retail")
        self.assertGreater(self.total(fac, "shop"), 0)
        self.assertEqual(self.total(fac, "balcony"), 0)

    def test_assembly_and_commercial_leave_the_shop_draw(self):
        for main in ("assembly", "commercial"):
            with self.subTest(main=main):
                fac = self.all_use(main)
                self.assertGreater(self.total(fac, "shop"), 0)
                self.assertEqual(self.total(fac, "balcony"), 0)
                self.assertIn("as drawn", fac.report["buildings"]["f-bld-tall"]["use"]["source"])

    def test_observed_facts_win(self):
        fac = self.all_use("office", shop=fact(True, "OPEN", "seen (test)"),
                           balconies=fact({"kind": "slab"}, "OPEN", "seen (test)"))
        self.assertGreater(self.total(fac, "shop"), 0)
        self.assertGreater(self.total(fac, "balcony"), 0)
        self.assertEqual(fac.report["buildings"]["f-bld-tall"]["use"]["source"], "seen (test)")
        fac = self.all_use("retail", shop=fact(False, "OPEN", "seen (test)"))
        self.assertEqual(self.total(fac, "shop", "shop_door"), 0)

    def test_family_redraw_does_not_bring_balconies_back(self):
        fac = self.all_use("office", construction_year=fact(2001, "OPEN", "register (test)"))
        self.assertEqual(self.total(fac, "balcony"), 0)

    def test_no_use_fact_changes_nothing_and_use_makes_no_draw(self):
        other = {"wall": fact({"material": "brick"}), "frame": fact("light")}
        a = self.obs({"f-bld-tall": other})
        b = self.obs({"f-bld-tall": other, "f-bld-low": {"use": use("office")}})
        for f in FIDS:
            if f != "f-bld-low":
                self.assertEqual(a.layouts[f], b.layouts[f])
        c = self.obs({"f-bld-tall": dict(other, use=use("office"))})
        self.assertEqual(a.layouts["f-bld-tall"]["wall_material"], c.layouts["f-bld-tall"]["wall_material"])
        self.assertEqual(a.report["buildings"]["f-bld-tall"]["frame"], c.report["buildings"]["f-bld-tall"]["frame"])

    def test_bad_values_fail_closed(self):
        bad = ("office", {}, {"main": "woonfunctie"}, {"main": "office", "also": []}, {"main": "office", "also": "retail"},
               {"main": "office", "also": ["office"]}, {"main": "office", "also": ["retail", "retail"]},
               {"main": "office", "also": ["x"]}, {"main": "office", "share": 1}, {"main": ["office"]},
               {"also": ["office"]}, {"main": "office", "also": [["retail"]]}, None, True)
        for v in bad:
            with self.subTest(v=v), self.assertRaises(ValueError):
                FA.load_observations(obs_doc(self.frame, {"f-bld-low": {"use": fact(v, "OPEN")}}), self.frame)

    def test_licence_class(self):
        doc = obs_doc(self.frame, {"f-bld-low": {"use": use("office")}})
        out, rep = FA.load_observations(doc, self.frame, open_only=True)
        self.assertEqual(rep["facts_kept"], {"OPEN": 1})
        self.assertEqual(out["f-bld-low"]["use"]["licence_class"], "OPEN")


PAND = ("0000100000000001", "0000100000000002", "0000100000000003")


def unit(n, pand, doel, area, status="Verblijfsobject in gebruik"):
    return {"id": f"u{n}", "properties": {"identificatie": f"{n:016d}", "status": status, "gebruiksdoel": doel,
                                          "oppervlakte": area, "pand.href": [f"https://x/pand/items/p{pand}"]}}


class Producer(unittest.TestCase):
    def setUp(self):
        import bag_use
        self.B = bag_use
        self.pands = [{"id": f"p{i}", "properties": {"identificatie": p}} for i, p in enumerate(PAND)]
        self.units = [unit(1, 0, "kantoorfunctie", 900), unit(2, 0, "woonfunctie", 100),
                      unit(3, 1, "woonfunctie", 80), unit(4, 1, "woonfunctie", 80), unit(5, 1, "winkelfunctie", 100),
                      unit(6, 2, "winkelfunctie", 500, "Verblijfsobject ingetrokken")]

    def test_categories_and_main(self):
        uses, stats = self.B.pand_uses(self.pands, self.units)
        self.assertEqual(self.B.use_value(uses[PAND[0]]), {"main": "office", "also": ["residential"]})
        self.assertEqual(self.B.use_value(uses[PAND[1]]), {"main": "residential", "also": ["retail"]})
        self.assertNotIn(PAND[2], uses)
        self.assertEqual(stats["unit_used"], 5)
        self.assertEqual(set(self.B.USE_NL.values()) - set(FA.USE_CATEGORIES), set())

    def test_a_pand_with_a_unit_not_downloaded_gets_no_fact(self):
        self.pands[0]["properties"]["verblijfsobject.href"] = ["https://x/items/u1", "https://x/items/u99"]
        self.pands[1]["properties"]["verblijfsobject.href"] = ["https://x/items/u3"]
        uses, stats = self.B.pand_uses(self.pands, self.units)
        self.assertEqual(sorted(uses), [PAND[1]])
        self.assertEqual(stats["pand_units_not_all_fetched"], 1)

    def test_invalid_units_stop_the_run(self):
        for bad in (unit(9, 0, "casino", 5), unit(9, 0, "woonfunctie", -1), unit(9, 0, "woonfunctie", "5"),
                    {"id": "u", "properties": {"identificatie": "../etc", "status": "x"}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.B.pand_uses(self.pands, [bad])

    def test_merge_writes_a_new_loadable_file(self):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="use1m_", dir=base))
        self.addCleanup(shutil.rmtree, tmp, True)
        attrs = {fid: (mk, a + [["src_bag_pnd", PAND[i % 3]]]) for i, (fid, (mk, a)) in
                 enumerate(sorted(T10.BUILDINGS.items()))}
        with mock.patch.dict(T10.BUILDINGS, attrs):
            rel = T10.make_release(tmp / "rel")
        (tmp / "bag").mkdir()
        for name, feats in (("pand", self.pands), ("verblijfsobject", self.units)):
            data = json.dumps({"features": feats}).encode()
            (tmp / "bag" / f"{name}.geojson").write_bytes(data)
            (tmp / "bag" / f"{name}.geojson.provenance.json").write_text(json.dumps(
                {"sha256": hashlib.sha256(data).hexdigest(), "retrieval_time_utc": "2000-01-01T00:00:00Z"}))
        self.B.merge(rel, tmp / "bag", tmp / "obs.json", None)
        frame = Release(rel).frame_digest
        out, rep = FA.load_observations(tmp / "obs.json", frame, open_only=True)
        self.assertEqual(len(out), sum(1 for i in range(len(attrs)) if i % 3 != 2))
        self.assertEqual({tuple(f) for f in out.values()}, {("use",)})
        with self.assertRaises(ValueError):                        # never over an existing file
            self.B.merge(rel, tmp / "bag", tmp / "obs.json", None)
        (tmp / "bag" / "pand.geojson").write_bytes(b"{}")
        with self.assertRaises(ValueError):                        # not what was downloaded
            self.B.merge(rel, tmp / "bag", tmp / "obs2.json", None)


if __name__ == "__main__":
    unittest.main()
