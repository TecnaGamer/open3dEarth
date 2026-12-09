"""GEO-1: official horizontal + vertical transformations (compiler/real/geodesy.py).

Invariant: every real-region vertex reaches ETRS89 geocentric quanta through ONE pinned transformation (EPSG operation
+ PROJ pipeline + sha256-verified grids); a missing/altered grid is a hard failure, never a ballpark fallback; the
former constant geoid offsets (43 m NL, 47 m NO) cannot come back.
Fail-first evidence: test_proj_alone_falls_back_silently shows the hazard the guard exists for (PROJ, left to itself
without the grids, returns a ballpark operation and no error); the guard then turns the same situation into an error.
Control values: no externally published RDNAPTRANS2018 / Kartverket test points were available offline (network was
authorised only for grid downloads), so tolerances are checked against (a) PROJ's own EPSG-registered operation,
(b) an independent second path (RDNAPTRANS2018 variant 1: rdcorr2018 + 7-parameter similarity; Krueger series for
UTM; numpy bilinear interpolation of the grid files) and (c) the EPSG:28992 natural-origin definition.
Run: <venv python> -I -B -m unittest discover -s compiler/tests -t .
"""
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler.real import geodesy as G

REPO = Path(__file__).resolve().parents[2]
TMP = os.environ.get("O3E_TEST_TMP")
R_EARTH = 6371000.0
NL_BB = (92300.0, 435400.0, 93300.0, 436400.0)
NO_BB = (-31670.0, 6733100.0, -30670.0, 6734100.0)
RDCORR = ("nl_nsgi_rdcorr2018.tif", "978fb0caf0026a4ddd65eb211f797d7240a7dc6810462a66f60b61d5df615bab")
HELM8 = ("+step +proj=push +v_3 +step +proj=cart +ellps=bessel +step +proj=helmert +x=565.7381 +y=50.4018 "
         "+z=465.2904 +rx=0.395025981036064 +ry=-0.330772431242031 +rz=1.87607329462821 +s=4.07244 "
         "+convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3")
STEREA = ("+step +inv +proj=sterea +lat_0=52.1561605555556 +lon_0=5.38763888888889 +k=0.9999079 +x_0=155000 "
          "+y_0=463000 +ellps=bessel")


def _pts(bb, n=9):
    xs, ys = np.meshgrid(np.linspace(bb[0], bb[2], n), np.linspace(bb[1], bb[3], n))
    return xs.ravel(), ys.ravel()


def _dist(lat1, lon1, lat2, lon2):
    dy = np.radians(np.asarray(lat2) - lat1) * R_EARTH
    dx = np.radians(np.asarray(lon2) - lon1) * R_EARTH * np.cos(np.radians(lat1))
    return np.hypot(dx, dy)


def _have_grids():
    try:
        for g in G.GRIDS:
            G.verify_grid(g)
        return True
    except G.GeodesyError:
        return False


HAVE = _have_grids()


