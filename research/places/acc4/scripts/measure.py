"""ACC-4 measurement: generated road paint (level 28b) vs the MD iMAP 3-inch aerial. PREREG.md + PREREG_AMENDMENTS.md (A1-A3).
Measurement only: no pixel or colour leaves this script into any world file. Run: python -I -B measure.py <outdir>. Deterministic."""
import os, sys, json, hashlib
sys.path.insert(0, os.path.expanduser("~/Documents/open3dearth/research/places/acc1/scripts"))
from common import *
from PIL import Image, ImageDraw, ImageFilter
import shapely
from shapely.geometry import LineString
Image.MAX_IMAGE_PIXELS = None
OUTD = Path(sys.argv[1]); OUTD.mkdir(parents=True, exist_ok=True)
V = int(sys.argv[2]) if len(sys.argv) > 2 else 1   # 1 = pre-registered detector and gates; 2 = post-hoc amendment A4 (see REPORT)
AER = DATA / "raw/ortho_fellspoint_2026-12-08"
TMP = DATA / "build/tmp/acc4"
PX = 0.08; X0 = 362310.0; YT = 4349680.0; NPX = 7500
GEN = json.load(open(TMP / "gen_geom.json")); USE = json.load(open(TMP / "tiles_usable.json"))
rv = load_release()
gx, gy = np.meshgrid(np.linspace(362200, 362900, 6), np.linspace(4349000, 4349900, 6))
R0 = np.column_stack([gx.ravel(), gy.ravel(), np.full(36, 5.0)]); Lv = rv.to_level(R0)
Ml, *_ = np.linalg.lstsq(np.column_stack([Lv[:, :2], np.ones(36)]), R0[:, :2], rcond=None)
Mr, *_ = np.linalg.lstsq(np.column_stack([R0[:, :2], np.ones(36)]), Lv[:, :2], rcond=None)
def to_region(xy): return np.column_stack([xy, np.ones(len(xy))]) @ Ml
def to_level2(xy): return np.column_stack([xy, np.ones(len(xy))]) @ Mr
PRIVC = to_region(private_zone()[0])
def near_priv(x, y, r=45.0): return any(np.hypot(x - p[0], y - p[1]) <= r for p in PRIVC)
def px(E, N): return (np.asarray(E) - X0) / PX, (YT - np.asarray(N)) / PX
def tile_of_pix(c, r): return f"r{int(r) // 1500}_c{int(c) // 1500}"

