"""DATA-2 fail-first tests: the city plan's chunk-size rule must be memory-safe for local density peaks
(research/places/data2/NOTES.md). The CITY-1 rule chose the core size from the superblock MEAN density, so a dense hot spot
inside a sparse superblock got a large chunk whose estimated peak RSS was above the per-job budget (DATA-1: 57 cores over
4,500 MB with the area-equivalent proxy). On the HEAD before DATA-2 test_hot_spot_within_budget fails."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

CELL = 128


def _field(bg_rho, hot=None, sb=(0, 0)):
    """per-cell building counts over one 3072 m superblock (sb index) at bg_rho, plus hot: (x0, y0, x1, y1, rho) in
    local metres (128 m aligned) -> {(cx, cy): n}"""
    ref = 3150.0
    per = ref * (CELL / 1000.0) ** 2
    out = {}
    for cy in range(sb[1] * 24, sb[1] * 24 + 24):
        for cx in range(sb[0] * 24, sb[0] * 24 + 24):
            out[(cx, cy)] = bg_rho * per
    if hot:
        x0, y0, x1, y1, r = hot
        for cy in range(y0 // CELL, y1 // CELL):
            for cx in range(x0 // CELL, x1 // CELL):
                out[(cx, cy)] = r * per
    return out


def _write(td, counts):
    p = Path(td) / "d.json"
    p.write_text(json.dumps({"cell_m": CELL, "counts": [[[cx, cy], round(n, 3)] for (cx, cy), n in sorted(counts.items())]}))
    return p


def _box_count(counts, core, halo):
    x0, y0, x1, y1 = core[0] - halo, core[1] - halo, core[2] + halo, core[3] + halo
    return sum(n for (cx, cy), n in counts.items() if x0 <= cx * CELL < x1 and y0 <= cy * CELL < y1)


def _est_rss_mib(cfg, n_box):
    m = cfg["measurements"]["build_peak_rss_gb"]
    return (m["fixed"] + m["per_km2_box_at_rho1"] * n_box / cfg["density_reference_buildings_per_km2"]) * 1024.0


class MemorySafePlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.web import city as CT
        cls.CT = CT
        cls.cfg = CT.load_config()

    def _plan(self, counts):
        with tempfile.TemporaryDirectory() as td:
            return self.CT.plan(density_file=_write(td, counts))

    def test_hot_spot_within_budget(self):
        """a 512 m hot spot at rho 1.6 in a rho 0.3 superblock: every planned chunk's box (core + halo), counted from the
        cells themselves, stays within mem_job_mb (the mean-only rule planned a 768 m core at about 5.1 GB here)"""
        counts = _field(0.3, hot=(768, 768, 1280, 1280, 1.6))
        r = self._plan(counts)
        halo = self.cfg["halo_m"]
        worst = max(_est_rss_mib(self.cfg, _box_count(counts, row["core"], halo)) for row in r["table"])
        self.assertLessEqual(worst, self.cfg["mem_job_mb"], f"a chunk is planned at {worst:.0f} MiB")
        self.assertEqual(r["estimate"]["chunks_over_budget"], 0)
        # the planner's own per-chunk estimate is the box-count one (not the superblock mean)
        for row in r["table"]:
            self.assertAlmostEqual(row["est_rss_gb"] * 1024.0, _est_rss_mib(self.cfg, _box_count(counts, row["core"], halo)),
                                   delta=0.01 * 1024 + 1.0)

    def _sizes(self, r):
        size = {}
        for row in r["table"]:
            sbx, sby = int(row["core"][0] // 3072), int(row["core"][1] // 3072)
            size.setdefault((sbx, sby), []).append(row)
        return size

    def _check_nested(self, rows, parent_m):
        """DATA-3: every core lies on the 128 m grid and inside ONE cell of the superblock's mean-rule tiling (parent_m)"""
        for row in rows:
            x0, y0, x1, y1 = row["core"]
            self.assertTrue(all(v % 128 == 0 for v in row["core"]), row["core"])
            self.assertEqual(x1 - x0, row["core_m"])
            self.assertEqual(y1 - y0, row["core_m"])
            self.assertEqual(x0 // parent_m, (x1 - 1) // parent_m, row["core"])
            self.assertEqual(y0 // parent_m, (y1 - 1) // parent_m, row["core"])

    def test_hot_spot_steps_down_only_its_superblock(self):
        counts = _field(0.3, hot=(768, 768, 1280, 1280, 1.6))
        counts.update(_field(0.3, sb=(1, 0)))                     # a uniform neighbour: keeps the mean-rule size
        r = self._plan(counts)
        size = self._sizes(r)
        self.assertEqual({row["core_m"] for row in size[(1, 0)]}, {768})
        self.assertLess(min(row["core_m"] for row in size[(0, 0)]), 768)

    def test_hot_chunk_shrinks_only_its_own_core(self):
        """DATA-3 (fail-first; DATA-2 residual): one hot core must not shrink the whole superblock. The 512 m hot spot lies in
        ONE 768 m core of the mean-rule tiling; only that core is split (into sizes that divide it, on the 128 m grid), the
        other 15 cores keep 768 m, and the cores still partition the superblock (plan_cores checks the partition)."""
        counts = _field(0.3, hot=(768, 768, 1280, 1280, 1.6))
        r = self._plan(counts)
        rows = self._sizes(r)[(0, 0)]
        big = [row for row in rows if row["core_m"] == 768]
        small = [row for row in rows if row["core_m"] < 768]
        self.assertEqual(len(big), 15, sorted((row["core"], row["core_m"]) for row in rows))
        self.assertTrue(small)
        self.assertTrue(all(768 <= row["core"][0] < 1536 and 768 <= row["core"][1] < 1536 for row in small))
        self.assertEqual(sum(row["core_m"] ** 2 for row in rows), 3072 ** 2)
        self._check_nested(rows, 768)
        self.assertEqual(r["estimate"]["chunks_over_budget"], 0)
        steps = {tuple(s["superblock"]): s for s in r["memory_steps"]}
        self.assertEqual((steps[(0, 0)]["from_core_m"], steps[(0, 0)]["split_cores"]), (768, 1), r["memory_steps"])

    def test_split_takes_a_size_that_fits(self):
        """DATA-3: a 768 m hot core whose 384 m quarters are still over budget is split into 256 m cores (3 x 3), not left
        over budget at 384 m (384 has no allowed divisor)"""
        counts = _field(0.3, hot=(768, 768, 1536, 1536, 2.03))   # 384 m boxes ~1,814, 256 m <= ~1,675 of 1,745
        r = self._plan(counts)
        rows = self._sizes(r)[(0, 0)]
        self.assertEqual(r["estimate"]["chunks_over_budget"], 0)
        inner = [row for row in rows if 768 <= row["core"][0] < 1536 and 768 <= row["core"][1] < 1536]
        self.assertEqual(sorted({row["core_m"] for row in inner}), [256])
        self.assertEqual(len(inner), 9)
        self.assertEqual(len([row for row in rows if row["core_m"] == 768]), 15)
        self._check_nested(rows, 768)

    def test_split_is_recursive(self):
        """DATA-3: a 1024 m core (sparse superblock) with a small hot spot: the core is split into 512 m quarters and only the
        quarter(s) still over budget are split again into 256 m cores"""
        counts = _field(0.1, hot=(1152, 1152, 1408, 1408, 7.8))   # 512 m box ~1,775, 256 m ~1,672 of 1,745
        r = self._plan(counts)
        rows = self._sizes(r)[(0, 0)]
        self._check_nested(rows, 1024)
        by = {}
        for row in rows:
            by[row["core_m"]] = by.get(row["core_m"], 0) + 1
        self.assertEqual(by.get(1024), 8, by)
        self.assertGreaterEqual(by.get(512, 0), 1, by)
        self.assertGreaterEqual(by.get(256, 0), 4, by)
        self.assertLess(len(rows), 8 + 16, by)                  # not the whole parent at 256 m
        self.assertEqual(r["estimate"]["chunks_over_budget"], 0)

    def test_uniform_field_unchanged(self):
        """additive: without a peak above the budget the mean rule's sizes are kept (rho 0.7 -> 512, 0.3 -> 768,
        0.1 -> 1024), and the no-density plan is the CITY-1 one"""
        for rho, want in ((0.7, 512), (0.3, 768), (0.1, 1024)):
            r = self._plan(_field(rho))
            mine = [row for row in r["table"] if 0 <= row["core"][0] < 3072 and 0 <= row["core"][1] < 3072]
            self.assertTrue(mine and all(row["core_m"] == want for row in mine), rho)
        r = self.CT.plan(density_file=None)
        self.assertEqual(r["chunks_by_core_m"], {512: r["estimate"]["chunks"]})
        self.assertEqual(r["estimate"]["chunks_over_budget"], 0)

    def test_unreachable_peak_is_reported(self):
        """a peak no allowed core size can hold is counted (never silently planned as fitting)"""
        counts = _field(0.3, hot=(768, 768, 1280, 1280, 9.0))
        r = self._plan(counts)
        self.assertGreater(r["estimate"]["chunks_over_budget"], 0)
        self.assertEqual(min(row["core_m"] for row in r["table"]), min(self.CT.allowed_core_sizes(self.cfg)))

    def test_allowed_sizes_tile_the_superblock(self):
        sizes = self.CT.allowed_core_sizes(self.cfg)
        self.assertTrue(all(3072 % c == 0 and c % 128 == 0 for c in sizes))
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        with tempfile.TemporaryDirectory() as td:
            bad = dict(self.cfg, memory_safe={**self.cfg["memory_safe"], "extra_core_m": [640]})
            (Path(td) / "c.json").write_text(json.dumps(bad))
            with self.assertRaises(self.CT.CityError):
                self.CT.load_config(Path(td) / "c.json")

    def test_density_grid_box_sum(self):
        from compiler.web.city import DensityGrid
        counts = {(0, 0): 5.0, (1, 0): 7.0, (-1, -1): 2.0, (3, 2): 1.0}
        g = DensityGrid(CELL, counts, 3150.0)
        self.assertAlmostEqual(g.box_count(0, 0, 256, 128), 12.0)
        self.assertAlmostEqual(g.box_count(-128, -128, 512, 384), 15.0)
        self.assertAlmostEqual(g.box_count(1000, 1000, 2000, 2000), 0.0)
        self.assertAlmostEqual(g(0, 0, 256, 128), 12.0 / (256 * 128 / 1e6) / 3150.0)
        rng = np.random.default_rng(1)
        cc = {(int(a), int(b)): float(v) for a, b, v in zip(rng.integers(-5, 5, 40), rng.integers(-5, 5, 40), rng.random(40))}
        g = DensityGrid(CELL, cc, 3150.0)
        for _ in range(20):
            x0, y0 = (int(v) * CELL for v in rng.integers(-6, 6, 2))
            x1, y1 = x0 + int(rng.integers(1, 6)) * CELL, y0 + int(rng.integers(1, 6)) * CELL
            want = sum(n for (cx, cy), n in cc.items() if x0 <= cx * CELL < x1 and y0 <= cy * CELL < y1)
            self.assertAlmostEqual(g.box_count(x0, y0, x1, y1), want, places=9)


if __name__ == "__main__":
    unittest.main()
