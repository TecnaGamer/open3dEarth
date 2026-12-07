"""TERR-3-V2 experiment (opt-in params.corridor_v1.inferred_width; handoffs/TERR-3-V2-final.md): INFERRED design-prior
widths admitted per stretch only by the ground-displacement check D_g <= dg_max (parked design DESIGN_TERR3 3.3).
Synthetic, fail-first: the check must reject a too-wide strip on a hillside terrace, catch an edge-only bank, never
widen a legacy footprint, label the evidence INFERRED, and leave a V1 configuration untouched."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely

from compiler.real import corridor_v1 as C
from compiler.real.scene_no import Cand

P = dict(C.DEFAULTS)


def terrace(x, y, half=2.0, bank=1.0):
    """Flat 4.0 m carriageway terrace (|y| <= half) cut into a hillside: 1:1 bank up on the left, down on the right."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    over = np.maximum(np.abs(y) - half, 0.0)
    return 20.0 + 0.05 * x + np.where(y > 0, bank, -bank) * over


def run_plan(extra, ground, legacy_lanes=2):
    """corridor_v1.plan on a fake builder (one 150 m car segment without width records) whose partition_l0 is the
    real level-0 arrangement (test_terr3v3.partition_fn): the displacement decision is taken on delivered vertices."""
    from compiler.tests.test_terr3v3 import partition_fn
    tmp = Path(tempfile.mkdtemp())
    for t in (838, 583):
        (tmp / f"{t}.json").write_text(json.dumps({"vegobjekttype": {"id": t}, "objekter": []}))
    bbox = (-50.0, -60.0, 200.0, 60.0)
    b = SimpleNamespace(P={"corridor_v1": dict(extra)}, bbox=bbox, partition_l0=partition_fn(bbox),
                        inputs={"nvdb_width_838": SimpleNamespace(path=tmp / "838.json"),
                                "nvdb_width_583": SimpleNamespace(path=tmp / "583.json")}, comps=[], tun=[])
    line = np.array([[0.0, 0.0, 20.0], [150.0, 0.0, 27.5]])
    sg = SimpleNamespace(key="seg1", line=line, refs=[(1, 0.0, 1.0)],
                         props={"lanes": legacy_lanes, "z_sentinel": False, "adresse": "Testveien", "vegsystemreferanse": "KV1"})
    part = shapely.LineString(line[:, :2])
    w = legacy_lanes * 3.25
    g = shapely.buffer(part, w / 2.0)
    cands = [(5, "road_car", Cand("seg1", {"seg": sg, "w": w, "wrule": "lanes(%d)x3250mm" % legacy_lanes, "mat": "asphalt",
                                            "removed": [], "parts": [part]}), g)]
    out, cf, rep = C.plan(b, cands, ground)
    return out, cf, rep, g


def fixed(mm):
    return {"inferred_width": {"mode": "fixed", "total_mm": mm}}


class Displacement(unittest.TestCase):
    """TERR-3-V3: the INFERRED acceptance is the DELIVERED displacement (max |Z - G| over the delivered level-0 vertices
    in the zone), judged after partition; the former sampled D_g check is gone."""

    def reg(self, extra, ground):
        out, cf, rep, g = run_plan(extra, ground)
        e = [r for r in rep["dg_register"] if r["evidence"] == "INFERRED"]
        self.assertEqual(len(e), 1, rep["dg_register"])
        return e[0], cf, rep

    def test_terrace_width_decides(self):
        """S0 reference: a 4.0 m strip on the 4.0 m terrace passes 0.30; a 6.5 m strip reaches up the bank at its
        edge and fails. Fail-first: D == 0 would accept both."""
        e, cf, rep = self.reg(fixed(4000), terrace)
        self.assertEqual(e["decision"], "accepted")
        self.assertLess(e["dg_max_mm"], 300)
        e, cf, rep = self.reg({"inferred_width": {"mode": "lanes", "lane_mm": 3250}}, terrace)
        self.assertEqual(e["decision"], "dg_exceeds_limit")
        self.assertGreater(e["dg_max_mm"], 800)
        self.assertFalse(cf.stretches)

    def test_edge_only_bank_is_caught(self):
        """A 0.5 m step only in the outer 0.2 m of each side (outside the fit band)."""
        def g(x, y):
            x, y = np.asarray(x, float), np.asarray(y, float)
            return 3.0 + 0.01 * x + np.where(np.abs(y) > 2.3, 0.5, 0.0)
        e, cf, rep = self.reg(fixed(5000), g)
        self.assertEqual(e["decision"], "dg_exceeds_limit")
        self.assertGreater(e["dg_max_mm"], 450)

    def test_plane_ground_is_zero(self):
        e, cf, rep = self.reg(fixed(5000), lambda x, y: 1.0 + 0.03 * np.asarray(x) - 0.02 * np.asarray(y))
        self.assertEqual(e["decision"], "accepted")
        self.assertEqual(e["dg_max_mm"], 0)
        self.assertEqual(len(cf.stretches), 1)