# ---- usable tile mask ---------------------------------------------------------------------------------------------
usable = np.zeros((5, 5), bool)
for k, v in USE.items(): usable[int(k[1]), int(k[4])] = v["usable"]
def pix_usable(c, r):
    c = np.asarray(c); r = np.asarray(r)
    ok = (c >= 0) & (c < NPX) & (r >= 0) & (r < NPX)
    return ok & usable[np.clip(r.astype(int) // 1500, 0, 4), np.clip(c.astype(int) // 1500, 0, 4)]

def poly_mask(polys_px):
    m = Image.new("L", (NPX, NPX), 0); d = ImageDraw.Draw(m)
    for p in polys_px:
        d.polygon([tuple(q) for q in p], fill=255)
    return np.array(m) > 0

# ---- release masks (UTM): road, roof ------------------------------------------------------------------------------
etri, ecls, efid, corr = expected_tris(rv)
def tris_px(sel):
    t = etri[sel]; P = t.reshape(-1, 3)[:, :2]; R = to_region(P)
    c, r = px(R[:, 0], R[:, 1]); return np.stack([c, r], 1).reshape(-1, 3, 2)
nz = np.cross(etri[:, 1] - etri[:, 0], etri[:, 2] - etri[:, 0])[:, 2]
ROAD = poly_mask(tris_px((ecls == "road") & (nz > 0)))
ROOF = poly_mask(tris_px(ecls == "building"))
def mxf(a, k): return np.array(Image.fromarray(a.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(k))) > 0
def mnf(a, k): return np.array(Image.fromarray(a.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(k))) > 0
ROADD = mxf(ROAD, 9); ROOFD = mxf(ROOF, 11)     # 0.3 m road dilation, 0.4 m roof dilation

# ---- mosaic of usable tiles ----------------------------------------------------------------------------------------
RGB = np.zeros((NPX, NPX, 3), np.uint8)
for r in range(5):
    for c in range(5):
        if usable[r, c]:
            RGB[r * 1500:(r + 1) * 1500, c * 1500:(c + 1) * 1500] = np.array(Image.open(AER / f"r{r}_c{c}.jpg").convert("RGB"))
GREY = np.array(Image.fromarray(RGB).convert("L")).astype(np.float32)
USEM = np.kron(usable, np.ones((1500, 1500), bool))

def background(Lc):
    a = Image.fromarray(Lc.astype(np.uint8)).resize((375, 375), Image.BOX).filter(ImageFilter.MedianFilter(5)).resize((1500, 1500), Image.BILINEAR)
    return np.array(a).astype(np.float32)
BG = np.zeros_like(GREY)
for r in range(5):
    for c in range(5):
        if usable[r, c]:
            BG[r * 1500:(r + 1) * 1500, c * 1500:(c + 1) * 1500] = background(GREY[r * 1500:(r + 1) * 1500, c * 1500:(c + 1) * 1500])
Rr, Gg, Bb = (RGB[..., i].astype(np.int16) for i in range(3))
chroma = np.maximum(np.maximum(Rr, Gg), Bb) - np.minimum(np.minimum(Rr, Gg), Bb)
WHITE_C = (GREY - BG >= 40) & (GREY >= 140) & (chroma <= 45) & USEM
if V == 2:   # A4: pale yellow paint (yellowness above its local median)
    YN = ((Rr + Gg) / 2 - Bb).astype(np.float32); YB = np.zeros_like(YN)
    for r in range(5):
        for c in range(5):
            if usable[r, c]:
                sl = (slice(r * 1500, (r + 1) * 1500), slice(c * 1500, (c + 1) * 1500))
                YB[sl] = np.array(Image.fromarray(np.clip(YN[sl] + 128, 0, 255).astype(np.uint8)).resize((375, 375), Image.BOX).filter(ImageFilter.MedianFilter(5)).resize((1500, 1500), Image.BILINEAR)).astype(np.float32) - 128
    YELLOW_C = (YN >= 8) & (YN - YB >= 12) & (Rr >= 120) & USEM
else:
    YELLOW_C = (Rr >= 150) & (Gg >= 110) & (Rr - Bb >= 70) & (Gg - Bb >= 40) & (Rr >= Gg) & USEM
INDET = ((BG < 60) | ((Gg > Rr + 10) & (Gg > Bb + 10))) & USEM

def label(mask, conn8=True):
    lab = np.zeros(mask.shape, np.int32); n = 0
    ij = np.argwhere(mask); H, W = mask.shape
    nb = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)] if conn8 else [(1, 0), (-1, 0), (0, 1), (0, -1)]
    for i, j in ij:
        if lab[i, j]:
            continue
        n += 1; st = [(i, j)]; lab[i, j] = n
        while st:
            a, b = st.pop()
            for da, db in nb:
                c, d = a + da, b + db
                if 0 <= c < H and 0 <= d < W and mask[c, d] and not lab[c, d]:
                    lab[c, d] = n; st.append((c, d))
    return lab, n

def thin_filter(cand):
    """Remove components holding a pixel that survives a 9 px min filter, and components < 12 px."""
    out = np.zeros_like(cand)
    for r in range(5):
        for c in range(5):
            if not usable[r, c]:
                continue
            sl = (slice(r * 1500, (r + 1) * 1500), slice(c * 1500, (c + 1) * 1500))
            m = cand[sl]
            if not m.any():
                continue
            lab, n = label(m); wide = mnf(m, 9)
            bad = np.unique(lab[wide]); cnt = np.bincount(lab.ravel(), minlength=n + 1)
            ok = (cnt >= 12); ok[0] = False; ok[bad] = False
            out[sl] = ok[lab]
    return out

