"""BRG-4 S4: markings consumer for chained bridge units (compiler/real/DESIGN_BRG4.md section 12). Invariant: on a
unit's surface every plan point is painted from at most one route segment's reference frame. Synthetic NVDB inputs
through the real release path (markings.release.build) and the independent checker. Fail-first: the unit cases overlap
without the route-cell mechanism; the no-unit case pins that nothing changes outside units."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from compiler.real.markings import check as CK
from compiler.real.markings import product as PR
from compiler.real.markings import release as MR
from compiler.tests.test_mark1 import FRAME, FREC

HALF = 4.0
FEAT_DIGEST = "sha256:" + "ab" * 32


def _dir(deg):
    return np.array([np.cos(np.radians(deg)), np.sin(np.radians(deg))])


def _polyline(headings, length=40.0):
    """Vertices of a route of straight legs starting at (0, 0); heading of leg i in degrees."""
    P = [np.zeros(2)]
    for h in headings:
        P.append(P[-1] + length * _dir(h))
    return np.asarray(P)


def _strip(P, headings):
    """Mitred carriageway strip of half width HALF around the route -> one delivered unit approach feature."""
    left, right = [], []
    for i, p in enumerate(P):
        h0, h1 = headings[max(i - 1, 0)], headings[min(i, len(headings) - 1)]
        n = _dir(0.5 * (h0 + h1) + 90.0) * HALF / np.cos(np.radians(0.5 * (h1 - h0)))
        left.append(p + n)
        right.append(p - n)
    V = np.array([[*q, 0.0] for pair in zip(right, left) for q in pair])
    T = []
    for i in range(len(P) - 1):
        a = 2 * i
        T += [[a, a + 2, a + 3], [a, a + 3, a + 1]]
    return {"feature_id": "unit-approach", "class": "road",
            "external_keys": [["no.nvdb.bru", "bru1#refline-approach-1"]],
            "attributes": [["refline_kind", "approach"], ["refline_site", "bru1"]],
            "positions_q": FRAME.local_to_ecef_q(V).ravel(), "triangles": np.asarray(T).ravel()}


def _derive(headings, unit=True, reverse=(), felt=("1", "2")):
    P = _polyline(headings)
    segs, raw = [], []
    for i in range(len(headings)):
        xy, nodes = P[i:i + 2], (str(i), str(i + 1))
        if i in reverse:                              # digitised against the route
            xy, nodes = xy[::-1], nodes[::-1]
        key = f"9-{i + 1}-1"
        segs.append(SimpleNamespace(key=key, line=np.c_[xy, np.zeros(2)], refs=((9, i * 0.1, i * 0.1 + 0.1),),
                                    props={"detaljniva": "Vegtrase og kjorebane", "type_veg": "Enkel bilveg",
                                           "z_sentinel": False}))
        raw.append({"referanse": key, "startnode": nodes[0], "sluttnode": nodes[1], "feltoversikt": list(felt),
                    "startposisjon": 0.0, "sluttposisjon": 1.0, "lengde": 40.0})
    props = {"chain": [f"+{s.key}" for s in segs]}
    if unit:
        props["unit"] = {"members": ["1", "2"]}
    report = {"refline": {"groups": [{"site": "bru1", "properties": props}]}}
    feats = [_strip(P, headings)]
    region = {"profile": "no", "bbox_mm": [-10 ** 6] * 2 + [10 ** 6] * 2,
              "derived_products": {"markings": {"enabled": True}}}
    conv = SimpleNamespace(to_ecef_q=FRAME.local_to_ecef_q)
    with tempfile.TemporaryDirectory() as t:
        veg = Path(t) / "veg.json"
        veg.write_text(json.dumps({"objekter": raw}))
        with mock.patch("compiler.real.sources_no.load_nvdb_segments", lambda i, b: (segs, None)), \
             mock.patch("compiler.real.geodesy.converter_for_region", lambda r: conv):
            data = MR.build(region, {"nvdb_vegnett": veg}, feats, FREC, report, FEAT_DIGEST,
                            [{"name": "t", "source_id": "t", "digest": "x", "licence_id": "CC0-1.0"}])
    return data, feats


def _check(data, feats):
    return CK.run(PR.decode(data), feats)


class RouteCells(unittest.TestCase):
    def _clean(self, data, feats):
        r = _check(data, feats)
        for k in ("overlap", "on_surface", "inside_road", "direction", "continuity", "boundary_state", "zones",
                  "phase_joins"):
            self.assertEqual(r[k]["fail"], 0, (k, r[k]["worst"]))
        return PR.decode(data)

    def test_fixture_is_a_defect_without_a_unit(self):
        """The invalid state is detected; a non-unit group keeps today's behaviour (default path unchanged)."""
        data, feats = _derive([0.0, -6.0], unit=False)
        self.assertGreater(_check(data, feats)["overlap"]["fail"], 0)

    def test_two_segments_kinked_right(self):
        self._clean(*_derive([0.0, -6.0]))

    def test_two_segments_kinked_left(self):
        self._clean(*_derive([0.0, 6.0]))

    def test_digitised_against_route(self):
        for rev in ((0,), (1,), (0, 1)):
            self._clean(*_derive([0.0, -6.0], reverse=rev))

    def test_three_segments(self):
        self._clean(*_derive([0.0, -5.0, 3.0]))

    def test_joint_gap_is_small_and_both_sides_painted(self):
        doc = self._clean(*_derive([0.0, -6.0]))
        J = np.array([40.0, 0.0])
        for rk in ("no.nvdb.vegnett:9-1-1", "no.nvdb.vegnett:9-2-1"):
            for k in (0, 2):                          # both solid edge lines reach the joint
                pts = [r for m in doc["markings"] if m["road_key"] == rk and m["slot"].startswith(f"b{k}:")
                       for p in m["pieces"] for r in PR.runs_enu(doc, p)]
                self.assertTrue(pts, (rk, k))
                d = min(float(np.hypot(*(r[:, :2] - J).T).min()) for r in pts)
                # offset from the axis <= HALF; gap to the bisector <= HALF tan(3 deg) + margin
                self.assertLess(d, np.hypot(HALF, HALF * np.tan(np.radians(3)) + 0.05), (rk, k, d))

    def test_straight_joint(self):
        self._clean(*_derive([0.0, 0.0]))

    def test_deterministic(self):
        self.assertEqual(_derive([0.0, -6.0])[0], _derive([0.0, -6.0])[0])


class RouteJoints(unittest.TestCase):
    def test_non_continuing_branch_is_not_partitioned(self):
        ends = {"a": [("n0", (0.0, 0.0), (-1.0, 0.0)), ("n1", (40.0, 0.0), (1.0, 0.0))],
                "b": [("n1", (40.0, 0.0), (0.0, -1.0)), ("n2", (40.0, 40.0), (0.0, 1.0))]}
        self.assertEqual(MR.route_joints(ends), {})


if __name__ == "__main__":
    unittest.main()
