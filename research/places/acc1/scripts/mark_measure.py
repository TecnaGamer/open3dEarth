"""ACC-1b part C: generated road paint vs the MD 3-inch aerial windows A, B, C (measurement only). PREREG.md C1-C4."""
import os
import json, sys
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
from beamng import dae as DA
from PIL import Image, ImageDraw, ImageFilter
from collections import deque

AER = DATA / "raw/ortho_fellspoint_2026-12-08"   # MD iMAP 3-inch mosaic, 25 tiles of 120 m, origin (362310, 4349560); r0 = south band
WIN = {f"r{r}_c{c}": (362310 + 120 * c + 60, 4349560 + 120 * r + 60) for r in range(5) for c in range(5)}
PX = 0.08  # m per pixel (120 m / 1500 px)


def paint_tris():
    lvl = next((BUILD / "package" / "levels").iterdir())
    items = [json.loads(s) for s in (lvl / "main/MissionGroup/O3E_Tiles/items.level.json").read_text().splitlines() if s.strip()]
    out = {"white": [], "yellow": []}
    for it in sorted(items, key=lambda d: d.get("name", "")):
        if "shapeName" not in it:
            continue
        o = np.array(it["position"], float)
        d = DA.read_dae(lvl.parent.parent / it["shapeName"].lstrip("/"))
        for nd in d["nodes"]:
            m = nd["material"] or ""
            if m.startswith("o3e_v_marking_") and len(nd["tris"]):
                out["yellow" if m.endswith("yellow") else "white"].append(nd["tris"] + o)
    return {k: (np.concatenate(v) if v else np.zeros((0, 3, 3))) for k, v in out.items()}


def label(mask):
    lab = np.zeros(mask.shape, np.int32); n = 0
    for i, j in zip(*np.nonzero(mask)):
        if lab[i, j]:
            continue
        n += 1; q = deque([(i, j)]); lab[i, j] = n
        while q:
            a, b = q.popleft()
            for c, d in ((a+1, b), (a-1, b), (a, b+1), (a, b-1), (a+1, b+1), (a-1, b-1), (a+1, b-1), (a-1, b+1)):
                if 0 <= c < mask.shape[0] and 0 <= d < mask.shape[1] and mask[c, d] and not lab[c, d]:
                    lab[c, d] = n; q.append((c, d))
    return lab, n


def mx(img, k):
    return np.array(Image.fromarray(img.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(k))) > 0