class GridGuard(unittest.TestCase):
    """Hard failure on missing / altered grids (runs without the grids too)."""

    def test_missing_grid_hard_fails(self):
        with tempfile.TemporaryDirectory(dir=TMP) as td:
            for pid in G.PROFILES:
                with self.assertRaisesRegex(G.GeodesyError, "GRID_MISSING"):
                    G.Converter(pid, root=td)

    def test_missing_grid_fails_the_region_pipeline(self):
        from compiler.real import pipeline_real as P
        region = json.loads((REPO / "compiler/real/regions/rotterdam_slice1.json").read_bytes())
        old = os.environ.get(G.GRID_DIR_ENV)
        with tempfile.TemporaryDirectory(dir=TMP) as td:
            os.environ[G.GRID_DIR_ENV] = td
            try:
                with self.assertRaisesRegex(G.GeodesyError, "GRID_MISSING"):
                    P.make_converter(region)
            finally:
                if old is None:
                    os.environ.pop(G.GRID_DIR_ENV, None)
                else:
                    os.environ[G.GRID_DIR_ENV] = old

    @unittest.skipUnless(HAVE, "pinned PROJ grids absent")
    def test_altered_grid_hard_fails(self):
        with tempfile.TemporaryDirectory(dir=TMP) as td:
            for g in G.GRIDS:
                d = Path(td) / Path(g).stem
                d.mkdir()
                shutil.copyfile(G.grid_path(g), d / g)
            G.Converter("nl-rdnap2018", root=td)                       # intact copy works
            p = Path(td) / "nl_nsgi_nlgeo2018" / "nl_nsgi_nlgeo2018.tif"
            b = bytearray(p.read_bytes())
            b[len(b) // 2] ^= 0x01
            p.write_bytes(bytes(b))
            with self.assertRaisesRegex(G.GeodesyError, "GRID_DIGEST_MISMATCH"):
                G.Converter("nl-rdnap2018", root=td)
            G.Converter("no-utm33-nn2000", root=td)                    # other profile unaffected

    def test_proj_alone_falls_back_silently(self):
        """The hazard: without grids on its search path PROJ picks a ballpark operation and raises nothing. Fresh
        isolated process: PROJ caches grid lookups per context, so an in-process check would see earlier tests."""
        import subprocess
        import sys
        code = ("import pyproj; pyproj.network.set_network_enabled(False); "
                "t = pyproj.Transformer.from_crs('EPSG:7415', 'EPSG:4937', always_xy=True); "
                "print(t.transform(92800.0, 435900.0, 0.0, errcheck=True)[2])")
        out = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True,
                             check=True).stdout.splitlines()
        h = float(out[0])
        if abs(h) > 1.0:
            self.skipTest("this PROJ installation has the grids on its default search path")
        self.assertLess(abs(h), 1e-6)            # ellipsoidal h == NAP height: 43.6 m wrong, and no error raised
        with tempfile.TemporaryDirectory(dir=TMP) as td:   # the guard turns the same situation into an error
            with self.assertRaisesRegex(G.GeodesyError, "GRID_MISSING"):
                G.Converter("nl-rdnap2018", root=td)

    def test_unknown_profile_and_crs_rejected(self):
        with self.assertRaises(G.GeodesyError):
            G.Converter("nl-helmert-approx")
        with self.assertRaises(G.GeodesyError):
            G.profile_for_region({"profile": "no", "crs_epsg": 25835})


