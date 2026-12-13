"""Private-zone gate for the local UI (research/places/ui1/DESIGN.md I4). Reads the owner's pinned denylist from the data root
(same format as the roof denylist: crs_epsg, feature_keys, discs{e,n,r_mm}, polygons_wkt; metres in the region CRS) and answers
geometric questions with exact Euclidean distances (no circle approximation: a disc is the exact closed disc, a polygon the
exact polygon). NOTHING from the file is ever put in an error message, a log or a response: refusals say only that the zone
rule failed."""
from __future__ import annotations

import hashlib
import json
import math
import os
import stat
from pathlib import Path

BUF_TILE_MM = 135_000                      # region window / tile buffer (EDIT-4 3.4, owner item 25c)
BUF_POINT_MM = 45_000                      # point buffer
KEYS = {"crs_epsg", "feature_keys", "discs", "polygons_wkt", "note"}
REPO_ROOT = Path(__file__).resolve().parents[3]


class PrivacyError(Exception):
    """message is safe to show: it never contains denylist content"""


def _no_dups(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate member")
        d[k] = v
    return d


def _read_nofollow(path: Path, cap=8 << 20) -> bytes:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        raise PrivacyError("the private-zone denylist is missing, unreadable or a symlink") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
            raise PrivacyError("the private-zone denylist is not a regular file of acceptable size")
        with os.fdopen(fd, "rb") as fh:
            fd = -1
            return fh.read(cap + 1)
    finally:
        if fd >= 0:
            os.close(fd)


def _rect_point_dist(x0, y0, x1, y1, px, py) -> float:
    return math.hypot(max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1))


class Denylist:
    def __init__(self, keys, discs, polys, crs):
        self.keys, self.discs, self.polys, self.crs = set(keys), list(discs), list(polys), crs

    # ---- loading ----------------------------------------------------------------------------------------------------
    @classmethod
    def load(cls, path, region_epsg: int, repo_root=REPO_ROOT):
        import shapely
        p = Path(path)
        try:
            p.resolve().relative_to(Path(repo_root).resolve())
        except ValueError:
            pass
        else:
            raise PrivacyError("the private-zone denylist is inside the repository tree (it lives in the data root only)")
        if p.is_symlink():
            raise PrivacyError("the private-zone denylist is a symlink")
        raw = _read_nofollow(p)
        if not raw.strip():
            raise PrivacyError("the private-zone denylist is empty (an empty list must be written explicitly)")
        pin = _read_nofollow(Path(str(p) + ".sha256"), 4096).decode("ascii", "replace").strip().lower()
        if len(pin) != 64 or any(c not in "0123456789abcdef" for c in pin) or hashlib.sha256(raw).hexdigest() != pin:
            raise PrivacyError("the private-zone denylist does not match its sha256 pin")
        try:
            d = json.loads(raw, object_pairs_hook=_no_dups)
        except ValueError:
            raise PrivacyError("the private-zone denylist is not valid JSON") from None
        if not isinstance(d, dict) or not set(d) <= KEYS or type(d.get("crs_epsg")) is not int:
            raise PrivacyError("the private-zone denylist has an unexpected shape")
        if d["crs_epsg"] != region_epsg:
            raise PrivacyError("the private-zone denylist is in a different coordinate system than the region")
        keys, discs, polys = d.get("feature_keys", []), d.get("discs", []), d.get("polygons_wkt", [])
        if not (isinstance(keys, list) and all(type(k) is str for k in keys) and isinstance(discs, list)
                and isinstance(polys, list) and all(type(w) is str for w in polys)):
            raise PrivacyError("the private-zone denylist has malformed lists")
        dl = []
        for c in discs:
            if not (isinstance(c, dict) and set(c) == {"e", "n", "r_mm"}
                    and all(isinstance(c[k], (int, float)) and not isinstance(c[k], bool) and math.isfinite(c[k]) for k in ("e", "n"))
                    and type(c["r_mm"]) is int and c["r_mm"] > 0):
                raise PrivacyError("the private-zone denylist has a malformed disc")
            dl.append((float(c["e"]), float(c["n"]), c["r_mm"] / 1000.0))
        zones = []
        for w in polys:
            try:
                g = shapely.from_wkt(w)
            except Exception:
                raise PrivacyError("the private-zone denylist has an unreadable polygon") from None
            if g is None or g.is_empty or g.geom_type != "Polygon" or not g.is_valid:
                raise PrivacyError("the private-zone denylist has an invalid polygon")
            zones.append(g)
        return cls(keys, dl, zones, d["crs_epsg"])

    # ---- queries (mm in, exact) ---------------------------------------------------------------------------------------
    def _near_rect(self, bb, buf_mm) -> bool:
        import shapely
        x0, y0, x1, y1 = (v / 1000.0 for v in bb)
        buf = buf_mm / 1000.0
        for e, n, r in self.discs:
            if _rect_point_dist(x0, y0, x1, y1, e, n) <= r + buf:
                return True
        if self.polys:
            box = shapely.box(x0, y0, x1, y1)
            if any(z.distance(box) <= buf for z in self.polys):
                return True
        return False

    def window_clear(self, bbox_mm) -> bool:
        """True only if the whole region window is farther than the 135 m tile buffer from every zone"""
        return not self._near_rect(bbox_mm, BUF_TILE_MM)

    def bbox_denied(self, bb) -> bool:
        return self._near_rect(bb, BUF_POINT_MM)

    def point_denied(self, x_mm, y_mm) -> bool:
        return self._near_rect((x_mm, y_mm, x_mm, y_mm), BUF_POINT_MM)

    def key_denied(self, key: str) -> bool:
        return key in self.keys
