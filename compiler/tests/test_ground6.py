"""GROUND-6 E1 (opt-in `ramp_end_reach_mm`): a crossing way whose END node lies inside the approximate carriageway outline
never crosses it at that end, so HEAD generates no ramp site there (the kerb node is then missed). With the param > 0 the end is
extended along its last segment up to the reach and the first outline crossing becomes a site.

Fail-first: on HEAD the param is unknown (DEFAULTS has no key), so `param` raises KeyError for the ON cases."""
import unittest
from types import SimpleNamespace as NS

import numpy as np
import shapely

from compiler.real import kerb_osm as K

STRIP = shapely.box(-50, -5, 50, 5)                     # carriageway outline, boundary at y = -5 and y = +5


class SB:
    bbox = (-100.0, -100.0, 100.0, 100.0)
    _kerb_building_cands = []


def sites(coords, **P):
    cands = [(2, "road_car", NS(key="car/1", data={"parts": [shapely.LineString([(-50, 0), (50, 0)])]}), STRIP)]
    walk = [NS(key="way/9", geom=shapely.LineString(coords))]
    out, cnt = K.ramp_sites(SB, cands, walk, [], dict(P))
    return sorted(out, key=lambda s: s[0]), cnt


class EndReach(unittest.TestCase):
    def test_default_off_leaves_head_result(self):
        s, _ = sites([(0, -12), (0, 3)])
        self.assertEqual([x[0] for x in s], ["way/9#ramp0"])

    def test_end_inside_outline_gets_a_site(self):
        s, _ = sites([(0, -12), (0, 3)], ramp_end_reach_mm=3000)
        self.assertEqual([x[0] for x in s], ["way/9#ramp0", "way/9.e1#ramp0"])
        _, X, n, _, _, _ = s[1]
        np.testing.assert_allclose(X, [0, 5], atol=1e-9)
        np.testing.assert_allclose(n, [0, 1], atol=1e-9)           # axis points out of the carriageway

    def test_start_end_symmetric(self):
        s, _ = sites([(0, 3), (0, -12)], ramp_end_reach_mm=3000)
        self.assertEqual([x[0] for x in s], ["way/9#ramp0", "way/9.e0#ramp0"])

    def test_reach_too_short(self):
        s, _ = sites([(0, -12), (0, 1)], ramp_end_reach_mm=3000)       # outline 4 m away
        self.assertEqual(len(s), 1)

    def test_end_next_to_existing_crossing_not_duplicated(self):
        s, _ = sites([(0, -12), (0, -4.5)], ramp_end_reach_mm=3000)    # crossing at y = -5 is within 2 m of the end
        self.assertEqual(len(s), 1)

    def test_end_outside_outline_untouched(self):
        s, _ = sites([(0, -12), (0, 12)], ramp_end_reach_mm=3000)
        self.assertEqual(len(s), 2)
        self.assertTrue(all(".e" not in x[0] for x in s))


if __name__ == "__main__":
    unittest.main()
