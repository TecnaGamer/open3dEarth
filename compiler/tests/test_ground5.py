"""GROUND-5 (design GROUND-3 P3, invariant R1): two crossing ends at one corner must be ONE ramp owner, not one ramp
plus a dropped one. Opt-in region param `ramp_merge`.

Fail-first: on HEAD `plan_ramps` always drops the second overlapping site, so the merge tests fail there."""
import random
import unittest
from unittest import mock

import numpy as np
import shapely

from compiler.real import kerb_osm as K


def site(key, x, y, ev="OSM_TAG", tag="lowered"):
    n = np.array([0.0, 1.0])
    return (key, np.array([x, y], float), n, np.array([-n[1], n[0]]), ev, tag)


class SB:
    bbox = (-100.0, -100.0, 100.0, 100.0)
    sea = shapely.Polygon()
    osm = {"highway": [], "water": []}
    epsg = 6347

    inputs = {"osm": type("I", (), {"path": None})()}


def plan(sites, **P):
    with mock.patch.object(K, "osm_nodes", return_value=[]), \
            mock.patch.object(K, "ramp_sites", return_value=(list(sites), {"crossing_points": len(sites)})):
        return K.plan_ramps(SB, [], P)


CORNER = [site("way/1#ramp0", 0, 0), site("way/2#ramp1", 1.5, 0)]        # two crossings ending at one corner


class Merge(unittest.TestCase):
    def test_default_is_the_old_drop(self):
        c, _, cnt = plan(CORNER)
        self.assertEqual((len(c), cnt["dropped_overlap"], "merged_sites" in cnt), (1, 1, False))

    def test_two_sites_one_cluster(self):
        c, lines, cnt = plan(CORNER, ramp_merge=True)
        self.assertEqual(cnt["dropped_overlap"], 0)
        self.assertEqual((len(c), cnt["ramps"], cnt["merged_sites"], cnt["clusters"]), (1, 1, 2, 1))
        d = c[0][2]
        self.assertEqual(d.key, "way/1#ramp0~2")
        self.assertEqual(len(d.data["sites"]), 2)
        R = [K.ramp_rects(s, {})[1] for s in CORNER]
        self.assertAlmostEqual(d.data["ramp"].area, shapely.union_all(R).area, places=9)
        self.assertTrue(shapely.contains(d.data["zone"], d.data["ramp"]))
        for s in CORNER:                                                    # both ramp centres inside the one owner
            self.assertTrue(shapely.contains_xy(d.data["ramp"], *(s[1] + 0.5 * s[2])))
        self.assertEqual(len(lines), 1)

    def test_disjoint_sites_not_merged(self):
        c, _, cnt = plan([site("a#ramp0", 0, 0), site("b#ramp0", 10, 0)], ramp_merge=True)
        self.assertEqual((len(c), cnt["merged_sites"], cnt["clusters"]), (2, 0, 2))
        self.assertEqual([x[2].key for x in c], ["a#ramp0", "b#ramp0"])

    def test_single_cluster_identical_to_old_ramp(self):
        a = plan([site("a#ramp0", 0, 0)])[0][0][2].data
        b = plan([site("a#ramp0", 0, 0)], ramp_merge=True)[0][0][2].data
        self.assertTrue(shapely.equals_exact(a["ramp"], b["ramp"], 0) and shapely.equals_exact(a["zone"], b["zone"], 0))

    def test_chain_over_cap_split_and_counted(self):
        chain = [site(f"w#ramp{i}", 1.8 * i, 0) for i in range(4)]
        c, _, cnt = plan(chain, ramp_merge=True, ramp_cluster_max_m2=12)
        self.assertEqual(cnt["dropped_overlap"], 0)
        self.assertGreater(cnt["dropped_cluster_cap"], 0)
        self.assertEqual((len(c), cnt["dropped_cluster_cap"]), (2, 2))          # greedy: keep 0 and 2, drop 1 and 3
        self.assertTrue(all(x[2].data["ramp"].area <= 12 for x in c))
        c2, _, cnt2 = plan(chain, ramp_merge=True, ramp_cluster_max_m2=1000)
        self.assertEqual((len(c2), cnt2["merged_sites"], cnt2["dropped_cluster_cap"]), (1, 4, 0))

    def test_water_edge_still_dropped(self):
        sb = type("SB2", (SB,), {"sea": shapely.box(-3, -3, 3, 3)})
        with mock.patch.object(K, "osm_nodes", return_value=[]), \
                mock.patch.object(K, "ramp_sites", return_value=(CORNER + [site("e#ramp0", 99.8, 0)], {})):
            c, _, cnt = K.plan_ramps(sb, [], {"ramp_merge": True})
        self.assertEqual((len(c), cnt["dropped_water_or_box_edge"], cnt["merged_sites"]), (0, 3, 0))

    def test_input_order_does_not_matter(self):
        base = [site(f"w#ramp{i}", x, y) for i, (x, y) in enumerate([(0, 0), (1.5, 0), (9, 0), (10.2, 0), (20, 0)])]
        ref = [(x[2].key, x[2].data["zone"].wkb) for x in plan(base, ramp_merge=True)[0]]
        for seed in range(5):
            s = base[:]
            random.Random(seed).shuffle(s)
            self.assertEqual([(x[2].key, x[2].data["zone"].wkb) for x in plan(s, ramp_merge=True)[0]], ref)


if __name__ == "__main__":
    unittest.main()
