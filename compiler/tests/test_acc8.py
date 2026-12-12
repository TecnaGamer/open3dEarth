"""ACC-8 tests: shells are bound to the building OBSERVATION they were measured on (compiler/adapters/beamng/lidar_shapes.py,
research/places/acc8/DESIGN.md, research/places/acc7/DESIGN.md). Synthetic fixtures only (DEMO-10 release seen through a
view that gives every building its observation id, as real releases do).
Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_acc8.py
Mutation harness: <data>/build/tmp/acc8/mut.py."""
import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from beamng import lidar_shapes as LS  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_acc2 as A2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_demo14 as T14  # noqa: E402
from compiler.tests import test_lidar1 as T1  # noqa: E402

TALL = T14.TALL


def obs_of(geom, key="way/1"):
    """A stand-in for the content-addressed observation id: digest of the key and the 0.1 mm-quantised outline."""
    q = shapely.transform(shapely.normalize(geom), lambda a: np.round(a * 1e4))
    return "obs-" + hashlib.sha256((key + shapely.to_wkt(q)).encode()).hexdigest()[:40]


class View:
    """A release seen through modified feature records: {feature_id: {field: value}} overrides (default: every building
    gets one external key and one observation id, which the DEMO-10 fixture release lacks)."""

    def __init__(self, rel, over=None, name=None):
        self._rel, self._over, self._name = rel, over or {}, name

    def __getattr__(self, k):
        return getattr(self._rel, k)

    @property
    def dir(self):
        return Path(self._name) if self._name else self._rel.dir

    def features(self):
        doc = copy.deepcopy(self._rel.features())
        for f in doc["features"]:
            if f["class"] == "building":
                f["external_keys"] = [["org.osm.overpass", "way/" + f["feature_id"]]]
                f["observations"] = ["obs-" + f["feature_id"]]
                f.update(copy.deepcopy(self._over.get(f["feature_id"], {})))
        return doc


