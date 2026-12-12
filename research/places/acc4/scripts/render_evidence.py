"""ACC-4 evidence montages (public street crops only; tiles within 135 m of the private zone are never opened). python -I -B render_evidence.py <run dir> <out dir> <tag>"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
RUN, OUT, TAG = sys.argv[1], sys.argv[2], sys.argv[3]
D = os.path.expanduser("~/open3dearth-data"); X0 = 362310.0; YT = 4349680.0; PX = 0.08
res = json.load(open(f"{RUN}/result.json")); gen = json.load(open(f"{D}/build/tmp/acc4/gen_geom.json")); use = json.load(open(f"{D}/build/tmp/acc4/tiles_usable.json"))
M = np.load(f"{RUN}/masks.npz"); PW = np.unpackbits(M["w"])[:7500 * 7500].reshape(7500, 7500).astype(bool); PY = np.unpackbits(M["y"])[:7500 * 7500].reshape(7500, 7500).astype(bool)
cache = {}
def tile(r, c):
    if (r, c) not in cache:
        cache[(r, c)] = np.array(Image.open(f"{D}/raw/ortho_fellspoint_2026-12-08/r{r}_c{c}.jpg").convert("RGB"))
    return cache[(r, c)]
def crop(E, N, half, scale=2.0):
    h = int(half / PX); c = int((E - X0) / PX); r = int((YT - N) / PX)
    out = np.zeros((2 * h, 2 * h, 3), np.uint8)
    for i in range(2 * h):
        pass
    r0, c0 = r - h, c - h
    for tr in range(5):
        for tc in range(5):
            if not use[f"r{tr}_c{tc}"]["usable"]: continue
            a0, b0 = tr * 1500, tc * 1500
            ra, rb = max(r0, a0), min(r0 + 2 * h, a0 + 1500); ca, cb = max(c0, b0), min(c0 + 2 * h, b0 + 1500)
            if ra < rb and ca < cb:
                out[ra - r0:rb - r0, ca - c0:cb - c0] = tile(tr, tc)[ra - a0:rb - a0, ca - b0:cb - b0]
    ov = out.copy(); sl = (slice(max(r0, 0), min(r0 + 2 * h, 7500)), slice(max(c0, 0), min(c0 + 2 * h, 7500)))
    return out, (r0, c0, h)
def draw_strips(im, rec, r0, c0, shift, scale, colour):
    d = ImageDraw.Draw(im)
    for s in rec["strips"]:
        xy = np.array(s["xy"]); cc = ((xy[:, 0] - X0) / PX - c0 + shift[0]) * scale; rr = ((YT - xy[:, 1]) / PX - r0 + shift[1]) * scale
        d.line([(a, b) for a, b in zip(cc, rr)], fill=colour, width=1)
def tint(arr, r0, c0, h, scale):
    sub = np.zeros((2 * h, 2 * h), bool); ra, rb, ca, cb = max(r0, 0), min(r0 + 2 * h, 7500), max(c0, 0), min(c0 + 2 * h, 7500)
    sub[ra - r0:rb - r0, ca - c0:cb - c0] = (PW | PY)[ra:rb, ca:cb]
    return sub
def montage(items, name, cols=4, half=12, cell=360):
    if not items: return None
    rows = (len(items) + cols - 1) // cols; W = Image.new("RGB", (cols * cell, rows * cell), (20, 20, 20))
    for k, it in enumerate(items):
        im, (r0, c0, h) = crop(it["E"], it["N"], half); sc = cell / (2 * h)
        sub = tint(None, r0, c0, h, sc); a = im.copy(); a[sub] = (255, 60, 60)
        img = Image.fromarray(a).resize((cell, cell), Image.NEAREST)
        if it.get("rec") is not None:
            draw_strips(img, it["rec"], r0, c0, (0, 0), sc, (0, 255, 255))
            sh = it.get("shift", (0, 0))
            if sh != (0, 0): draw_strips(img, it["rec"], r0, c0, sh, sc, (255, 255, 0))
        d = ImageDraw.Draw(img); d.rectangle([0, 0, cell, 14], fill=(0, 0, 0)); d.text((2, 1), it["label"][:52], fill=(255, 255, 255))
        if it.get("cross"):
            d.ellipse([cell / 2 - 5, cell / 2 - 5, cell / 2 + 5, cell / 2 + 5], outline=(0, 255, 0))
        W.paste(img, ((k % cols) * cell, (k // cols) * cell))
    W.save(f"{OUT}/{name}", optimize=False)
    return name
recs = {r["id"]: r for r in gen["records"]}
made = []
for typ, nm in (("crosswalk", "crosswalks"), ("stop_line", "stoplines"), ("centreline", "centrelines")):
    items = []
    for r in res["records"]:
        if r["type"] != typ or r.get("status") not in ("supported", "unsupported"): continue
        items.append({"E": r["E"], "N": r["N"], "rec": recs[r["id"]], "shift": tuple(r["shift_px"]), "label": f'{r["id"].split(":")[1][:22]} {r["status"][:5]} c={r["cov"]}'})
    made.append(montage(items, f"{TAG}_{nm}.png", cols=5 if typ != "centreline" else 4, half=12 if typ != "centreline" else 18, cell=300 if typ != "centreline" else 360))
items = [{"E": x["E"], "N": x["N"], "cross": True, "label": f'unmarked n/{x["node"][-6:]} auto={x["auto_visible"]}'} for x in res["B5"]["rows"]]
made.append(montage(items, f"{TAG}_osm_unmarked_sample.png", cols=6, half=10, cell=280))
items = [{"E": x["E"], "N": x["N"], "cross": True, "label": f'marked n/{x["node"][-6:]} auto={x["auto_visible"]}'} for x in res["B5"]["positive_control"]["rows"]]
made.append(montage(items, f"{TAG}_osm_marked_control.png", cols=5, half=10, cell=280))
items = [{"E": c["E"], "N": c["N"], "cross": True, "label": f'aerial crosswalk {c["kind"]} gen={c["gen_within_6m"]}'} for c in res["aerial_clusters"] if not c["gen_within_6m"]]
made.append(montage(items, f"{TAG}_aerial_crosswalk_not_generated.png", cols=4, half=12, cell=320))
print([m for m in made if m])
