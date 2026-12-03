import unittest

import numpy as np

from compiler.ownership_exact import Crossing, validate as _validate
from compiler.tests.fixtures_rca import FRAME, claim_m


def validate(claims, crossings):
    return _validate(claims, crossings, FRAME)          # M0-S2: the ONE exact gate on shipped quanta


def Claim(owner, cls, tris):
    return claim_m(owner, cls, tris)


def square(x0, y0, size, z, z2=None):
    z2 = z if z2 is None else z2
    v = np.array([[x0, y0, z], [x0 + size, y0, z], [x0 + size, y0 + size, z2], [x0, y0 + size, z2]], float)
    return v[[[0, 1, 2], [0, 2, 3]]]


def codes(rep):
    return sorted(e["code"] for e in rep["errors"])


class Ownership(unittest.TestCase):
    def test_coincident_surfaces_two_owners_rejected(self):
        rep = validate([Claim("f-a", "road", square(0, 0, 10, 0)), Claim("f-b", "road", square(5, 5, 10, 0.02))], [])
        self.assertEqual(codes(rep), ["DOUBLE_OWNERSHIP"])

    def test_intersecting_surfaces_rejected(self):
        rep = validate([Claim("f-a", "road", square(0, 0, 10, -1, 1)), Claim("f-b", "terrain", square(0, 0, 10, 0))], [])
        self.assertEqual(codes(rep), ["DOUBLE_OWNERSHIP"])

    def test_stacked_surfaces_kept_distinct(self):
        rep = validate([Claim("f-deck", "bridge_deck", square(0, 0, 10, 6.5)), Claim("f-road", "road", square(0, 0, 10, 0))],
                       [Crossing("f-deck", "f-road", 4500, "rel-1")])
        self.assertEqual(rep["status"], "OK")
        self.assertEqual(len(rep["stacked"]), 1)
        s = rep["stacked"][0]
        self.assertEqual((s["upper"], s["lower"], s["min_separation_mm_approx"], s["declared_crossing"]),
                         ("f-deck", "f-road", 6500, True))

    def test_collapsed_and_clearance_and_wrong_order(self):
        road = Claim("f-road", "road", square(0, 0, 10, 0))
        x = [Crossing("f-deck", "f-road", 4500, "rel-1")]
        self.assertIn("COLLAPSED_STACKED_CROSSING", codes(validate([Claim("f-deck", "bridge_deck", square(0, 0, 10, 0)), road], x)))
        self.assertEqual(codes(validate([Claim("f-deck", "bridge_deck", square(0, 0, 10, 4.0)), road], x)),
                         ["CLEARANCE_VIOLATION"])
        self.assertEqual(codes(validate([Claim("f-deck", "bridge_deck", square(0, 0, 10, -6)), road], x)),
                         ["COLLAPSED_STACKED_CROSSING"])
        self.assertEqual(codes(validate([Claim("f-deck", "bridge_deck", square(50, 50, 10, 6)), road], x)),
                         ["CROSSING_WITHOUT_OVERLAP"])

    def test_edge_contact_is_not_overlap(self):
        rep = validate([Claim("f-a", "road", square(0, 0, 10, 0)), Claim("f-b", "junction", square(10, 0, 10, 0)),
                        Claim("f-c", "road", square(0, 10, 10, 0))], [])
        self.assertEqual(rep["status"], "OK")
        self.assertEqual(rep["stacked"], [])

    def test_order_independent(self):
        cl = [Claim("f-a", "road", square(0, 0, 10, 0)), Claim("f-b", "bridge_deck", square(2, 2, 3, 7)),
              Claim("f-c", "terrain", square(4, 4, 10, 0.01))]
        self.assertEqual(validate(cl, []), validate(cl[::-1], []))


if __name__ == "__main__":
    unittest.main()
