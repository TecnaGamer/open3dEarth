"""COLOR-2 tests: opt-in `--brick-tint-bounds` (research/places/color1/DESIGN.md 4.3, handoffs/COLOR-2-prereg.md): a CIELAB
envelope on PRIOR brick wall tints, a weights variant with fewer salmon/orange facades, five value steps. Observed walls are
never clamped; no flag = the TEX-1 behaviour. Synthetic fixtures only (generated textures from test_tex1).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_color2.py
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import matlib as ML  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_tex1 as T1  # noqa: E402

TIGHT = {"brick": {"Lmin": 45.0, "Lmax": 46.0, "Cmax": 5.0}, "painted": {"Lmin": 60.0, "Lmax": 61.0, "Cmax": 3.0}}


def ok_env(lab, env, tol=0.6):
    """A colour made from the target by sRGB rounding lies inside the envelope within a rounding tolerance."""
    return env["Lmin"] - tol <= lab[0] <= env["Lmax"] + tol and float(np.hypot(lab[1], lab[2])) <= env["Cmax"] + tol


class Base(T1.Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bd = ML.MaterialLibrary(cls.libd, log=lambda *a: None, tint_bounds=ML.TINT_BOUNDS)
        cls.on_b = T1.run(cls.reld, cls.bd, observations=cls.obs)
        cls.tl = ML.MaterialLibrary(cls.libd, log=lambda *a: None, tint_bounds=TIGHT)
        cls.on_t = T1.run(cls.reld, cls.tl, observations=cls.obs)


class Clamp(unittest.TestCase):
    def test_inside_unchanged_outside_clamped_hue_kept(self):
        env = {"Lmin": 28.0, "Lmax": 62.0, "Cmax": 38.0}
        inside = np.array([40.0, 20.0, 15.0])
        self.assertTrue(np.array_equal(ML.clamp_lab(inside, env), inside))
        out = ML.clamp_lab(np.array([20.0, 40.0, 30.0]), env)
        self.assertEqual(out[0], 28.0)
        self.assertAlmostEqual(float(np.hypot(out[1], out[2])), 38.0, 6)
        self.assertAlmostEqual(out[2] / out[1], 30.0 / 40.0, 9)             # hue preserved
        self.assertEqual(ML.clamp_lab(np.array([90.0, 0.0, 0.0]), env)[0], 62.0)

    def test_invalid_envelopes_refused(self):                  # invalid fixtures: the check detects them
        good = json.loads(json.dumps(ML.TINT_BOUNDS))
        for mut in (lambda b: b["brick"].update(Lmin=70.0), lambda b: b["brick"].update(Cmax=-1.0),
                    lambda b: b["painted"].update(Lmax=101.0), lambda b: b["brick"].pop("Cmax"),
                    lambda b: b.pop("painted"), lambda b: b["brick"].update(Lmin=float("nan"))):
            bad = json.loads(json.dumps(good))
            mut(bad)
            with self.assertRaises(ValueError):
                ML.check_bounds(bad)
        self.assertEqual(ML.check_bounds(good), good)


class Library(Base):
    def test_default_is_tex1(self):                            # no bounds: 3 steps, no suffix, no report key, original weights
        self.assertIsNone(self.lib.bounds)
        self.assertNotIn("tint_bounds", self.lib.report())
        for name in self.lib.specs:
            self.assertFalse(name.endswith("c") and "_wall_" in name, name)
        for fid, r in self.lib.report()["buildings"].items():
            for w in r.get("walls", []):
                self.assertIn(w["tint"][0], (-1, 0, 1))
                self.assertNotIn("bounds", w)
        self.assertNotIn("walls_bounded", self.on.style.get("walls", {}))
        self.assertIs(self.on.style["walls"]["masonry_old"], FA._ROW_WALLS)

    def test_flag_changes_weights_only_with_flag(self):
        self.assertIs(self.on_b.style["walls"]["masonry_old"], FA._ROW_WALLS_BOUNDED)
        w, w0 = FA._ROW_WALLS_BOUNDED, FA._ROW_WALLS
        self.assertLess(w["brick_salmon"] / sum(w.values()), w0["brick_salmon"] / sum(w0.values()))
        self.assertLess(w["brick_orange"] / sum(w.values()), w0["brick_orange"] / sum(w0.values()))
        self.assertEqual(set(w), set(w0))

    def test_prior_targets_inside_envelope_observed_not_clamped(self):
        for lib in (self.bd, self.tl):
            env = lib.bounds
            recs = lib.report()["buildings"]
            n_prior = 0
            for fid, r in recs.items():
                for w in r.get("walls", []):
                    sp = lib.specs[w["material"]]
                    kind = FA.FT.ALL_WALLS[w["palette"]][0]
                    if w["evidence"].startswith("OBSERVED"):
                        self.assertNotIn("bounds", w)
                        self.assertFalse(w["material"].endswith("c"), w)
                        continue
                    if kind == "brick":
                        n_prior += 1
                        e = env["painted" if w["palette"].startswith("brick_painted_") else "brick"]
                        self.assertTrue(ok_env(ML.lab(sp["target"]), e), (w, sp["target"], e))
                        self.assertIn(w["tint"][0], (-2, -1, 0, 1, 2))
                        self.assertTrue(w["material"].endswith("c"))
            self.assertGreater(n_prior, 0)

    def test_tight_envelope_forces_every_prior_brick(self):    # the clamp really acts (not only in range)
        self.assertGreater(len(self.tl.specs), 0)
        for name, sp in self.tl.specs.items():
            if sp["kind"] == "wall" and name.endswith("c") and FA.FT.ALL_WALLS[sp["palette"]][0] == "brick":
                painted = sp["palette"].startswith("brick_painted_")
                self.assertTrue(ok_env(ML.lab(sp["target"]), TIGHT["painted" if painted else "brick"]), name)

    def test_observed_material_identical_with_and_without(self):
        a = self.lib.choice[(T1.OBS_FID, self.on.layouts[T1.OBS_FID]["wall_material"])]
        b = self.bd.choice[(T1.OBS_FID, self.on_b.layouts[T1.OBS_FID]["wall_material"])]
        if self.on.layouts[T1.OBS_FID]["wall_material"] == self.on_b.layouts[T1.OBS_FID]["wall_material"]:
            self.assertEqual(a[0], b[0])
            self.assertEqual(self.lib.specs[a[0]]["target"], self.bd.specs[b[0]]["target"])

    def test_deterministic_across_hash_seeds(self):
        code = ("import sys,json;sys.path[:0]=[%r,%r];from beamng import matlib as ML;"
                "print(json.dumps([ML._h('f-%%d'%%i)[1]%%5-2 for i in range(40)]))" % (str(ROOT), str(ROOT / "compiler" / "adapters")))
        outs = [subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                               env={"PYTHONHASHSEED": s, "PATH": ""}).stdout for s in ("0", "7")]
        self.assertEqual(outs[0], outs[1])
        self.assertIn(2, json.loads(outs[0]))
        self.assertIn(-2, json.loads(outs[0]))


class Needs(Base):
    def test_needs_library(self):
        with self.assertRaises(ValueError):
            B.build(self.reld, self.tmp / "nl", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                    facades=T1.STYLE, brick_tint_bounds=True)

    def test_invalid_bounds_library_refused(self):
        with self.assertRaises(ValueError):
            ML.MaterialLibrary(self.libd, log=lambda *a: None, tint_bounds={"brick": {"Lmin": 50, "Lmax": 40, "Cmax": 9},
                                                                            "painted": ML.TINT_BOUNDS["painted"]})


if __name__ == "__main__":
    unittest.main()
