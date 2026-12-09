"""AUTO-1 measurement harness: score automatically extracted building facts against hand-read facts.

Ground truth is an `o3e-facade-observations@1` file (compiler/adapters/beamng/DESIGN.md 15.1); only facts whose
`ids` name a street photo (prefix `mapillary:`) count as photo ground truth. Each is reduced to canonical facts that
an extractor can predict:

  floors (int), shop (bool), wall_rgb ([r, g, b]), material ('brick' | 'painted'),
  bay_spacing_m (float, from `houses` width / bays), bays (int, from `wall_layout` with one entry),
  frame_light (bool: white or cream frames), cornice (bool), cornice_bracketed (bool), shutters (bool),
  awning (bool), arches (bool, positives only in the facts file)

Predictions: `{"kind": "o3e-auto1-predictions@1", "method": str, "buildings": {feature_id: {fact: {"value": v,
"confidence": 0..1}}}}`. A missing fact, or value None, is an abstention. Scoring (per fact, over buildings that have
that ground-truth fact):
  - binary facts: coverage, accuracy on covered, precision / recall / F1 of the positive class (an abstention is a
    miss for recall), and the majority-class baseline accuracy;
  - floors: coverage, exact and within-1 accuracy, mean absolute error;
  - wall_rgb: CIEDE2000 and CIE76 colour difference (sRGB D65 -> CIELAB), median and p90;
  - material: accuracy; bay_spacing_m: median absolute error in metres; bays: exact accuracy.

Pure Python + the standard library, so it runs in any venv. Usage:
  python -I tools/eval/auto1_facts.py GT.json PRED.json [--split dev|test|all] [--out score.json]
"""
import argparse
import hashlib
import json
import math
import statistics
import sys

PRED_KIND = "o3e-auto1-predictions@1"
GT_KIND = "o3e-facade-observations@1"
BINARY = ("shop", "frame_light", "cornice", "cornice_bracketed", "shutters", "awning", "arches")
LIGHT_FRAMES = {"white", "cream"}


# ---------------------------------------------------------------- colour
def _srgb_to_linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb_to_lab(rgb):
    """sRGB 0-255 -> CIELAB (D65)."""
    if len(rgb) != 3 or any((not isinstance(v, (int, float))) or v < 0 or v > 255 for v in rgb):
        raise ValueError(f"bad rgb {rgb!r}")
    r, g, b = (_srgb_to_linear(float(v)) for v in rgb)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.0
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e76(a, b):
    return math.dist(rgb_to_lab(a), rgb_to_lab(b))


def delta_e2000(a, b):
    """CIEDE2000 between two sRGB colours."""
    return delta_e2000_lab(rgb_to_lab(a), rgb_to_lab(b))


def delta_e2000_lab(lab1, lab2):
    """CIEDE2000 (Sharma, Wu, Dalal 2005 formulation) between two CIELAB colours."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if C1p else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if C2p else 0.0
    dLp, dCp = L2 - L1, C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hbp = (h1p + h2p + 360) / 2
    else:
        hbp = (h1p + h2p - 360) / 2
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    dth = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


# ---------------------------------------------------------------- ground truth
def _is_photo_fact(f):
    return any(str(i).startswith("mapillary:") for i in (f.get("ids") or []))


def canonical_truth(facts):
    """Reduce one building's photo facts (name -> fact record) to canonical facts. Unknown shapes raise."""
    v = {k: f["value"] for k, f in facts.items() if _is_photo_fact(f)}
    out = {}
    if "floors" in v:
        if not isinstance(v["floors"], int) or isinstance(v["floors"], bool) or not 1 <= v["floors"] <= 60:
            raise ValueError(f"bad floors {v['floors']!r}")
        out["floors"] = v["floors"]
    if "shop" in v:
        if not isinstance(v["shop"], bool):
            raise ValueError(f"bad shop {v['shop']!r}")
        out["shop"] = v["shop"]
    wall = v.get("wall")
    zones = v.get("zones") or {}
    upper_wall = (zones.get("upper") or {}).get("wall")
    src = upper_wall or wall          # the extractor reads the upper wall; an upper zone wall wins
    if isinstance(src, dict):
        if src.get("rgb") is not None:
            rgb_to_lab(src["rgb"])    # validates
            out["wall_rgb"] = list(src["rgb"])
        if src.get("material") in ("brick", "painted"):
            out["material"] = src["material"]
    houses = v.get("houses")
    if isinstance(houses, dict) and "width_m" in houses and "bays" in houses:
        if not isinstance(houses["bays"], int) or houses["bays"] < 1 or not houses["width_m"] > 0:
            raise ValueError(f"bad houses {houses!r}")
        out["bay_spacing_m"] = houses["width_m"] / houses["bays"]
        out["house_width_m"] = houses["width_m"]
        out["house_bays"] = houses["bays"]
    wl = v.get("wall_layout")
    if isinstance(wl, list) and len(wl) == 1 and isinstance(wl[0].get("bays"), int):
        out["bays"] = wl[0]["bays"]
        out["bays_facing"] = wl[0].get("facing")
    if "frame" in v and isinstance(v["frame"], str):
        out["frame_light"] = v["frame"] in LIGHT_FRAMES
    c = v.get("cornice")
    if isinstance(c, dict) and c.get("kind") in ("bracketed", "plain", "none"):
        out["cornice"] = c["kind"] != "none"
        out["cornice_bracketed"] = c["kind"] == "bracketed"
    s = v.get("shutters")
    if isinstance(s, dict) and s.get("kind") in ("louvred", "panel", "none"):
        out["shutters"] = s["kind"] != "none"
    if "awning" in v:
        out["awning"] = bool(v["awning"]) if not isinstance(v["awning"], dict) else True
    if isinstance(v.get("arches"), dict):
        out["arches"] = True
    return out


