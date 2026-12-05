"""Visual baseline renderer for a compiled region release (read-only on the build dir).

  $PY -I -B tools/visual/render_baseline.py --release <build dir> --region <region json> --out <dir>
        [--views tools/visual/views/<region>.json] [--only name,name] [--jobs 3] [--analyse] [--keep-work]

Pipeline: CURRENT release -> work dir (scene_glb.js: visual.glb; scene_col.js: collision product grouped by class) ->
headless Chromium (SwiftShader WebGL, same approach as compiler/real/viewer.py) + tools/visual/viewer_template.html ->
PNG 1600x1000 -> PIL label/legend overlay -> contact sheet.  Views are listed in a JSON file (ENU metres; eye height is
snapped to the collision surface); nothing here is authoritative geometry, it only reads released products.
"""
from __future__ import annotations

import argparse
import base64
import collections
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import o3v  # noqa: E402

HERE = Path(__file__).resolve().parent
THREE = Path("/home/tecnagamer/open3dearth-data/cache/three-0.147.0")
SIZE = (1600, 1000)
KIND_COL = {"OBSERVED": (26, 152, 80), "INFERRED": (244, 109, 67)}
CLASS_COL = {"road": (80, 80, 90), "terrain": (120, 170, 80), "building": (225, 190, 120), "water": (60, 120, 200),
             "bank_wall": (150, 90, 50), "road_verge": (60, 200, 140), "structure": (170, 100, 200),
             "bridge_structure": (230, 60, 60), "bridge_pier": (240, 140, 20), "deck_surface": (250, 220, 40),
             "ground_unclassified": (130, 130, 130), "tunnel_bore": (20, 190, 210), "tunnel_portal": (255, 80, 200),
             "tunnel_road": (30, 60, 160)}


def font(sz):
    for p in ("/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default(sz)


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler.real.markings.mesh import PAINT, MARK_LIFT_M, marking_mesh  # noqa: E402  (shared with the web viewer)


def write_scene_files(work: Path, rel: Path, col: o3v.Collision, need_col: bool, marks=None):
    work.mkdir(parents=True, exist_ok=True)
    if marks:
        parts = [{"color": c[0] << 16 | c[1] << 8 | c[2], "pos": base64.b64encode(v.tobytes()).decode(),
                  "idx": base64.b64encode(i.tobytes()).decode()} for c, (v, i) in sorted(marks.items())]
        (work / "scene_mark.js").write_text("window.O3E_MARK=" + json.dumps({"parts": parts}) + ";\n")
    elif (work / "scene_mark.js").exists():
        (work / "scene_mark.js").unlink()
    (work / "scene_glb.js").write_text('window.O3E_GLB_B64="' + base64.b64encode((rel / "visual.glb").read_bytes()).decode() + '";\n')
    if need_col:
        parts = []
        for ci, cname in enumerate(col.classes):
            tr = col.t[col.tri_class == ci]
            uv, inv = np.unique(tr.ravel(), return_inverse=True)
            p = col.v[uv]
            gl = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1).astype("<f4")
            c = CLASS_COL.get(cname, (255, 0, 255))
            parts.append({"name": cname, "color": c[0] << 16 | c[1] << 8 | c[2], "pos": base64.b64encode(gl.tobytes()).decode(),
                          "idx": base64.b64encode(inv.astype("<u4").tobytes()).decode()})
        (work / "scene_col.js").write_text("window.O3E_COL=" + json.dumps({"classes": parts}) + ";\n")
    shutil.copy(HERE / "viewer_template.html", work / "index.html")
    t = (work / "index.html").read_text().replace("__THREE__", os.path.relpath(THREE, work))
    (work / "index.html").write_text(t)


