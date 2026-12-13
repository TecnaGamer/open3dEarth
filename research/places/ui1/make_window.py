"""Write a public-window copy of a region JSON: the largest axis-aligned strip of the region bbox that stays more than the 135 m
buffer (plus 5 m) away from every private zone of the owner's denylist (zones are taken as their bounding boxes: a superset).
Prints ONLY the window size in metres and the output path, never a coordinate.
Usage: <venv python> -B research/places/ui1/make_window.py REGION.json DENYLIST.json OUT_REGION.json NEW_NAME
The result is an ordinary region JSON; compile it with `compile-region`, then serve it with `ops serve`."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.ops.ui import privacy     # noqa: E402


def main(region_p, deny_p, out_p, name):
    region = json.loads(Path(region_p).read_bytes())
    dl = privacy.Denylist.load(deny_p, int(region["crs_epsg"]))
    buf = privacy.BUF_TILE_MM + 5000
    x0, y0, x1, y1 = region["bbox_mm"]
    boxes = [((e - 0) * 1000 - r * 1000 - buf, n * 1000 - r * 1000 - buf, e * 1000 + r * 1000 + buf, n * 1000 + r * 1000 + buf) for e, n, r in dl.discs]
    boxes += [tuple(int(v * 1000) + d for v, d in zip(z.bounds, (-buf, -buf, buf, buf))) for z in dl.polys]
    cands = []
    for bx0, by0, bx1, by1 in boxes:
        pass
    # the free strips left of / right of / below / above the union of the zone boxes
    if boxes:
        ux0, uy0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        ux1, uy1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        cands = [(x0, y0, min(x1, ux0), y1), (max(x0, ux1), y0, x1, y1), (x0, y0, x1, min(y1, uy0)), (x0, max(y0, uy1), x1, y1)]
    else:
        cands = [(x0, y0, x1, y1)]
    cands = [(round(a, -3), round(b, -3), round(c, -3), round(d, -3)) for a, b, c, d in cands if c - a > 0 and d - b > 0]
    if not cands:
        print("no clear strip")
        return 2
    # the DEM adapter requires the raster origin (top-left) to equal the bbox top-left: keep that corner of the region
    cands = [c for c in cands if c[0] == x0 and c[3] == y1]
    if not cands:
        print("no clear strip keeps the region's top-left corner")
        return 2
    best = max(cands, key=lambda c: (c[2] - c[0]) * (c[3] - c[1]))
    assert dl.window_clear(list(best)), "internal: window not clear"
    new = json.loads(json.dumps(region))
    new["bbox_mm"] = list(best)
    new["name"] = name
    # the shore/pier document was measured for the whole region and is rejected as stale when a pier falls outside the window
    new["inputs"].pop("shore_obs", None)
    new["params"]["shore_surface"] = False
    Path(out_p).write_text(json.dumps(new, sort_keys=True, indent=1) + "\n")
    print(f"window {(best[2] - best[0]) / 1000:.0f} m x {(best[3] - best[1]) / 1000:.0f} m, clear of every private zone by more than 135 m; wrote {out_p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