@unittest.skipUnless(HAVE, "pinned PROJ grids absent")
class ControlValues(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import pyproj
        cls.pyproj = pyproj
        pyproj.network.set_network_enabled(False)
        cls.nl = G.Converter("nl-rdnap2018")
        cls.no = G.Converter("no-utm33-nn2000")

    def test_pinned_pipeline_equals_epsg_registered_operation(self):
        from pyproj.transformer import TransformerGroup
        orig = self.pyproj.datadir.get_data_dir()
        # PLACE-2: only the grids of the profiles checked here. With every pinned grid directory appended (4 since the
        # GEOID18 grid) the search path passes ~380 characters and PROJ 9.8.1 no longer finds nlgeo2018 (LOCAL-MEASURED:
        # 3 dirs / 316 chars -> registered operation; 4 dirs / 382 chars -> ballpark). The compiler itself never uses
        # the search path (absolute grid paths in the pinned pipeline), so this is a test-harness limit only.
        for g in self.nl.profile.grids + self.no.profile.grids:
            self.pyproj.datadir.append_data_dir(str(G.grid_path(g).parent))
        try:
            for conv, src, bb in ((self.nl, "EPSG:7415", NL_BB), (self.no, "EPSG:5973", NO_BB)):
                tr = TransformerGroup(src, "EPSG:4937", always_xy=True).transformers[0]
                self.assertTrue(tr.description.startswith(conv.profile.epsg_operation), tr.description)
                self.assertAlmostEqual(tr.accuracy * 1000, conv.profile.accuracy_v_mm, places=6)
                x, y = _pts(bb)
                H = np.full_like(x, 7.5)
                lat, lon, h = conv.geodetic3(x, y, H)
                lo2, la2, h2 = tr.transform(x, y, H)
                self.assertLess(float(_dist(lat, lon, la2, lo2).max()), 1e-6)
                self.assertLess(float(np.abs(h2 - h).max()), 1e-6)
        finally:
            self.pyproj.datadir.set_data_dir(orig)

    def test_nl_hybrid_matches_variant1_within_1mm(self):
        """Independent second path (NSGI-recommended RDNAPTRANS2018 variant 1) over a nationwide 10 km lattice."""
        p = G.grid_dir() / Path(RDCORR[0]).stem / RDCORR[0]
        if not p.is_file():
            self.skipTest("validation grid nl_nsgi_rdcorr2018 absent")
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), RDCORR[1])
        v1 = self.pyproj.Transformer.from_pipeline(f"+proj=pipeline {STEREA} +step +proj=hgridshift +grids={p} "
                                                   f"{HELM8} +step +proj=unitconvert +xy_in=rad +xy_out=deg")
        xs, ys = np.meshgrid(np.arange(15000.0, 275001.0, 10000.0), np.arange(310000.0, 615001.0, 10000.0))
        xs, ys = xs.ravel(), ys.ravel()
        lat, lon, _ = self.nl.geodetic3(xs, ys, np.zeros_like(xs))
        vlo, vla = v1.transform(xs, ys, np.zeros_like(xs))[:2]
        self.assertLess(float(_dist(lat, lon, vla, vlo).max()), 0.001)       # measured 0.13 mm

    def test_old_helmert_path_differs_measurably(self):
        """Detection: the replaced Helmert (8) path is 3.6-4.5 cm off in the Rotterdam slice (would fail the 1 mm
        tolerance above), so the tests can tell old from new."""
        old = self.pyproj.Transformer.from_pipeline(f"+proj=pipeline {STEREA} {HELM8} "
                                                    "+step +proj=unitconvert +xy_in=rad +xy_out=deg")
        x, y = _pts(NL_BB)
        lat, lon, _ = self.nl.geodetic3(x, y, np.zeros_like(x))
        olo, ola = old.transform(x, y, np.zeros_like(x))[:2]
        d = _dist(lat, lon, ola, olo)
        self.assertGreater(float(d.min()), 0.03)
        self.assertLess(float(d.max()), 0.05)

    def test_vertical_grid_independent_bilinear(self):
        import rasterio
        for conv, bb, grid, lo_hi in ((self.nl, NL_BB, "nl_nsgi_nlgeo2018.tif", (43.60, 43.62)),
                                      (self.no, NO_BB, "no_kv_HREF2018B_NN2000_EUREF89.tif", (45.01, 45.06))):
            x, y = _pts(bb)
            H = np.full_like(x, 3.0)
            lat, lon, h = conv.geodetic3(x, y, H)
            with rasterio.open(G.grid_path(grid)) as d:
                a, t = d.read(1).astype(np.float64), d.transform
            fx, fy = (lon - t.c) / t.a - 0.5, (lat - t.f) / t.e - 0.5          # PixelIsPoint node centres
            i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
            tx, ty = fx - i, fy - j
            n_ind = ((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty)
                     + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)
            self.assertLess(float(np.abs((h - H) - n_ind).max()), 1e-6)
            self.assertTrue(lo_hi[0] <= float((h - H).min()) and float((h - H).max()) <= lo_hi[1])

    def test_no_utm_independent_krueger(self):
        n_ = (1 / 298.257222101) / (2 - 1 / 298.257222101)
        A = 6378137.0 / (1 + n_) * (1 + n_ ** 2 / 4 + n_ ** 4 / 64 + n_ ** 6 / 256)
        beta = [n_ / 2 - 2 * n_ ** 2 / 3 + 37 * n_ ** 3 / 96 - n_ ** 4 / 360 - 81 * n_ ** 5 / 512,
                n_ ** 2 / 48 + n_ ** 3 / 15 - 437 * n_ ** 4 / 1440 + 46 * n_ ** 5 / 105,
                17 * n_ ** 3 / 480 - 37 * n_ ** 4 / 840 - 209 * n_ ** 5 / 4480,
                4397 * n_ ** 4 / 161280 - 11 * n_ ** 5 / 504, 4583 * n_ ** 5 / 161280]
        delta = [2 * n_ - 2 * n_ ** 2 / 3 - 2 * n_ ** 3 + 116 * n_ ** 4 / 45 + 26 * n_ ** 5 / 45,
                 7 * n_ ** 2 / 3 - 8 * n_ ** 3 / 5 - 227 * n_ ** 4 / 45 + 2704 * n_ ** 5 / 315,
                 56 * n_ ** 3 / 15 - 136 * n_ ** 4 / 35 - 1262 * n_ ** 5 / 105,
                 4279 * n_ ** 4 / 630 - 332 * n_ ** 5 / 35, 4174 * n_ ** 5 / 315]
        x, y = _pts(NO_BB)
        xi, eta = y / (0.9996 * A), (x - 500000.0) / (0.9996 * A)
        xp, ep = xi.copy(), eta.copy()
        for k, b in enumerate(beta, 1):
            xp -= b * np.sin(2 * k * xi) * np.cosh(2 * k * eta)
            ep -= b * np.cos(2 * k * xi) * np.sinh(2 * k * eta)
        chi = np.arcsin(np.sin(xp) / np.cosh(ep))
        klon = np.degrees(math.radians(15.0) + np.arctan2(np.sinh(ep), np.cos(xp)))
        klat = chi.copy()
        for k, d in enumerate(delta, 1):
            klat += d * np.sin(2 * k * chi)
        lat, lon = self.no.geodetic(x, y)
        self.assertLess(float(_dist(lat, lon, np.degrees(klat), klon).max()), 1e-4)   # n^5 series: < 0.1 mm

    def test_rd_natural_origin_definition(self):
        t = self.pyproj.Transformer.from_crs("EPSG:28992", "EPSG:4289", always_xy=True)
        lo, la = t.transform(155000.0, 463000.0)
        self.assertLess(float(_dist(52 + 9 / 60 + 22.178 / 3600, 5 + 23 / 60 + 15.5 / 3600, la, lo)), 1e-6)

    def test_round_trip(self):
        for conv, bb in ((self.nl, NL_BB), (self.no, NO_BB)):
            x, y = _pts(bb)
            H = np.linspace(-6.0, 290.0, len(x))
            lat, lon, h = conv.geodetic3(x, y, H)
            xb, yb, Hb = conv._t.transform(lon, lat, h, direction="INVERSE")
            self.assertLess(float(np.hypot(xb - x, yb - y).max()), 1e-6)
            self.assertLess(float(np.abs(Hb - H).max()), 1e-6)