def resolve_cam(col, v):
    def pt(spec, absk, fallback_z=None):
        if absk in v:
            e, n, u = v[absk]
            return [e, n, u]
        s = v[spec]
        e, n = s["en"]
        if "h" in s:
            g = col.ground_z(e, n, s.get("max_z"))
            if g is None:
                if fallback_z is None:
                    raise SystemExit(f"view {v['name']}: no surface under {e},{n}")
                return [e, n, fallback_z]       # look-at point off any surface: keep the eye height (level gaze)
            return [e, n, g + s["h"]]
        return [e, n, s["z"]]
    eye = pt("eye", "eye_abs")
    tgt = pt("look", "look_abs", eye[2])
    return eye, tgt


def run_chromium(index: Path, shot: Path, qs: str, profile: Path):
    exe = shutil.which("chromium")
    cmd = ["nice", "-n", "19", exe, "--headless=new", "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
           "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--disable-gpu-sandbox",
           f"--window-size={SIZE[0]},{SIZE[1] + 143}", "--virtual-time-budget=90000", f"--user-data-dir={profile}",
           f"--screenshot={shot}", index.resolve().as_uri() + "?" + qs]
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def legend_items(mode, col, rel_features):
    if mode == "kind":
        return [("OBSERVED  (%d features)" % rel_features.get("OBSERVED", 0), KIND_COL["OBSERVED"]),
                ("INFERRED  (%d features)" % rel_features.get("INFERRED", 0), KIND_COL["INFERRED"])]
    if mode == "collision":
        cnt = collections.Counter(col.tri_class.tolist())
        return [("%s  (%dk tri)" % (c, round(cnt[i] / 1000)), CLASS_COL.get(c, (255, 0, 255)))
                for i, c in enumerate(col.classes)]
    return []


def overlay(png: Path, label: str, legend, title=None):
    im = Image.open(png).convert("RGB")
    if im.size[0] != SIZE[0] or im.size[1] < SIZE[1]:
        raise SystemExit(f"unexpected screenshot size {im.size}")
    im = im.crop((0, 0) + SIZE)             # headless window is taller than the viewport; content starts at the top
    d = ImageDraw.Draw(im, "RGBA")
    f = font(15)
    w = d.textlength(label, font=f)
    d.rectangle([0, SIZE[1] - 24, w + 16, SIZE[1]], fill=(0, 0, 0, 170))
    d.text((8, SIZE[1] - 21), label, font=f, fill=(255, 255, 255))
    if legend:
        lf = font(14)
        wid = max(d.textlength(t, font=lf) for t, _ in legend) + 40
        d.rectangle([8, 8, 8 + wid, 12 + 20 * len(legend) + 22], fill=(255, 255, 255, 215))
        d.text((16, 12), title or "", font=lf, fill=(0, 0, 0))
        for i, (t, c) in enumerate(legend):
            y = 34 + 20 * i
            d.rectangle([16, y + 2, 30, y + 16], fill=c, outline=(0, 0, 0))
            d.text((38, y), t, font=lf, fill=(0, 0, 0))
    im.save(png, optimize=True)