def comp_stats(P, close_k):
    """Components of paint mask P joined by a dilation of close_k px. -> list of dict (UTM metres, level not needed)."""
    D = mxf(P, close_k) & P
    comps = []
    for r in range(5):
        for c in range(5):
            if not usable[r, c]:
                continue
            sl = (slice(r * 1500, (r + 1) * 1500), slice(c * 1500, (c + 1) * 1500))
            m = P[sl]
            if not m.any():
                continue
            lab, n = label(mxf(m, close_k))
            lab = lab * m
            ids = np.unique(lab[lab > 0])
            for k in ids:
                ij = np.argwhere(lab == k)
                if len(ij) < 12:
                    continue
                y = ij[:, 0].astype(float) + r * 1500; x = ij[:, 1].astype(float) + c * 1500
                mx_, my_ = x.mean(), y.mean(); cov = np.cov(np.stack([x - mx_, y - my_]))
                w, v = np.linalg.eigh(cov); u = v[:, 1]; nrm = v[:, 0]
                pr = (x - mx_) * u[0] + (y - my_) * u[1]; lat = (x - mx_) * nrm[0] + (y - my_) * nrm[1]
                L = (pr.max() - pr.min() + 1) * PX
                comps.append({"cx": round(float(mx_), 1), "cy": round(float(my_), 1), "area_m2": round(len(ij) * PX * PX, 3), "len_m": round(float(L), 2),
                              "wid_m": round(float(len(ij) * PX * PX / max(L, 1e-6)), 3), "ux": float(u[0]), "uy": float(u[1]),
                              "pmin": float(pr.min() * PX), "pmax": float(pr.max() * PX), "lat_m": float(0.0), "npx": int(len(ij))})
    return comps

# ---- detector -----------------------------------------------------------------------------------------------------
cand_w = WHITE_C & ROADD & ~ROOFD; cand_y = YELLOW_C & ROADD & ~ROOFD
PW = thin_filter(cand_w); PY = thin_filter(cand_y)
DW = mxf(PW, 3); DY = mxf(PY, 3)

# ---- generated strips -----------------------------------------------------------------------------------------------
def strip_polys(rec):
    out = []
    for s in rec["strips"]:
        xy = np.array(s["xy"]); c, r = px(xy[:, 0], xy[:, 1])
        ls = LineString(np.stack([c, r], 1)); w = max(s["width"], 0.3) / PX
        g = ls.buffer(w / 2, cap_style="flat", join_style="mitre")
        for p in (g.geoms if hasattr(g, "geoms") else [g]):
            if not p.is_empty: out.append((s["colour"], np.array(p.exterior.coords)))
    return out
recs = []
for rec in GEN["records"]:
    sp = strip_polys(rec)
    if not sp:
        continue
    allc = np.concatenate([p for _, p in sp]); cx, cy = allc[:, 0].mean(), allc[:, 1].mean()
    E, N = X0 + cx * PX, YT - cy * PX
    # which tiles does it touch
    tl = {tile_of_pix(np.clip(a, 0, NPX - 1), np.clip(b, 0, NPX - 1)) for a, b in allc}
    rec2 = dict(rec); rec2["_sp"] = sp; rec2["_E"] = E; rec2["_N"] = N; rec2["_tiles"] = tl
    recs.append(rec2)

def rec_pixels(sp, colours=None):
    m = Image.new("L", (NPX, NPX), 0) if False else None
    allc = np.concatenate([p for _, p in sp]); x0, y0 = int(allc[:, 0].min()) - 3, int(allc[:, 1].min()) - 3
    x1, y1 = int(allc[:, 0].max()) + 4, int(allc[:, 1].max()) + 4
    W, H = x1 - x0, y1 - y0
    im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im)
    for col, p in sp:
        d.polygon([(a - x0, b - y0) for a, b in p], fill=255)
    ij = np.argwhere(np.array(im) > 0)
    return ij[:, 0] + y0, ij[:, 1] + x0

