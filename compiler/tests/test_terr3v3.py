"""TERR-3-V3 (compiler/real/DESIGN_TERR3_V1.md section 7): the R-TERR3V2 reproductions as fail-first tests.

Every test plans with corridor_v1.plan on a fake builder whose partition_l0 is the REAL level-0 arrangement
(meshing.conform_partition, 1 mm snap rounding, grid lines, min-area release, terrain tiles), then judges the DELIVERED
result independently of the planner: delivered vertex heights, delivered footprints, delivered owners.
Ground truth here never reads the planner's own predictions (sampled displacement, fold check, touched vertices)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

from compiler.real import corridor_v1 as C
from compiler.real import meshing
from compiler.real.scene_no import Cand

FIXED = ("tunnel_cut", "building", "pier", "water")        # level-0 inputs not draped by the ground function


def partition_fn(bbox, cell=2.0, tile=100.0, min_area=0.5):
    """The scene's level-0 delivery in miniature: precedence partition of the candidates on the 1 mm arrangement
    (+ grid + extra lines), pieces under min_area released to the unowned remainder, remainder grouped in tiles."""
    def part(cands, lines=()):
        cs = sorted(cands, key=lambda c: (c[0], c[1], c[2].key))
        geoms = np.array([shapely.make_valid(c[3]) for c in cs], dtype=object)
        owner, faces = meshing.conform_partition(geoms, bbox, cell, extra_lines=list(lines))
        items, rel = {}, [faces[owner < 0]]
        for i, c in enumerate(cs):
            f = faces[owner == i]
            g = shapely.coverage_union_all(f) if len(f) else shapely.Polygon()
            if g.is_empty or g.area < min_area:
                rel.append(f)
                continue
            items[("piece", c[1], c[2].key)] = (g, f, c[1] not in FIXED)
        un = np.concatenate(rel)
        if len(un):
            rp = shapely.get_coordinates(shapely.point_on_surface(un))
            ti = np.floor((rp[:, 0] - bbox[0]) / tile).astype(np.int64)
            tj = np.floor((rp[:, 1] - bbox[1]) / tile).astype(np.int64)
            for a, b in sorted(set(zip(ti.tolist(), tj.tolist()))):
                m = (ti == a) & (tj == b)
                items[("tile", "t%d_%d" % (a, b))] = (shapely.coverage_union_all(un[m]), un[m], True)
        return SimpleNamespace(items=items, state=None)
    return part


def builder(tmp, bbox, objs838=(), corridor=None, cell=2.0, tile=100.0):
    tmp = Path(tmp)
    (tmp / "838.json").write_text(json.dumps({"vegobjekttype": {"id": 838}, "objekter": list(objs838)}))
    (tmp / "583.json").write_text(json.dumps({"vegobjekttype": {"id": 583}, "objekter": []}))
    return SimpleNamespace(P={"corridor_v1": dict(corridor or {})}, bbox=bbox, comps=[], tun=[],
                           partition_l0=partition_fn(bbox, cell, tile),
                           inputs={"nvdb_width_838": SimpleNamespace(path=tmp / "838.json"),
                                   "nvdb_width_583": SimpleNamespace(path=tmp / "583.json")})


def obj838(oid, vlsid, width):
    return {"id": oid, "metadata": {}, "egenskaper": [{"id": 9800, "verdi": width}],
            "lokasjon": {"stedfestinger": [{"veglenkesekvensid": vlsid, "startposisjon": 0.0, "sluttposisjon": 1.0}]}}


def car(key, vlsid, xy, lanes, box=None):
    xy = np.asarray(xy, float)
    sg = SimpleNamespace(key=key, line=np.column_stack([xy, np.full(len(xy), 10.0)]), refs=[(vlsid, 0.0, 1.0)],
                         props={"lanes": lanes, "z_sentinel": False, "adresse": key, "vegsystemreferanse": "FV1"})
    part = shapely.LineString(xy)
    w = lanes * 3.25
    g = shapely.buffer(part, w / 2.0)
    if box is not None:
        g = shapely.intersection(g, shapely.box(*box))
    return (2, "road_car", Cand(key, {"seg": sg, "w": w, "wrule": "lanes(%d)x3250mm" % lanes, "mat": "asphalt",
                                      "removed": [], "parts": [part]}), g)


def delivered_vertices(b, out, cf):
    """Unique vertices of the delivered level-0 arrangement of the planned candidates (+ the corridor lines)."""
    d = b.partition_l0(out, cf.lines())
    f = np.concatenate([it[1] for it in d.items.values()])
    return np.unique(np.rint(shapely.get_coordinates(f) * 1000.0).astype(np.int64), axis=0) / 1000.0, d


class SpiralSingleValued(unittest.TestCase):
    """R-TERR3V2 finding 1: a 150-segment spiral, radius 30 -> 31.25 m over 1.25 turns, passed planning; probes 0.2 um
    apart across the start bisector at x = 30.3 differed by 68.7 mm (non-adjacent strips compete for the point)."""

    def test_no_height_jump_where_spiral_turns_return(self):
        th = np.linspace(0.0, 2.5 * np.pi, 151)
        r = 30.0 + 1.25 * th / (2.5 * np.pi)
        xy = np.column_stack([r * np.cos(th), r * np.sin(th)])

        def ground(x, y):
            x, y = np.asarray(x, float), np.asarray(y, float)
            return 0.12 * (np.hypot(x, y) - 30.0) ** 2 + 0.02 * y
        tau = (xy[1] - xy[0]) / np.hypot(*(xy[1] - xy[0]))
        yc = xy[0, 1] - (30.3 - xy[0, 0]) * tau[0] / tau[1]            # start cap (flat end bisector) at x = 30.3
        with tempfile.TemporaryDirectory() as tmp:
            b = builder(tmp, (-60.0, -60.0, 60.0, 60.0), [obj838(1, 1, 4.0)])
            out, cf, rep = C.plan(b, [car("S", 1, xy, 1)], ground)
            x = np.array([30.3, 30.3])
            y = np.array([yc + 1e-7, yc - 1e-7])
            z = cf.apply(x, y, ground(x, y))         # HEAD: 68.7 mm apart (R-TERR3V2 value reproduced exactly)
            self.assertLess(abs(float(z[0] - z[1])), 1e-3, (z, rep["rejected_mm"], [s.key for s in cf.stretches]))
            # the planner's own single-valuedness condition must reject the spiral (fail closed), not merely miss the probe
            self.assertFalse(cf.stretches, rep["rejected_mm"])
            self.assertGreater(rep["rejected_mm"].get("strip_overlap", 0), 0, rep["rejected_mm"])

    def test_control_open_arc_kept(self):
        """Control: a 3/4 turn on the same ground is single-valued and stays treated."""
        th = np.linspace(0.0, 1.5 * np.pi, 91)
        xy = np.column_stack([30.0 * np.cos(th), 30.0 * np.sin(th)])
        with tempfile.TemporaryDirectory() as tmp:
            b = builder(tmp, (-60.0, -60.0, 60.0, 60.0), [obj838(1, 1, 3.0)])
            out, cf, rep = C.plan(b, [car("S", 1, xy, 1)], lambda x, y: 5.0 + 0.01 * np.asarray(x) + 0.0 * np.asarray(y))
            self.assertEqual(len(cf.stretches), 1, rep["rejected_mm"])


class JoinOwnership(unittest.TestCase):
    """R-TERR3V2 finding 2: join_continuations gave both members of two end-to-end 60 m roads the whole merged platform;
    the partition assigned road B's centreline at x = 80 to road A. The option is removed (fail closed)."""

    def test_member_ownership_or_option_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = builder(tmp, (-50.0, -60.0, 200.0, 60.0), [obj838(1, 1, 7.0), obj838(2, 2, 7.0)],
                        corridor={"join_continuations": True})
            cands = [car("A", 1, [(0.0, 0.0), (60.0, 0.0)], 2), car("B", 2, [(60.0, 0.0), (120.0, 0.0)], 2)]
            ground = lambda x, y: 10.0 + 0.01 * np.asarray(x) + 0.02 * np.asarray(y)     # noqa: E731
            try:
                out, cf, rep = C.plan(b, cands, ground)
            except ValueError as e:
                self.assertIn("join_continuations", str(e))
                return
            d = b.partition_l0(out, cf.lines())
            owner = [k for k, it in d.items.items() if shapely.contains_xy(it[0], 80.0, 0.0)]
            self.assertEqual(owner, [("piece", "road_car", "B")], (owner, [s.info["segments"] for s in cf.stretches]))