def contact_sheet(files, out: Path, title: str, cols=4, tw=480):
    th = tw * SIZE[1] // SIZE[0]
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th + 28), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    d.text((8, 5), title, font=font(16), fill=(255, 255, 255))
    for i, (name, p) in enumerate(files):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = (i % cols) * tw, 28 + (i // cols) * th
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + d.textlength(name, font=font(13)) + 8, y + 17], fill=(0, 0, 0))
        d.text((x + 4, y + 1), name, font=font(13), fill=(255, 255, 0))
    sheet.save(out, optimize=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True, help="build dir (contains CURRENT) or a release dir")
    ap.add_argument("--region", required=True, help="region JSON (name used to find the views file)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--views", help="views JSON (default tools/visual/views/<region name>.json)")
    ap.add_argument("--only", help="comma list of view names")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--analyse", action="store_true", help="also compute raster diagnostics -> diagnostics.json")
    ap.add_argument("--keep-work", action="store_true")
    ap.add_argument("--markings", action="store_true", help="overlay markings.json ribbons (INT-3; render-only lift)")
    a = ap.parse_args()

    rb = Path(a.release)
    if (rb / "CURRENT").exists():
        rel, commit = o3v.find_release(rb)
    else:
        rel, commit = rb, "n/a"
    region = json.loads(Path(a.region).read_bytes())["name"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    vf = Path(a.views) if a.views else HERE / "views" / (region + ".json")
    views = json.loads(vf.read_bytes())["views"]
    if a.only:
        keep = set(a.only.split(","))
        views = [v for v in views if v["name"] in keep]
    col = o3v.Collision(rel / "collision.o3col")
    prov = json.loads((rel / "provenance.json").read_bytes())
    kinds = collections.Counter(f["kind"] for f in prov["features"])
    need_col = any(v["mode"] == "collision" for v in views)
    work = out / "work"
    marks = marking_mesh(rel) if a.markings else None
    write_scene_files(work, rel, col, need_col, marks)
    date = datetime.date.today().isoformat()
    short = "%s | commit %s | release %s | %s" % (region, commit.split(":")[-1][:10], rel.name[:10], date)
    if marks:
        short += " | markings.json overlay"

    cams = {}
    for v in views:
        e, t = resolve_cam(col, v)
        cams[v["name"]] = (e, t)
    pending = list(views)
    running = []
    results = {}
    t0 = time.time()
    while pending or running:
        while pending and len(running) < a.jobs:
            v = pending.pop(0)
            e, t = cams[v["name"]]
            qs = urllib.parse.urlencode({"mode": v["mode"], "fov": v.get("fov", 45), **({"marks": 1} if marks else {}),
                                         "cam": ",".join("%.3f" % x for x in o3v.enu_to_gl(e)),
                                         "target": ",".join("%.3f" % x for x in o3v.enu_to_gl(t)),
                                         **({"near": v["near"]} if "near" in v else {})}, safe=",")
            shot = out / (v["name"] + ".png")
            if shot.exists():
                shot.unlink()
            prof = work / ("prof_" + v["name"])
            running.append((v, shot, prof, run_chromium(work / "index.html", shot, qs, prof), time.time()))
        time.sleep(1)
        for r in list(running):
            v, shot, prof, p, ts = r
            if p.poll() is not None or time.time() - ts > 400:
                if p.poll() is None:
                    p.terminate()
                running.remove(r)
                shutil.rmtree(prof, ignore_errors=True)
                ok = shot.exists()
                results[v["name"]] = ok
                if ok:
                    lg = legend_items(v["mode"], col, kinds)
                    ttl = {"kind": "feature kind (provenance)", "collision": "collision class"}.get(v["mode"])
                    overlay(shot, "%s | %s [%s]" % (short, v["name"], v["mode"]), lg, ttl)
                print("%-22s %s (%.0fs)" % (v["name"], "ok" if ok else "FAILED", time.time() - ts), flush=True)
    files = [(v["name"], out / (v["name"] + ".png")) for v in views if results.get(v["name"])]
    if files:
        contact_sheet(files, out / "contact_sheet.png", short)
    (out / "views_resolved.json").write_text(json.dumps(
        {n: {"eye_enu": [round(x, 2) for x in c[0]], "target_enu": [round(x, 2) for x in c[1]]} for n, c in cams.items()}, indent=1))
    if a.analyse:
        diag = {"region": region, "commit": commit, "release": rel.name, "raster": o3v.raster_diagnostics(col),
                "buildings": o3v.building_base_check(col)}
        (out / "diagnostics.json").write_text(json.dumps(diag, indent=1))
        print("diagnostics.json written")
    if not a.keep_work:
        shutil.rmtree(work, ignore_errors=True)
    print("done in %.0fs; failed: %s" % (time.time() - t0, [n for n, ok in results.items() if not ok]))


if __name__ == "__main__":
    main()
