"""CV-9 tests (round 2 after the Codex review, research/places/cv9/REVIEW.md): opt-in roof colour facts (compiler/adapters/beamng/roof_colour.py, research/places/cv9/DESIGN.md).
Synthetic fixtures only (the GEN-1 release, whose buildings get one observation id each through a patched Release.features,
as real releases have). The denylist geometry is derived from the fixture's own footprints, never from real places.
Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_cv9.py
Mutation harness: <data>/build/tmp/cv9/mut.py."""
import copy
import hashlib
import inspect
import itertools
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools")]

from beamng import build as B  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import level as LV  # noqa: E402
import colour_facts as CF  # noqa: E402
import roof_colour_measure as RM  # noqa: E402
from beamng import roof_colour as RC  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_gen1 as G1  # noqa: E402
from compiler.tests import test_tex1 as T1  # noqa: E402

REAL_FEATURES = Release.features


def with_obs(self):
    doc = copy.deepcopy(REAL_FEATURES(self))
    for f in doc["features"]:
        if f["class"] == "building":
            f["observations"] = ["obs-" + f["feature_id"]]
            f["external_keys"] = [["org.osm.overpass", "way/" + f["feature_id"]]]
    return doc


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="cv9_", dir=base))
        cls.reld = G1.make_release(cls.tmp / "rel")
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.p = mock.patch.object(Release, "features", with_obs)
        cls.p.start()
        cls.rel = Release(cls.reld)
        cls.ids = sorted(f["feature_id"] for f in cls.rel.features()["features"] if f["class"] == "building")
        cls.geo = RC.building_geometry(cls.rel)
        cls.fp = {k: v[0] for k, v in cls.geo.items()}

    @classmethod
    def tearDownClass(cls):
        cls.p.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- helpers ----
    def doc(self, colours=None):
        """a good document: every building listed with its released footprint digest, colours {fid: [q, q, q, area]}"""
        colours = colours if colours is not None else {self.ids[0]: [25, 20, 18, 80], self.ids[1]: [30, 30, 33, 120]}
        b = {}
        for f in self.rel.features()["features"]:
            if f["class"] == "building":
                r = {"external_keys": copy.deepcopy(f["external_keys"]), "observations": list(f["observations"]),
                     "footprint_sha256": RC.footprint_digest(self.geo[f["feature_id"]][1])}
                if f["feature_id"] in colours:
                    r["colour"] = list(colours[f["feature_id"]])
                b[f["feature_id"]] = r
        return {"kind": RC.KIND, "frame": self.rel.frame_digest, "quant_step": 0.02,
                "source": {"id": "img", "date": "2025", "licence": "L", "acknowledgement": "Ack", "method_sha256": "a" * 64,
                           "note": "n"}, "buildings": b}

    def write(self, doc, name="f.json", raw=None):
        p = self.tmp / name
        data = raw if raw is not None else RC.canonical(doc)
        p.write_bytes(data)
        return p, sha(data)

    def deny(self, name="deny.json", **kw):
        p = self.tmp / name
        p.write_text(json.dumps({"crs_epsg": 6347, **kw}))
        return p

    def dsha(self, p):
        return sha(Path(p).read_bytes())

    def load(self, doc=None, deny=None, **kw):
        p, s = self.write(doc if doc is not None else self.doc())
        dp = deny or self.deny()
        return RC.load(kw.get("path", p), kw.get("sha", s), self.rel, dp, kw.get("dsha", self.dsha(dp)))

    def rejects(self, doc=None, **kw):
        with self.assertRaises(RC.RoofColourError) as cm:
            self.load(doc, **kw)
        return str(cm.exception)

    def disc_on(self, fid, r_mm=1000):
        c = self.fp[fid].centroid
        return {"e": c.x, "n": c.y, "r_mm": r_mm}


