#!/usr/bin/env python3
"""Fetch Mapillary street photos near a route. Standard library only; run with `python3 -I`.

The access token is sent only as a header to graph.mapillary.com and is never printed. Run once with --save-token to
keep it in TOKEN_FILE (private to your user, outside the repository); later runs read it there. Without that file it is
typed at a hidden prompt and kept in memory only. Images are CC BY-SA 4.0 (Mapillary contributors): keep them in the data root, never commit them.

Input: a JSON file {"lonlat": [[lon, lat], ...]} describing the route. Output (new, or an earlier run to add to):
manifest.json (every image found near the route, with date, heading, position, creator, sha256) and images/<id>.jpg.
"""
import argparse
import datetime
import getpass
import hashlib
import json
import math
import os
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://graph.mapillary.com/images"
FIELDS = ("id,captured_at,compass_angle,computed_compass_angle,computed_geometry,geometry,is_pano,camera_type,"
          "width,height,sequence,creator,thumb_2048_url")
IMAGE_HOSTS = (".fbcdn.net", ".mapillary.com")
LIMIT = 2000
MAX_IMAGE_BYTES = 8 * 1024 * 1024
HOME_DATA = Path.home() / "open3dearth-data"
TOKEN_FILE = Path.home() / ".config" / "open3dearth" / "mapillary_token"


def save_token(token, path=TOKEN_FILE):
    """Write the token so that only this user can read it."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.unlink(missing_ok=True)                        # a new file, so an old looser mode or a link cannot survive
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token + "\n")


def read_token(path=TOKEN_FILE):
    """The saved token, or None if there is none. The file is opened once, without following a symlink or blocking on
    a pipe; type, owner and mode are checked on that open descriptor, which is also the one read."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except FileNotFoundError:
        return None
    except OSError as e:
        sys.exit(f"{path} cannot be used as the token file (a symlink?): {e.strerror}")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            sys.exit(f"{path} is not a regular file")
        if st.st_uid != os.geteuid():
            sys.exit(f"{path} belongs to another user")
        if st.st_mode & 0o077:
            sys.exit(f"{path} is readable by others; run: chmod 600 {path}")
        data = os.read(fd, 4096)
    finally:
        os.close(fd)
    return data.decode("utf-8", "replace").strip() or None


def _open(url, token=None):
    req = urllib.request.Request(url, headers={"User-Agent": "street-photo-fetch/1"})
    if token:
        req.add_unredirected_header("Authorization", "OAuth " + token)    # never forwarded on a redirect
    return urllib.request.urlopen(req, timeout=60)


def query(bbox, token, depth=0, opener=_open):
    """All image records in bbox (w, s, e, n); splits the box when the answer is full or the server refuses it."""
    url = API + "?" + urllib.parse.urlencode({"bbox": ",".join(f"{v:.7f}" for v in bbox), "fields": FIELDS,
                                              "limit": LIMIT})
    try:
        with opener(url, token) as r:
            data = json.load(r)["data"]
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            sys.exit(f"Mapillary refused the token (HTTP {e.code}).")
        if e.code < 500 or depth >= 6:
            sys.exit(f"Mapillary request failed (HTTP {e.code}).")
        data = None
    if data is not None and (len(data) < LIMIT or depth >= 6):
        if len(data) >= LIMIT:
            print("warning: a smallest box is still full; some images there are missing")
        return data
    w, s, e, n = bbox
    mx, my = (w + e) / 2, (s + n) / 2
    out = []
    for sub in ((w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)):
        out += query(sub, token, depth + 1, opener)
    return out


def cells(route, within_m, size_m=50.0):
    """Small boxes covering the corridor. Asking for one large box can return only part of a busy area."""
    lon0, lat0 = route[0]
    dlon, dlat = size_m / (111320.0 * math.cos(math.radians(lat0))), size_m / 110540.0
    reach = within_m + size_m * 0.75
    xs, ys = [p[0] for p in route], [p[1] for p in route]
    pad_x, pad_y = within_m / size_m * dlon, within_m / size_m * dlat
    out = []
    for i in range(int(math.ceil((max(xs) - min(xs) + 2 * pad_x) / dlon))):
        for j in range(int(math.ceil((max(ys) - min(ys) + 2 * pad_y) / dlat))):
            w, s = min(xs) - pad_x + i * dlon, min(ys) - pad_y + j * dlat
            if distance_to_route((w + dlon / 2, s + dlat / 2), route) <= reach:
                out.append((w, s, w + dlon, s + dlat))
    return out


def metres(lonlat, ref):
    return ((lonlat[0] - ref[0]) * 111320.0 * math.cos(math.radians(ref[1])), (lonlat[1] - ref[1]) * 110540.0)


