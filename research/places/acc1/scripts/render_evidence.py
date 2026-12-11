import os
import json, numpy as np
from PIL import Image, ImageDraw
W = os.path.expanduser("~/open3dearth-data/build/tmp/acc1/"); O = os.path.expanduser("~/open3dearth-data/out/acc1/")
L = np.load(W + "tree_layers.npz"); x0, y0 = float(L["x0"]), float(L["y0"])
nx, ny = L["canopy"].shape; S = 2
def base():
    im = np.zeros((ny * S, nx * S, 3), np.uint8) + 30
    def paint(mask, col):
        m = np.kron(mask.T[::-1], np.ones((S, S), bool)); im[m] = col
    return im, paint
im, paint = base()
paint(L["bld"], (90, 90, 90)); paint(L["lid_can"] & ~L["canopy"], (120, 120, 40)); paint(L["canopy"], (40, 170, 60)); paint(L["priv"], (0, 0, 0))
img = Image.fromarray(im); dr = ImageDraw.Draw(img)
def xy(x, y): return ((x - x0) * S, (ny - (y - y0)) * S)
for t in json.load(open(W + "tree_rows.json")):
    cx, cy = xy(t["x"], t["y"]); r = max(t["r"], 0.5) * S
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 40, 40) if t["adm"] else (240, 220, 60), width=2 if t["adm"] else 1)
img.save(O + "trees_canopy_vs_generated.png")
d = json.load(open(W + "bld_rows.json"))["rows"]
im, paint = base(); paint(L["bld"], (80, 80, 80)); paint(L["priv"], (0, 0, 0))
img = Image.fromarray(im); dr = ImageDraw.Draw(img)
for r in d:
    cx, cy = xy(r["x"], r["y"]); rad = max(4, (r["area_m2"] ** .5) * S / 2)
    if r.get("hw"): dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(255, 0, 255), width=3)
    elif r.get("off"): dr.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=(255, 60, 60), width=3)
    elif r["shell"]: dr.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(60, 200, 90))
img.save(O + "buildings_off_and_headwing.png")
print("ok")