class Loader(Base):
    def test_good_file_loads_only_buildings_with_a_colour(self):
        rc = self.load()
        self.assertEqual(sorted(rc.colours), sorted(self.ids[:2]))
        for v in rc.colours.values():                       # grid of 8 (literal: the constant is under test)
            self.assertTrue(all(c % 8 == 0 for c in v), v)
        self.assertEqual(rc.colours[self.ids[0]], (128, 104, 96))
        self.assertEqual(rc.colours[self.ids[1]], (152, 152, 168))
        self.assertEqual(len(rc.colours), 2)
        self.assertNotIn("with_colour", rc.report)          # no count that could be differenced against another printed total
        self.assertNotIn("materials", rc.report)
        self.assertEqual(rc.report["buildings_in_file"], len(self.ids))
        self.assertIn("OWNER OVERRIDE", rc.report["override"])

    def test_sha_pin_is_required_and_exact(self):
        p, s = self.write(self.doc())
        dp = self.deny()
        for bad in (None, "", "0" * 64, s.upper()):
            with self.assertRaises(RC.RoofColourError):
                RC.load(p, bad, self.rel, dp, self.dsha(dp))

    def test_structure_rejections(self):
        def mut(f):
            d = self.doc()
            f(d)
            return d
        i2 = self.ids[2]
        cases = {
            "kind": lambda d: d.update(kind="x"), "producer key": lambda d: d.update(producer="y"),
            "frame": lambda d: d.update(frame="sha256:0"), "step": lambda d: d.update(quant_step=0.04),
            "step int": lambda d: d.update(quant_step=1),
            "top key": lambda d: d.update(extra=1), "no source": lambda d: d.pop("source"),
            "source key missing": lambda d: d["source"].pop("licence"),
            "source extra key": lambda d: d["source"].update(extra="x"),
            "source empty": lambda d: d["source"].update(acknowledgement=" "),
            "source type": lambda d: d["source"].update(date=2025),
            "source sha": lambda d: d["source"].update(method_sha256="xyz"),
            "buildings list": lambda d: d.update(buildings=[]),
            "record key": lambda d: d["buildings"][self.ids[0]].update(zzz=1),
            "no keys": lambda d: d["buildings"][i2].pop("external_keys"),
            "keys type": lambda d: d["buildings"][i2].update(external_keys=[["a"]]),
            "obs empty": lambda d: d["buildings"][i2].update(observations=[]),
            "no footprint": lambda d: d["buildings"][i2].pop("footprint_sha256"),
            "footprint not hex": lambda d: d["buildings"][i2].update(footprint_sha256="xyz"),
            "footprint upper": lambda d: d["buildings"][i2].update(footprint_sha256=d["buildings"][i2]["footprint_sha256"].upper()),
        }
        for name, f in cases.items():
            with self.subTest(name):
                self.rejects(mut(f))

    def test_must_cover_exactly_the_release_buildings(self):
        d = self.doc()
        d["buildings"].pop(self.ids[3])
        self.assertIn("absent", self.rejects(d))
        d = self.doc()
        d["buildings"]["f-ghost"] = copy.deepcopy(d["buildings"][self.ids[3]])
        self.assertIn("not buildings", self.rejects(d))

    def test_stale_binding_rejects_the_whole_file_and_lists_ids(self):
        d = self.doc()
        d["buildings"][self.ids[0]]["observations"] = ["obs-other"]          # reused id, new building
        d["buildings"][self.ids[4]]["external_keys"] = [["org.osm.overpass", "way/other"]]
        msg = self.rejects(d)
        self.assertIn(self.ids[0], msg)
        self.assertIn(self.ids[4], msg)
        d = self.doc()
        d["buildings"][self.ids[1]]["observations"] = list(reversed(d["buildings"][self.ids[1]]["observations"] + ["obs-x"]))
        self.rejects(d)                                                   # order and content both matter

    def test_old_colour_on_a_changed_footprint_with_the_same_keys_is_rejected(self):
        """REVIEW P2-2: keys and observation ids survive a footprint change; the footprint digest must not."""
        p, s = self.write(self.doc())                                      # measured on the original footprints
        dp = self.deny()
        for victim, dq in ((self.ids[0], 1000), (self.ids[3], 2500)):    # a coloured and an uncoloured building move (10 / 25 mm)
            def moved(self_, victim=victim, dq=dq):
                d = with_obs(self_)
                for f in d["features"]:
                    if f["feature_id"] == victim:
                        pq = f["positions_q"].copy()
                        pq[:, 0] += dq
                        f["positions_q"] = pq
                return d
            with self.subTest(victim=victim), mock.patch.object(Release, "features", moved):
                with self.assertRaises(RC.RoofColourError) as cm:
                    RC.load(p, s, Release(self.reld), dp, self.dsha(dp))
                self.assertIn(victim, str(cm.exception))
        # the unchanged release still loads
        self.assertEqual(len(RC.load(p, s, self.rel, dp, self.dsha(dp)).colours), 2)

    def test_footprint_digest_is_a_function_of_the_released_footprint_only(self):
        digs = {RC.footprint_digest(self.geo[i][1]) for i in self.ids}
        self.assertEqual(len(digs), len(self.ids))
        again = RC.building_geometry(self.rel)
        self.assertEqual({i: RC.footprint_digest(again[i][1]) for i in self.ids}, {i: RC.footprint_digest(self.geo[i][1]) for i in self.ids})
        self.assertNotEqual(RC.footprint_digest(self.geo[self.ids[0]][1][:-1]), RC.footprint_digest(self.geo[self.ids[0]][1]))

    def test_duplicate_ids_are_rejected(self):
        d = self.doc()
        raw = RC.canonical(d).decode()
        k = json.dumps(self.ids[0])
        i = raw.index(k)
        j = raw.index("}", i) + 1                                          # duplicate one record under the same key
        dup = (raw[:j] + "," + raw[i:j] + raw[j:]).encode()
        self.rejects(None, path=self.write(None, "dup.json", dup)[0], sha=sha(dup))

    def test_malformed_colours_are_rejected(self):
        for c in ([51, 0, 0, 80], [-1, 0, 0, 80], [1, 2, 80], [1, 2, 3, 4, 5], [10, 10, 10, 80, 5], [1, 2, 3], [1, 2, 3, 5], [1, 2, 3, 10 ** 7],
                  [True, 2, 3, 80], [1.0, 2, 3, 80], ["1", 2, 3, 80], [1, 2, 3, True], None, "x", {}, [1, 2, 3, 80.0]):
            with self.subTest(c=c):
                d = self.doc()
                d["buildings"][self.ids[0]]["colour"] = c
                self.rejects(d)

    def test_non_json_constants_and_size(self):
        raw = RC.canonical(self.doc()).replace(b'"quant_step":0.02', b'"quant_step":NaN')
        self.rejects(None, path=self.write(None, "nan.json", raw)[0], sha=sha(raw))

    def test_facts_file_inside_the_repository_is_refused(self):
        with mock.patch.object(RC, "REPO_ROOT", self.tmp):
            self.assertIn("repository", self.rejects())

    def test_material_names_and_info(self):
        rc = self.load()
        n = rc.name(self.ids[0])
        self.assertTrue(n.startswith(RC.PREFIX) and rc.owns(n))
        i = rc.info(n)
        self.assertEqual(set(i), {"colour", "roughness", "metallic"})
        with self.assertRaises(RC.RoofColourError):
            rc.info("o3e_v_other")