@unittest.skipUnless(HAVE, "pinned PROJ grids absent")
class DeterminismAndRecords(unittest.TestCase):
    PTS = {"nl-rdnap2018": ([[92300.0, 435400.0, 0.0], [93300.0, 436400.0, -5.25], [92812.5, 435937.25, 44.0]],
                            "a6506878af251e36a2c8f2b4fca02c95bfc24b5d41c88986d04d3807f825ad48"),
           "no-utm33-nn2000": ([[-31670.0, 6733100.0, 0.0], [-30670.0, 6734100.0, 290.5],
                                [-31170.25, 6733600.75, 12.0]],
                               "031bf04d634cb8bc5d5a6d9c62e2b6d8b9901d62e27ee252e5c06eb1f7680d66")}

    def test_deterministic_bytes(self):
        """Two fresh converters give identical int64 quanta; digest pinned on this host/toolchain (PROJ 9.8.1)."""
        for pid, (pts, dig) in self.PTS.items():
            a = G.Converter(pid).to_ecef_q(np.array(pts)).astype("<i8").tobytes()
            b = G.Converter(pid).to_ecef_q(np.array(pts)).astype("<i8").tobytes()
            self.assertEqual(a, b)
            self.assertEqual(hashlib.sha256(a).hexdigest(), dig, f"{pid}: quanta changed (PROJ/grid/pipeline?)")

    def test_record_and_step(self):
        from compiler.coordinates import CRSRecord, FrameError
        for pid in ("nl-rdnap2018", "no-utm33-nn2000"):
            c = G.Converter(pid)
            r = c.record
            self.assertEqual([g["sha256"] for g in r["grids"]], [G.GRIDS[g].sha256 for g in c.profile.grids])
            self.assertEqual(r["pipeline"], c.profile.pipeline)
            self.assertNotIn("/", r["pipeline"])                  # no host path in the keyed record
            self.assertIn("accuracy_mm", r)
            self.assertTrue(c.step.startswith(f"crs-transform@{pid}:"))
            bb = NL_BB if pid.startswith("nl") else NO_BB
            f = c.frame((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2, 0.0)
            self.assertEqual(f.crs.crs_id, "EPSG:4936")
        with self.assertRaises(FrameError):
            CRSRecord(crs_id="EPSG:4936-approx", horizontal_datum="ETRS89", realization="x",
                      vertical_reference="y", unit="m", epoch="unspecified")

    def test_step_registered_and_keyed(self):
        from compiler import canon
        from compiler.observations import Kind, Provenance
        from compiler.real import pipeline_real as P
        from compiler.real import sources
        from compiler.terms import check_provenance
        for name in ("rotterdam_slice1.json", "bergen_slice1.json"):
            region = P.load_region(REPO / "compiler/real/regions" / name)
            conv = P.make_converter(region)
            steps = P.step_effects(region)
            self.assertEqual(steps["crs-transform"], "PRESERVES")
            sid = "nl.ahn4.dtm05" if name.startswith("rot") else "no.hoydedata.dtm1"
            reg = sources.terms_registry()
            terms = reg.terms_for_source(sid)
            p = Provenance(sid, "1", "2020", "2026-12-03", reg.licence_for_source(sid), "x",
                           ("terrain-field@1", conv.step), terms)
            check_provenance(p, Kind.OBSERVED, reg, steps, "dtm")        # the transform keeps OBSERVED
            with self.assertRaisesRegex(Exception, "UNKNOWN_PROCESSING_STEP"):   # not registered by the scene alone
                check_provenance(p, Kind.OBSERVED, reg, P.scene_module(region).STEP_EVIDENCE, "dtm")
            frame = P.region_frame(region, conv)
            k1 = P.scene_key_inputs(region, [], frame, conv)
            conv.record = dict(conv.record, grids=[dict(g, sha256="0" * 64) for g in conv.record["grids"]])
            k2 = P.scene_key_inputs(region, [], frame, conv)
            self.assertNotEqual(canon.digest_obj(k1), canon.digest_obj(k2))   # grid digest is in the cache key


class OldConstantsForbidden(unittest.TestCase):
    """The ESTIMATED constant geoid offsets must not return anywhere on the compile path."""

    def test_no_geoid_offset_in_code_or_regions(self):
        pat = re.compile(r"geoid_offset", re.I)
        bad = []
        for p in sorted((REPO / "compiler").rglob("*")):
            if p.suffix not in (".py", ".json") or "__pycache__" in p.parts or p.name == "test_geodesy.py":
                continue
            if pat.search(p.read_text(errors="replace")):
                bad.append(str(p.relative_to(REPO)))
        self.assertEqual(bad, [])

    def test_regions_carry_no_offset_param(self):
        for p in sorted((REPO / "compiler/real/regions").glob("*.json")):
            r = json.loads(p.read_bytes())
            for k in r["params"]:
                self.assertFalse(k.startswith("geoid"), f"{p.name}: {k}")
            self.assertFalse([k for k in r.get("param_notes", {}) if "geoid" in k])

    def test_converters_take_no_offset(self):
        from compiler.real import rd, utm
        with self.assertRaises(Exception):
            rd.RDConverter(43000)
        with self.assertRaises(G.GeodesyError):
            utm.ProjConverter(25833, 47000)
