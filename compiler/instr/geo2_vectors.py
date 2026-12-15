"""INSTR-5: writes the GEO2 reference test vectors (research/places/instr5/test_vectors.json; FORMAT_V2.md).

  python -I -B -c 'import sys; sys.path.insert(0, "."); from compiler.instr.geo2_vectors import main; main()'

Each vector: a tiny mesh in the writer's input form (integer positions in quanta, int8 normals, integer uvs, triangles),
the GEO2 chunk payload as hex, and the decoded arrays (output vertices in first-use order). The cases cover: a welded quad
(parallelogram), a flat-shaded cube corner with per-corner normals (position references + face-normal rule), a uv seam on
a smooth strip (same-position normal rule), positions only (the L1 class), a degenerate and a duplicate triangle.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import geom2 as G2

OUT = Path(__file__).resolve().parents[2] / "research" / "places" / "instr5" / "test_vectors.json"


def cases():
    quad = ([[0, 0, 0], [1000, 0, 0], [1000, 1000, 0], [0, 1000, 0]], [[0, 0, 127]] * 4,
            [[0, 0], [10000, 0], [10000, 10000], [0, 10000]], [[0, 1, 2], [0, 2, 3]])
    # cube corner: three faces, per-corner normals (unwelded tuples)
    Pc, Nc, Uc, Tc = [], [], [], []
    for n, quadp in (([0, 0, 127], [[0, 0, 2000], [2000, 0, 2000], [2000, 2000, 2000], [0, 2000, 2000]]),
                     ([0, -127, 0], [[0, 0, 0], [2000, 0, 0], [2000, 0, 2000], [0, 0, 2000]]),
                     ([127, 0, 0], [[2000, 0, 0], [2000, 2000, 0], [2000, 2000, 2000], [2000, 0, 2000]])):
        k = len(Pc)
        Pc += quadp
        Nc += [n] * 4
        Uc += [[0, 0], [5000, 0], [5000, 5000], [0, 5000]]
        Tc += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    # smooth strip with a uv seam at x = 1000 (same position, same normal, different uv)
    Ps = [[0, 0, 0], [1000, 0, 100], [1000, 1000, 100], [0, 1000, 0], [1000, 0, 100], [2000, 0, 0], [2000, 1000, 0],
          [1000, 1000, 100]]
    Ns = [[-12, 0, 126], [0, 0, 127], [0, 0, 127], [-12, 0, 126], [0, 0, 127], [12, 0, 126], [12, 0, 126], [0, 0, 127]]
    Us = [[0, 0], [10000, 0], [10000, 10000], [0, 10000], [0, 0], [10000, 0], [10000, 10000], [0, 10000]]
    Ts = [[0, 1, 2], [0, 2, 3], [4, 5, 6], [4, 6, 7]]
    # positions only (L1 class): a box with a degenerate and a duplicate triangle
    Pb = [[0, 0, 0], [3000, 0, 0], [3000, 2000, 0], [0, 2000, 0], [0, 0, 4000], [3000, 0, 4000], [3000, 2000, 4000],
          [0, 2000, 4000]]
    Tb = [[4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [4, 5, 6], [2, 2, 3]]
    return [("welded_quad", *quad), ("cube_corner_flat", Pc, Nc, Uc, Tc), ("uv_seam_smooth", Ps, Ns, Us, Ts),
            ("positions_only_box", Pb, None, None, Tb)]


def main():
    vec = []
    for name, P, N, UV, T in cases():
        a = (np.asarray(P, np.int64), None if N is None else np.asarray(N, np.int64),
             None if UV is None else np.asarray(UV, np.int64), np.asarray(T, np.int64))
        b = G2.encode_tile([a])
        _, _, [(P2, N2, UV2, T2)] = G2.decode_tile(b)
        vec.append({"name": name, "mesh": {"P": a[0].ravel().tolist(), "N": None if N is None else a[1].ravel().tolist(),
                                           "UV": None if UV is None else a[2].ravel().tolist(), "T": a[3].ravel().tolist()},
                    "geo2_hex": b.hex(),
                    "decoded": {"P": P2.ravel().tolist(), "N": None if N2 is None else N2.ravel().tolist(),
                                "UV": None if UV2 is None else UV2.ravel().tolist(), "T": T2.ravel().tolist()}})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"format": "GEO2 test vectors (research/places/instr5/FORMAT_V2.md)", "q_um": 1000,
                               "uv_units": 10000, "vectors": vec}, indent=1) + "\n")
    print(OUT, len(vec))


if __name__ == "__main__":
    main()
