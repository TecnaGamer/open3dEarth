"""Terrain tiles: the Python reference and the Rust crate give the same bytes and heights (native/o3e-terrain/tests/vectors.txt,
invented ground only). `python -m compiler.tests.test_instr_terrain --write` makes the vectors again from the reference.
"""
from __future__ import annotations

import math
import random
import sys
import unittest
from pathlib import Path

from compiler.instr import terrain as T
from compiler.instr.codec import InstrError

VECTORS = Path(__file__).resolve().parents[2] / "native/o3e-terrain/tests/vectors.txt"


def ground(n, seed, noise=0, scale=1.0):
    r = random.Random(seed)
    waves = [(0.09 * 1.6 ** i * math.cos(a), 0.09 * 1.6 ** i * math.sin(a), 9000 / 1.8 ** i)
             for i, a in enumerate(r.uniform(0, 6) for _ in range(6))]
    return [[round(scale * max(sum(c * math.sin(a * x + b * y + c) for a, b, c in waves), -4000)) + r.randint(0, noise)
             for x in range(n + 1)] for y in range(n + 1)]


def cases():
    H = T.Head
    yield "flat", H(4, 100), [[-1200] * 17 for _ in range(17)], None
    yield "smallest", H(1, 1), [[5, -3, 8], [0, 7, 1], [2, 2, -9]], None
    yield "smooth", H(5, 100), ground(32, 1), None
    yield "rough", H(4, 7), ground(16, 2, 60000), None
    yield "finer", H(5, 100, finer=1), ground(32, 7, 50), None
    yield "wide", H(3, 1), [[T.MAX_HEIGHT * (-1) ** (x + y) for x in range(9)] for y in range(9)], None
    parent = T.encode(H(4, 300), ground(16, 3))[1]
    fine = ground(32, 3, 40)
    quarter = [row[8:17] for row in parent[:9]]
    yield "child", H(4, 100, (100, 0, 0, 100), 3, True), [r[:17] for r in fine[:17]], quarter
    yield "restated", H(4, 20, (20, 5, 0, 20), 3, True, True), [r[16:] for r in fine[:17]], quarter
    yield "two steps", H(5, 50, (0, 0, 0, 0), 3, True), fine, quarter
    yield "all at once", H(5, 60, (60, 0, 9, 1), 3, True, True, 3), fine, quarter


def text(rows):
    return " ".join(str(v) for row in rows for v in row) if rows else "-"


def write():
    out = ["# name, tile, parent posts, source heights, heights read back. Made by compiler/tests/test_instr_terrain.py"]
    for name, head, src, base in cases():
        tile, seen = T.encode(head, src, base)
        out += [name, tile.hex(), text(base), text(src), text(seen)]
    VECTORS.write_text("\n".join(out) + "\n")


class Terrain(unittest.TestCase):
    def test_vectors(self):
        lines = VECTORS.read_text().splitlines()[1:]
        found = {lines[i]: lines[i + 1:i + 5] for i in range(0, len(lines), 5)}
        self.assertEqual(list(found), [c[0] for c in cases()])
        for name, head, src, base in cases():
            tile, seen = T.encode(head, src, base)
            self.assertEqual(found[name][0], tile.hex(), name)
            self.assertEqual(found[name][3], text(seen), name)
            got, h = T.decode(tile, base)
            self.assertEqual(text(h), found[name][3], name)
            self.assertEqual(got.pack(), head.pack())

    def test_within_half_a_step(self):
        for name, head, src, base in cases():
            h, n = T.decode(T.encode(head, src, base)[0], base)[1], 1 << head.k
            own = range(1, n)
            w = n >> head.start if head.child and not head.restate else 0
            for y in own:
                for x in own:
                    if not (w and x % w == 0 and y % w == 0):   # those are the parent's
                        self.assertLessEqual(abs(h[y][x] - src[y][x]) * 2, head.step + 1, name)

    def test_neighbours_share_their_edge(self):
        src = [a + b[1:] for a, b in zip(ground(16, 5, 30), ground(16, 6, 30))]
        left = T.encode(T.Head(4, 50), [r[:17] for r in src])[1]
        right = T.encode(T.Head(4, 900, (900, 900, 50, 900)), [r[16:] for r in src])[1]
        self.assertEqual([r[16] for r in left], [r[0] for r in right])

    def test_refused(self):
        _, head, src, _ = next(c for c in cases() if c[0] == "smooth")
        good = T.encode(head, src)[0]
        bad = {"short": good[:13], "corners": good[:20], "version": b"\2" + good[1:], "k": good[:1] + b"\x09" + good[2:],
               "flags": good[:3] + b"\4" + good[4:], "step": good[:4] + b"\0\0" + good[6:], "zero": good + b"\0",
               "tail": good + b"\1" * 9, "parent": good[:2] + b"\3\1" + good[4:]}
        for name, b in bad.items():
            with self.assertRaises(InstrError, msg=name):
                T.decode(b)


if __name__ == "__main__":
    write() if "--write" in sys.argv else unittest.main()