class ExtentOnlyProvenance(unittest.TestCase):
    """R-TERR3V2 finding 3: on flat ground a 6.5 m road widened to an observed 10 m (1 m ring) swallowed one of two
    60 m x 1.5 m footway parts; the emitted footway shrank 180 -> 90 m2 and kept dtm_field without corridor steps."""

    def run_case(self):
        tmp = tempfile.mkdtemp()
        b = builder(tmp, (-50.0, -60.0, 200.0, 60.0), [obj838(1, 1, 10.0)])
        road = car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)
        fw = shapely.union(shapely.box(45.0, 3.5, 105.0, 5.0), shapely.box(45.0, 30.0, 105.0, 31.5))
        cands = [road, (4, "road_walk", Cand("F", {}), fw)]
        out, cf, rep = C.plan(b, cands, lambda x, y: 10.0 + 0.0 * np.asarray(x) * np.asarray(y))
        return b, out, cf, rep, cands

    def test_shrunk_footway_carries_corridor_provenance(self):
        b, out, cf, rep, cands = self.run_case()
        self.assertEqual(len(cf.stretches), 1, rep["rejected_mm"])
        legacy = b.partition_l0([(2, "road_car", cands[0][2], car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)[3]), cands[1]])
        _, d = delivered_vertices(b, out, cf)
        fid = ("piece", "road_walk", "F")
        self.assertAlmostEqual(legacy.items[fid][0].area, 180.0, places=3)
        self.assertAlmostEqual(d.items[fid][0].area, 90.0, places=3)              # the reproduction itself
        rec = getattr(cf, "receivers", None) or {}
        self.assertEqual(rec.get(fid), [cf.stretches[0].key], rec)
        from compiler.real.scene_no import NorwaySceneBuilder
        fake = SimpleNamespace(corridor=cf, P=b.P, inputs={n: SimpleNamespace(provenance=lambda n=n: n)
                                                          for n in ("nvdb_width_838", "nvdb_width_583")})
        keys, ins, steps = NorwaySceneBuilder._corridor_receiving(fake, fid)
        self.assertEqual(keys, [cf.stretches[0].key])
        self.assertIn("corridor-v1-width@1", steps)
        self.assertEqual(ins, ["nvdb_width_838", "nvdb_width_583"])

    def test_untouched_features_not_labelled(self):
        b, out, cf, rep, cands = self.run_case()
        """Control: a receiver is an item whose delivered footprint or heights differ from legacy, nothing else; a
        footway far from the zone and the unchanged remainder of the region are not labelled."""
        rec = getattr(cf, "receivers", None) or {}
        legacy = b.partition_l0([(2, "road_car", cands[0][2], car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)[3]), cands[1]])
        _, d = delivered_vertices(b, out, cf)
        u = shapely.union_all([s.zone for s in cf.stretches])
        for k in rec:
            self.assertTrue(shapely.intersects(shapely.union(d.items[k][0], legacy.items[k][0]), u), k)
            self.assertFalse(shapely.equals(d.items[k][0], legacy.items[k][0]) and k[0] == "piece" and k[2] == "F", k)
        far = [k for k in d.items if k in legacy.items and not shapely.intersects(
            shapely.union(d.items[k][0], legacy.items[k][0]), u.buffer(0.01))]
        self.assertTrue(far or len(d.items) <= 3)
        self.assertFalse(set(far) & set(rec), set(far) & set(rec))