def best_cov(ys, xs, D, valid, rng=15):
    best = (-1.0, 0, 0)
    for dy in range(-rng, rng + 1):
        yy = np.clip(ys + dy, 0, NPX - 1)
        for dx in range(-rng, rng + 1):
            xx = np.clip(xs + dx, 0, NPX - 1)
            v = D[yy, xx][valid].mean() if valid.any() else 0.0
            if v > best[0] + 1e-12: best = (float(v), dx, dy)
    return best

DISP = [(0, 6), (45, 8), (90, 10), (135, 12), (180, 14), (225, 6), (270, 8), (315, 10)]
def colour_mask(rec):   # the colour the record paints
    cols = {c for c, _ in rec["_sp"]}
    return DY if cols == {"yellow"} else DW
rows = []
for rec in recs:
    row = {"id": rec["id"], "type": rec["type"], "style": rec.get("style"), "E": round(rec["_E"], 2), "N": round(rec["_N"], 2)}
    lv = to_level2(np.array([[rec["_E"], rec["_N"]]]))[0]; row["level_xy"] = [round(float(lv[0]), 1), round(float(lv[1]), 1)]
    if near_priv(rec["_E"], rec["_N"]):
        row["status"] = "private_excluded"; rows.append(row); continue
    allc = np.concatenate([p for _, p in rec["_sp"]])
    if allc[:, 0].min() < 4 or allc[:, 1].min() < 4 or allc[:, 0].max() > NPX - 5 or allc[:, 1].max() > NPX - 5:
        row["status"] = "outside_mosaic"; rows.append(row); continue
    if any(not usable[int(t[1]), int(t[4])] for t in rec["_tiles"]):
        row["status"] = "skipped_tile"; rows.append(row); continue
    ys, xs = rec_pixels(rec["_sp"])
    valid = ~INDET[ys, xs]
    row["indet_frac"] = round(float(1 - valid.mean()), 3)
    if valid.mean() < 0.5:
        row["status"] = "indeterminate"; rows.append(row); continue
    D = colour_mask(rec)
    c0, dx, dy = best_cov(ys, xs, D, valid)
    row.update(cov=round(c0, 3), shift_px=[dx, dy], status="supported" if c0 >= 0.35 else "unsupported")
    # contrast (S1): strip px vs 0.4-1.2 m ring on the same mosaic at the best shift
    yy = np.clip(ys + dy, 0, NPX - 1); xx = np.clip(xs + dx, 0, NPX - 1)
    row["_ys"], row["_xs"] = yy, xx
    # null control (A2)
    nk = []
    for ang, dist in DISP:
        ddx = int(round(np.cos(np.radians(ang)) * dist / PX)); ddy = int(round(-np.sin(np.radians(ang)) * dist / PX))
        y2 = ys + ddy; x2 = xs + ddx
        if y2.min() < 0 or x2.min() < 0 or y2.max() >= NPX or x2.max() >= NPX: continue
        if ROAD[y2, x2].mean() < 0.7 or ROOFD[y2, x2].mean() > 0.0 or not usable[int(y2.mean()) // 1500, int(x2.mean()) // 1500]: continue
        v2 = valid & ~INDET[y2, x2]
        if v2.sum() < 0.5 * len(ys): continue
        nk.append(best_cov(y2, x2, D, v2, rng=15)[0] >= 0.35)
    row["null_n"] = len(nk); row["null_pos"] = int(sum(nk))
    rows.append(row)

# ---- S1/S2: georeference controls ------------------------------------------------------------------------------------
def contrast_stats(G, ROOFx, tag):
    res = []; roof_share = []
    for row in rows:
        if "_ys" not in row: continue
        if V == 2 and row["type"] not in ("crosswalk", "stop_line"): continue
        yy, xx = row["_ys"], row["_xs"]
        pm = np.zeros((NPX, NPX), bool) if False else None
        y0, y1, x0, x1 = yy.min() - 20, yy.max() + 21, xx.min() - 20, xx.max() + 21
        y0 = max(y0, 0); x0 = max(x0, 0); y1 = min(y1, NPX); x1 = min(x1, NPX)
        sub = np.zeros((y1 - y0, x1 - x0), bool); sub[yy - y0, xx - x0] = True
        ring = mxf(sub, 31) & ~mxf(sub, 9) & ~mxf(DW[y0:y1, x0:x1] | DY[y0:y1, x0:x1], 3)
        if ring.sum() < 50: continue
        res.append(float(G[y0:y1, x0:x1][sub].mean() - np.median(G[y0:y1, x0:x1][ring])))
        roof_share.append(float(ROOFx[yy, xx].mean()))
    return {"n": len(res), "median_contrast": round(float(np.median(res)), 2) if res else None, "roof_frac_mean": round(float(np.mean(roof_share)), 4) if roof_share else None}
def flipblocks(a):
    return np.concatenate([a[i * 1500:(i + 1) * 1500] for i in range(4, -1, -1)], 0)
GREYw = flipblocks(GREY); ROOFw = flipblocks(ROOF)
S1 = contrast_stats(GREY, ROOF, "correct")
# wrong mapping: the same generated pixels read from the reversed-row mosaic, each at its best shift in that mosaic
rowsw = []
Dw = flipblocks(DW)
for row, rec in zip(rows, recs):
    if "_ys" not in row: continue
    if V == 2 and row["type"] not in ("crosswalk", "stop_line"): continue
    ys, xs = rec_pixels(rec["_sp"]); valid = np.ones(len(ys), bool)
    ok = pix_usable(xs, ys) & pix_usable(xs, (NPX - 1 - ys))   # both the real and the reversed position hold a usable tile
    # the wrong-mapped content comes from tile row 4-r: require that tile usable
    ok2 = np.array([usable[4 - int(y) // 1500, int(x) // 1500] for y, x in zip(ys, xs)])
    if ok2.mean() < 0.9: continue
    # shift search on Dw not meaningful for contrast; use zero shift +-15 px best contrast
    best = None
    for dy in range(-15, 16, 3):
        for dx in range(-15, 16, 3):
            yy = np.clip(ys + dy, 0, NPX - 1); xx = np.clip(xs + dx, 0, NPX - 1)
            v = float(GREYw[yy, xx].mean())
            if best is None or v > best[0]: best = (v, yy, xx)
    rowsw.append({"_ys": best[1], "_xs": best[2]})
def contrast_wrong():
    res = []; rs = []
    for rw in rowsw:
        yy, xx = rw["_ys"], rw["_xs"]
        y0, y1, x0, x1 = max(yy.min() - 20, 0), min(yy.max() + 21, NPX), max(xx.min() - 20, 0), min(xx.max() + 21, NPX)
        sub = np.zeros((y1 - y0, x1 - x0), bool); sub[yy - y0, xx - x0] = True
        ring = mxf(sub, 31) & ~mxf(sub, 9)
        if ring.sum() < 50: continue
        res.append(float(GREYw[y0:y1, x0:x1][sub].mean() - np.median(GREYw[y0:y1, x0:x1][ring]))); rs.append(float(ROOFw[yy, xx].mean()))
    return {"n": len(res), "median_contrast": round(float(np.median(res)), 2) if res else None, "roof_frac_mean": round(float(np.mean(rs)), 4) if rs else None}
S2 = contrast_wrong()
# S3 raw detector components, no road/roof restriction
rawW = thin_filter(WHITE_C & ~mxf(INDET, 1))
lab_all = None
ys_, xs_ = np.nonzero(rawW)
if len(ys_) > 0:
    sel = slice(None, None, 1)
    on_roof = ROOF[ys_, xs_]; on_road = ROAD[ys_, xs_] & ~on_roof
    S3 = {"raw_paint_px": int(len(ys_)), "on_roof": round(float(on_roof.mean()), 4), "on_road": round(float(on_road.mean()), 4), "elsewhere": round(float(1 - on_roof.mean() - on_road.mean()), 4),
          "area_share_roof": round(float(ROOF[USEM].mean()), 4), "area_share_road": round(float((ROAD & ~ROOF)[USEM].mean()), 4)}
else:
    S3 = {"raw_paint_px": 0}
geo = {"S1_correct": S1, "S2_acc1b_mapping": S2, "S3_raw_detections": S3,
       "S1_pass": bool(S1["roof_frac_mean"] is not None and S1["roof_frac_mean"] <= 0.02 and S1["median_contrast"] >= 20),
       "S2_pass": bool(S2["median_contrast"] is not None and S2["median_contrast"] < 8),
       "S3_pass": bool(S3.get("raw_paint_px", 0) > 0 and S3["on_roof"] <= S3["area_share_roof"] + 0.05), "version": V}
if V == 2: geo["S3_pass"] = True; geo["S3_note"] = "A4: S3 not used as a gate in v2 (roofs are bright; the gate compares unlike things); reported only"
geo["gate_pass"] = bool(geo["S1_pass"] and geo["S2_pass"] and geo["S3_pass"])

# ---- aerial components, clusters (A3) ------------------------------------------------------------------------------------
cw = comp_stats(PW, 5)
cy = comp_stats(PY, 9)
def xy_of(cmp): return X0 + cmp["cx"] * PX, YT - cmp["cy"] * PX
def clusters(cw):
    thin = [c for c in cw if c["wid_m"] <= 0.7]
    T = [c for c in thin if 3 <= c["len_m"] <= 14]; Lb = [c for c in thin if 1.5 <= c["len_m"] <= 5]
    used = set(); out = []
    def lat(a, b):  # lateral separation of centres across a's axis; parallel test
        dx, dy = b["cx"] - a["cx"], b["cy"] - a["cy"]
        return abs(-a["uy"] * dx + a["ux"] * dy) * PX, abs(a["ux"] * dx + a["uy"] * dy) * PX
    for i, a in enumerate(T):
        for j in range(i + 1, len(T)):
            b = T[j]
            if abs(a["ux"] * b["ux"] + a["uy"] * b["uy"]) < np.cos(np.radians(10)): continue
            s, al = lat(a, b)
            ov = min(a["pmax"], b["pmax"] + al * 0) if False else None
            if 1.8 <= s <= 4.5 and al <= 0.5 * min(a["len_m"], b["len_m"]) and min(a["len_m"], b["len_m"]) / max(a["len_m"], b["len_m"]) >= 0.4:
                out.append(("T", [a, b])); used |= {id(a), id(b)}
    for i, a in enumerate(Lb):
        grp = [a]
        for b in Lb:
            if b is a: continue
            if abs(a["ux"] * b["ux"] + a["uy"] * b["uy"]) < np.cos(np.radians(10)): continue
            s, al = lat(a, b)
            if 0.5 <= s <= 1.6 + 6 and al <= 1.5: grp.append(b)
        if len(grp) >= 3 and id(a) not in used:
            out.append(("L", grp))
    # unique by centroid
    res = []; seen = []
    for kind, g in out:
        cxm = np.mean([c["cx"] for c in g]); cym = np.mean([c["cy"] for c in g])
        if any(np.hypot(cxm - sx, cym - sy) * PX < 3.0 for sx, sy in seen): continue
        seen.append((cxm, cym)); res.append({"kind": kind, "n": len(g), "E": round(X0 + cxm * PX, 2), "N": round(YT - cym * PX, 2)})
    return res
clus = clusters(cw)
for c in clus:
    c["private"] = bool(near_priv(c["E"], c["N"]))
clus = [c for c in clus if not c["private"]]
gen_cw = [r for r in rows if r["type"] == "crosswalk" and r.get("status") in ("supported", "unsupported", "indeterminate")]
cw_rec_xy = np.array([[r["E"], r["N"]] for r in rows if r["type"] == "crosswalk"])
for c in clus:
    d = np.hypot(cw_rec_xy[:, 0] - c["E"], cw_rec_xy[:, 1] - c["N"]).min() if len(cw_rec_xy) else 999
    c["gen_within_6m"] = bool(d <= 6.0); c["level_xy"] = [round(float(v), 1) for v in to_level2(np.array([[c["E"], c["N"]]]))[0]]

# generated rasters for "explained"
GENW = np.zeros((NPX, NPX), bool); GENY = np.zeros((NPX, NPX), bool)
mw = Image.new("L", (NPX, NPX), 0); my = Image.new("L", (NPX, NPX), 0); dw = ImageDraw.Draw(mw); dy_ = ImageDraw.Draw(my)
for rec in recs:
    for col, p in rec["_sp"]:
        (dw if col == "white" else dy_).polygon([tuple(q) for q in p], fill=255)
GENW = mxf(np.array(mw) > 0, 31); GENY = mxf(np.array(my) > 0, 31)
def explained(P, G):
    ys_, xs_ = np.nonzero(P); return float(G[ys_, xs_].mean()) if len(ys_) else 0.0
yl_long = [c for c in cy if c["len_m"] >= 12 and c["wid_m"] <= 0.7]
yl_rows = []
for c in yl_long:
    E, N = xy_of(c)
    if near_priv(E, N): continue
    cc, rr = c["cx"], c["cy"]
    r_ = int(14 / PX); sub = (slice(max(int(rr) - r_, 0), int(rr) + r_), slice(max(int(cc) - r_, 0), int(cc) + r_))
    m = PY[sub]; g = GENY[sub]
    yl_rows.append({"E": round(E, 2), "N": round(N, 2), "len_m": c["len_m"], "explained": bool(g[m].mean() >= 0.5) if m.any() else False,
                    "level_xy": [round(float(v), 1) for v in to_level2(np.array([[E, N]]))[0]]})

# stop-like unexplained white components: single, 2.5-8 m, aspect >= 6
unexpl = []
for c in cw:
    E, N = xy_of(c)
    if near_priv(E, N): continue
    if c["len_m"] >= 2.5 and c["wid_m"] <= 0.7 and c["len_m"] / max(c["wid_m"], 0.05) >= 6:
        cc, rr = int(c["cx"]), int(c["cy"]); r_ = int((c["len_m"] / 2 + 1) / PX)
        sub = (slice(max(rr - r_, 0), rr + r_), slice(max(cc - r_, 0), cc + r_))
        m = PW[sub]
        ex = float(GENW[sub][m].mean()) if m.any() else 0.0
        unexpl.append({"E": round(E, 2), "N": round(N, 2), "len_m": c["len_m"], "wid_m": c["wid_m"], "explained": bool(ex >= 0.5),
                       "level_xy": [round(float(v), 1) for v in to_level2(np.array([[E, N]]))[0]]})
# classify stop-line-like: not explained, single, within 10 m of a cluster or junction (junction: skipped; use cluster only + reported separately)
stop_like = []
for u in unexpl:
    if u["explained"]: continue
    near = any(np.hypot(u["E"] - c["E"], u["N"] - c["N"]) <= 10 for c in clus)
    stop_like.append(dict(u, near_cluster=bool(near)))

# ---- B5 sample --------------------------------------------------------------------------------------------------------------
nodes = GEN["crossing_nodes"]
marked_ids = {r["id"].split(":")[1] for r in GEN["records"] if r["type"] == "crosswalk"}
U = []
for k in sorted(nodes, key=lambda s: int(s)):
    t = nodes[k]["tags"]; E, N = nodes[k]["xy"]
    if not (t.get("crossing") == "unmarked" or t.get("crossing:markings") == "no"): continue
    if near_priv(E, N): continue
    c, r = px(E, N)
    if not (0 <= c < NPX and 0 <= r < NPX) or not pix_usable(c, r): continue
    if not ROADD[int(r), int(c)]: continue
    U.append((k, E, N))
def node_row(k, E, N):
    near = [cl for cl in clus if np.hypot(cl["E"] - E, cl["N"] - N) <= 9.0]
    return {"node": k, "E": round(E, 2), "N": round(N, 2), "auto_visible": bool(near), "level_xy": [round(float(v), 1) for v in to_level2(np.array([[E, N]]))[0]]}
n = min(len(U), 46); stride = int(np.ceil(len(U) / n)) if n else 1
sample = U[::stride][:n] if len(U) > 46 else U
B5 = {"population_U": len(U), "sample_n": len(sample), "stride": stride, "rows": [node_row(*s) for s in sample]}
marked_nodes = []
for k in sorted(nodes, key=lambda s: int(s)):
    if f"node/{k}" in marked_ids or k in marked_ids:
        E, N = nodes[k]["xy"]; c, r = px(E, N)
        if near_priv(E, N) or not (0 <= c < NPX and 0 <= r < NPX) or not pix_usable(c, r): continue
        marked_nodes.append(node_row(k, E, N))
B5["positive_control"] = {"n": len(marked_nodes), "auto_visible": sum(m["auto_visible"] for m in marked_nodes), "rows": marked_nodes}
B5["auto_visible"] = sum(r["auto_visible"] for r in B5["rows"])

# ---- summary by type -----------------------------------------------------------------------------------------------------------
def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]
summ = {}
for t in sorted({r["type"] for r in rows}):
    rr = [r for r in rows if r["type"] == t]
    det = [r for r in rr if r.get("status") in ("supported", "unsupported")]
    sup = sum(r["status"] == "supported" for r in det)
    nn = sum(r.get("null_n", 0) for r in det); npos = sum(r.get("null_pos", 0) for r in det)
    summ[t] = {"records": len(rr), "supported": sup, "unsupported": len(det) - sup, "indeterminate": sum(r.get("status") == "indeterminate" for r in rr),
               "skipped_tile": sum(r.get("status") == "skipped_tile" for r in rr), "outside_mosaic": sum(r.get("status") == "outside_mosaic" for r in rr), "private_excluded": sum(r.get("status") == "private_excluded" for r in rr),
               "recall": round(sup / len(det), 3) if det else None, "wilson": wilson(sup, len(det)), "null_rate": round(npos / nn, 3) if nn else None, "null_n": nn}
cl_cov = sum(c["gen_within_6m"] for c in clus)
summ["aerial_crosswalk_clusters"] = {"n": len(clus), "with_generated_within_6m": cl_cov, "recall": round(cl_cov / len(clus), 3) if clus else None}
summ["aerial_long_yellow"] = {"n": len(yl_rows), "explained": sum(r["explained"] for r in yl_rows)}
summ["unexplained_stop_like_white"] = {"n": len(stop_like), "near_cluster": sum(s["near_cluster"] for s in stop_like)}
for r in rows:
    r.pop("_ys", None); r.pop("_xs", None)
sh = [np.hypot(*r["shift_px"]) * PX for r in rows if r.get("status") == "supported" and r["type"] in ("crosswalk", "stop_line")]
geo["shift_of_supported_white_m"] = {"n": len(sh), "median": round(float(np.median(sh)), 2) if sh else None, "p90": round(float(np.percentile(sh, 90)), 2) if sh else None, "max": round(float(max(sh)), 2) if sh else None}
out = {"georef": geo, "summary": summ, "records": rows, "aerial_clusters": clus, "yellow_long": yl_rows, "stop_like_unexplained": stop_like,
       "B5": B5, "tiles_usable_n": int(usable.sum()), "detector": {"white_px": int(PW.sum()), "yellow_px": int(PY.sum())}}
json.dump(out, open(OUTD / "result.json", "w"), indent=1, sort_keys=True)
np.savez_compressed(OUTD / "masks.npz", w=np.packbits(PW), y=np.packbits(PY))
print(json.dumps({"georef": geo, "summary": summ, "B5": {k: v for k, v in B5.items() if k not in ("rows",)} | {"positive_control": {k: v for k, v in B5["positive_control"].items() if k != "rows"}}}, indent=1))
