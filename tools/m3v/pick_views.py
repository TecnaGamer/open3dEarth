"""Pick render views (ENU m rel. frame origin) around the densest tree cluster and the densest streetlight/pole run.
Reproducible: deterministic from instances.arrow only. usage: pick_views.py <release dir> <out views json> <tag>"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa


def enu_rows(rel):
    tab = pa.ipc.open_file(pa.py_buffer((Path(rel) / "instances.arrow").read_bytes())).read_all()
    meta = {k.decode(): v.decode() for k, v in tab.schema.metadata.items()}
    fr = json.loads(meta["o3e.frame_record"])
    b = np.array([float.fromhex(x) for x in fr["basis_hex"]]).reshape(3, 3)
    rows = tab.to_pylist()
    d = np.array([r["anchor"] for r in rows], np.float64) * 2.0 ** fr["crs"]["quantum_exp"]
    return rows, d @ b.T


def densest(p, cell=60.0, lim=430.0):
    m = (np.abs(p[:, 0]) < lim) & (np.abs(p[:, 1]) < lim)
    p = p[m]
    k = np.floor(p[:, :2] / cell).astype(int)
    keys, cnt = np.unique(k, axis=0, return_counts=True)
    i = int(np.argmax(cnt))
    sel = p[(k == keys[i]).all(1)]
    return sel.mean(0), int(cnt[i])


def main(rel, out, tag):
    rows, enu = enu_rows(rel)
    cls = np.array([r["class"] for r in rows])
    tc, nt = densest(enu[cls == "tree"])
    fc, nf = densest(enu[cls != "tree"], cell=80.0)
    lights = [i for i in range(len(rows)) if rows[i]["class"] == "streetlight"]

    def street(c):
        """eye on the road beside the streetlight nearest c (4 m along its yaw = towards the road), looking 35 m along
        the road in the direction that faces c."""
        i = min(lights, key=lambda j: float(np.sum((enu[j, :2] - c[:2]) ** 2)))
        yaw = np.radians(rows[i]["yaw_mdeg"] / 1000.0)
        d = np.array([np.cos(yaw), np.sin(yaw)])
        e = enu[i, :2] + 4.0 * d
        t = np.array([-d[1], d[0]])
        if float(np.dot(c[:2] - e, t)) < 0:
            t = -t
        return {"en": [float(e[0]), float(e[1])], "h": 1.7}, [float(e[0] + 35 * t[0]), float(e[1] + 35 * t[1]),
                                                              float(enu[i, 2] + 3.0)]
    ts_eye, ts_look = street(tc)
    fs_eye, fs_look = street(fc)
    views = [
        {"name": f"{tag}_01_trees_aerial", "mode": "shaded", "fov": 50,
         "eye_abs": [float(tc[0] - 110), float(tc[1] - 120), float(tc[2] + 95)],
         "look_abs": [float(tc[0]), float(tc[1]), float(tc[2] + 4)]},
        {"name": f"{tag}_02_trees_street", "mode": "shaded", "fov": 70,
         "eye": ts_eye, "look_abs": ts_look},
        {"name": f"{tag}_03_furniture_aerial", "mode": "shaded", "fov": 50,
         "eye_abs": [float(fc[0] - 70), float(fc[1] - 80), float(fc[2] + 60)],
         "look_abs": [float(fc[0]), float(fc[1]), float(fc[2] + 3)]},
        {"name": f"{tag}_04_furniture_street", "mode": "shaded", "fov": 70,
         "eye": fs_eye, "look_abs": fs_look},
        {"name": f"{tag}_05_collision", "mode": "collision", "fov": 50,
         "eye_abs": [float(tc[0] - 60), float(tc[1] - 65), float(tc[2] + 45)],
         "look_abs": [float(tc[0]), float(tc[1]), float(tc[2] + 2)]},
    ]
    Path(out).write_text(json.dumps({"_note": f"M3-V views picked by tools/m3v/pick_views.py: densest 60 m tree cell "
                                              f"({nt} trees) and 80 m furniture cell ({nf})", "views": views}, indent=1))
    print(out, nt, nf)


if __name__ == "__main__":
    main(*sys.argv[1:4])
