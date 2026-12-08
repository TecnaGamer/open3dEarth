"""DEMO-28 tests: build_report.json facades.buildings wall/frame are the ones the layout used, and the package README
credits the observed facts that were applied (compiler/adapters/beamng/DESIGN.md 15.3). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo28.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

FIDS = ("f-bld-gable", "f-bld-tall", "f-bld-low", "f-bld-step")
HEADING = "## Observed facade facts: sources and attribution"


def photo(value, who, lic="CC BY-SA 4.0", cls="OPEN", src="street photos, read by eye (test)"):
    return fact(value, cls, src, licence=lic, attribution=[who])


class Demo28(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo28_", dir=base))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.facts = {
            "f-bld-tall": {"construction_year": fact(1905, "OPEN", "register (test)"),
                           "shop": photo(True, "alice (photo:1, 2020-01-01)"),
                           "course": photo(True, "bob (photo:2, 2021-02-02)\n## injected"),
                           # does not fit the eave: not applied, so its creator must not be listed
                           "floors": photo(40, "nobody (photo:3, 2022-03-03)")},
            "f-bld-low": {"win_frac": photo(0.5, "carol (photo:4, 2023-04-04)", lic="licence not cleared (test)",
                                            cls="PRIVATE", src="private texture (test)"),
                          "awning": photo(True, "alice (photo:5, 2020-01-02)")},
        }

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def build(self, name, facts=None, **kw):
        if facts is not None:
            p = self.tmp / f"{name}.json"
            p.write_text(json.dumps(obs_doc(self.frame, facts)))
            kw.update(facades="temperate_brick", facade_observations=str(p))
        B.build(self.rel, self.tmp / name, self.tmp / "route.json", self.tex, log=lambda *a: None, write_zip=False,
                **kw)
        return (self.tmp / name / "README.md").read_text()

    # ---- (1) the report names the wall and frame the layout used -----------------------------------------------------
    def test_report_wall_and_frame_are_the_layouts(self):
        frames_seen = 0
        for year in (1900, 1960, 2000):
            for extra in ({}, {"wall": fact({"material": "brick"}), "frame": fact("dark")}):
                f = run(self.rel, obs_doc(self.frame, {fid: dict(extra, construction_year=fact(year, "OPEN", "reg"))
                                                       for fid in FIDS}))
                for fid in FIDS:
                    rec, info = f.layouts[fid], f.report["buildings"][fid]
                    self.assertEqual(info["wall"], rec["wall_material"], (fid, year))
                    used = {e["frame"]["material"] for w in rec["walls"] for e in w["elements"]
                            if e["type"] == "window" and e["frame"]["style"] == "modelled"}
                    if used:
                        frames_seen += 1
                        self.assertEqual(used, {"solid_frame_" + info["frame"]}, (fid, year))
                by_wall = {}
                for rec in f.layouts.values():
                    by_wall[rec["wall_material"]] = by_wall.get(rec["wall_material"], 0) + 1
                self.assertEqual(f.report["summary"]["by_wall"], by_wall)
        self.assertGreater(frames_seen, 8)

    # ---- (2) README credits ------------------------------------------------------------------------------------------
    def test_readme_credits_applied_facts(self):
        t = self.build("all", self.facts)
        self.assertIn(HEADING, t)
        s = t.split(HEADING)[1].split("\n## ")[0]
        for who in ("alice", "bob", "carol", "photo:1", "photo:5", "register (test)", "CC BY-SA 4.0",
                    "https://creativecommons.org/licenses/by-sa/4.0/", "read by eye", "No pixels of these photos",
                    "share-alike", "UNRESOLVED"):
            self.assertIn(who, s)
        self.assertNotIn("nobody", t)
        self.assertNotIn("\n## injected", t)

    def test_open_only_drops_private_credits(self):
        t = self.build("open", self.facts, facade_obs_open_only=True)
        self.assertIn("alice", t)
        for who in ("carol", "licence not cleared", "private texture"):
            self.assertNotIn(who, t)
        self.assertNotIn("carol", (self.tmp / "open" / "build_report.json").read_text())

    def test_no_attribution_no_photo_claims(self):
        t = self.build("plain", {"f-bld-tall": {"construction_year": fact(1905, "OPEN", "register (test)")}})
        self.assertIn("register (test)", t)
        for text in ("read by eye", "share-alike", "No pixels of these photos"):
            self.assertNotIn(text, t)
        self.assertNotIn(HEADING, self.build("none", facades="temperate_brick"))

    def test_bad_attribution_refused(self):
        for bad in ({"attribution": 3}, {"attribution": [{"a": 1}]}, {"licence": ["x"]}):
            doc = obs_doc(self.frame, {"f-bld-tall": {"shop": fact(True, **bad)}})
            with self.assertRaises(ValueError, msg=bad):
                FA.load_observations(doc, self.frame)

    def test_sky_claim_follows_daylight(self):
        self.assertIn("sky uses engine defaults", self.build("day_off"))
        t = self.build("day_on", daylight=True)
        self.assertNotIn("sky uses engine defaults", t)
        self.assertIn("stock sky gradient", t)


if __name__ == "__main__":
    unittest.main()