def distance_to_route(p, route):
    """Plan distance in metres from lon/lat p to the route polyline."""
    best = float("inf")
    pts = [metres(q, p) for q in route]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
        best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def near_route(records, route, within_m):
    out = {}
    for r in records:
        iid = str(r.get("id", ""))
        geo = (r.get("computed_geometry") or r.get("geometry") or {}).get("coordinates")
        if not iid.isdigit() or not geo:
            continue
        d = distance_to_route(geo, route)
        if d <= within_m:
            out[iid] = dict(r, id=iid, lonlat=geo, route_distance_m=round(d, 2))
    return out


def thin(images, spacing_m):
    """One image per (cell of spacing_m, 45 degree heading sector, year), newest first; 360 photos ignore heading."""
    seen, keep = set(), []
    for r in sorted(images.values(), key=lambda r: (-(r.get("captured_at") or 0), r["id"])):
        x, y = metres(r["lonlat"], (4.0, 52.0))
        heading = r.get("computed_compass_angle") or r.get("compass_angle") or 0.0
        year = datetime.datetime.fromtimestamp((r.get("captured_at") or 0) / 1000, datetime.timezone.utc).year
        key = (int(x // spacing_m), int(y // spacing_m), "pano" if r.get("is_pano") else int(heading // 45), year)
        if key not in seen:
            seen.add(key)
            keep.append(r)
    return keep


def download(rec, dest, opener=_open):
    url = rec.get("thumb_2048_url") or ""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or not (u.hostname or "").endswith(IMAGE_HOSTS):
        return None
    try:
        with opener(url) as r:                       # no token: the image URL is already signed
            data = r.read(MAX_IMAGE_BYTES + 1)
    except OSError:
        return None
    if len(data) > MAX_IMAGE_BYTES or data[:3] != b"\xff\xd8\xff":
        return None
    dest.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--route", default=str(HOME_DATA / "out/demo-route/route_lonlat.json"))
    ap.add_argument("--out", default=str(HOME_DATA / f"raw/mapillary_rotterdam_{datetime.date.today()}"))
    ap.add_argument("--within-m", type=float, default=30.0)
    ap.add_argument("--spacing-m", type=float, default=5.0)
    ap.add_argument("--max-images", type=int, default=1500)
    ap.add_argument("--save-token", action="store_true", help=f"type the token once and keep it in {TOKEN_FILE}")
    a = ap.parse_args(argv)
    if a.save_token:
        token = getpass.getpass("Mapillary client token (hidden): ").strip()
        if not token:
            sys.exit("No token typed.")
        save_token(token)
        print(f"saved to {TOKEN_FILE}")
        return
    route = json.loads(Path(a.route).read_text())["lonlat"]
    out = Path(a.out)
    if out.exists() and any(out.iterdir()) and not (out / "manifest.json").is_file():
        sys.exit(f"{out} is not empty and is not an earlier download; pick another --out.")
    token = read_token() or getpass.getpass("Mapillary client token (hidden, not saved): ").strip()
    if not token:
        sys.exit("No token typed.")
    boxes = cells(route, a.within_m)
    records = []
    for i, box in enumerate(boxes, 1):
        records += query(box, token)
        if i % 20 == 0:
            print(f"  asked {i}/{len(boxes)} squares")
    del token
    found = near_route(records, route, a.within_m)
    keep = thin(found, a.spacing_m)[:a.max_images]
    panos = sum(bool(r.get("is_pano")) for r in found.values())
    print(f"{panos} of them are 360 photos, {len(found) - panos} ordinary")
    print(f"{len(found)} photos within {a.within_m:.0f} m of the route; downloading {len(keep)}")
    (out / "images").mkdir(parents=True, exist_ok=True)
    got = 0
    for i, rec in enumerate(keep, 1):
        dest = out / "images" / f"{rec['id']}.jpg"
        sha = hashlib.sha256(dest.read_bytes()).hexdigest() if dest.is_file() else download(rec, dest)
        if sha:
            found[rec["id"]]["sha256"] = sha
            got += 1
        if i % 100 == 0:
            print(f"  {i}/{len(keep)}")
    for iid, r in found.items():                                    # keep images of an earlier run listed
        dest = out / "images" / f"{iid}.jpg"
        if "sha256" not in r and dest.is_file():
            r["sha256"] = hashlib.sha256(dest.read_bytes()).hexdigest()
    old = out / "manifest.json"
    if old.is_file():
        for r in json.loads(old.read_text())["images"]:
            found.setdefault(r["id"], r)
    for r in found.values():
        r.pop("thumb_2048_url", None)
    (out / "manifest.json").write_text(json.dumps(
        {"source": API, "licence": "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)",
         "attribution": "Mapillary contributors (creator recorded per image)",
         "fetched": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
         "images": [found[k] for k in sorted(found)]}, indent=1))
    print(f"done: {got} images and manifest.json in {out}")


if __name__ == "__main__":
    main()