def load_truth(path):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if doc.get("kind") != GT_KIND:
        raise ValueError(f"not {GT_KIND}: {doc.get('kind')!r}")
    out = {}
    for fid, b in doc["buildings"].items():
        t = canonical_truth(b.get("facts") or {})
        if t:
            out[fid] = t
    return out


def split_of(fid):
    """Deterministic hold-out: about one third of buildings are 'test' (sha256 of the feature id)."""
    return "test" if int(hashlib.sha256(fid.encode()).hexdigest(), 16) % 3 == 0 else "dev"


# ---------------------------------------------------------------- scoring
def _pred_value(pred, fid, fact):
    p = (pred.get(fid) or {}).get(fact)
    if p is None:
        return None
    return p.get("value") if isinstance(p, dict) else p


def score(truth, pred, fids=None):
    """truth: fid -> canonical facts; pred: fid -> {fact: {value, confidence}}. Returns a dict of per-fact scores."""
    fids = sorted(truth if fids is None else fids)
    res = {"n_buildings": len(fids)}
    for fact in BINARY:
        rows = [(truth[f][fact], _pred_value(pred, f, fact)) for f in fids if fact in truth[f]]
        if not rows:
            continue
        n = len(rows)
        cov = [(t, p) for t, p in rows if p is not None]
        tp = sum(1 for t, p in cov if t and p)
        fp = sum(1 for t, p in cov if (not t) and p)
        pos = sum(1 for t, _ in rows if t)
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / pos if pos else None
        f1 = 2 * prec * rec / (prec + rec) if prec and rec else (0.0 if prec is not None and rec is not None else None)
        res[fact] = {"n": n, "positives": pos, "coverage": len(cov) / n,
                     "accuracy_covered": (sum(1 for t, p in cov if bool(p) == t) / len(cov)) if cov else None,
                     "precision": prec, "recall": rec, "f1": f1,
                     "majority_baseline_accuracy": max(pos, n - pos) / n}
    rows = [(truth[f]["floors"], _pred_value(pred, f, "floors")) for f in fids if "floors" in truth[f]]
    if rows:
        cov = [(t, p) for t, p in rows if p is not None]
        res["floors"] = {"n": len(rows), "coverage": len(cov) / len(rows),
                         "exact": (sum(1 for t, p in cov if int(p) == t) / len(cov)) if cov else None,
                         "within1": (sum(1 for t, p in cov if abs(int(p) - t) <= 1) / len(cov)) if cov else None,
                         "mae": (statistics.mean(abs(int(p) - t) for t, p in cov)) if cov else None,
                         "confusion": sorted(f"{t}->{int(p)}" for t, p in cov)}
    rows = [(truth[f]["wall_rgb"], _pred_value(pred, f, "wall_rgb")) for f in fids if "wall_rgb" in truth[f]]
    if rows:
        cov = [(t, p) for t, p in rows if p is not None]
        d00 = sorted(delta_e2000(t, p) for t, p in cov)
        d76 = sorted(delta_e76(t, p) for t, p in cov)
        res["wall_rgb"] = {"n": len(rows), "coverage": len(cov) / len(rows),
                           "de2000_median": statistics.median(d00) if d00 else None,
                           "de2000_p90": d00[min(len(d00) - 1, int(0.9 * len(d00)))] if d00 else None,
                           "de76_median": statistics.median(d76) if d76 else None,
                           "share_de2000_le10": (sum(1 for d in d00 if d <= 10) / len(d00)) if d00 else None}
    rows = [(truth[f]["material"], _pred_value(pred, f, "material")) for f in fids if "material" in truth[f]]
    if rows:
        cov = [(t, p) for t, p in rows if p is not None]
        res["material"] = {"n": len(rows), "coverage": len(cov) / len(rows),
                           "accuracy_covered": (sum(1 for t, p in cov if t == p) / len(cov)) if cov else None,
                           "truth_counts": {k: sum(1 for t, _ in rows if t == k) for k in ("brick", "painted")}}
    rows = [(truth[f], _pred_value(pred, f, "bay_spacing_m")) for f in fids if "bay_spacing_m" in truth[f]]
    if rows:
        cov = [(t, p) for t, p in rows if p is not None]
        err = sorted(abs(p - t["bay_spacing_m"]) for t, p in cov)
        hb = [(t["house_bays"], max(1, round(t["house_width_m"] / p))) for t, p in cov if p > 0]
        res["bay_spacing_m"] = {"n": len(rows), "coverage": len(cov) / len(rows),
                                "abs_err_median": statistics.median(err) if err else None,
                                "house_bays_exact": (sum(1 for a, b in hb if a == b) / len(hb)) if hb else None}
    rows = [(truth[f]["bays"], _pred_value(pred, f, "bays")) for f in fids if "bays" in truth[f]]
    if rows:
        cov = [(t, p) for t, p in rows if p is not None]
        res["bays"] = {"n": len(rows), "coverage": len(cov) / len(rows),
                       "exact": (sum(1 for t, p in cov if int(p) == t) / len(cov)) if cov else None}
    return res


def load_predictions(path):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if doc.get("kind") != PRED_KIND:
        raise ValueError(f"not {PRED_KIND}: {doc.get('kind')!r}")
    return doc["buildings"], doc.get("method")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("truth")
    ap.add_argument("pred")
    ap.add_argument("--split", default="all", choices=("dev", "test", "all"))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    truth = load_truth(a.truth)
    pred, method = load_predictions(a.pred)
    fids = [f for f in truth if a.split == "all" or split_of(f) == a.split]
    res = {"method": method, "split": a.split, "scores": score(truth, pred, fids)}
    txt = json.dumps(res, indent=1, sort_keys=True)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    sys.exit(main())