class Bound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="acc8_", dir=base))
        cls.real = Release(T10.make_release(cls.tmp / "rel"))
        cls.rel = View(cls.real)
        cls.lane, _ = T14.lane_of(cls.real)
        with mock.patch.object(T1, "true_gable", A2.gentle_gable):
            cls.cloud = T1.unclassified_cloud(cls.real, trees=False)
        cls.cloud.select_building(LS.P_PLANES)
        orig = LS.released_buildings

        def lod1(rel):
            out = orig(rel)
            for b in out.values():
                b.lod = "LoD1-like extrusion of OSM footprint"
            return out

        cls.runs = {}
        with mock.patch.object(LS, "released_buildings", lod1):
            for name, prm in (("bind", dict(LS.P_PLANES, **LS.LADDER_KEYS, **LS.BIND_KEYS)),
                              ("ladder", dict(LS.P_PLANES, **LS.LADDER_KEYS)),
                              ("bindonly", dict(LS.P_PLANES, **LS.BIND_KEYS)),
                              ("default", LS.P_PLANES)):
                cls.runs[name] = LS.produce(cls.rel, cls.cloud, cls.lane, cls.tmp / name, log=lambda *a: None, prm=prm)
        cls.doc = json.loads((cls.tmp / "bind" / "building_shapes.json").read_text())
        # a second corrected shell (the TALL shell moved onto another released building) for the multi-record tests
        bl = LS.released_buildings(cls.real)
        other = next(k for k in sorted(bl) if k != TALL)
        x0, y0, x1, y1 = bl[other].footprint.bounds
        z0, z1 = float(bl[other].base), float(bl[other].top)
        r2 = copy.deepcopy(cls.doc["buildings"][TALL])
        r2["mesh"] = {"V": [[x, y, z] for z in (z0, z1) for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))],
                      "T": [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                            [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]}
        r2["external_keys"], r2["observations"] = LS.building_identity(cls.rel)[other]
        cls.doc["buildings"][other] = r2
        cls.ids = sorted(f["feature_id"] for f in cls.rel.features()["features"] if f["class"] == "building")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def load(self, mutate, name, rel=None, **kw):
        d = copy.deepcopy(self.doc)
        mutate(d)
        p = self.tmp / f"{name}.json"
        p.write_text(json.dumps(d))
        rep = {}
        with contextlib.redirect_stderr(io.StringIO()) as err:
            out = LS.load_shapes(p, rel or self.rel, report=rep, **kw)
        return out, rep, err.getvalue()

    def rec(self, d, k=TALL):
        return d["buildings"][k]

    # ---- producer -------------------------------------------------------------------------------------------------
    def test_bound_file_carries_the_released_identity_on_every_shell(self):
        self.assertEqual(self.doc["version"], "lidar-shapes@5")
        ident = LS.building_identity(self.rel)
        shells = [k for k, r in self.doc["buildings"].items() if r["status"] == "corrected"]
        self.assertIn(TALL, shells)
        for k in shells:
            r = self.doc["buildings"][k]
            self.assertEqual((r["external_keys"], r["observations"]), ident[k])
        self.assertTrue(all("external_keys" not in r and "observations" not in r
                            for r in self.doc["buildings"].values() if r["status"] != "corrected"))

    def test_flags_are_independent_and_default_is_untouched(self):
        self.assertEqual(self.runs["default"][3], A2.GOLDEN_DEFAULT_SHA)           # default producer bytes unchanged
        self.assertEqual(json.loads((self.tmp / "ladder" / "building_shapes.json").read_text())["version"], "lidar-shapes@3")
        d = json.loads((self.tmp / "bindonly" / "building_shapes.json").read_text())
        self.assertEqual(d["version"], "lidar-shapes@5")
        self.assertTrue(all("rung" not in r for r in d["buildings"].values()))

    def test_binding_does_not_change_geometry(self):
        a, b = self.runs["bind"], self.runs["ladder"]
        self.assertEqual({k: r["status"] for k, r in a[0].items()}, {k: r["status"] for k, r in b[0].items()})
        for k in a[1]:
            np.testing.assert_array_equal(a[1][k][0], b[1][k][0])
            np.testing.assert_array_equal(a[1][k][1], b[1][k][1])

    # ---- loader: the invariant ------------------------------------------------------------------------------------
    def test_matching_identity_binds_in_default_mode(self):
        out, rep, err = self.load(lambda d: None, "ok")
        self.assertIn(TALL, out)
        self.assertEqual((rep["version"], rep["bound"], rep["legacy_by_release"]), ("lidar-shapes@5", len(out), 0))
        self.assertEqual(err, "")

    def test_the_release_name_is_not_a_gate_for_bound_files(self):
        out, _, _ = self.load(lambda d: d.__setitem__("release", "some-other-release"), "label")
        self.assertIn(TALL, out)

    def _view(self, **over):
        return View(self.real, over)

    def test_reused_id_is_rejected(self):
        for name, over in {
            "other_key": {"external_keys": [["org.osm.overpass", "way/999"]]},                 # id reused by another building
            "other_obs": {"observations": ["obs-another"]},
            "other_source": {"external_keys": [["nl.3dbag", "way/" + TALL]]},
        }.items():
            with self.assertRaisesRegex(LS.ShapeError, TALL, msg=name):
                self.load(lambda d: None, name, rel=self._view(**{TALL: over}))

    def test_ids_swapped_between_two_buildings_are_rejected(self):
        a, b = [k for k in self.ids if self.doc["buildings"][k]["status"] == "corrected"][:2]
        ident = LS.building_identity(self.rel)
        over = {a: {"external_keys": ident[b][0], "observations": ident[b][1]},
                b: {"external_keys": ident[a][0], "observations": ident[a][1]}}
        with self.assertRaisesRegex(LS.ShapeError, a):
            self.load(lambda d: None, "swap", rel=self._view(**over))

    def test_split_merge_and_edit_are_rejected(self):
        k0, o0 = LS.building_identity(self.rel)[TALL]
        cases = {"split_new_keys": {"external_keys": [["org.osm.overpass", "way/5001"]], "observations": ["obs-5001"]},
                 "split_same_key_new_obs": {"observations": ["obs-half"]},
                 "merge_extra_key": {"external_keys": k0 + [["org.osm.overpass", "way/7"]], "observations": o0 + ["obs-7"]},
                 "merge_extra_obs": {"observations": o0 + ["obs-7"]},
                 "edited_geometry_same_way": {"observations": [obs_of(shapely.box(0, 0, 10, 31))]}}
        for name, over in cases.items():
            with self.assertRaises(LS.ShapeError, msg=name):
                self.load(lambda d: None, name, rel=self._view(**{TALL: over}))

    def test_codex_counterexample_wings_50mm_apart_reusing_the_old_id(self):
        """Two 10 x 30 m wings 50 mm apart; the stale shell was measured on the old connected 20.05 x 30 m building and
        its id is reused by one wing. Footprint area/Hausdorff tolerances bind this; the observation differs, so it rejects."""
        old = shapely.box(0, 0, 20.05, 30)
        wing = shapely.box(0, 0, 10, 30)
        stale_obs = obs_of(old)
        wing_obs = obs_of(wing)
        self.assertNotEqual(stale_obs, wing_obs)
        def mut(d):
            self.rec(d)["observations"] = [stale_obs]
        with self.assertRaisesRegex(LS.ShapeError, TALL):
            self.load(mut, "wings", rel=self._view(**{TALL: {"observations": [wing_obs]}}))
        # the unchanged building (same observation) still binds
        out, _, _ = self.load(lambda d: self.rec(d).__setitem__("observations", [stale_obs]), "wings_same",
                              rel=self._view(**{TALL: {"observations": [stale_obs]}}))
        self.assertIn(TALL, out)

    def test_codex_counterexample_45_degree_strip_at_every_grid_phase(self):
        """A 45 degree strip: a true difference of 0.0096 m2 that a 1 mm grid verdict passed or failed by phase. The
        observation differs at every phase, and there is no grid in the decision."""
        for ph in np.linspace(0, 0.001, 11):
            a = shapely.Polygon([(ph, 0), (30 + ph, 30), (30 + ph, 30.0 + 0.0045), (ph, 0.0045)]).buffer(0.0)
            b = shapely.Polygon([(ph, 0), (30 + ph, 30), (30 + ph, 30.0 + 0.0045 + 0.00032), (ph, 0.0045)]).buffer(0.0)
            oa, ob = obs_of(a), obs_of(b)
            self.assertNotEqual(oa, ob, ph)
            with self.assertRaises(LS.ShapeError, msg=ph):
                self.load(lambda d: self.rec(d).__setitem__("observations", [oa]), f"strip{ph:.4f}",
                          rel=self._view(**{TALL: {"observations": [ob]}}))

    def test_order_matters_and_lists_are_not_compared_as_sets(self):
        keys = [["org.osm.overpass", "way/a"], ["org.osm.overpass", "way/b"]]
        obs = ["obs-a", "obs-b"]
        v1 = self._view(**{TALL: {"external_keys": keys, "observations": obs}})
        out, _, _ = self.load(lambda d: self.rec(d).update(external_keys=keys, observations=obs), "multi", rel=v1)
        self.assertIn(TALL, out)
        for name, m in {"keys_reversed": lambda r: r.update(external_keys=keys[::-1]),
                        "obs_reversed": lambda r: r.update(observations=obs[::-1]),
                        "obs_duplicated": lambda r: r.update(observations=obs + obs[:1])}.items():
            with self.assertRaises(LS.ShapeError, msg=name):
                self.load(lambda d: (self.rec(d).update(external_keys=keys, observations=obs), m(self.rec(d))), name, rel=v1)

    def test_one_stale_record_rejects_the_whole_file_and_all_stale_ids_are_listed(self):
        ids = [k for k in self.ids if self.doc["buildings"][k]["status"] == "corrected"]
        self.assertGreaterEqual(len(ids), 2)
        over = {k: {"observations": ["obs-new-" + k]} for k in ids}
        with self.assertRaises(LS.ShapeError) as cm:
            self.load(lambda d: None, "allstale", rel=self._view(**over))
        for k in ids:
            self.assertIn(k, str(cm.exception))
        one = ids[0]
        with self.assertRaises(LS.ShapeError) as cm:
            self.load(lambda d: None, "onestale", rel=self._view(**{one: over[one]}))
        self.assertIn(one, str(cm.exception))
        self.assertTrue(all(k not in str(cm.exception) for k in ids[1:]))

    def test_tampered_stored_identity_is_rejected(self):
        for name, m in {"key": lambda r: r["external_keys"][0].__setitem__(1, "way/1"),
                        "obs": lambda r: r["observations"].__setitem__(0, "obs-x"),
                        "obs_case": lambda r: r["observations"].__setitem__(0, r["observations"][0].upper()),
                        "obs_space": lambda r: r["observations"].__setitem__(0, r["observations"][0] + " ")}.items():
            with self.assertRaises(LS.ShapeError, msg=name):
                self.load(lambda d: m(self.rec(d)), name)

    def test_missing_or_partial_identity_fields_reject_the_file(self):
        muts = {
            "no_keys": lambda r: r.pop("external_keys"),
            "no_obs": lambda r: r.pop("observations"),
            "both_missing": lambda r: (r.pop("external_keys"), r.pop("observations")),
            "keys_empty": lambda r: r.__setitem__("external_keys", []),
            "obs_empty": lambda r: r.__setitem__("observations", []),
            "keys_string": lambda r: r.__setitem__("external_keys", "org.osm.overpass"),
            "obs_string": lambda r: r.__setitem__("observations", "obs-f-bld-tall"),
            "key_triple": lambda r: r["external_keys"][0].append("x"),
            "key_single": lambda r: r.__setitem__("external_keys", [["only"]]),
            "key_ints": lambda r: r.__setitem__("external_keys", [[1, 2]]),
            "obs_int": lambda r: r.__setitem__("observations", [5]),
            "obs_null": lambda r: r.__setitem__("observations", [None]),
            "keys_null": lambda r: r.__setitem__("external_keys", None),
            "bool": lambda r: r.__setitem__("observations", [True]),
        }
        for name, m in muts.items():
            with self.assertRaises(LS.ShapeError, msg=name):
                self.load(lambda d: m(self.rec(d)), name)

    def test_release_feature_without_observation_cannot_bind(self):
        with self.assertRaises(LS.ShapeError):                                       # no proof is not a match
            self.load(lambda d: self.rec(d).update(observations=[]), "relempty", rel=self._view(**{TALL: {"observations": []}}))

    def test_unknown_or_non_building_id_rejects(self):
        def mut(d):
            d["buildings"]["f-unknown"] = copy.deepcopy(self.rec(d))
        with self.assertRaises(LS.ShapeError):
            self.load(mut, "unknown")
        road = next(f["feature_id"] for f in self.rel.features()["features"] if f["class"] != "building")
        def mut2(d):
            d["buildings"][road] = copy.deepcopy(self.rec(d))
        with self.assertRaises(LS.ShapeError):
            self.load(mut2, "road")

    def test_kept_records_need_no_identity(self):
        out, _, _ = self.load(lambda d: None, "kept")
        kept = [k for k, r in self.doc["buildings"].items() if r["status"] != "corrected"]
        self.assertTrue(kept)
        self.assertTrue(all(k not in out for k in kept))

    # ---- legacy versions: only on the release they were produced on --------------------------------------------------
    def _legacy(self, release):
        def m(d):
            d["version"] = "lidar-shapes@3"
            d["release"] = release
            for r in d["buildings"].values():
                r.pop("external_keys", None), r.pop("observations", None)
        return m

    def test_legacy_file_loads_only_when_its_release_is_the_consumed_release(self):
        here = self.rel.dir.name
        out, rep, err = self.load(self._legacy(here), "leg_ok")
        self.assertIn(TALL, out)
        self.assertEqual((rep["legacy_by_release"], rep["bound"]), (len(out), 0))
        self.assertIn("carry no per-building identity", err)
        for name, rel in {"other": "some-other-release", "empty": "", "none": None, "case": here.upper() + "x"}.items():
            with self.assertRaisesRegex(LS.ShapeError, "produced on release", msg=name):
                self.load(self._legacy(rel), "leg_" + name)
        def no_header(d):
            self._legacy(here)(d)
            d.pop("release")
        with self.assertRaises(LS.ShapeError):
            self.load(no_header, "leg_nohdr")

    def test_legacy_release_rule_is_checked_even_with_no_corrected_shell(self):
        def m(d):
            self._legacy("other")(d)
            for r in d["buildings"].values():
                r["status"] = "kept"
        with self.assertRaises(LS.ShapeError):
            self.load(m, "leg_empty")

    def test_strict_mode_refuses_every_legacy_version_and_passes_bound(self):
        for ver in ("lidar-shapes@1", "lidar-shapes@2", "lidar-shapes@3"):
            with self.assertRaisesRegex(LS.ShapeError, "lidar-shapes@5 is required"):
                self.load(lambda d, ver=ver: (self._legacy(self.rel.dir.name)(d), d.__setitem__("version", ver)), "strict" + ver[-1],
                          strict=True)
        out, _, _ = self.load(lambda d: None, "strict_ok", strict=True)
        self.assertIn(TALL, out)

    def test_unknown_version_is_rejected(self):
        for v in ("lidar-shapes@4", "lidar-shapes@6", None):
            with self.assertRaises(LS.ShapeError, msg=v):
                self.load(lambda d, v=v: d.__setitem__("version", v), "ver")

    def test_binding_cannot_be_turned_off(self):
        import inspect
        for fn in (LS.load_shapes, LS.load_shapes_doc, LS.apply):
            self.assertEqual(set(inspect.signature(fn).parameters) & {"require_bound", "bind", "unbound", "allow_unbound"}, set(), fn)

    # ---- duplicate ids and the height-fact reader --------------------------------------------------------------------
    def _raw_with_duplicate(self, name, first_stale=True, legacy=False):
        d = copy.deepcopy(self.doc)
        if legacy:
            self._legacy(self.rel.dir.name)(d)
        good = json.dumps(d["buildings"][TALL], sort_keys=True)
        stale = copy.deepcopy(d["buildings"][TALL])
        if not legacy:
            stale["observations"] = ["obs-stale"]
        bad = json.dumps(stale, sort_keys=True)
        d["buildings"][TALL] = "@@DUP@@"
        txt = json.dumps(d, sort_keys=True)
        first, second = (bad, good) if first_stale else (good, bad)
        txt = txt.replace('"@@DUP@@"', first + ', ' + json.dumps(TALL) + ': ' + second)
        p = self.tmp / f"{name}.json"
        p.write_text(txt)
        return p

    def test_duplicate_building_id_rejects_the_file_for_every_version(self):
        for legacy in (False, True):
            for first_stale in (True, False):
                p = self._raw_with_duplicate(f"dup{legacy}{first_stale}", first_stale, legacy)
                json.loads(p.read_text())                                        # a plain parse accepts it (last wins)
                with self.assertRaisesRegex(LS.ShapeError, "duplicate key"):
                    LS.load_shapes(p, self.rel)

    def test_height_facts_reader_uses_the_shared_binding(self):
        from beamng import height_facts as HF
        def run(p):
            raw = Path(p).read_bytes()
            return HF.produce(self.rel, None, p, hashlib.sha256(raw).hexdigest(), None, {})
        bad = {}
        d = copy.deepcopy(self.doc); d["buildings"][TALL]["observations"] = ["obs-reused"]; bad["stale_bound"] = d
        d = copy.deepcopy(self.doc); self._legacy("some-other-release")(d); bad["legacy_other_release"] = d
        for name, dd in bad.items():
            p = self.tmp / f"hf_{name}.json"
            p.write_text(json.dumps(dd))
            with self.assertRaises(HF.HeightFactError, msg=name):
                run(p)
        with self.assertRaises(HF.HeightFactError):
            run(self._raw_with_duplicate("hf_dup"))
        # a valid file passes the binding (fails later only because no cloud is given)
        p = self.tmp / "hf_ok.json"
        p.write_text(json.dumps(self.doc))
        with self.assertRaises(Exception) as cm:
            run(p)
        self.assertNotIsInstance(cm.exception, HF.HeightFactError)

    def test_no_product_code_reads_a_shapes_file_directly(self):
        root = Path(__file__).resolve().parents[2]
        for f in ("height_facts.py", "pavilion.py", "roof_elements.py", "build.py", "run.py"):
            txt = (root / "compiler" / "adapters" / "beamng" / f).read_text()
            self.assertNotIn("a.building_shapes).read", txt)
            self.assertNotRegex(txt, r"(json\.loads|json\.load)\([^)]*shapes_path", f)

    # ---- render ---------------------------------------------------------------------------------------------------
    def test_render_validates_and_reads_the_bytes_once(self):
        d = copy.deepcopy(self.doc)
        p = self.tmp / "render_ok.json"
        p.write_text(json.dumps(d))
        n = []
        from beamng import spec as S
        real = S.read_bytes
        stale = self._view(**{TALL: {"observations": ["obs-other"]}})
        with mock.patch.object(S, "read_bytes", lambda *a, **k: (n.append(a[0]), real(*a, **k))[1]):
            with self.assertRaises(LS.ShapeError):
                LS.render_all(stale, self.cloud, self.lane, p, self.tmp / "rend", [TALL], log=lambda *a: None)
            self.assertEqual(len(n), 1)
            n.clear()
            LS.render_all(self.rel, self.cloud, self.lane, p, self.tmp / "rend2", [TALL], log=lambda *a: None)
            self.assertEqual(len(n), 1)                                   # validated and drawn from ONE read

    def test_apply_attaches_the_report(self):
        sr = LS.apply(self.rel, self.tmp / "bind" / "building_shapes.json", None, True)
        self.assertEqual(sr.binding["version"], "lidar-shapes@5")
        self.assertEqual(sr.binding["bound"], len(sr.shapes))