class DeliveredDisplacement(unittest.TestCase):
    """R-TERR3V2 finding 4: a straight 150 m road, 4 m INFERRED width, on a 1 m bilinear field with one 0.62 m raster
    row at y = 1.875 between the cross-platform samples: the planner accepted 295 mm; the delivered mesh vertex
    (40, 1.875) was displaced 360 mm (limit 300)."""

    @staticmethod
    def row(x, y, h=0.62):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return h * np.clip(1.0 - np.abs(y - 1.875), 0.0, None) + 0.0 * x

    def run_case(self, ground):
        tmp = tempfile.mkdtemp()
        b = builder(tmp, (-50.0, -60.125, 200.0, 60.0), (), corridor={"inferred_width": {"mode": "fixed", "total_mm": 4000}})
        out, cf, rep = C.plan(b, [car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)], ground)
        v, _ = delivered_vertices(b, out, cf)
        g = ground(v[:, 0], v[:, 1])
        return cf, rep, v, np.abs(cf.apply(v[:, 0], v[:, 1], g) - g)

    def test_delivered_vertices_within_limit(self):
        cf, rep, v, D = self.run_case(self.row)
        self.assertTrue(((np.abs(v[:, 0] - 40.0) < 1e-9) & (np.abs(v[:, 1] - 1.875) < 1e-9)).any())   # vertex exists
        self.assertLessEqual(float(D.max()), 0.300 + 1e-9, (float(D.max()), rep.get("dg_register")))
        self.assertGreater(rep["rejected_mm"].get("dg_exceeds_limit", 0), 0, rep["rejected_mm"])

    def test_control_low_row_accepted_and_measured_on_delivered_vertices(self):
        cf, rep, v, D = self.run_case(lambda x, y: self.row(x, y, 0.2))
        self.assertEqual(len(cf.stretches), 1, rep["rejected_mm"])
        self.assertLessEqual(float(D.max()), 0.300 + 1e-9)
        e = [r for r in rep["dg_register"] if r["decision"] == "accepted"][0]
        self.assertEqual(e["dg_max_mm"], int(round(float(D.max()) * 1000)))         # the register IS the delivered maximum