class Rule(unittest.TestCase):
    """REVIEW P3: integer, monotone bucket rule; the final colour is inside the stated envelope."""

    def test_exact_rule_values(self):
        # dequant floor(q*5.1+0.5); snap to 8 (half up, max 248); chroma <= 64 about the middle; luma 40..232 by a uniform shift
        self.assertEqual(RC.dequant([25, 20, 18]), [128, 102, 92])
        self.assertEqual(RC.dequant([50, 0, 1]), [255, 0, 5])
        for q, want, cl in (([25, 20, 18], [128, 104, 96], False), ([25, 25, 25], [128, 128, 128], False),
                            ([0, 0, 0], [40, 40, 40], True), ([50, 0, 0], [160, 96, 96], True),
                            ([50, 50, 50], [232, 232, 232], True), ([40, 12, 10], [160, 104, 96], True)):
            self.assertEqual(RC.roof_rgb(q), (want, cl), q)

    def test_dequant_is_exact_integer_arithmetic(self):
        from fractions import Fraction
        for q in range(51):
            self.assertEqual(RC.dequant([q])[0], math.floor(Fraction(q) * Fraction(51, 10) + Fraction(1, 2)), q)

    def test_neutral_stays_neutral(self):
        """REVIEW P3-1: [18,18,18] became [96,96,88] through a float round trip; now a neutral is a neutral for every input."""
        for q in range(51):
            s, _ = RC.roof_rgb([q, q, q])
            self.assertEqual(len(set(s)), 1, (q, s))
        self.assertEqual(RC.roof_rgb(RC.dequant([0, 0, 0]))[0], [40, 40, 40])
        self.assertEqual(RC.fit([18, 18, 18])[0], [40, 40, 40])
        for v in range(256):
            self.assertEqual(len(set(RC.fit([v, v, v])[0])), 1)

    def test_final_colour_is_always_inside_the_stated_envelope(self):
        """every quantised fact (51^3 triples) and a lattice of 8-bit values (step 5 and the extremes)"""
        lat = list(range(0, 256, 5)) + [251, 252, 253, 254, 255]
        inputs = [RC.dequant(q) for q in itertools.product(range(51), repeat=3)] + [list(t) for t in itertools.product(lat, repeat=3)]
        for rgb in inputs:
            s, _ = RC.fit(rgb)
            if not (all(v % 8 == 0 and 0 <= v <= 248 for v in s) and 40 <= RC.luma(s) <= 232 and max(s) - min(s) <= 64):
                self.fail((rgb, s))
        self.assertEqual((RC.Y_MIN, RC.Y_MAX, RC.CHROMA_MAX, RC.GRID), (40, 232, 64, 8))     # the stated envelope

    def test_inside_envelope_colours_only_snap_and_the_map_is_idempotent(self):
        for rgb in ([128, 102, 92], [100, 100, 110], [200, 190, 180], [60, 60, 60]):
            s, cl = RC.fit(rgb)
            self.assertFalse(cl)
            self.assertEqual(s, [RC.snap(v) for v in rgb])
        for rgb in itertools.product(range(0, 256, 17), repeat=3):
            s, _ = RC.fit(list(rgb))
            self.assertEqual(RC.fit(s), (s, False))

    def test_snap_is_monotone_and_the_luma_weights_sum_to_256(self):
        prev = -1
        for v in range(0, 300):
            cur = RC.snap(v)
            self.assertGreaterEqual(cur, prev)
            prev = cur
        self.assertEqual(RC.snap(251), 248)
        self.assertEqual(RC.snap(4), 8)
        self.assertEqual(RC.snap(3), 0)
        self.assertEqual(RC.luma([255, 255, 255]), 255)
        self.assertEqual(RC.luma([40, 40, 40]), 40)

    def test_chroma_clamp_keeps_hue_order(self):
        for rgb in ([255, 0, 0], [0, 255, 0], [0, 0, 255], [250, 120, 10], [10, 120, 250]):
            s, cl = RC.fit(rgb)
            self.assertTrue(cl)
            self.assertEqual(sorted(range(3), key=lambda i: (rgb[i], i)), sorted(range(3), key=lambda i: (s[i], i)))
            self.assertEqual(max(s) - min(s), 64)


