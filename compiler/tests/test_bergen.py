"""M1-b tests: Norway profile adapters and Bergen slice invariants (contrasting terrain: slopes, sea, NVDB bridges and
tunnels, OSM fallback layers).

Unit tests use small synthetic inputs (always run). Region tests compile the Bergen slice twice from clean (about
2-4 min on a loaded machine) and are skipped if the downloaded data are absent.
Fail-first / detection evidence (greenfield): each invariant test also feeds a deliberately broken variant (tunnel
draped onto / lifted through the terrain, deck flattened onto the ground, missing terms, tunnel linkage disabled)
to the same check and asserts that it is detected.
Run: <venv python> -I -B -m unittest discover -s compiler/tests -t .
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler import product_formats
from compiler.adapters import AdapterError
from compiler.observations import Kind, ProvenanceError

REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ.get("O3E_DATA_ROOT", "/home/tecnagamer/open3dearth-data"))
REGION = REPO / "compiler" / "real" / "regions" / "bergen_slice1.json"
HAVE_DATA = (DATA_ROOT / "raw" / "nvdb" / "bergen_slice1" / "vegobjekter_67_tunnellop.json").exists()


def _sidecar(p: Path, licence: str):
    from compiler.real.sources import sha256_file
    d = sha256_file(p)
    Path(str(p) + ".provenance.json").write_text(json.dumps(
        {"licence_id": licence, "attribution": "test", "sha256": d.split(":")[1],
         "retrieval_time_utc": "2026-12-03T00:00:00Z"}))


def _nvdb_obj(oid, z=5.0, ended=None, name="B"):
    return {"id": oid, "metadata": {"type": {"id": 60}, "versjon": 1, "startdato": "2025-01-01", "sluttdato": ended},
            "egenskaper": [{"navn": "Navn", "verdi": name}, {"navn": "Bredde", "verdi": 7.5}],
            "geometri": {"wkt": f"LINESTRING Z (10 10 {z}, 50 10 {z})", "srid": 5973},
            "lokasjon": {"stedfestinger": [{"type": "Linje", "veglenkesekvensid": 7, "startposisjon": 0.1,
                                            "sluttposisjon": 0.2, "kjørefelt": ["1", "3"]}]}}


class TestNorwayAdapters(unittest.TestCase):
    def test_sidecar_licence_must_match_terms_registry(self):
        from compiler.real.sources import open_input
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.json"
            p.write_text("{}")
            spec = {"path": "x.json", "source_id": "no.nvdb.bru", "kind": "nvdb_obj"}
            _sidecar(p, "NLOD-2.0")
            inp = open_input("x", spec, Path(tmp))
            self.assertEqual(inp.provenance().licence_id, "NLOD-2.0")
            self.assertEqual(inp.provenance().terms, ("no.nvdb@1",))
            _sidecar(p, "CC0-1.0")                                  # wrong legal label -> refused
            with self.assertRaises(AdapterError):
                open_input("x", spec, Path(tmp))
            # free-text Hoydedata label is accepted only because the terms record lists it verbatim
            spec_h = {"path": "x.json", "source_id": "no.hoydedata.dtm1", "kind": "hoydedata"}
            _sidecar(p, "CC-BY-4.0 (dataset, per DATA-1 4a); service record: INSPIRE noConditionsApply")
            self.assertEqual(open_input("x", spec_h, Path(tmp)).provenance().licence_id, "CC-BY-4.0")
            _sidecar(p, "CC-BY-4.0 (dataset); something else")
            with self.assertRaises(AdapterError):
                open_input("x", spec_h, Path(tmp))
            _sidecar(p, "ODbL-1.0")
            spec_o = {"path": "x.json", "source_id": "org.osm.overpass", "kind": "osm"}
            self.assertEqual(open_input("x", spec_o, Path(tmp)).provenance().licence_id, "ODbL-1.0")

    def test_nvdb_objects_lifecycle_sentinel_duplicates(self):
        from compiler.real.sources import open_input
        from compiler.real.sources_no import load_nvdb_objects
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "b.json"
            spec = {"path": "b.json", "source_id": "no.nvdb.bru", "kind": "nvdb_obj"}
            objs = [_nvdb_obj(1), _nvdb_obj(2, ended="2025-06-01"), _nvdb_obj(3, z=-999999.0), _nvdb_obj(1)]
            p.write_text(json.dumps({"vegobjekttype": 60, "objekter": objs}))
            _sidecar(p, "NLOD-2.0")
            recs, rep = load_nvdb_objects(open_input("b", spec, Path(tmp)), (0, 0, 100, 100))
            self.assertEqual([r.key for r in recs], ["1"])
            self.assertEqual((rep.dropped_ended, rep.dropped_empty, rep.kept), (1, 1, 1))
            self.assertEqual(recs[0].props["bredde_mm"], 7500)
            self.assertEqual(recs[0].props["kjorefelt"], "1,3")
            self.assertEqual(recs[0].refs, ((7, 0.1, 0.2),))
            objs[3] = _nvdb_obj(1, name="other")                   # same id, different content -> no silent pick
            p.write_text(json.dumps({"vegobjekttype": 60, "objekter": objs}))
            _sidecar(p, "NLOD-2.0")
            with self.assertRaises(AdapterError):
                load_nvdb_objects(open_input("b", spec, Path(tmp)), (0, 0, 100, 100))

    def test_linear_reference_overlap_and_lane_side(self):
        from compiler.real.scene_no import _lane_side
        from compiler.real.sources_no import NvdbObject, refs_overlap
        self.assertTrue(refs_overlap(((7, 0.0, 0.5),), ((7, 0.4, 0.9),)))
        self.assertFalse(refs_overlap(((7, 0.0, 0.4),), ((7, 0.4, 0.9),)))     # touching is not overlap
        self.assertFalse(refs_overlap(((7, 0.0, 0.5),), ((8, 0.0, 0.5),)))
        mk = lambda lanes: NvdbObject("1", 67, np.zeros((2, 3)), {"kjorefelt": lanes} if lanes else {}, (), "")  # noqa
        self.assertEqual([_lane_side(mk(x)) for x in ("1,3", "2,4", "1,2", "")], [1, -1, 0, 0])

    def test_sea_polygon_follows_coastline_orientation(self):
        from compiler.real.sources_no import OsmRecord, sea_polygon
        box = (0.0, 0.0, 100.0, 100.0)
        line = shapely.linestrings([[0.0, 50.0], [100.0, 50.0]])        # heading east: water on the right = south
        sea, votes = sea_polygon([OsmRecord("way/1", line, {"natural": "coastline"})], box)
        self.assertAlmostEqual(sea.area, 5000.0, places=3)
        self.assertLess(sea.centroid.y, 50.0)
        rev = shapely.linestrings([[100.0, 50.0], [0.0, 50.0]])
        sea2, _ = sea_polygon([OsmRecord("way/1", rev, {"natural": "coastline"})], box)
        self.assertGreater(sea2.centroid.y, 50.0)
        self.assertTrue(sea_polygon([], box)[0].is_empty)

    def test_terms_gate_rejects_missing_or_wrong_terms(self):
        """Detection evidence for 'provenance/terms on all features': the gate fails closed."""
        from compiler.real import scene_no, sources
        from compiler.observations import Provenance
        from compiler.terms import check_provenance
        reg = sources.terms_registry()
        ok = Provenance("org.osm.overpass", "v; sha256:0", "2026", "2026", "ODbL-1.0", "OSM", ("osm-overpass@1",),
                        ("org.osm@1",))
        check_provenance(ok, Kind.OBSERVED, reg, scene_no.STEP_EVIDENCE, "ok")
        bad = [Provenance("org.osm.overpass", "v", "2026", "2026", "ODbL-1.0", "OSM", ("osm-overpass@1",), ()),
               Provenance("org.osm.overpass", "v", "2026", "2026", "CC0-1.0", "OSM", ("osm-overpass@1",), ("org.osm@1",)),
               Provenance("no.nvdb.bru", "v", "2026", "2026", "ODbL-1.0", "x", ("nvdb-vegobjekt@1",), ("org.osm@1",))]
        for p in bad:
            with self.assertRaises(ProvenanceError):
                check_provenance(p, Kind.INFERRED, reg, scene_no.STEP_EVIDENCE, "bad")
        # an INFERS step can never be labelled OBSERVED (tunnel corridor geometry is inferred)
        inf = Provenance("no.nvdb.tunnellop", "v", "2026", "2026", "NLOD-2.0", "x",
                         ("nvdb-vegobjekt@1", "tunnel-corridor@1"), ("no.nvdb@1",))
        with self.assertRaises(ProvenanceError):
            check_provenance(inf, Kind.OBSERVED, reg, scene_no.STEP_EVIDENCE, "inf")
        check_provenance(inf, Kind.INFERRED, reg, scene_no.STEP_EVIDENCE, "inf")


def _attrs(f):
    return dict((k, v) for k, v in f["attributes"])


@unittest.skipUnless(HAVE_DATA, "Bergen slice data not present")
def z_at(tris, pts, eps=1e-9):
    """Test helper (moved from the deleted ownership_scaled): per point (min z, max z) over all triangles containing
    it in XY (NaN where none). Used only to construct a draped-bore counterexample."""
    n = len(pts)
    zmin, zmax = np.full(n, np.inf), np.full(n, -np.inf)
    lo, hi = tris[:, :, :2].min(axis=1), tris[:, :, :2].max(axis=1)
    for k0 in range(0, n, 64):
        p = pts[k0:k0 + 64]
        cand = np.nonzero(np.any((lo[None, :, 0] <= p[:, None, 0]) & (p[:, None, 0] <= hi[None, :, 0]) &
                                 (lo[None, :, 1] <= p[:, None, 1]) & (p[:, None, 1] <= hi[None, :, 1]), axis=0))[0]
        if not len(cand):
            continue
        t = tris[cand]
        x0, y0, z0 = t[:, 0, 0], t[:, 0, 1], t[:, 0, 2]
        x1, y1, z1 = t[:, 1, 0], t[:, 1, 1], t[:, 1, 2]
        x2, y2, z2 = t[:, 2, 0], t[:, 2, 1], t[:, 2, 2]
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        px, py = p[:, None, 0], p[:, None, 1]
        l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / det
        l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / det
        inside = (1.0 - l1 - l2 >= -eps) & (l1 >= -eps) & (l2 >= -eps)
        z = z0 * (1.0 - l1 - l2) + z1 * l1 + z2 * l2
        zmin[k0:k0 + 64] = np.where(inside, z, np.inf).min(axis=1)
        zmax[k0:k0 + 64] = np.where(inside, z, -np.inf).max(axis=1)
    zmin[~np.isfinite(zmin)] = np.nan
    zmax[~np.isfinite(zmax)] = np.nan
    return zmin, zmax


class TestBergenRegion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real
        cls.pr = pipeline_real
        cls._td = tempfile.TemporaryDirectory(prefix="o3e-m1b-", dir=os.environ.get("O3E_TEST_TMP"))
        cls.tmp = Path(cls._td.name)
        cls.r1 = pipeline_real.compile_region(REGION, cls.tmp / "a", DATA_ROOT)
        cls.rel = Path(cls.r1["release_dir"])
        cls.features = product_formats.read_feature_records(cls.rel)
        cls.byid = {f["feature_id"]: f for f in cls.features}
        cls.prov = json.loads((cls.rel / "provenance.json").read_bytes())
        cls.own = json.loads((cls.rel / "ownership.json").read_bytes())
        cls.manifest = json.loads((cls.rel / "manifest.json").read_bytes())
        region = pipeline_real.load_region(REGION)
        cls.frame = pipeline_real.region_frame(region, pipeline_real.make_converter(region))

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def tris(self, f):
        pos = np.array(f["positions_q"], dtype=np.int64).reshape(-1, 3)
        tri = np.array(f["triangles"], dtype=np.int64).reshape(-1, 3)
        return self.frame.ecef_q_to_local(pos)[tri]

    def fp(self, f):
        """XY footprint of the non-vertical triangles (M0-S2: local helper; ownership_scaled was deleted)."""
        t = self.tris(f)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        t = t[np.abs(n[:, 2]) > 0.05 * np.sqrt((n * n).sum(axis=1))]
        if not len(t):
            return shapely.Polygon()
        return shapely.union_all(shapely.polygons(np.concatenate([t[:, :, :2], t[:, :1, :2]], axis=1)))

    def qclaim(self, f_or_id, cls, tris_local=None):
        """Exact-gate claim: the shipped quanta of a feature, or local triangles re-quantized through the frame."""
        from compiler.ownership_exact import Claim
        if tris_local is None:
            f = f_or_id
            return Claim(f["feature_id"], cls, np.array(f["positions_q"], np.int64).reshape(-1, 3),
                         np.array(f["triangles"], np.int64).reshape(-1, 3))
        v = tris_local.reshape(-1, 3)
        uniq, inv = np.unique(v, axis=0, return_inverse=True)
        return Claim(f_or_id, cls, self.frame.local_to_ecef_q(uniq), inv.reshape(-1, 3).astype(np.int64))

    def validate(self, claims, xs):
        from compiler.ownership_exact import validate
        return validate(claims, xs, self.frame)

    def of_class(self, *cls):
        return [f for f in self.features if f["class"] in cls]

    # ---- determinism -------------------------------------------------------------------------------------------
    def test_deterministic_bytes_and_incremental_rerun(self):
        r2 = self.pr.compile_region(REGION, self.tmp / "b", DATA_ROOT)
        self.assertEqual(self.r1["release"], r2["release"])
        for p in sorted(self.rel.iterdir()):
            self.assertEqual(p.read_bytes(), (Path(r2["release_dir"]) / p.name).read_bytes(), p.name)
        r3 = self.pr.compile_region(REGION, self.tmp / "b", DATA_ROOT)
        self.assertEqual(r3["executed"], 0)
        self.assertEqual(self.pr.verify_region(REGION, self.tmp / "b", DATA_ROOT)["status"], "OK")

    # ---- tunnels ------------------------------------------------------------------------------------------------
    def test_tunnel_not_collapsed_into_terrain(self):
        self.assertEqual(self.own["status"], "OK")
        bores = self.of_class("tunnel_bore")
        roads = self.of_class("tunnel_road")
        names = {_attrs(f)["nvdb_name"] for f in bores}
        self.assertEqual(len(names), 4, names)                     # all four NVDB Tunnelløp have a bored section
        self.assertEqual(len(self.of_class("tunnel_portal")), 4)    # one portal per in-bbox endpoint
        tun_ids = {f["feature_id"] for f in bores + roads}
        decl = [s for s in self.own["stacked"] if s["declared_crossing"] and s["lower"] in tun_ids]
        self.assertTrue({s["lower"] for s in decl} == tun_ids)    # every tunnel surface has terrain/road above it
        for s in decl:
            self.assertIn(self.byid[s["upper"]]["class"], ("terrain", "road", "water"))
            self.assertGreaterEqual(s["min_separation_mm_approx"], 150)
        # The exact gate also reports a stack where a bore ceiling ends above ITS OWN portal floor at the mouth:
        # V-up is tilted from the construction vertical, so the ceiling's mouth edge (H above the floor seam)
        # projects up to H * tilt over the approach. M1-fix (M1-R04): that exemption is now a real assertion, not a
        # key-prefix match: the pair must be (bore ceiling, floor of a portal of the same tunnel), the portal floor
        # must share a conforming seam (>= 90 % of the width) with THIS run's floor, and the overlap must lie within
        # d_max = H * (tilt of V-up + D / R) * 1.25 + 2 mm of the seam. Every other terrain/road/water surface must
        # never lie below a tunnel surface.
        exempt = [s for s in self.own["stacked"] if s["upper"] in tun_ids and
                  self.byid[s["lower"]]["class"] in ("terrain", "road", "water")]
        for s in exempt:
            self.assertEqual(self.mouth_problems(self.byid[s["upper"]], self.byid[s["lower"]]), [], s)

    def _key(self, f):
        return f["external_keys"][0][1]

    def _oblique(self, tris_local):
        """Project local ENU triangles along V-up (the gate's projection axis) onto the local horizontal plane."""
        from compiler import ownership_exact as OX
        m = OX.frame_matrix(self.frame).astype(np.float64)[2]
        u = self.frame.basis @ (m / np.linalg.norm(m))                 # V-up in local ENU
        t = tris_local.copy()
        t[:, :, 0] -= t[:, :, 2] * u[0] / u[2]
        t[:, :, 1] -= t[:, :, 2] * u[1] / u[2]
        return t, float(np.hypot(u[0], u[1]) / u[2])

    def _flat_fp(self, tris_local):
        t, _ = self._oblique(tris_local)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        t = t[np.abs(n[:, 2]) > 0.05 * np.sqrt((n * n).sum(axis=1))]
        return shapely.union_all(shapely.polygons(np.concatenate([t[:, :, :2], t[:, :1, :2]], axis=1)))

    def mouth_problems(self, upper, lower, upper_tris=None):
        """Problems with treating (upper, lower) as the bore-ceiling-over-own-portal mouth stack (see above)."""
        ku, kl = self._key(upper), self._key(lower)
        if upper["class"] != "tunnel_bore" or "#bore" not in ku or lower["class"] != "road":
            return [f"not a bore ceiling over a portal floor: {upper['class']} {ku} / {lower['class']} {kl}"]
        tkey, suffix = ku.split("#bore")
        if not (kl.startswith(tkey + "#portal") and kl.endswith("#floor")):
            return [f"{kl} is not the floor of a portal of {tkey}"]
        run_floor = [f for f in self.of_class("tunnel_road") if self._key(f) == f"{tkey}#road{suffix}"]
        if len(run_floor) != 1:
            return [f"no floor for run {ku}"]
        a = _attrs(upper)
        H, w = a["clear_height_mm"] / 1000.0, a["width_mm"] / 1000.0
        portal_fp = self._flat_fp(self.tris(lower))
        seam = shapely.intersection(portal_fp.boundary, self._flat_fp(self.tris(run_floor[0])).boundary)
        if seam.length < 0.9 * w:
            return [f"portal floor {kl} shares only {seam.length:.3f} m of seam with run {ku} (width {w} m)"]
        ceil_fp = self._flat_fp(upper_tris if upper_tris is not None else self.tris(upper))
        overlap = shapely.intersection(ceil_fp, portal_fp)
        _, k_m = self._oblique(np.zeros((1, 3, 3)))
        c = shapely.get_coordinates(seam).mean(axis=0)
        d_max = H * (k_m + float(np.hypot(*c)) / 6.371e6) * 1.25 + 0.002
        pts = shapely.points(shapely.get_coordinates(overlap))
        far = shapely.distance(pts, seam) if len(pts) else np.zeros(0)
        if len(far) and far.max() > d_max:
            return [f"ceiling {ku} reaches {far.max():.4f} m over portal floor {kl} (bound {d_max:.4f} m)"]
        return []

    def test_mouth_exemption_rejects_deep_intrusion_and_wrong_pairs(self):
        """Mutations of the mouth assertion: a bore ceiling extended over the approach (portal-floor triangles
        within 3 m of the seam, lifted to the ceiling), a tunnel road instead of the ceiling, and another
        tunnel's portal floor must all be rejected."""
        bores = self.of_class("tunnel_bore")
        floors = {self._key(f): f for f in self.of_class("road") if "#portal" in self._key(f)}
        checked = 0
        for b in bores:
            tkey = self._key(b).split("#bore")[0]
            mine = [f for k, f in floors.items() if k.startswith(tkey + "#portal")]
            other = [f for k, f in floors.items() if not k.startswith(tkey + "#portal")]
            for pf in mine:
                if self.mouth_problems(b, pf):
                    continue                     # this portal is not at this run's mouth (seam check)
                checked += 1
                road = [f for f in self.of_class("tunnel_road") if self._key(f).startswith(tkey + "#road")][0]
                self.assertTrue(self.mouth_problems(road, pf))
                if other:
                    self.assertTrue(self.mouth_problems(b, other[0]))
                tp = self.tris(pf)
                seam_pts = shapely.get_coordinates(shapely.intersection(
                    self._flat_fp(tp).boundary, self._flat_fp(self.tris(road)).boundary))
                cen = tp.mean(axis=1)[:, :2]
                near = shapely.distance(shapely.points(cen), shapely.multipoints(seam_pts)) < 3.0
                ext = tp[near].copy()
                ext[:, :, 2] += _attrs(b)["clear_height_mm"] / 1000.0
                self.assertTrue(near.any())
                self.assertTrue(self.mouth_problems(b, pf, np.concatenate([self.tris(b), ext])))
        self.assertGreaterEqual(checked, 1)

    def test_terrain_above_bore_is_not_cut(self):
        """Terrain/roads/buildings at level 0 cover the whole bore footprint: the surface above the tunnel is
        continuous (only the portal cuts, outside the bored section, remove terrain)."""
        level0 = [f for f in self.features if f["class"] in ("terrain", "road", "building", "water")]
        for b in self.of_class("tunnel_bore"):
            bfp = self.fp(b)
            x0, y0, x1, y1 = bfp.bounds
            near = [f for f in level0 if shapely.intersects(shapely.box(x0, y0, x1, y1), self.fp(f))]
            cover = shapely.union_all([self.fp(f) for f in near])
            hole = shapely.difference(bfp, cover).area
            self.assertLess(hole, 0.01 * bfp.area + 0.5, (_attrs(b)["nvdb_name"], hole, bfp.area))
            terr = shapely.union_all([self.fp(f) for f in near if f["class"] == "terrain"])
            self.assertGreater(shapely.intersection(bfp, terr).area, 0.5 * bfp.area)

    def test_gate_detects_tunnel_draped_or_lifted(self):
        """Fail-first on real geometry: the same claims pass; the bore draped onto the terrain or lifted through it
        must fail the ownership gate."""
        from compiler.ownership_exact import Crossing
        validate = self.validate
        bore = [f for f in self.of_class("tunnel_bore") if "øst" in _attrs(f)["nvdb_name"]][0]
        decl = [s for s in self.own["stacked"] if s["declared_crossing"] and s["lower"] == bore["feature_id"]
                and self.byid[s["upper"]]["class"] == "terrain"]
        self.assertTrue(decl)
        terr = [self.byid[s["upper"]] for s in decl]
        tt = np.concatenate([self.tris(f) for f in terr])
        xs = [Crossing(f["feature_id"], bore["feature_id"], 150, f"rel-{i}") for i, f in enumerate(terr)]
        base = self.tris(bore)
        claims = lambda t: [self.qclaim(bore["feature_id"], "tunnel_bore", t)] + [  # noqa: E731
            self.qclaim(f, "terrain") for f in terr]
        self.assertEqual(validate([self.qclaim(bore, "tunnel_bore")] + [self.qclaim(f, "terrain") for f in terr],
                                  xs)["status"], "OK")
        flat = base.copy()                                         # ceiling draped onto the terrain surface
        zmin, _ = z_at(tt, flat.reshape(-1, 3)[:, :2])
        z = zmin.reshape(flat.shape[:2])
        flat[:, :, 2] = np.where(np.isfinite(z), z, flat[:, :, 2])
        n = np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0])
        flat = flat[np.sqrt((n * n).sum(axis=1)) / 2.0 > 1e-6]     # vertical walls collapse: drop them
        bad = validate(claims(flat), xs)
        self.assertEqual(bad["status"], "ERROR")
        self.assertIn("COLLAPSED_STACKED_CROSSING", {e["code"] for e in bad["errors"]})
        lifted = base.copy()
        lifted[:, :, 2] += 60.0                                    # bore lifted above the hill: wrong order
        bad = validate(claims(lifted), xs)
        self.assertIn("COLLAPSED_STACKED_CROSSING", {e["code"] for e in bad["errors"]})

    def _tunnel_linked_segments(self):
        from compiler.real import pipeline_real, sources_no
        from compiler.real.sources import open_input
        region = pipeline_real.load_region(REGION)
        bbox = tuple(v / 1000.0 for v in region["bbox_mm"])
        tun, _ = sources_no.load_nvdb_objects(open_input("t", region["inputs"]["nvdb_tunnellop"], DATA_ROOT), bbox)
        seg, _ = sources_no.load_nvdb_segments(open_input("s", region["inputs"]["nvdb_vegnett"], DATA_ROOT), bbox)
        return {s.key for s in seg if any(sources_no.refs_overlap(s.refs, t.refs) for t in tun)}

    def test_in_tunnel_roads_not_draped_on_terrain(self):
        """The road INSIDE a tunnel (NVDB segments linked to a Tunnelløp by linear reference, own or
        superstedfesting) is never draped on the terrain above the bore; at-grade streets that legitimately cross
        above a tunnel are not affected. Detection evidence: with linkage and the Z safety net disabled, the same
        check finds the linked segments draped over the bores."""
        linked = self._tunnel_linked_segments()
        self.assertGreaterEqual(len(linked), 4)
        bfp = shapely.union_all([self.fp(f) for f in self.of_class("tunnel_road")])
        over = sum(shapely.intersection(self.fp(f), bfp).area for f in self.of_class("road")
                   if f["external_keys"][0][1] in linked and shapely.intersects(self.fp(f), bfp))
        self.assertLess(over, 60.0)                                # round end caps at the portal only
        from compiler.real import pipeline_real, scene_no
        region = pipeline_real.load_region(REGION)
        region["params"] = dict(region["params"], road_underground_mm=10 ** 7)
        orig = scene_no.refs_overlap
        scene_no.refs_overlap = lambda a, b: False
        try:
            sb = scene_no.NorwaySceneBuilder(region, DATA_ROOT)
            feats, _, _ = sb.run()
        finally:
            scene_no.refs_overlap = orig
        tun = shapely.union_all([f.fp for f in feats if f.cls == "tunnel_road"])
        broken = sum(shapely.intersection(f.fp, tun).area for f in feats if f.cls == "road" and f.key in linked)
        self.assertGreater(broken, 4 * max(over, 60.0))

    # ---- bridges ------------------------------------------------------------------------------------------------
    def test_bridge_stacked(self):
        bridges = {f["feature_id"]: f for f in self.of_class("bridge_structure")}
        self.assertGreaterEqual(len(bridges), 8)
        decl = [s for s in self.own["stacked"] if s["declared_crossing"] and (s["upper"] in bridges or s["lower"] in bridges)]
        self.assertGreaterEqual(len(decl), 20)
        for s in decl:
            self.assertIn(s["upper"], bridges)                     # the deck is above, never below
            self.assertGreaterEqual(s["min_separation_mm_approx"], 150)
        viad = [f for f in bridges.values() if "viad" in _attrs(f).get("nvdb_name", "").lower()]
        self.assertEqual(len(viad), 2)
        under_roads = [s for s in decl if s["upper"] in {f["feature_id"] for f in viad}
                       and self.byid[s["lower"]]["class"] == "road"]
        self.assertTrue(under_roads)
        for f in bridges.values():
            a = _attrs(f)
            self.assertEqual(f["kind"], "INFERRED")
            # M2-b: decks edited by the landing blend / clamp carry the suffix (height INFERRED, test_m2a)
            self.assertIn(a["z_rule"], ("nvdb_centreline_z_flat_crossfall",
                                        "nvdb_centreline_z_flat_crossfall+landing_blend_clamp"))
        # NVDB records that never clear the ground (culverts, retaining wall, portal structures) are not decks
        rep = self.manifest["scene"]["report"]["structures"]
        self.assertTrue(any("Støttekonstruksjon" in x[2] for x in rep["bridges_not_emitted"]))

    def test_gate_detects_flattened_deck(self):
        from compiler.ownership_exact import Crossing
        validate = self.validate
        bridges = {f["feature_id"]: f for f in self.of_class("bridge_structure")}
        s = max((s for s in self.own["stacked"] if s["declared_crossing"] and s["upper"] in bridges),
                key=lambda s: s["min_separation_mm_approx"])
        deck, low = self.byid[s["upper"]], self.byid[s["lower"]]
        xs = [Crossing(deck["feature_id"], low["feature_id"], 150, "rel-t")]
        dt, lt = self.tris(deck), self.tris(low)
        self.assertEqual(validate([self.qclaim(deck, "bridge_structure"), self.qclaim(low, low["class"])],
                                  xs)["status"], "OK")
        flat = dt.copy()
        flat[:, :, 2] = float(np.median(lt[:, :, 2]))
        n = np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0])
        # M2-b: 1 cm^2 floor (was 1 mm^2). Deck pieces are now snap-rounded to the 1 mm lattice before triangulation;
        # a flattened 1-2 mm^2 sliver can quantize to zero area in the shipped frame (INVALID_CLAIM), which would mask
        # the collapse this test is about. Only the mutation input is filtered; the gate is unchanged.
        flat = flat[np.sqrt((n * n).sum(axis=1)) / 2.0 > 1e-4]
        low_flat = lt.copy()
        low_flat[:, :, 2] = float(np.median(lt[:, :, 2]))
        bad = validate([self.qclaim(deck["feature_id"], "bridge_structure", flat),
                        self.qclaim(low["feature_id"], low["class"], low_flat)], xs)
        self.assertEqual(bad["status"], "ERROR")
        self.assertIn("COLLAPSED_STACKED_CROSSING", {e["code"] for e in bad["errors"]})

    # ---- provenance / terms / labels ----------------------------------------------------------------------------
    def test_provenance_and_terms_on_every_feature(self):
        pf = {p["feature_id"]: p for p in self.prov["features"]}
        self.assertEqual(set(pf), set(self.byid))
        self.assertGreater(len(pf), 1000)
        lic = {}
        for fid, p in pf.items():
            for o in p["observations"]:
                pr = o["provenance"]
                for k in ("source_id", "source_version", "vintage", "retrieved", "licence_id", "attribution"):
                    self.assertTrue(pr[k], (fid, k))
                self.assertTrue(pr["terms"], fid)
                self.assertTrue(pr["processing"])
                self.assertIn("sha256:", pr["source_version"])
                lic[fid] = pr["licence_id"]
        for f in self.features:
            src = f["external_keys"][0][0]
            if src.startswith("org.osm."):
                self.assertIn("ODbL-1.0", lic[f["feature_id"]])
            if src.startswith("no.nvdb."):
                self.assertIn("NLOD-2.0", lic[f["feature_id"]])
            if f["class"] in ("terrain", "building", "road", "bridge_structure", "tunnel_bore"):
                self.assertIn("CC-BY-4.0", lic[f["feature_id"]])       # DTM heights contribute
            if f["class"] == "terrain":
                self.assertIn("ODbL-1.0", lic[f["feature_id"]])        # footprint shaped by OSM owners (conservative)
        used = set(self.manifest["terms"]["terms_used"])
        self.assertTrue({"no.hoydedata@1", "no.nvdb@1", "org.osm@1"} <= used)
        att = " ".join(a["attribution"] for a in self.prov["attribution"])
        for s in ("OpenStreetMap", "NVDB", "Kartverket"):
            self.assertIn(s, att)

    def test_inferred_labelling_and_dom_not_terrain(self):
        n_obs = 0
        for f in self.features:
            a = _attrs(f)
            if f["class"] in ("water", "bank_wall", "bridge_structure", "tunnel_bore", "tunnel_road", "tunnel_portal",
                              "road"):
                self.assertEqual(f["kind"], "INFERRED", f["class"])
            # M0-S2 (ADR-reassessment 1b): kind = meet of assertions. Extruded buildings have an inferred surface;
            # terrain tiles have an inferred footprint (remainder after inferred road buffers); a height is OBSERVED
            # only when nothing inferred touched it
            asr = dict(f["assertions"])
            if f["class"] == "building":
                self.assertEqual((f["kind"], asr["surface"]), ("INFERRED", "INFERRED"))
                if asr["height"] == "OBSERVED":
                    self.assertEqual(a["z_rule"], "osm_height_tag")
            if f["class"] == "terrain":
                self.assertEqual((f["kind"], asr["footprint"]), ("INFERRED", "INFERRED"))
                self.assertEqual(a["z_rule"], "dtm_field")
                n_obs += 1
        self.assertGreater(n_obs, 50)
        # M1-R06: an NVDB record does not observe the vertical order of a particular pair
        for r in self.prov["relations"]:
            self.assertEqual(dict(r["assertions"]), {"clearance": "INFERRED", "order": "INFERRED"})
        # M1-R03: elevation edits recorded per feature and checked against the declared rounding bound
        from compiler.tests.test_m1_fix import check_displacement_records
        check_displacement_records(self, self.features)
        # the DOM enters only as a labelled comparison attribute, never as a feature's primary source
        self.assertFalse([f for f in self.features if f["external_keys"][0][0] == "no.hoydedata.dom1"])
        cmp = [f for f in self.of_class("building") if "cmp_dom_minus_dtm_p90_mm" in _attrs(f)]
        self.assertGreater(len(cmp), 100)
