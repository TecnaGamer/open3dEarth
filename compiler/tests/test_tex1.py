"""TEX-1 tests: shared CC0 material library, evidence-ordered structure set and tint per building (opt-in
`--material-library`, compiler/adapters/beamng/DESIGN_TEX1.md). Synthetic fixtures only (generated textures stand in
for the CC0 sets).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_tex1.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import matlib as ML  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo12 as T12  # noqa: E402
from compiler.tests import test_gen1 as G1  # noqa: E402

STYLE = "midatlantic_rowhouse"
OBS_FID, OBS_RGB = "f-row", [150.0, 50.0, 40.0]       # a red-brick reading, darker / redder than most palette entries


def make_library(d: Path):
    """One synthetic set per library name: striped colour (variation to keep), flat normal, roughness."""
    from PIL import Image
    d.mkdir(parents=True, exist_ok=True)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    mats = []
    for k, name in enumerate(ML.SETS):
        (d / name).mkdir()
        a = np.zeros((64, 64, 3), np.uint8)
        a[:] = (120 + 5 * k, 70, 50)
        a[::8] = (200, 190, 170)                       # "mortar" rows
        Image.fromarray(a).save(d / name / "color.png")
        Image.new("RGB", (64, 64), (128, 128, 255)).save(d / name / "normal.png")
        Image.new("L", (64, 64), 200).save(d / name / "roughness.png")
        mats.append({"name": name, "asset_id": f"T{k}", "source_page": "test", "licence": "CC0-1.0",
                     "repeat_size_m": None, "repeat_size_estimate_m": [1.0 + 0.1 * k] * 2,
                     "files": {kind: {"file": f"{name}/{kind}.png", "sha256": sha(d / name / f"{kind}.png")}
                               for kind in ("color", "normal", "roughness")}})
    (d / "manifest.json").write_text(json.dumps({"normal_convention": "OpenGL (+Y up, glTF)", "materials": mats}))
    return d


def run(rel_dir, lib=None, observations=None):
    rel = Release(rel_dir)
    kw = {"matlib": lib} if lib is not None else {}
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, STYLE, log=lambda *a: None,
                     observations=observations, **kw)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate()
    return fac


def geometry(fac):
    """All emitted triangles as sorted corner tuples (material-free)."""
    tris = []
    for _, (P, T, N, UV) in fac.out.arrays():
        tris.extend(map(lambda t: tuple(np.round(P[t].ravel(), 6)), T))
    return sorted(tris)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="tex1_", dir=base))
        cls.reld = G1.make_release(cls.tmp / "rel")
        cls.libd = make_library(cls.tmp / "lib")
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        rel = Release(cls.reld)
        cls.obs = cls.tmp / "obs.json"
        cls.obs.write_text(json.dumps(T12.obs_doc(rel.frame_digest, {
            OBS_FID: {"wall": T12.fact({"material": "brick", "rgb": OBS_RGB})}})))
        cls.off = run(cls.reld, observations=cls.obs)
        cls.lib = ML.MaterialLibrary(cls.libd, log=lambda *a: None)
        cls.on = run(cls.reld, cls.lib, observations=cls.obs)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class Library(Base):
    def test_default_has_no_library(self):                # opt-in: no library names, plain Out, no report key
        self.assertIs(type(self.off.out), FA.Out)
        self.assertFalse(any(m.startswith(ML.PREFIX) for m, _ in self.off.out.arrays()))

    def test_geometry_and_layouts_unchanged(self):        # only names and UVs change
        self.assertEqual(json.dumps(self.off.layouts, sort_keys=True), json.dumps(self.on.layouts, sort_keys=True))
        self.assertEqual(self.off.out.tris(), self.on.out.tris())
        self.assertEqual(geometry(self.off), geometry(self.on))

    def test_walls_renamed(self):
        names = {m for m, _ in self.on.out.arrays()}
        self.assertFalse(any(m.startswith(ML.WALL_KEY) and FA.FT.ALL_WALLS[m[len(ML.WALL_KEY):]][0] in
                             ("brick", "render") for m in names), names)
        self.assertTrue(any(m.startswith(ML.PREFIX + "wall_") for m in names))

    def test_evidence_order(self):                         # observed colour first, else the prior step
        recs = self.lib.report()["buildings"]
        obs = recs[OBS_FID]["walls"][0]
        self.assertTrue(obs["evidence"].startswith("OBSERVED"), obs)
        d = ML.lab(OBS_RGB) - ML.lab(FA.FT.ALL_WALLS[obs["palette"]][1])
        want = [int(np.clip(np.round(d[0] / self.lib.range[0]), -1, 1)), int(np.clip(np.round(d[2] / self.lib.range[1]), -1, 1))]
        self.assertEqual(obs["tint"], want)
        for fid, r in recs.items():
            if fid != OBS_FID:
                for w in r.get("walls", []):
                    self.assertTrue(w["evidence"].startswith("PRIOR"), (fid, w))
                    self.assertEqual(w["tint"][1], 0)
                    self.assertIn(w["tint"][0], (-1, 0, 1))

    def test_tint_within_range(self):                     # every target lies within the measured range of its entry
        sL, sb = self.lib.range
        for name, sp in self.lib.specs.items():
            if sp["kind"] != "wall":
                continue
            kind, col, mortar, _ = FA.FT.ALL_WALLS[sp["palette"]]
            base = (1 - ML.MORTAR_SHARE) * np.asarray(col) + ML.MORTAR_SHARE * np.asarray(mortar) \
                if sp["set"] in ML.BRICKS and not sp["palette"].startswith("brick_painted_") else np.asarray(col)
            d = ML.lab(sp["target"]) - ML.lab(base)
            self.assertLessEqual(abs(d[0]), sL + 0.5, name)
            self.assertLessEqual(abs(d[2]), sb + 0.5, name)

    def test_deterministic_and_order_free(self):          # a pure function of the building id and its evidence
        again = ML.MaterialLibrary(self.libd, log=lambda *a: None)
        fac = run(self.reld, again, observations=self.obs)
        self.assertEqual(self.lib.report()["buildings"], again.report()["buildings"])
        third = ML.MaterialLibrary(self.libd, log=lambda *a: None)
        for fid in sorted(fac.layouts, reverse=True):
            lay = fac.layouts[fid]
            info = self.on.report["buildings"][fid]
            self.assertEqual(third.wall(fid, lay["wall_material"], lay, info),
                             self.lib.choice[(fid, lay["wall_material"])][0])

    def test_era_rule(self):
        lay = {"wall_material": "brick_red", "observed": {"construction_year": {"value": 1890}}}
        s = {self.lib._structure(f"f{k}", "brick_red", lay, {})[0] for k in range(30)}
        self.assertEqual(s, {"brick_old_red", "brick_red_clean"})
        lay = {"wall_material": "brick_red", "observed": {"construction_year": {"value": 1990}}}
        self.assertEqual(self.lib._structure("f1", "brick_red", lay, {"family": {"value": "modern"}})[0], "brick_mixed")
        self.assertEqual(self.lib._structure("f1", "brick_painted_white", lay, {})[0], "brick_red_clean")
        self.lib.wall("fp", "brick_painted_white", lay, {})
        self.assertEqual(self.lib.specs[self.lib.choice[("fp", "brick_painted_white")][0]]["mode"], "paint")
        self.assertIsNone(self.lib._structure("f1", "concrete", lay, {})[0])
        self.assertEqual(self.lib.roof("fa", {"observed": {"construction_year": {"value": 1880}}}, {}),
                         ML.PREFIX + "roof_slate")
        self.assertIsNone(self.lib.roof("fb", {"observed": {"construction_year": {"value": 1980}}}, {}))

    def test_stone_cells_textured(self):                   # stone trim quads move to the stone set, planar UVs
        names = {m: (P, T, UV) for m, (P, T, N, UV) in self.on.out.arrays()}
        stone = [m for m in names if m.startswith(ML.PREFIX + "stone_")]
        self.assertTrue(stone, sorted(names))
        for m in stone:
            UV = names[m][2]
            self.assertGreater(float(np.ptp(UV[:, 0]) + np.ptp(UV[:, 1])), 0.01, m)    # not one collapsed texel


class Invalid(Base):
    def test_tampered_set_refused(self):
        bad = self.tmp / "bad"
        shutil.copytree(self.libd, bad)
        (bad / "stone_ashlar" / "color.png").write_bytes(b"not the file")
        with self.assertRaises(ValueError):
            ML.MaterialLibrary(bad, log=lambda *a: None)

    def test_missing_set_refused(self):
        bad = self.tmp / "bad2"
        shutil.copytree(self.libd, bad)
        man = json.loads((bad / "manifest.json").read_text())
        man["materials"] = [m for m in man["materials"] if m["name"] != "roof_slate"]
        (bad / "manifest.json").write_text(json.dumps(man))
        with self.assertRaises(ValueError):
            ML.MaterialLibrary(bad, log=lambda *a: None)

    def test_needs_facades(self):
        with self.assertRaises(ValueError):
            B.build(self.reld, self.tmp / "nf", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                    material_library=str(self.libd))


class Package(Base):
    def test_package_maps_and_report(self):
        tex = T2.make_textures(self.tmp / "tex")
        rep = B.build(self.reld, self.tmp / "pkg", self.tmp / "route.json", tex, log=lambda *a: None,
                      write_zip=False, facades=STYLE, material_library=str(self.libd))
        ml = rep["facades"]["material_library"]
        self.assertEqual(ml["kind"], ML.KIND)
        self.assertGreater(ml["materials"], 0)
        lvl = next((self.tmp / "pkg" / "package" / "levels").iterdir())
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        lib = [m for m in mats if m.startswith(ML.PREFIX)]
        self.assertTrue(lib)
        for m in lib:
            st = mats[m]["Stages"][0]
            for f in ("baseColorMap", "normalMap", "roughnessMap"):
                self.assertTrue((self.tmp / "pkg" / "package" / st[f].lstrip("/")).is_file(), (m, f))


if __name__ == "__main__":
    unittest.main()