class Forwarding(unittest.TestCase):
    """The binding is the default in every consumer (build, pavilion, roof_elements); --require-bound-shapes (strict) reaches
    LS.apply through run.py -> build.build and through both measurement CLIs. Nothing is written outside a temp dir."""

    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="acc8f_", dir=base))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.cwd = os.getcwd()
        self.before = set(os.listdir(self.cwd))

    def tearDown(self):
        self.assertEqual(set(os.listdir(self.cwd)) - self.before, set(), "a test wrote into the working directory")

    def test_run_cli_to_build_to_apply(self):
        from beamng import build as B
        from beamng import run as R
        got = {}
        out = str(self.tmp / "o")
        args = ["build", "--release", "r", "--out", out, "--route", "x.json", "--materials", "m", "--building-shapes", "s.json",
                "--building-shapes-sha256", "ab", "--level", "o3e_x"]
        with mock.patch.object(R.B, "build", lambda *a, **k: got.update(k) or {"check": {"references_ok": True}}), \
                mock.patch.object(R, "_write_timing", lambda *a, **k: None):
            with contextlib.suppress(SystemExit):
                R.main(args + ["--require-bound-shapes"])
            self.assertIs(got.get("require_bound_shapes"), True, got)
            got.clear()
            with contextlib.suppress(SystemExit):
                R.main(args)
            self.assertFalse(got.get("require_bound_shapes", False), got)       # default: binding on, strict off
        seen = {}

        class Stop(Exception):
            pass

        def fake_apply(rel, path, sha, strict=False):
            seen["strict"] = strict
            raise Stop

        with mock.patch.object(B, "Release", lambda d: object()), mock.patch.object(B.LS, "apply", fake_apply):
            for kw, want in (({"require_bound_shapes": True}, True), ({}, False)):
                with self.assertRaises(Stop):
                    B.build("rel", str(self.tmp / "o2"), "route.json", building_shapes="s.json", building_shapes_sha256="ab", **kw)
                self.assertIs(seen["strict"], want)

    def test_pavilion_and_roof_elements_forward_strict_to_apply(self):
        from beamng import pavilion as PV
        from beamng import roof_elements as RE
        class Stop(Exception):
            pass
        seen = []

        def fake_apply(rel, path, sha, strict=False):
            seen.append(strict)
            raise Stop

        for mod in (PV, RE):
            base = ["measure", "--release", str(self.tmp / "norel"), "--points", "p.npz", "--out", str(self.tmp / "o.json"),
                    "--building-shapes", "s.json", "--building-shapes-sha256", "ab"]
            with mock.patch("beamng.lidar_shapes.apply", fake_apply), mock.patch("beamng.release.Release", lambda d: object()):
                for extra, want in (([], False), (["--require-bound-shapes"], True)):
                    seen.clear()
                    with self.assertRaises(Stop, msg=mod.__name__):
                        mod.main(base + extra)
                    self.assertEqual(seen, [want], mod.__name__)

    def test_default_path_rejects_a_stale_file_in_build_pavilion_and_roof(self):
        """No flag anywhere: a @5 file whose identity differs from the release is refused by every consumer."""
        from beamng import build as B
        from beamng import pavilion as PV
        from beamng import roof_elements as RE
        rel = Release(T10.make_release(self.tmp / "rel"))
        ident = LS.building_identity(rel)            # the fixture release has no observation ids at all: every shell is stale
        doc = {"kind": LS.KIND, "version": LS.VERSION_BOUND, "frame": rel.frame_digest, "release": "old", "buildings": {
            TALL: {"status": "corrected", "external_keys": ident[TALL][0], "observations": ["obs-old"], "mesh": {"V": [[0, 0, 0]], "T": [[0, 0, 0]]}}}}
        raw = (json.dumps(doc, sort_keys=True) + "\n").encode()
        p = self.tmp / "stale.json"
        p.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(LS.ShapeError, TALL):
            B.build(str(rel.dir), str(self.tmp / "ob"), "route.json", building_shapes=str(p), building_shapes_sha256=sha)
        for mod in (PV, RE):
            with self.assertRaisesRegex(LS.ShapeError, TALL, msg=mod.__name__):
                mod.main(["measure", "--release", str(rel.dir), "--points", "p.npz", "--out", str(self.tmp / "o.json"),
                          "--building-shapes", str(p), "--building-shapes-sha256", sha])


if __name__ == "__main__":
    unittest.main()
