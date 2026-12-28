"""The terrain layer of a site, on invented ground: written, read back against its pin, drawn within the tolerance, refused
when a byte, a file or a tile's place is wrong. Needs the Rust program (cargo build --release -p o3e-terrain).
"""
from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.instr import container, terrain, terrain_site as S
from compiler.instr.codec import InstrError

RECORD = {"grid": {"crs": "EPSG:26918", "east_mm": 0, "north_mm": 0, "spacing_mm": 1000}, "vertical": "NAVD88",
          "source": {"name": "invented"}, "evidence": "invented"}


def ground(ny, nx, noise=0.0):
    y, x = np.mgrid[:ny, :nx].astype(float)
    r = np.random.default_rng(4)
    return 9 * np.sin(x / 90) + 5 * np.cos(y / 40 + x / 200) + 3 * (x > 200) + (x > nx / 2) * noise * r.random((ny, nx))


@unittest.skipUnless(Path(S.program()).exists(), "o3e-terrain is not built")
class Layer(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(prefix="o3e-terrain.")
        self.addCleanup(self.dir.cleanup)
        self.site = Path(self.dir.name)
        self.h = ground(513, 1025, 0.4)
        # 2^9 divides both sides; small tiles make four levels and two generations of objects
        was = S.MAX_K
        S.MAX_K = 5
        self.addCleanup(setattr, S, "MAX_K", was)
        self.index = S.write(self.site, "demo", self.h, RECORD, step_mm=200, tolerance_mm=100)

    def files(self):
        return {p.relative_to(self.site).as_posix(): p.read_bytes() for p in self.site.rglob("*") if p.is_file()}

    def test_within_the_tolerance(self):
        got = S.check(self.site, "demo", self.h)
        self.assertLessEqual(got["worst_mm"], 101)
        self.assertEqual((self.index["plan"]["levels"], self.index["plan"]["roots_x"]), (4, 2))
        self.assertGreater(got["objects"], 2)
        tiles = S.read(self.site, "demo")[1]
        self.assertLess(len(tiles), 2 * (1 + 4 + 16 + 64 + 256), "smooth ground needs no fine tiles")
        with self.assertRaisesRegex(InstrError, "from the source"):
            S.check(self.site, "demo", self.h + 0.2)

    def test_same_input_same_files(self):
        before = self.files()
        S.write(self.site, "demo", self.h, RECORD, step_mm=200, tolerance_mm=100)
        self.assertEqual(self.files(), before)

    def test_the_reference_reads_it(self):
        _, tiles = S.read(self.site, "demo")
        drawn = S.surface(*S.read(self.site, "demo"))
        fine = max(tiles)
        posts, line = None, [(level, fine[1] >> (fine[0] - level), fine[2] >> (fine[0] - level)) for level in range(fine[0] + 1)]
        for level, x, y in line:
            base = None
            if posts:
                i, j = x % 2 * 16, y % 2 * 16
                base = [row[i:i + 17] for row in posts[j:j + 17]]
            posts = terrain.decode(tiles[level, x, y], base)[1]
        _, x, y = fine
        np.testing.assert_array_equal(np.array(posts)[1:-1, 1:-1], drawn[y * 32:y * 32 + 33, x * 32:x * 32 + 33][1:-1, 1:-1])

    def test_wrong_bytes_are_refused(self):
        for name, data in self.files().items():
            path = self.site / name
            path.write_bytes(data[:-3] + bytes([data[-3] ^ 1]) + data[-2:])
            with self.assertRaises((InstrError, KeyError, ValueError), msg=name):
                S.read(self.site, "demo")
            path.unlink()
            with self.assertRaises(FileNotFoundError, msg=name):
                S.read(self.site, "demo")
            path.write_bytes(data)
        S.read(self.site, "demo")

    def reseal(self, change):
        index = json.loads(json.dumps(self.index))
        change(index)
        data = canon.canonical_bytes(index)
        sha = hashlib.sha256(data).hexdigest()
        S._put(self.site / "terrain/demo" / sha[:16] / "index.json", data)
        S._put(self.site / "terrain/demo/latest.json", canon.canonical_bytes({"build": sha[:16], "manifest_sha256": sha}))

    def test_a_tile_in_the_wrong_place(self):
        def swap(index):
            a, b = index["objects"][:2]
            a[3:], b[3:] = b[3:], a[3:]
        self.reseal(swap)
        with self.assertRaisesRegex(InstrError, "wrong object"):
            S.read(self.site, "demo")

    def test_an_object_without_its_parent(self):
        self.reseal(lambda index: index["objects"].pop(0))
        with self.assertRaisesRegex(InstrError, "Base"):
            S.check(self.site, "demo")

    def test_refused_input(self):
        hole = self.h.copy()
        hole[3, 3] = np.nan
        for h, record in ((hole, RECORD), (self.h[:-1], RECORD), (self.h, {**RECORD, "evidence": "sure"}),
                          (self.h, {k: v for k, v in RECORD.items() if k != "vertical"}), (self.h + 20000, RECORD)):
            with self.assertRaises(InstrError):
                S.write(self.site, "other", h, record, step_mm=200, tolerance_mm=100)
        with self.assertRaises(InstrError):
            S.write(self.site, "../up", self.h, RECORD, step_mm=200, tolerance_mm=100)

    def test_old_readers_refuse_the_chunk(self):
        data = next(v for k, v in self.files().items() if k.endswith(".o3i"))
        with self.assertRaisesRegex(InstrError, "unknown critical"):
            container.read(data, {b"GEO2"})


if __name__ == "__main__":
    unittest.main()
