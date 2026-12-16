"""R0-hitch: static-view pixel diff of suite shot results against the INSTR-5b raw PNGs (research/places/instr5/VERIFY.txt
rule: max over RGB of |a-b| > 24, share of pixels; PSNR over RGB). Also default-vs-all within this run.
  python -I -B shots_diff.py <results dir> <instr5 shots_raw dir>  -> prints JSON, writes <results>/shots_diff.json"""
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

RES, REF = Path(sys.argv[1]), Path(sys.argv[2])
VIEWS = ["pendry", "overview", "street1", "terrain", "road"]


def img(p):
    if p.suffix == ".png":
        return np.asarray(Image.open(p).convert("RGB")).astype(np.int16)
    d = json.loads(p.read_text())
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(d["png"].split(",", 1)[1]))).convert("RGB")).astype(np.int16)


def diff(a, b):
    if a.shape != b.shape:
        return {"shape": [list(a.shape), list(b.shape)]}
    d = np.abs(a - b).max(axis=2)
    mse = float(((a - b) ** 2).mean())
    return {"over24_pct": round(float((d > 24).mean()) * 100, 4), "over24_px": int((d > 24).sum()), "any_px": int((d > 0).sum()),
            "max": int(d.max()), "psnr": None if mse == 0 else round(10 * np.log10(255 ** 2 / mse), 1)}


out = {}
for v in VIEWS:
    r = {}
    ref = REF / f"{v}_instr5.png"
    for tag in ("default", "all"):
        p = RES / f"shot_{v}_{tag}.json"
        if p.is_file() and ref.is_file():
            r[f"{tag}_vs_instr5b"] = diff(img(p), img(ref))
            st = json.loads(p.read_text())["stats"]
            r[f"{tag}_stats"] = {k: st.get(k) for k in ("viewCompleteMs", "firstFrameMs", "requests", "netBytes", "errors")}
            r[f"{tag}_stats"]["gpu_total"] = st["gpu"]["total"]
            r[f"{tag}_stats"]["calls"] = st["gpu"]["info"]["calls"]
    a, b = RES / f"shot_{v}_default.json", RES / f"shot_{v}_all.json"
    if a.is_file() and b.is_file():
        r["all_vs_default"] = diff(img(b), img(a))
    out[v] = r
(RES / "shots_diff.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out))