class InferredNeverWider(unittest.TestCase):
    """R-TERR3V2 finding 5 (nit): an equal-width 6.5 m INFERRED stretch with a 5.7 deg bend gained 0.0013 m2 where the
    mitred platform extended past the rounded legacy footprint."""

    def test_footprint_within_legacy(self):
        a = np.radians(5.7)
        xy = [(0.0, 0.0), (75.0, 0.0), (75.0 + 75.0 * np.cos(a), 75.0 * np.sin(a))]
        with tempfile.TemporaryDirectory() as tmp:
            b = builder(tmp, (-50.0, -60.0, 200.0, 80.0), (), corridor={"inferred_width": {"mode": "lanes", "lane_mm": 3250}})
            c = car("A", 1, xy, 2)
            legacy = c[3]
            out, cf, rep = C.plan(b, [c], lambda x, y: 3.0 + 0.02 * np.asarray(x) + 0.01 * np.asarray(y))
            self.assertEqual(len(cf.stretches), 1, rep["rejected_mm"])
            self.assertLess(shapely.difference(out[0][3], legacy).area, 1e-7)


class RemainderRebinning(unittest.TestCase):
    """Bergen (TERR-3-V3 run 1): an unowned TIN face straddling a terrain-tile line, split by a zone outline, moved
    0.243 m2 to the neighbouring tile; the remainder surface did not change. Without a grid (cell 0, like the Bergen TIN
    level 0) and with 50 m tiles every unowned face straddles tile lines: the stretch must survive, the remainder is
    judged as one surface, and the re-binned tiles are extent receivers."""

    def test_rebinned_tiles_are_receivers_not_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = builder(tmp, (-50.0, -60.0, 200.0, 60.0), [obj838(1, 1, 5.0)], cell=0.0, tile=50.0)
            out, cf, rep = C.plan(b, [car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)],
                                  lambda x, y: 10.0 + 0.01 * np.asarray(x) + 0.03 * np.asarray(y) ** 2)
            self.assertEqual(len(cf.stretches), 1, (rep["rejected_mm"], rep.get("judge_rejections")))
            legacy = b.partition_l0([car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)])
            d = b.partition_l0(out, cf.lines())
            lt = {k for k in legacy.items if k[0] == "tile"}
            ct = {k for k in d.items if k[0] == "tile"}
            changed = {k for k in lt | ct if k not in lt or k not in ct or not shapely.equals(legacy.items[k][0], d.items[k][0])}
            self.assertTrue(changed)
            self.assertTrue(changed <= set(cf.receivers), (changed, cf.receivers))


class AllClassHeadline(unittest.TestCase):
    """R-TERR3V2 finding 6: narrowing a 6.5 m road to 4 m on a flat 4 m terrace with 1:1 banks moved 275 m2 above grade
    0.15 from road to terrain while all-class steep area stayed 440 m2. The headline statistic must be all-class."""

    def test_headline_is_all_class(self):
        import importlib.util
        p = Path(__file__).resolve().parents[2] / "tools" / "eval" / "terr3v3_compare.py"
        self.assertTrue(p.exists(), p)
        spec = importlib.util.spec_from_file_location("terr3v3_compare", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        # base: 440 m2 steep, 275 of them drivable; new: same 440 m2 steep, none drivable (reclassified)
        T = {"base": dict(ar=np.array([275.0, 165.0, 100.0]), g=np.array([1.0, 1.0, 0.0]), drv=np.array([True, False, True])),
             "new": dict(ar=np.array([275.0, 165.0, 100.0]), g=np.array([1.0, 1.0, 0.0]), drv=np.array([False, False, True]))}
        h = m.headline(T["base"], T["new"])
        self.assertEqual(h["metric"], "all_class_over_0.15_m2")
        self.assertEqual((h["base"], h["new"], h["delta"]), (440.0, 440.0, 0.0))
        self.assertEqual(h["secondary"]["drivable_over_0.15_m2"], {"base": 275.0, "new": 0.0, "delta": -275.0})
        self.assertEqual(h["secondary"]["reclassified_out_of_drivable_over_0.15_m2"], 275.0)


if __name__ == "__main__":
    unittest.main()