class Width(unittest.TestCase):
    def d(self, lanes=2, w=6.5):
        return {"w": w, "seg": SimpleNamespace(props={"lanes": lanes})}

    def test_lanes_and_fixed_never_wider_than_legacy(self):
        self.assertEqual(C.inferred_width(self.d(2, 6.5), {"mode": "lanes", "lane_mm": 3250}), (6.5, "inferred_lanes_prior"))
        self.assertEqual(C.inferred_width(self.d(2, 6.5), {"mode": "fixed", "total_mm": 4000}), (4.0, "inferred_fixed_prior"))
        self.assertEqual(C.inferred_width(self.d(1, 3.25), {"mode": "fixed", "total_mm": 5000})[0], 3.25)
        self.assertEqual(C.inferred_width(self.d(1, 3.25), {"mode": "lanes", "lane_mm": 4000})[0], 3.25)
        with self.assertRaises(ValueError):
            C.inferred_width(self.d(), {"mode": "guess"})

    def test_step_evidence_only_when_opted_in(self):
        v1 = {"params": {"corridor_v1": {}}}
        v2 = {"params": {"corridor_v1": {"inferred_width": {"mode": "fixed", "total_mm": 4000}}}}
        self.assertEqual(C.step_evidence(v1), C.STEP_EVIDENCE)
        e = C.step_evidence(v2)
        self.assertEqual(e["corridor-v2-width-inferred"], "INFERS")
        self.assertTrue(set(C.STEP_EVIDENCE) < set(e))


class Plan(unittest.TestCase):
    """corridor_v1.plan on a fake builder: one car segment, no width records, terrace ground."""

    def run_plan(self, extra):
        return run_plan(extra, terrace)

    def test_v1_config_unchanged(self):
        out, cf, rep, g = self.run_plan({})
        self.assertEqual(rep["rejected_mm"], {"no_observed_width": 150000})
        self.assertFalse(cf.stretches)
        self.assertNotIn("v2", rep)
        self.assertNotIn("dg_register", rep)
        self.assertIs(out[0][3], g)

    def test_inferred_too_wide_rejected_legacy_kept(self):
        out, cf, rep, g = self.run_plan({"inferred_width": {"mode": "lanes", "lane_mm": 3250}})
        self.assertFalse(cf.stretches)
        self.assertEqual([e["decision"] for e in rep["dg_register"]], ["dg_exceeds_limit"])
        self.assertIn("dg_exceeds_limit", rep["inferred_rejected_by_street_mm"]["Testveien"])
        self.assertIs(out[0][3], g)                                  # legacy footprint byte-for-byte
        self.assertEqual(out[0][2].data["w"], 6.5)
        self.assertNotIn("width_evidence", out[0][2].data)

    def test_inferred_narrow_accepted_inferred_label_and_footprint(self):
        out, cf, rep, g = self.run_plan({"inferred_width": {"mode": "fixed", "total_mm": 4000}})
        self.assertEqual(len(cf.stretches), 1)
        s = cf.stretches[0]
        e = rep["dg_register"][0]
        self.assertEqual((e["decision"], e["evidence"]), ("accepted", "INFERRED"))
        self.assertLessEqual(e["dg_max_mm"], 300)
        self.assertEqual(s.info["width_evidence"], "INFERRED")
        self.assertGreaterEqual(s.hw + s.rw, 3.25)                   # ring reaches the legacy edge
        d = out[0][2].data
        self.assertEqual((d["w"], d["width_evidence"]), (4.0, "INFERRED"))
        self.assertTrue(d["wrule"].startswith("inferred_fixed_prior(4000mm)@platform+lanes(2)x3250mm"))
        fp = out[0][3]
        mid = s.core.length / 2.0
        p = s.core.interpolate(mid)
        # full-weight platform: footprint is exactly the 4.0 m platform (the 2.0-3.25 m bank strip is no longer road)
        self.assertTrue(fp.contains(shapely.Point(p.x, 1.9)))
        self.assertFalse(fp.contains(shapely.Point(p.x, 2.6)))
        self.assertFalse(fp.contains(shapely.Point(p.x, -2.6)))
        self.assertTrue(fp.within(g.buffer(1e-6)))                  # never wider than legacy
        # the surface on the platform is the flat terrace, the narrowed strip is draped by the ring (continuous)
        x = np.full(5, p.x)
        y = np.array([-1.9, 0.0, 1.9, 2.6, 3.4])
        z = cf.apply(x, y, terrace(x, y))
        self.assertLess(float(np.ptp(z[:3])), 0.02)


if __name__ == "__main__":
    unittest.main()
