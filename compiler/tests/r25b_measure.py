"""Compare Python BSHL against JS segment/soup arrays, in memory, in wire order."""
import json
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path.cwd()))
from compiler.instr import codec, records, shell


def field():
    n, = struct.unpack("<I", sys.stdin.buffer.read(4))
    b = sys.stdin.buffer.read(n)
    assert len(b) == n
    return b


layouts = records.decode_records(field())["layouts"]
b = field()
py = shell.decode(b, layouts)
js = np.frombuffer(field(), dtype="<f8").reshape(-1, 3)
st = codec.unpack_streams(b)
vals = lambda k: codec.uvarint_decode(st[k][2], st[k][1]).astype(np.int64)
assert vals(0)[1] == 1000
q = 0.001
segments = iter(vals(2).reshape(-1, 3))
codes = vals(3)
pos = 0
counts = dict(wall=0, corners=0, rest=0, restCorners=0, changedWall=0, changedCorners=0,
              affected=0, affectedSegments=0, segments=0, ties=0, same=0)
for l, item, (_, _, nw, tw, nr, tr) in zip(layouts, py, vals(1).reshape(-1, 6), strict=True):
    v = l["floors"]["z0"] / q
    half = v - np.floor(v) == 0.5
    shift = half and round(v) < v
    counts["ties"] += int(half)
    counts["same"] += int(half and not shift)
    active = False
    meshes = [(s, *next(segments)[:2], True) for s in item["segs"]]
    meshes += [(item["rest_wall"], nw, tw, False), (item["rest_roof"], nr, tr, False)]
    for src, nv, nt, wall in meshes:
        n = int(nt * 3)
        first = codes[pos:pos+n] == 0  # each high-water zero introduces one vertex
        assert first.sum() == nv
        a = src.reshape(-1, 3)
        j = js[pos:pos+n]
        pos += n
        delta = np.rint(j / q).astype(np.int64) - np.rint(a / q).astype(np.int64)
        expected = int(wall and shift)
        assert np.all(delta[:, :2] == 0) and np.all(delta[:, 2] == expected)
        assert np.allclose(j - a, [0, 0, expected * q], rtol=0, atol=1e-12)
        if wall:
            counts["segments"] += 1
            counts["wall"] += int(nv)
            counts["corners"] += n
            counts["changedWall"] += int(np.count_nonzero(delta[first, 2]))
            counts["changedCorners"] += int(np.count_nonzero(delta[:, 2]))
            if expected and n:
                counts["affectedSegments"] += 1
                active = True
        else:
            counts["rest"] += int(nv)
            counts["restCorners"] += n
    counts["affected"] += int(active)
assert pos == len(js) == len(codes)
print(json.dumps(counts))
