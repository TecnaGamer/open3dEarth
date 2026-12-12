"""ACC-4: which of the 25 tiles may be opened (rectangle distance to the private zone centre > 135 m). Prints only the counts."""
import os, sys, json
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
rv = load_release()
gx, gy = np.meshgrid(np.linspace(362200, 362900, 6), np.linspace(4349000, 4349900, 6))
R0 = np.column_stack([gx.ravel(), gy.ravel(), np.full(36, 5.0)]); Lv = rv.to_level(R0)
A = np.column_stack([Lv[:, :2], np.ones(36)]); Ml, *_ = np.linalg.lstsq(A, R0[:, :2], rcond=None)
A2 = np.column_stack([R0[:, :2], np.ones(36)]); Mr, *_ = np.linalg.lstsq(A2, Lv[:, :2], rcond=None)
c = np.column_stack([private_zone()[0], np.ones(len(private_zone()[0]))]) @ Ml     # private centres, region frame (never printed)
out = {}
for r in range(5):
    for k in range(5):
        x0, y0 = 362310 + 120 * k, 4349080 + 120 * (4 - r)
        d = min(float(np.hypot(max(x0 - p[0], 0, p[0] - (x0 + 120)), max(y0 - p[1], 0, p[1] - (y0 + 120)))) for p in c)
        dc = min(float(np.hypot(x0 + 60 - p[0], y0 + 60 - p[1])) for p in c)
        out[f"r{r}_c{k}"] = {"usable": bool(d > 135.0), "usable_centre_rule": bool(dc > 135.0)}
json.dump(out, open(DATA / "build/tmp/acc4/tiles_usable.json", "w"), indent=0, sort_keys=True)
print("usable (rectangle rule):", sum(v["usable"] for v in out.values()), "of 25; (ACC-1b centre rule):", sum(v["usable_centre_rule"] for v in out.values()))
print("usable:", sorted(k for k, v in out.items() if v["usable"]))