def main():
    rv = load_release()
    PT = paint_tris()
    etri, ecls, efid, corr = expected_tris(rv)
    road = etri[ecls == "road"]
    nz = np.cross(road[:, 1] - road[:, 0], road[:, 2] - road[:, 0])[:, 2]; road = road[nz > 0]
    gx, gy = np.meshgrid(np.linspace(362200, 362900, 6), np.linspace(4349000, 4349900, 6))
    R0 = np.column_stack([gx.ravel(), gy.ravel(), np.full(36, 5.0)]); Lv = rv.to_level(R0)
    A = np.column_stack([R0[:, :2], np.ones(36)]); Mr, *_ = np.linalg.lstsq(A, Lv[:, :2], rcond=None)   # region -> level
    A2 = np.column_stack([Lv[:, :2], np.ones(36)]); Ml, *_ = np.linalg.lstsq(A2, R0[:, :2], rcond=None)  # level -> region
    res = {"affine_resid_m": float(max(np.abs(A @ Mr - Lv[:, :2]).max(), np.abs(A2 @ Ml - R0[:, :2]).max())), "windows": {}}
    for name, (cx, cy) in WIN.items():
        Lc = rv.to_level(np.array([[cx, cy, 5.0]]))[0][:2]
        if np.hypot(*(Lc - private_zone()[0][0])) < 135:
            continue                                     # tile touches the private zone: never opened
        im = Image.open(AER / f"{name}.jpg").convert("RGB"); L = np.array(im.convert("L")).astype(float)
        def to_px(tris):
            P = tris.reshape(-1, 3)[:, :2]; Rg = np.column_stack([P, np.ones(len(P))]) @ Ml
            col = (Rg[:, 0] - (cx - 60)) / PX; row = (cy + 60 - Rg[:, 1]) / PX
            return np.stack([col, row], 1).reshape(-1, 3, 2)
        def raster(tris):
            t = to_px(tris); keep = (t[:, :, 0].max(1) > 0) & (t[:, :, 0].min(1) < 1500) & (t[:, :, 1].max(1) > 0) & (t[:, :, 1].min(1) < 1500)
            m = Image.new("L", (1500, 1500), 0); dr = ImageDraw.Draw(m)
            for tri in t[keep]:
                dr.polygon([tuple(p) for p in tri], fill=255)
            return np.array(m) > 0
        paint = raster(PT["white"]) | raster(PT["yellow"]); roadm = raster(road)
        if paint.sum() < 300:
            res["windows"][name] = {"skipped": "no paint in tile"}; continue
        res["windows"][name] = {"paint_px": int(paint.sum()), "road_px": int(roadm.sum())}
        # registration: shift of the paint mask that maximises contrast to its ring
        ring = mx(paint, 21) & ~mx(paint, 9) & roadm
        def contrast(dx, dy):
            p = np.roll(np.roll(paint, dy, 0), dx, 1); r = np.roll(np.roll(ring, dy, 0), dx, 1)
            return float(L[p].mean() - np.median(L[r])) if p.sum() and r.sum() else -999.0
        c0 = contrast(0, 0)
        best = max(((contrast(dx, dy), dx, dy) for dx in range(-25, 26, 5) for dy in range(-25, 26, 5)))
        res["windows"][name]["contrast_at_zero"] = c0; res["windows"][name]["best_shift_px"] = [best[1], best[2]]; res["windows"][name]["best_contrast"] = best[0]
        dx, dy = best[1], best[2]
        P = np.roll(np.roll(paint, dy, 0), dx, 1); RN = np.roll(np.roll(ring, dy, 0), dx, 1); RD = np.roll(np.roll(roadm, dy, 0), dx, 1)
        # components of the generated paint (crosswalk stripes merged by a 0.3 m bridge)
        lab, n = label(mx(P, 9) & mx(P, 9))
        comps = []
        for k in range(1, n + 1):
            ij = np.argwhere((lab == k) & P)
            if len(ij) < 30:
                continue
            r0, r1, c0_, c1 = ij[:, 0].min(), ij[:, 0].max(), ij[:, 1].min(), ij[:, 1].max()
            sl = (slice(max(r0 - 25, 0), r1 + 26), slice(max(c0_ - 25, 0), c1 + 26))
            pm = np.zeros_like(P); pm[tuple(ij.T)] = True
            rr = RN[sl] & ~mx(P, 9)[sl]
            if rr.sum() < 50:
                continue
            ring_med = float(np.median(L[sl][rr])); pl = L[sl][pm[sl]]
            con = float(pl.mean() - ring_med); frac = float((pl > ring_med + 20).mean())
            comps.append({"px": int(len(ij)), "m2": round(len(ij) * PX * PX, 2), "contrast": round(con, 1), "frac_bright": round(frac, 2), "present": bool(con >= 25 and frac >= 0.4)})
        res["windows"][name]["generated_components"] = len(comps)
        res["windows"][name]["present"] = sum(c["present"] for c in comps)
        res["windows"][name]["components"] = comps
        # C3: unlabelled bright thin paint on the carriageway (shifted frame)
        rm = np.array(Image.fromarray((RD).astype(np.uint8) * 255).filter(ImageFilter.MinFilter(9))) > 0   # 0.36 m inside the carriageway
        bg = np.array(im.convert("L").filter(ImageFilter.MedianFilter(1)))  # no-op, keeps type
        small = Image.fromarray(L.astype(np.uint8)).resize((375, 375), Image.BILINEAR).filter(ImageFilter.MedianFilter(9)).resize((1500, 1500), Image.BILINEAR)
        loc = np.array(small).astype(float)
        bright = (L > loc + 45) & rm & ~mx(P, 15)
        lab2, n2 = label(bright)
        cand = []
        for k in range(1, n2 + 1):
            ij = np.argwhere(lab2 == k)
            if len(ij) < 0.8 / (PX * PX):
                continue
            m = np.zeros((1500, 1500), bool); m[tuple(ij.T)] = True
            per = float((m & ~np.roll(m, 1, 0)).sum() + (m & ~np.roll(m, -1, 0)).sum() + (m & ~np.roll(m, 1, 1)).sum() + (m & ~np.roll(m, -1, 1)).sum())
            width = 2 * len(ij) / max(per, 1) * 2 * PX    # ~ mean width (m) of a thin shape
            cand.append({"m2": round(len(ij) * PX * PX, 2), "width_m": round(width, 2), "rc": [int(ij[:, 0].mean()), int(ij[:, 1].mean())]})
        thin = [c for c in cand if c["width_m"] <= 0.7]
        res["windows"][name]["unlabelled_bright_components"] = len(cand); res["windows"][name]["unlabelled_thin_paint_like"] = len(thin)
        res["windows"][name]["unlabelled"] = cand
        # overlay evidence
        ov = np.array(im).copy()
        edge = P & ~np.roll(P, 1, 0) | P & ~np.roll(P, 1, 1)
        ov[mx(edge, 3)] = (0, 255, 255)
        for c in thin:
            r, c_ = c["rc"]; r0, c0b = max(r - 14, 0), max(c_ - 14, 0)
            ov[r0:r + 14, c0b:c0b + 3] = (255, 0, 0); ov[r0:r + 14, c_ + 11:c_ + 14] = (255, 0, 0); ov[r0:r0 + 3, c0b:c_ + 14] = (255, 0, 0); ov[r + 11:r + 14, c0b:c_ + 14] = (255, 0, 0)
        Image.fromarray(ov.astype(np.uint8)).resize((1000, 1000), Image.LANCZOS).save(DATA / f"out/acc1/markings_{name}.png")
    json.dump(res, open(WORK / "mark_summary.json", "w"), indent=1)
    for n, w in res["windows"].items():
        print(n, {k: v for k, v in w.items() if k not in ("components", "unlabelled")})


main()