class Denylist(Base):
    def test_denylist_is_mandatory_and_pinned(self):
        p, s = self.write(self.doc())
        dp = self.deny()
        for dl, ds in ((None, self.dsha(dp)), ("", self.dsha(dp)), (self.tmp / "missing.json", "0" * 64), (dp, None), (dp, ""),
                       (dp, "0" * 64), (dp, self.dsha(dp).upper()), (dp, self.dsha(dp)[:-1])):
            with self.subTest(dl=str(dl), ds=ds), self.assertRaises(RC.RoofColourError):
                RC.load(p, s, self.rel, dl, ds)

    def test_symlink_and_empty_file_are_refused(self):
        p, s = self.write(self.doc())
        real = self.deny("real.json")
        link = self.tmp / "link.json"
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to(real)
        with self.assertRaises(RC.RoofColourError) as cm:
            RC.load(p, s, self.rel, link, self.dsha(real))
        self.assertIn("symlink", str(cm.exception))
        for blob in (b"", b" \n\t "):
            e = self.tmp / "empty.json"
            e.write_bytes(blob)
            with self.assertRaises(RC.RoofColourError) as cm:
                RC.load(p, s, self.rel, e, sha(blob))              # even with a matching pin
            self.assertIn("empty", str(cm.exception))

    def test_denylist_inside_the_repository_is_refused(self):
        dp = self.deny()
        with mock.patch.object(RC, "REPO_ROOT", self.tmp):
            with self.assertRaises(RC.RoofColourError) as cm:
                RC.load_denylist(dp, self.dsha(dp), self.rel, {})
        self.assertIn("repository", str(cm.exception))

    def test_malformed_or_stale_denylists_fail_closed(self):
        bowtie = "POLYGON((0 0, 4 4, 4 0, 0 4, 0 0))"
        holey = "POLYGON((0 0, 10 0, 10 10, 0 10, 0 0), (2 2, 4 2, 4 4, 2 4, 2 2))"
        for d in ({"feature_keys": ["way/nope"]}, {"feature_keys": "x"}, {"discs": [{"e": 0, "n": 0}]},
                  {"discs": [{"e": 0, "n": 0, "r_mm": 0}]}, {"discs": [{"e": True, "n": 0, "r_mm": 5}]},
                  {"discs": [{"e": 0, "n": 0, "r_mm": 1000.0}]}, {"discs": [{"e": 0, "n": 0, "r_mm": True}]},
                  {"discs": [{"e": "0", "n": 0, "r_mm": 5}]}, {"discs": [{"e": 0, "n": 0, "r_mm": 5, "x": 1}]}, {"discs": {}},
                  {"polygons_wkt": ["nonsense"]}, {"polygons_wkt": ["POINT(0 0)"]}, {"polygons_wkt": [bowtie]},
                  {"polygons_wkt": ["POLYGON((0 0, 1 0, 1 1, 0 1))"]},                     # ring not closed
                  {"polygons_wkt": [holey]}, {"polygons_wkt": ["MULTIPOLYGON(((0 0,1 0,1 1,0 0)))"]},
                  {"polygons_wkt": [5]}, {"note": 5}, {"zzz": []}):
            with self.subTest(d=d):
                self.rejects(deny=self.deny(**d))
        for crs in (32618, 6347.0, "6347", True, None):                  # REVIEW: fractional / typed CRS codes
            with self.subTest(crs=crs):
                p = self.tmp / "deny_crs.json"
                p.write_text(json.dumps({"crs_epsg": crs, "discs": []}))
                self.rejects(deny=p)
        p = self.tmp / "deny_bad.json"
        p.write_text("not json")
        self.rejects(deny=p)
        p.write_text("[]")
        self.rejects(deny=p)

    def test_duplicate_keys_in_the_denylist_are_rejected(self):
        """REVIEW mutation: a repeated key silently keeps the last value in a plain parse"""
        for raw in ('{"crs_epsg": 6347, "discs": [], "discs": [{"e": 1, "n": 1, "r_mm": 9}]}',
                    '{"crs_epsg": 6347, "crs_epsg": 6347}',
                    '{"crs_epsg": 6347, "discs": [{"e": 1, "n": 1, "r_mm": 9, "r_mm": 2}]}'):
            p = self.tmp / "deny_dup.json"
            p.write_text(raw)
            self.assertIn("denylist", self.rejects(deny=p))

    def test_empty_list_is_explicit_and_applies_nothing(self):
        self.assertEqual(len(self.load(deny=self.deny()).colours), 2)

    def test_denied_building_keeps_the_default_and_the_file_is_not_rejected(self):
        """REVIEW P2-3: a colour on a denied building is not an error; the building is simply not tinted"""
        v = self.ids[0]
        c = self.fp[v].centroid
        wkt = self.fp[v].buffer(0.5).wkt
        for name, dd in (("key", {"feature_keys": ["way/" + v]}), ("disc", {"discs": [self.disc_on(v)]}),
                         ("polygon", {"polygons_wkt": [wkt]}),
                         ("closed boundary", {"discs": [{"e": c.x + 1.0, "n": c.y, "r_mm": 1000}]})):
            with self.subTest(name):
                rc = self.load(deny=self.deny(**dd))
                self.assertNotIn(v, rc.colours)
                self.assertIn(self.ids[1], rc.colours)             # the neighbour keeps its colour
                self.assertFalse(rc.has(v))

    def test_report_carries_no_denied_count_or_detail(self):
        v = self.ids[0]
        a = self.load()
        b = self.load(deny=self.deny(discs=[self.disc_on(v)]))
        self.assertEqual((len(a.colours), len(b.colours)), (2, 1))
        for r in (a.report, b.report):                             # only post-denylist numbers exist, and no total to difference
            self.assertFalse({"with_colour", "materials", "eligible", "measured"} & set(r))
        self.assertEqual(a.report["buildings_in_file"], b.report["buildings_in_file"])
        txt = json.dumps(b.report)
        for w in ("denied", "excluded", "private", "mask"):
            self.assertNotIn(w, txt.lower().replace("denylist", ""))
        self.assertEqual(b.report["denylist"], a.report["denylist"])           # same generic text with or without a hit
        self.assertNotIn(self.dsha(self.deny(discs=[self.disc_on(v)])), txt)

    def test_a_denied_building_without_a_colour_changes_nothing(self):
        rc = self.load(deny=self.deny(discs=[self.disc_on(self.ids[3])]))
        self.assertEqual(sorted(rc.colours), sorted(self.ids[:2]))

    def test_closed_boundary_and_polygon_touch(self):
        import shapely
        v = self.ids[1]
        minx, miny, maxx, maxy = self.fp[v].bounds
        e, n = maxx + 2.0, (miny + maxy) / 2
        d = self.fp[v].distance(shapely.Point(e, n))
        self.assertIn(v, self.load(deny=self.deny(discs=[{"e": e, "n": n, "r_mm": int((d - 0.05) * 1000)}])).colours)   # 5 cm short
        self.assertNotIn(v, self.load(deny=self.deny(discs=[{"e": e, "n": n, "r_mm": int((d + 0.05) * 1000)}])).colours)
        touch = f"POLYGON(({maxx} {miny - 5}, {maxx + 5} {miny - 5}, {maxx + 5} {maxy + 5}, {maxx} {maxy + 5}, {maxx} {miny - 5}))"
        self.assertNotIn(v, self.load(deny=self.deny(polygons_wkt=[touch])).colours)     # shares the boundary: closed set

    def test_disc_is_exact_not_an_inscribed_polygon(self):
        """REVIEW P2-1: a point 0.99999 m from the centre of a 1 m disc, midway between two vertices of any buffer polygon,
        is inside the disc and must be excluded; 1.00001 m is outside; exactly 1 m (the boundary) is inside."""
        import shapely
        dp = self.deny(discs=[{"e": 100.0, "n": 200.0, "r_mm": 1000}])
        for quad_segs in (4, 16, 64):                                  # midway between the vertices of a 4*quad_segs-gon
            half = math.pi / (2 * quad_segs)
            for k in range(0, 4 * quad_segs, max(1, quad_segs // 2)):
                a = (k + 0.5) * 2 * half
                for dist, want in ((0.99999, True), (1.00001, False)):
                    h = shapely.Point(100.0 + dist * math.cos(a), 200.0 + dist * math.sin(a))
                    got = RC.load_denylist(dp, self.dsha(dp), self.rel, {"b": h}) == {"b"}
                    self.assertEqual(got, want, (quad_segs, k, dist))
        for h, want in ((shapely.Point(101.0, 200.0), True), (shapely.Point(100.0, 199.0), True),
                        (shapely.Point(101.000001, 200.0), False), (shapely.Point(100.0, 200.0), True)):
            self.assertEqual(RC.load_denylist(dp, self.dsha(dp), self.rel, {"b": h}) == {"b"}, want, h)
        # a hull edge crossing the disc without a vertex inside it, and a hull that contains the centre
        for poly, want in ((shapely.box(99.5, 190.0, 100.5, 198.99999), False), (shapely.box(99.5, 190.0, 100.5, 199.0), True),
                           (shapely.box(99.5, 190.0, 100.5, 210.0), True), (shapely.box(50.0, 150.0, 150.0, 250.0), True),
                           (shapely.LineString([(99.0, 201.00001), (101.0, 201.00001)]), False),
                           (shapely.LineString([(99.0, 201.0), (101.0, 201.0)]), True)):
            self.assertEqual(RC.load_denylist(dp, self.dsha(dp), self.rel, {"b": poly}) == {"b"}, want, poly.wkt)

    def test_disc_unit_is_millimetres(self):
        import shapely
        for r_mm, want in ((999, False), (1000, True), (1001, True)):
            dp = self.deny(discs=[{"e": 0.0, "n": 0.0, "r_mm": r_mm}])
            self.assertEqual(RC.load_denylist(dp, self.dsha(dp), self.rel, {"b": shapely.Point(1.0, 0.0)}) == {"b"}, want, r_mm)


class Measure(Base):
    """REVIEW P2-3: the facts file is measured for every eligible building; it does not encode the private zone."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        import numpy as np
        xs = [v[0].bounds for v in cls.geo.values()]
        x0, y1 = min(b[0] for b in xs) - 20.0, max(b[3] for b in xs) + 20.0
        nx = int((max(b[2] for b in xs) + 20.0 - x0) / 0.5) + 1
        ny = int((y1 - (min(b[1] for b in xs) - 20.0)) / 0.5) + 1
        rgb = np.zeros((ny, nx, 3), np.float32)
        rgb[:] = (130.0, 120.0, 110.0)
        cls.raster = CF.Raster(rgb, x0, y1, 0.5, "synthetic")
        cls.src = {"date": "2025", "licence": "L", "acknowledgement": "Ack"}

    def test_signature_has_no_mask_or_denylist(self):
        self.assertEqual(list(inspect.signature(RM.measure).parameters), ["rel", "raster", "src"])
        self.assertEqual(sorted(a for a in vars(RM) if "mask" in a.lower() or "exclu" in a.lower() or "deny" in a.lower()), [])
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf), self.assertRaises(SystemExit):
            RM.main(["--release", str(self.reld), "--source", "md", "--out", str(self.tmp / "o.json"), "--exclude-wkt", "x"])

    def test_every_eligible_building_is_measured_and_the_facts_load(self):
        doc, st = RM.measure(self.rel, self.raster, self.src)
        eligible = [i for i in self.ids if self.geo[i][1].size and RC.footprint_polygon(self.geo[i][1]).area >= CF.P["roof_min_building_m2"]]
        self.assertEqual(sorted(i for i, r in doc["buildings"].items() if "colour" in r), sorted(eligible))
        self.assertEqual(st, {"buildings": len(self.ids), "eligible": len(eligible), "with_colour": len(eligible)})
        self.assertEqual(len(eligible), len(self.ids))
        p, s = self.write(doc, "measured.json")
        dp = self.deny()
        rc = RC.load(p, s, self.rel, dp, self.dsha(dp))
        self.assertEqual(sorted(rc.colours), sorted(eligible))
        q = doc["buildings"][self.ids[0]]["colour"]
        self.assertEqual(q[:3], [round(v / 255 / 0.02) for v in (130, 120, 110)])

    def test_eligibility_reconstruction_does_not_reveal_the_private_zone(self):
        """The attack: rebuild the eligible set from public inputs (footprint area, image coverage) and compare with the buildings
        that carry a colour; the difference was the zone. Now the two sets are equal: the zone is not in the facts file."""
        v = self.ids[0]
        doc1, _ = RM.measure(self.rel, self.raster, self.src)
        doc2, _ = RM.measure(self.rel, self.raster, self.src)
        self.assertEqual(RC.canonical(doc1), RC.canonical(doc2))                      # nothing else could enter: no mask input
        reconstructed = {i for i in self.ids if RC.footprint_polygon(self.geo[i][1]).area >= CF.P["roof_min_building_m2"]
                         and self.raster.covers(RC.footprint_polygon(self.geo[i][1]))}
        self.assertEqual({i for i, r in doc1["buildings"].items() if "colour" in r}, reconstructed)
        self.assertIn("colour", doc1["buildings"][v])                                 # the zone building HAS a measured colour here
        # the consumer applies the denylist and the building keeps the default
        p, s = self.write(doc1, "measured2.json")
        dp = self.deny(discs=[self.disc_on(v)])
        rc = RC.load(p, s, self.rel, dp, self.dsha(dp))
        self.assertNotIn(v, rc.colours)
        self.assertEqual(sorted(rc.colours), sorted(set(self.ids) - {v}))

    def test_colour_is_the_cv8_sample_of_the_footprint_inset_one_metre(self):
        """the method is tools/colour_facts.py: median of clean cells inside the footprint inset 1 m (a textured image shows it)"""
        import numpy as np
        import shapely
        ny, nx = self.raster.rgb.shape[:2]
        yy, xx = np.indices((ny, nx))
        tex = np.stack([100 + (xx * 7 + yy * 13) % 50, 90 + (xx * 5 + yy * 3) % 60, 80 + (xx * 11 + yy * 2) % 40], axis=-1).astype(np.float32)
        ras = CF.Raster(tex, self.raster.x0, self.raster.y1, 0.5, "textured")
        doc, _ = RM.measure(self.rel, ras, self.src)
        for i in self.ids:
            pg = RC.footprint_polygon(self.geo[i][1])
            r = CF.sample(ras, shapely.buffer(pg, -1.0), "roof")
            self.assertEqual(doc["buildings"][i]["colour"], CF.quant(r[0]) + [int(round(r[1]))], i)
            wide = CF.sample(ras, pg, "roof")                                   # without the inset the number differs somewhere
        self.assertTrue(any(CF.quant(CF.sample(ras, RC.footprint_polygon(self.geo[i][1]), "roof")[0]) !=
                            doc["buildings"][i]["colour"][:3] for i in self.ids))

    def test_a_building_outside_the_image_or_too_small_has_no_colour_whatever_the_denylist(self):
        small = dict(CF.P, roof_min_building_m2=1e9)
        with mock.patch.object(CF, "P", small):
            doc, st = RM.measure(self.rel, self.raster, self.src)
        self.assertEqual((st["eligible"], st["with_colour"]), (0, 0))
        self.assertTrue(all("colour" not in r for r in doc["buildings"].values()))
        cut = CF.Raster(self.raster.rgb[:10], self.raster.x0, self.raster.y1, 0.5, "cut")
        doc, st = RM.measure(self.rel, cut, self.src)
        self.assertEqual(st["with_colour"], 0)

    def test_partly_covered_buildings_get_no_colour_and_uncoloured_buildings_stay_listed(self):
        """CV-8 rule: a footprint cut by the image edge is not eligible; the file still lists every building (nothing is omitted)"""
        v = self.ids[0]
        b = self.fp[v].bounds
        k = int((self.raster.y1 - (b[1] + b[3]) / 2) / 0.5)                  # the image ends half way through the footprint
        half = CF.Raster(self.raster.rgb[k:], self.raster.x0, self.raster.y1 - k * 0.5, 0.5, "half")
        self.assertFalse(half.covers(RC.footprint_polygon(self.geo[v][1])))
        doc, st = RM.measure(self.rel, half, self.src)
        self.assertNotIn("colour", doc["buildings"][v])
        self.assertEqual(sorted(doc["buildings"]), self.ids)                     # uncoloured buildings are listed, not dropped
        self.assertTrue(all(set(r) >= {"external_keys", "observations", "footprint_sha256"} for r in doc["buildings"].values()))
        p, s = self.write(doc, "half.json")
        dp = self.deny()
        rc = RC.load(p, s, self.rel, dp, self.dsha(dp))
        self.assertNotIn(v, rc.colours)
        self.assertEqual(len(rc.colours), st["with_colour"])
        # nothing coloured at all still loads: the building table is complete
        with mock.patch.object(CF, "P", dict(CF.P, roof_min_building_m2=1e9)):
            doc0, _ = RM.measure(self.rel, self.raster, self.src)
        p, s = self.write(doc0, "none.json")
        self.assertEqual(len(RC.load(p, s, self.rel, dp, self.dsha(dp)).colours), 0)

    def test_measure_refuses_an_output_path_inside_the_repository(self):
        with mock.patch.object(RC, "REPO_ROOT", self.tmp):
            with self.assertRaises(RC.RoofColourError):
                RM.main(["--release", str(self.reld), "--source", "md", "--out", str(self.tmp / "inside.json")])

    def test_tool_prints_no_counts(self):
        """a printed measured/coloured total minus the build's applied count would give the denied count"""
        import io
        import contextlib
        out = self.tmp / "printed" / "f.json"
        buf = io.StringIO()
        fake = dict(CF.SOURCES["md"], load=lambda: self.raster)
        with mock.patch.dict(CF.SOURCES, {"md": fake}), contextlib.redirect_stdout(buf):
            RM.main(["--release", str(self.reld), "--source", "md", "--out", str(out)])
        txt = buf.getvalue()
        self.assertEqual(sorted(txt.split()), sorted([str(out), sha(out.read_bytes())]))
        self.assertEqual((out.parent / "f.json.sha256").read_text(), f"{sha(out.read_bytes())}  f.json\n")

    def test_outputs_are_fresh_files_never_followed_or_overwritten(self):
        repo = self.tmp / "fakerepo"
        repo.mkdir(exist_ok=True)
        (repo / "tracked.txt").write_text("keep")
        outside = self.tmp / "outside"
        outside.mkdir(exist_ok=True)
        with mock.patch.object(RC, "REPO_ROOT", repo.resolve()):
            # hard link to a repo file: the destination exists, so it is refused and the repo file is untouched
            hl = outside / "hl.json"
            os.link(repo / "tracked.txt", hl)
            with self.assertRaises(RC.RoofColourError):
                RC.write_new(hl, b"x")
            self.assertEqual((repo / "tracked.txt").read_text(), "keep")
            # a symlinked destination / sidecar (dangling or to the repo) is refused, nothing is written through it
            sl = outside / "sl.json"
            sl.symlink_to(repo / "newfile")
            with self.assertRaises(RC.RoofColourError):
                RC.write_new(sl, b"x")
            self.assertFalse((repo / "newfile").exists())
            sl2 = outside / "sl2.sha256"
            sl2.symlink_to(repo / "tracked.txt")
            with self.assertRaises(RC.RoofColourError):
                RC.write_new(sl2, b"x")
            self.assertEqual((repo / "tracked.txt").read_text(), "keep")
            # a symlinked parent directory that resolves into the repo
            pd = outside / "pd"
            pd.symlink_to(repo, target_is_directory=True)
            with self.assertRaises(RC.RoofColourError):
                RC.write_new(pd / "f.json", b"x")
            self.assertEqual(sorted(p.name for p in repo.iterdir()), ["tracked.txt"])
            # an existing regular file is never overwritten; a good path is created fresh, no temp left behind
            ex = outside / "ex.json"
            ex.write_text("old")
            with self.assertRaises(RC.RoofColourError):
                RC.write_new(ex, b"new")
            self.assertEqual(ex.read_text(), "old")
            ok = outside / "ok.json"
            RC.write_new(ok, b"data")
            self.assertEqual(ok.read_bytes(), b"data")
            self.assertEqual(ok.stat().st_nlink, 1)
            self.assertFalse([p for p in outside.iterdir() if p.name.endswith(".tmp")])

    def test_tool_never_writes_through_a_planted_link(self):
        """the tool's own outputs (facts and sidecar) are fresh files: a symlinked or hard-linked destination is refused"""
        repo = self.tmp / "fakerepo2"
        repo.mkdir(exist_ok=True)
        victim = repo / "tracked.txt"
        victim.write_text("keep")
        d = self.tmp / "planted"
        d.mkdir(exist_ok=True)
        fake = dict(CF.SOURCES["md"], load=lambda: self.raster)
        args = lambda name: ["--release", str(self.reld), "--source", "md", "--out", str(d / name)]
        with mock.patch.dict(CF.SOURCES, {"md": fake}), mock.patch.object(RC, "REPO_ROOT", repo.resolve()):
            (d / "a.json.sha256").symlink_to(victim)                 # planted sidecar
            with self.assertRaises(RC.RoofColourError):
                RM.main(args("a.json"))
            self.assertEqual(victim.read_text(), "keep")
            self.assertFalse((d / "a.json").exists())               # no facts file left without its sidecar
            os.link(victim, d / "b.json")                           # planted hard link as the facts destination
            with self.assertRaises(RC.RoofColourError):
                RM.main(args("b.json"))
            self.assertEqual(victim.read_text(), "keep")
            # a planted symlink at the temp name is not followed either
            (d / f".c.json.{os.getpid()}.tmp").symlink_to(victim)
            with self.assertRaises((RC.RoofColourError, OSError)):
                RM.main(args("c.json"))
            self.assertEqual(victim.read_text(), "keep")

    def test_the_repository_holds_no_roof_colour_facts_file(self):
        """the facts hold colour numbers for the private zone: they live in the data root, never in the repo"""
        hits = []
        for p in RC.REPO_ROOT.rglob("*"):
            if p.is_file() and ".git" not in p.parts and p.suffix == ".json" and p.stat().st_size < 20_000_000:
                if RC.KIND in p.read_text(errors="ignore")[:4000]:
                    hits.append(str(p.relative_to(RC.REPO_ROOT)))
            if p.is_file() and "roof_colour_facts" in p.name and p.suffix != ".py":
                hits.append(str(p.relative_to(RC.REPO_ROOT)))
        self.assertEqual(hits, [])


class Hooks(Base):
    """The two places a colour is applied touch ONLY the roof triangles of the bound building."""

    def rc(self):
        return self.load(self.doc({i: [25, 20, 18, 80] for i in self.ids[:2]}))

    def test_flat_hook_only_up_faces_of_class_building_with_a_fact(self):
        rc = self.rc()
        rel = Release(self.reld)
        tex = LV.TextureSets(None)
        vm = next(v for v in rel.visual_meshes() if v["class"] == "building" and v["feature_id"] == self.ids[0])
        fn = FA.M.face_normals(vm["P"], vm["T"])[0]
        up = int((fn[:, 2] >= LV.ROOF_NZ).sum())
        self.assertTrue(0 < up < len(vm["T"]))               # the box has roof and wall triangles
        def run(cls, fid, rcx):
            col = B.Collector(128.0)
            B._add_feature_visual(col, rel, tex, vm["material"], vm["P"], vm["T"], vm["N"], None, fid, cls, None, rcx)
            return {k[2]: sum(len(c[0]) for c in v) for k, v in col.visual.items()}
        got = run("building", self.ids[0], rc)
        mine = {k: v for k, v in got.items() if k.startswith(RC.PREFIX)}
        self.assertEqual(sum(mine.values()), up)             # exactly the up-facing triangles
        self.assertEqual(sum(got.values()), len(vm["T"]))    # nothing lost, nothing added
        for cls, fid, r in (("tree", self.ids[0], rc), ("building", self.ids[3], rc), ("building", self.ids[0], None)):
            self.assertFalse([k for k in run(cls, fid, r) if k.startswith(RC.PREFIX)], (cls, fid))

    def test_flat_roof_uvs_are_those_of_the_original_material(self):
        """REVIEW P3-2: the swap is a material swap only; every vertex position and UV with the flag on equals the flag off"""
        import numpy as np
        rel = Release(self.reld)
        tex = LV.TextureSets(None)
        rc = self.rc()
        vm = next(v for v in rel.visual_meshes() if v["class"] == "building" and v["feature_id"] == self.ids[0])
        orig_name = LV.visual_material_name(LV.material_key(vm["material"], True)[0])

        class RL:                                   # a road look that records which material info the paving UVs were laid with
            def __init__(self):
                self.seen = []

            def surface_parts(self_, fid, cls, o3e_id, P, T, N):
                return [(None, P, T, N, None)]

            def paving_uv(self_, fid, info, P, T):
                self_.seen.append(info)
                return np.stack([P[:, 0] * 0.37, P[:, 1] * 0.11], axis=1)

        def run(rcx, rl):
            col = B.Collector(128.0)
            B._add_feature_visual(col, rel, tex, vm["material"], vm["P"], vm["T"], vm["N"], rl, self.ids[0], "building", None, rcx)
            return col

        def rows(col):
            return sorted(tuple(r) for v in col.visual.values() for c in v
                          for r in np.concatenate([c[0].reshape(-1, 3), c[2].reshape(-1, 2)], axis=1).tolist())
        for rl_on, rl_off in ((None, None), (RL(), RL())):
            off, on = run(None, rl_off), run(rc, rl_on)
            self.assertTrue([k for k in on.visual if k[2].startswith(RC.PREFIX)])
            self.assertEqual(rows(off), rows(on))                              # positions AND uv, bit for bit
            self.assertEqual(on.mat_info[rc.name(self.ids[0])]["repeat"], off.mat_info[orig_name]["repeat"])
            if rl_on is not None:
                self.assertTrue(rl_on.seen)
                self.assertTrue(all(i["repeat"] == off.mat_info[orig_name]["repeat"] and i["o3e_id"] != RC.O3E_ID for i in rl_on.seen))
                self.assertEqual(len(rl_on.seen), len(rl_off.seen))

    def test_steep_roof_uvs_are_unchanged_by_the_swap(self):
        import numpy as np
        rel = Release(self.reld)

        def run(rcx):
            with mock.patch.object(LV, "ROOF_NZ", 1.5):
                fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, T1.STYLE, roof_nz=LV.ROOF_NZ,
                                 log=lambda *a: None, roof_colour=rcx)
                for vm in rel.visual_meshes():
                    if vm["class"] == "building":
                        fac.take(vm, vm["T"])
                fac.generate()
            return {m: a for m, a in fac.out.arrays()}
        off, on = run(None), run(self.rc())
        roofs_off = [m for m in off if m == FA.MAT_ROOF]
        roofs_on = [m for m in on if m == FA.MAT_ROOF or m.startswith(RC.PREFIX)]
        self.assertTrue([m for m in on if m.startswith(RC.PREFIX)])
        a = np.concatenate([off[m][3] for m in roofs_off])
        b = np.concatenate([on[m][3] for m in roofs_on])
        self.assertEqual(a.shape, b.shape)
        self.assertEqual(sorted(map(tuple, a)), sorted(map(tuple, b)))               # same UV rows (grouping by material differs)

    def test_steep_hook_never_renames_the_wall_soup(self):
        rc = self.rc()
        rel = Release(self.reld)
        fid = self.ids[0]
        orig = FA.Facades.take

        def take(self_, vm, T):
            out = orig(self_, vm, T)
            if vm["feature_id"] == fid and len(vm["T"]):
                self_.rest_wall[fid].append(vm["P"][vm["T"][:1]])     # a non-wall, non-steep triangle
            return out
        fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, T1.STYLE, log=lambda *a: None,
                         roof_colour=rc)
        with mock.patch.object(FA.Facades, "take", take):
            for vm in rel.visual_meshes():
                if vm["class"] == "building":
                    fac.take(vm, vm["T"])
        fac.generate()
        self.assertFalse([m for m, _ in fac.out.arrays() if m.startswith(RC.PREFIX)])


