"""M3-V2 render views: the M3-V views (same region frame, so before/after are comparable) plus one aerial and one
street view at the densest 60 m cell of registry furniture (benches, signs, observed streetlights). Deterministic from
instances.arrow. Independent of compiler/. usage: views.py <release dir> <m3v views json> <out json> <tag>"""
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa


def main(rel, m3v_views, out, tag):
    tab = pa.ipc.open_file(pa.py_buffer((Path(rel) / "instances.arrow").read_bytes())).read_all()
    meta = {k.decode(): v.decode() for k, v in tab.schema.metadata.items()}
    fr = json.loads(meta["o3e.frame_record"])
    b = np.array([float.fromhex(x) for x in fr["basis_hex"]]).reshape(3, 3)
    rows = tab.to_pylist()
    enu = np.array([r["anchor"] for r in rows], np.float64) * 2.0 ** fr["crs"]["quantum_exp"] @ b.T
    sel = np.array([r["class"] in ("bench", "sign") or (r["class"] == "streetlight" and r["kind"] != "PROCEDURAL")
                    for r in rows])
    p = enu[sel]
    k = np.floor(p[:, :2] / 60.0).astype(int)
    keys, cnt = np.unique(k, axis=0, return_counts=True)
    i = int(np.argmax(cnt))
    c = p[(k == keys[i]).all(1)].mean(0)
    u = -c[:2] / max(float(np.hypot(*c[:2])), 1e-9)      # street eye on the region-centre side (inside the bbox)
    v = json.loads(Path(m3v_views).read_bytes())["views"]
    v += [{"name": f"{tag}_06_registry_furniture_aerial", "mode": "shaded", "fov": 45,
           "eye_abs": [float(c[0] - 45), float(c[1] - 55), float(c[2] + 35)],
           "look_abs": [float(c[0]), float(c[1]), float(c[2] + 1)]},
          {"name": f"{tag}_07_registry_furniture_street", "mode": "shaded", "fov": 70,
           "eye": {"en": [float(c[0] + 18 * u[0]), float(c[1] + 18 * u[1])], "h": 1.7},
           "look_abs": [float(c[0]), float(c[1]), float(c[2] + 1.5)]}]
    Path(out).write_text(json.dumps({"_note": f"M3-V views + densest 60 m registry-furniture cell ({int(cnt[i])} objects)",
                                     "views": v}, indent=1))
    print(out, int(cnt[i]))


if __name__ == "__main__":
    main(*sys.argv[1:5])
