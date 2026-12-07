"""QUAL-1: a level-0 structure that compose() drops must not leave its faces unowned.

Invariant (scene.py _plan_level0_structures / _release_level0): after level-0 planning, the faces emitted by
(draped pieces) + (structures with a plan) + (unowned remainder -> ground_unclassified) tile the region box exactly
once. Real case (REG-4 Rotterdam): BGT pijler at relatieveHoogteligging >= 1 (precedence -1) cut a pand, was dropped
with pier_no_headroom and left a 1.66 m^2 shaft with no surface at any level."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

import numpy as np
import shapely
from shapely.geometry import box

STRUCT = ("bgt_pand", "bgt_overbruggingsdeel")
BBOX = (0.0, 0.0, 20.0, 10.0)


def _rec(key, level=0):
    return SimpleNamespace(key=key, level=level, props={})


def _builder(cands, pier_ok=lambda p: False):
    """A SceneBuilder with only what partition + level-0 planning read; heights are stubbed (not under test)."""
    from compiler.real.scene import SceneBuilder
    b = object.__new__(SceneBuilder)
    b.P = {"drape_cell_mm": 1000, "min_area_mm2": 1000}
    b.bbox = BBOX
    b.report = {"dropped": {}, "notes": []}
    b.levels = {0: b._partition(cands)}
    b.unowned = {0: b._unowned}
    b.water_union = shapely.Polygon()
    b.wl = 0.0
    b.shore_calls = []
    b.set_shore = lambda water, other, wl: b.shore_calls.append((len(water), len(other)))

    def plan_pier(p):
        if pier_ok(p):
            return {"base": 0.0, "top": 3.0, "rule": "stub", "edit": {}}
        b.report["dropped"]["pier_no_headroom"] = b.report["dropped"].get("pier_no_headroom", 0) + 1
        return None
    b._plan_pier = plan_pier
    b._plan_building = lambda p: {"base": 0.0, "top": 5.0, "kind": None, "rule": "stub", "h": None, "edit": {}}
    b._plan_building_bands = lambda p: None
    return b


def _emitted(b, plans):
    """Plan-area polygons compose() emits at level 0: draped pieces, planned structures, unowned remainder."""
    out = []
    for p in b.levels.get(0, []):
        if p.inp in STRUCT and id(p) not in plans:
            continue                                     # not emitted (pre-QUAL-1: a dropped pier stayed here)
        out.extend(shapely.get_parts(p.geom))
    out.extend(b.unowned.get(0, []))
    return out


class TestDroppedStructureFaces(unittest.TestCase):
    def assertTiles(self, b, plans):
        parts = _emitted(b, plans)
        region = shapely.box(*BBOX)
        tot = float(sum(shapely.area(parts)))
        cov = shapely.union_all(parts)
        self.assertAlmostEqual(cov.area, region.area, places=6, msg="hole: region not covered by emitted faces")
        self.assertAlmostEqual(tot, region.area, places=6, msg="overlap: emitted faces double-own area")

    def _pand_with_pier_ge1(self):
        return [(0, "bgt_pand", _rec("pand-A"), box(2, 2, 12, 8)),
                (-1, "bgt_overbruggingsdeel", _rec("pier-ge1", 1), box(5, 4, 7, 6)),
                (3, "bgt_wegdeel", _rec("road-B"), box(12, 2, 18, 8))]

    def test_dropped_pier_faces_return_to_the_pand(self):
        """Fail-first: before QUAL-1 the pier's 4 m^2 stayed unowned inside the pand (a shaft with no surface)."""
        b = _builder(self._pand_with_pier_ge1())
        plans = b._plan_level0_structures()
        self.assertTiles(b, plans)
        pand = [p for p in b.levels[0] if p.rec.key == "pand-A"][0]
        self.assertEqual(len(pand.geom.interiors) if pand.geom.geom_type == "Polygon" else -1, 0)
        self.assertAlmostEqual(pand.geom.area, 60.0, places=6)
        self.assertAlmostEqual(pand.trimmed_m2, 0.0, places=6)          # the pand owns its whole source again
        self.assertIn(id(pand), plans)
        self.assertNotIn("pier-ge1", [p.rec.key for p in b.levels[0]])
        self.assertEqual(b.report["released_level0"],
                         [["bgt_overbruggingsdeel", "pier-ge1", 4000000], ["bgt_pand", "pand-A", 4000000]])
        self.assertEqual(b.shore_calls, [])                               # a pand receiver never touches the shore

    def test_dropped_pier_without_lower_source_goes_to_unowned_ground(self):
        b = _builder([(0, "bgt_pand", _rec("pand-A"), box(2, 2, 12, 8)),
                      (1, "bgt_overbruggingsdeel", _rec("pier-0"), box(14, 4, 16, 6))])
        n_unowned = len(b.unowned[0])
        plans = b._plan_level0_structures()
        self.assertTiles(b, plans)
        self.assertGreater(len(b.unowned[0]), n_unowned)
        self.assertEqual(b.report["released_level0"][-1][:2], ["unowned", ""])
        self.assertIs(b._unowned, b.unowned[0])                            # set_shore reads _unowned

    def test_receiver_is_the_next_rank_where_sources_overlap(self):
        """Two lower sources both cover the pier: the partition's rank rule picks the lower precedence number."""
        b = _builder([(3, "bgt_wegdeel", _rec("road-B"), box(4, 3, 18, 8)),
                      (0, "bgt_pand", _rec("pand-A"), box(2, 2, 8, 8)),
                      (-1, "bgt_overbruggingsdeel", _rec("pier-ge1", 1), box(5, 4, 7, 6))])
        plans = b._plan_level0_structures()
        self.assertTiles(b, plans)
        self.assertEqual(b.report["released_level0"][1][:2], ["bgt_pand", "pand-A"])

    def test_water_receiver_recomputes_water_outline_and_shore(self):
        b = _builder([(5, "bgt_waterdeel", _rec("water-W"), box(0, 0, 20, 10)),
                      (1, "bgt_overbruggingsdeel", _rec("pier-0"), box(9, 4, 11, 6))])
        b.water_union = shapely.difference(box(0, 0, 20, 10), box(9, 4, 11, 6))
        plans = b._plan_level0_structures()
        self.assertTiles(b, plans)
        self.assertAlmostEqual(b.water_union.area, 200.0, places=6)
        self.assertEqual(b.shore_calls, [(1, 0)])

    def test_no_drop_changes_nothing(self):
        cands = self._pand_with_pier_ge1()
        b = _builder(cands, pier_ok=lambda p: True)
        before = [(p.rec.key, p.geom.wkb, len(p.faces)) for p in b.levels[0]]
        plans = b._plan_level0_structures()
        self.assertTiles(b, plans)
        self.assertEqual([(p.rec.key, p.geom.wkb, len(p.faces)) for p in b.levels[0]], before)
        self.assertNotIn("released_level0", b.report)
        self.assertEqual(len(plans), 2)

    def test_wall_levels_follow_the_final_footprint(self):
        """The receiving building is planned AFTER the release: no wall-level key remains on the vanished pier ring
        unless another planned structure has a vertex there."""
        from compiler.real import meshing
        b = _builder(self._pand_with_pier_ge1())
        b._plan_level0_structures()
        kx, ky = meshing.lattice_key(np.array([5.0, 7.0, 7.0, 5.0]), np.array([4.0, 4.0, 6.0, 6.0]))
        self.assertFalse(any(k in b._wall_levels for k in zip(kx.tolist(), ky.tolist())))


if __name__ == "__main__":
    unittest.main()