class EndToEnd(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        kw = dict(log=lambda *a: None, write_zip=False, facades=T1.STYLE)
        cls.off = B.build(cls.reld, cls.tmp / "off", cls.tmp / "route.json", None, **kw)
        facts = cls.doc(cls, {cls.ids[0]: [25, 20, 18, 80], cls.ids[1]: [30, 30, 33, 120], cls.ids[2]: [40, 12, 10, 60]})
        cls.fp_path, cls.fp_sha = cls.write(cls, facts)
        cls.dl = cls.deny(cls)
        cls.dls = sha(cls.dl.read_bytes())
        cls.on = B.build(cls.reld, cls.tmp / "on", cls.tmp / "route.json", None, roof_colour_facts=cls.fp_path,
                         roof_colour_facts_sha256=cls.fp_sha, roof_colour_denylist=cls.dl, roof_colour_denylist_sha256=cls.dls, **kw)

    def files(self, d):
        return {str(p.relative_to(d)): p for p in sorted(Path(d).rglob("*")) if p.is_file()}

    def test_default_has_no_roof_colour_anything(self):
        self.assertNotIn("roof_colour", self.off)
        self.assertNotIn(RC.PREFIX, json.dumps(self.off))
        self.assertFalse(any(RC.PREFIX in p.read_text(errors="ignore") for p in self.files(self.tmp / "off").values()
                             if p.suffix in (".json", ".md")))

    def test_flag_changes_materials_only_not_geometry_or_collision(self):
        a, b = self.files(self.tmp / "off"), self.files(self.tmp / "on")
        for k, p in a.items():
            if "collision" in k or k.endswith(".o3col"):
                self.assertEqual(p.read_bytes(), b[k].read_bytes(), k)
        self.assertEqual(self.off["triangles"] if "triangles" in self.off else None, self.on["triangles"] if "triangles" in self.on else None)
        self.assertIn("roof_colour", self.on)
        ap = self.on["roof_colour"]["applied"]
        self.assertGreaterEqual(ap["buildings"], 1)
        self.assertEqual(ap["pavilion_owned_not_tinted"], 0)

    def test_materials_json_gets_flat_colour_roofs_without_textures(self):
        mj = json.loads(next(p for k, p in self.files(self.tmp / "on").items() if k.endswith("main.materials.json")).read_text())
        rc = {k: v for k, v in mj.items() if k.startswith(RC.PREFIX)}
        self.assertTrue(rc)
        for v in rc.values():
            st = v["Stages"][0]
            self.assertNotIn("baseColorMap", st)
            self.assertEqual(len(st["baseColorFactor"]), 4)

    def test_second_build_is_identical(self):
        facts_p, facts_s = self.fp_path, self.fp_sha
        B.build(self.reld, self.tmp / "on2", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                facades=T1.STYLE, roof_colour_facts=facts_p, roof_colour_facts_sha256=facts_s, roof_colour_denylist=self.dl, roof_colour_denylist_sha256=self.dls)
        a, b = self.files(self.tmp / "on"), self.files(self.tmp / "on2")
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            self.assertEqual(a[k].read_bytes(), b[k].read_bytes(), k)

    def test_a_denied_building_keeps_the_default_roof_in_the_build(self):
        dl = self.deny("deny_b.json", discs=[self.disc_on(self.ids[0])])
        rep = B.build(self.reld, self.tmp / "den", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                      facades=T1.STYLE, roof_colour_facts=self.fp_path, roof_colour_facts_sha256=self.fp_sha,
                      roof_colour_denylist=dl, roof_colour_denylist_sha256=sha(dl.read_bytes()))
        self.assertEqual(rep["roof_colour"]["applied"]["buildings"], 2)          # 3 in the file, one denied: not an error
        self.assertNotIn("with_colour", rep["roof_colour"])
        self.assertNotIn("denied", json.dumps(rep["roof_colour"]).lower())

    def test_flat_roofs_counted_as_flat_and_default_has_no_steep(self):
        ap = self.on["roof_colour"]["applied"]
        self.assertGreater(ap["triangles"]["flat"], 0)
        self.assertEqual(ap["triangles"]["steep"], 0)
        self.assertEqual(ap["buildings"], 3)

    def test_steep_roofs_take_the_same_colour_through_the_facade_path(self):
        # raising the flat-roof threshold turns every up-facing roof triangle into a pitched one (the facade path owns it)
        with mock.patch.object(LV, "ROOF_NZ", 1.5):
            rep = B.build(self.reld, self.tmp / "steep", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                          facades=T1.STYLE, roof_colour_facts=self.fp_path, roof_colour_facts_sha256=self.fp_sha,
                          roof_colour_denylist=self.dl, roof_colour_denylist_sha256=self.dls)
        ap = rep["roof_colour"]["applied"]
        self.assertGreater(ap["triangles"]["steep"], 0)
        self.assertEqual(ap["triangles"]["flat"], 0)
        mj = json.loads(next(p for k, p in self.files(self.tmp / "steep").items() if k.endswith("main.materials.json")).read_text())
        self.assertTrue([k for k in mj if k.startswith(RC.PREFIX)])
        self.assertNotIn("baseColorMap", next(v for k, v in mj.items() if k.startswith(RC.PREFIX))["Stages"][0])

    def test_cli_names_the_three_flags(self):
        import subprocess
        out = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "compiler/adapters/beamng/run.py"), "build", "--help"],
                             capture_output=True, text=True).stdout
        for f in ("--roof-colour-facts ", "--roof-colour-facts-sha256", "--roof-colour-denylist", "--roof-colour-denylist-sha256"):
            self.assertIn(f.strip(), out)

    def test_cli_plumbs_all_three_flags_into_the_build(self):
        from beamng import run as RUN
        out = self.tmp / "cli"
        args = ["build", "--release", str(self.reld), "--out", str(out), "--route", str(self.tmp / "route.json"), "--facades", T1.STYLE,
                "--no-zip", "--level", "o3e_cv9_cli", "--roof-colour-facts", str(self.fp_path),
                "--roof-colour-facts-sha256", self.fp_sha, "--roof-colour-denylist", str(self.dl),
                "--roof-colour-denylist-sha256", self.dls]
        RUN.main(args)
        rep = json.loads((out / "build_report.json").read_text())
        self.assertEqual(rep["roof_colour"]["applied"]["buildings"], 3)
        # each of the three flags is needed: dropping one fails closed
        for drop in ("--roof-colour-facts-sha256", "--roof-colour-denylist", "--roof-colour-denylist-sha256"):
            i = args.index(drop)
            with self.assertRaises(Exception):
                RUN.main(args[:i] + args[i + 2:] + ["--out", str(self.tmp / "cli_bad")])

    def test_flag_arguments_are_a_set(self):
        kw = dict(log=lambda *a: None, write_zip=False, facades=T1.STYLE)
        for extra in ({"roof_colour_facts_sha256": self.fp_sha}, {"roof_colour_denylist": self.dl}, {"roof_colour_denylist_sha256": self.dls}):
            with self.assertRaises(ValueError):
                B.build(self.reld, self.tmp / "x", self.tmp / "route.json", None, **kw, **extra)
        with self.assertRaises(ValueError):                              # needs --facades
            B.build(self.reld, self.tmp / "x", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False,
                    roof_colour_facts=self.fp_path, roof_colour_facts_sha256=self.fp_sha, roof_colour_denylist=self.dl, roof_colour_denylist_sha256=self.dls)
        with self.assertRaises(RC.RoofColourError):                      # no denylist
            B.build(self.reld, self.tmp / "x", self.tmp / "route.json", None, **kw, roof_colour_facts=self.fp_path,
                    roof_colour_facts_sha256=self.fp_sha)

    def test_bad_facts_reject_the_build_before_any_output(self):
        p, s = self.write(self.doc({self.ids[0]: [99, 0, 0, 80]}), "bad.json")
        out = self.tmp / "badout"
        with self.assertRaises(RC.RoofColourError):
            B.build(self.reld, out, self.tmp / "route.json", None, log=lambda *a: None, write_zip=False, facades=T1.STYLE,
                    roof_colour_facts=p, roof_colour_facts_sha256=s, roof_colour_denylist=self.dl, roof_colour_denylist_sha256=self.dls)
        self.assertFalse(any(out.glob("**/*.dae")))


if __name__ == "__main__":
    unittest.main()
