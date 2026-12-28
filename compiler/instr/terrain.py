"""Reference for the terrain tiles of native/o3e-terrain (research/places/terrain2/FORMAT.md). Slow and plain on purpose:
it states what the bytes mean and checks the Rust side. Heights are whole millimetres, rows of 2^k + 1 posts.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from .codec import InstrError

MAX_K, MAX_HEIGHT = 8, (1 << 24) - 1
CHILD, RESTATE = 1, 2
EDGE, CENTRE, MIDDLE, PARENT = range(4)
LEVELS = (0, 3, 7, 12, 18, 28, 44, 72, 120, 220, 440)
UNARY, CAP, HALF = 14, 1 << 20, 1 << 14


@dataclass(frozen=True)
class Head:
    k: int                      # 2^k cells a side
    step: int                   # corrections of the last halving are multiples of so many millimetres
    edges: tuple = None         # row 0, last row, column 0, last column; 0 = the parent's straight line
    start: int = 0              # a child starts from 2^start cells a side
    child: bool = False
    restate: bool = False       # the parent's posts are corrected too
    finer: int = 0              # each coarser halving has half the step of the next, so many times

    def pack(self):
        self.check()
        return struct.pack("<4B5H", 1, self.k, self.start, self.child * CHILD | self.restate * RESTATE | self.finer << 4,
                           self.step,
                           *(self.edges or (self.step,) * 4))

    def check(self):
        if not (1 <= self.k <= MAX_K and 0 < self.step < 65536 and 0 <= self.finer < 16 and (not self.restate or self.child)
                and (1 <= self.start < self.k if self.child else self.start == 0)):
            raise InstrError("terrain: header")

    @classmethod
    def unpack(cls, b):
        if len(b) < 14:
            raise InstrError("terrain: short")
        version, k, start, flags, step, *edges = struct.unpack_from("<4B5H", b)
        if version != 1 or flags & 12:
            raise InstrError("terrain: header")
        head = cls(k, step, tuple(edges), start, bool(flags & CHILD), bool(flags & RESTATE), flags >> 4)
        head.check()
        return head


def _step(step, finer, s):
    return max(step >> min(s.bit_length() - 1, finer), 1)


class _Reader:
    def __init__(self, data):
        self.data, self.pos, self.range, self.code = data, 0, 0xFFFFFFFF, 0
        for _ in range(4):
            self.code = self.code << 8 | self._next()

    def _next(self):
        self.pos += 1
        return self.data[self.pos - 1] if self.pos <= len(self.data) else 0

    def bit(self, p, _):
        bound = (self.range >> 15) * p
        bit = self.code < bound
        if bit:
            self.range = bound
        else:
            self.code -= bound
            self.range -= bound
        while self.range < 1 << 24:
            self.range <<= 8
            self.code = self.code << 8 | self._next()
        return bit

    def finish(self):
        if self.pos < len(self.data) or self.data[-1:] == b"\0":
            raise InstrError("terrain: bytes left over")


class _Writer:
    """The code is one long number; Python can add to it directly."""
    def __init__(self):
        self.low, self.range, self.shifts = 0, 0xFFFFFFFF, 0

    def bit(self, p, bit):
        bound = (self.range >> 15) * p
        if bit:
            self.range = bound
        else:
            self.low += bound
            self.range -= bound
        while self.range < 1 << 24:
            self.range <<= 8
            self.low <<= 8
            self.shifts += 1
        return bit

    def finish(self):
        return self.low.to_bytes(4 + self.shifts, "big").rstrip(b"\0")


class _Tile:
    def __init__(self, bits, head, src):
        self.bits, self.head, self.src, self.n = bits, head, src, 1 << head.k
        self.h = [[0] * (self.n + 1) for _ in range(self.n + 1)]
        self.miss = [[0] * (self.n + 1) for _ in range(self.n + 1)]
        self.models = {}

    def inside(self, x, y):
        return 0 <= x <= self.n and 0 <= y <= self.n

    def learned(self, key, bit):
        fast, slow = self.models.get(key, (HALF, HALF))
        bit = self.bits.bit(min(max((fast + slow) >> 1, 32), 32736), bit)
        self.models[key] = ((fast + ((32767 - fast) >> 4), slow + ((32767 - slow) >> 7)) if bit
                            else (fast - (fast >> 4), slow - (slow >> 7)))
        return bit

    def post(self, x, y, guess, rough, kind, step):
        d = (self.src[y][x] - guess + step // 2) // step if self.src else 0
        level, size = sum(rough > t for t in LEVELS), 0
        while size < UNARY and self.learned((kind, level, size), abs(d) > size):
            size += 1
        if size == UNARY:
            size += self.long(max(abs(d) - UNARY, 0))
        if size and self.bits.bit(HALF, d < 0):
            d = -size
        else:
            d = size
        self.h[y][x], self.miss[y][x] = guess + d * step, size
        if abs(self.h[y][x]) > MAX_HEIGHT:
            raise InstrError("terrain: height out of range")

    def long(self, v):
        want, length, out = (v + 1).bit_length() - 1, 0, 1
        while self.bits.bit(HALF, length < want):
            length += 1
            if length > 25:
                raise InstrError("terrain: height out of range")
        for i in reversed(range(length)):
            out = out << 1 | self.bits.bit(HALF, bool((v + 1) >> i & 1))
        return out - 1

    def line(self, x, y, dx, dy):
        def near(k):
            return self.h[y + k * dy][x + k * dx]
        b, c = near(-1), near(1)
        before, after = self.inside(x - 3 * dx, y - 3 * dy), self.inside(x + 3 * dx, y + 3 * dy)
        if before and after:
            return (9 * (b + c) - near(-3) - near(3) + 8) >> 4
        if before:
            return (6 * b + 3 * c - near(-3) + 4) >> 3
        if after:
            return (3 * b + 6 * c - near(3) + 4) >> 3
        return (b + c + 1) >> 1

    def size(self, x, y):
        return min(self.miss[y][x], CAP)

    def around(self, *posts):
        known = [(self.size(x, y) * w, w) for x, y, w in posts if self.inside(x, y)]
        return sum(m for m, _ in known) * 16 // sum(w for _, w in known) if known else None

    def edge(self, i, first, by, half):
        step = (self.head.edges or (self.head.step,) * 4)[i]
        step = step and _step(step, self.head.finer, first)
        for a in range(first, self.n, by):
            def height(a):
                x, y = ((a, 0), (a, self.n), (0, a), (self.n, a))[i]
                return self.h[y][x]
            x, y = ((a, 0), (a, self.n), (0, a), (self.n, a))[i]
            guess = (height(a - half) + height(a + half) + 1) >> 1 if half else height(a)
            if step:
                self.post(x, y, guess, 8, EDGE, step)
            else:
                self.h[y][x] = guess

    def parents(self, w):
        step = _step(self.head.step, self.head.finer, w)
        for i in range(4):
            self.edge(i, w, w, 0)
        for y in range(w, self.n, w):
            for x in range(w, self.n, w):
                rough = self.around((x - w, y, 3), (x, y - w, 3), (x + w, y - w, 2))
                self.post(x, y, self.h[y][x], rough, PARENT, step)

    def refine(self, w):
        n, s = self.n, w // 2
        step, part = _step(self.head.step, self.head.finer, s), 1 if s.bit_length() - 1 < self.head.finer else 2
        for i in range(4):
            self.edge(i, s, w, s)

        def apart(a, b):
            return min(abs(a - b) * 8 // step, CAP)
        for y in range(s, n, w):
            for x in range(s, n, w):
                a, b = self.line(x, y, s, s), self.line(x, y, s, -s)
                coarse = part * sum(self.size(x + i, y + j) for i in (-s, s) for j in (-s, s))
                same = self.around((x - w, y, 3), (x, y - w, 3), (x + w, y - w, 2))
                rough = (coarse + apart(a, b)) // 2 if same is None else (same * 3 + coarse + apart(a, b) * 2) // 6
                self.post(x, y, (a + b + 1) >> 1, rough, CENTRE, step)
        for y in range(s, n, s):
            even = y % w == 0
            i, j = (0, s) if even else (s, 0)
            for x in range(s if even else w, n, w):
                a, b = self.line(x, y, s, 0), self.line(x, y, 0, s)
                centre = 8 * (self.size(x - i, y - j) + self.size(x + i, y + j))
                same = self.around((x - s, y - s, 3), (x, y - w, 2), (x + s, y - s, 3))
                rough = (centre + apart(a, b)) // 2 if same is None else (same + centre + apart(a, b)) // 3
                self.post(x, y, (a + b + 1) >> 1, rough, MIDDLE, step)


def _run(bits, head, base, corners, src=None):
    side = (1 << head.start) + 1
    if (base is not None) != head.child or (base and [len(r) for r in base] != [side] * side):
        raise InstrError("terrain: wrong parent posts")
    t = _Tile(bits, head, src)
    n, w = t.n, t.n >> head.start
    if base:
        for y, row in enumerate(base):
            t.h[y * w][::w] = row
    if corners:
        t.h[0][0], t.h[0][n], t.h[n][0], t.h[n][n] = corners
    if any(abs(v) > MAX_HEIGHT for row in t.h for v in row):
        raise InstrError("terrain: height out of range")
    if head.restate:
        t.parents(w)
    while w > 1:
        t.refine(w)
        w //= 2
    return t


def decode(data: bytes, base=None):
    """(Head, rows of heights). A child needs the posts of its quarter of the parent."""
    head, at, corners = Head.unpack(data), 14, None
    if head.restate or not head.child:
        if len(data) < 30:
            raise InstrError("terrain: short")
        corners, at = struct.unpack_from("<4i", data, 14), 30
    t = _run(_Reader(data[at:]), head, base, corners)
    t.bits.finish()
    return head, t.h


def encode(head: Head, src, base=None):
    """(bytes, the rows a reader gets from them)."""
    out, corners, n = head.pack(), None, 1 << head.k
    if [len(r) for r in src] != [n + 1] * (n + 1):
        raise InstrError("terrain: wrong number of heights")
    if any(abs(v) > MAX_HEIGHT for row in src for v in row):
        raise InstrError("terrain: height out of range")
    if head.restate or not head.child:
        corners = src[0][0], src[0][n], src[n][0], src[n][n]
        out += struct.pack("<4i", *corners)
    t = _run(_Writer(), head, base, corners, src)
    return out + t.bits.finish(), t.h
