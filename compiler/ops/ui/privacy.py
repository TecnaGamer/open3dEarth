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


class OutsideWindow(PrivacyError):
    """a coordinate lies outside the region window (not itself a private-zone fact)"""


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


# ======================================================================================================================
# EDIT-15: the ONE gate over everything the editor UI exposes (release keys, emitted geometry / GLB nodes, op log, diff,
# check and compile diagnostics, roof preview inputs, error text). Every function raises PrivacyError with a fixed message; no
# value from the denylist or from a denied record ever appears in a message.
# ======================================================================================================================
import re
import struct

GENERIC_REFUSAL = "this feature or location cannot be edited here"
# diagnostics: the text of a binding / compile problem is chosen by its CODE (never interpolated from data: such text can carry
# source keys, candidate lists, paths or denylist-dependent facts)
SAFE_MSG = {"OPS_ORPHAN": "the target is not in the source records", "OPS_AMBIGUOUS": "the target matches several source records",
            "OPS_STALE": "the target moved or changed since the edit was made", "OPS_NOT_REALISED": "the target is not in the built scene",
            "OPS_CONFLICT": "edits conflict on one target", "OPS_BAD_VALUE": "a value is not valid", "OPS_UNKNOWN_FIELD": "a field is not accepted",
            "OPS_OUTSIDE_REGION": "a position is outside the region", "OPS_NOT_ENABLED": GENERIC_REFUSAL,
            "OPS_NEIGHBOUR_CHANGED": "an edit changed a feature it does not target", "OPS_GATE_ATTRIBUTED": "the build rejected the edits",
            "OPS_PROFILE_UNSUPPORTED": "the region profile does not support edits", "OPS_REGION_MISMATCH": "the layer is for another region"}
SAFE_COMPILE_CODES = set(SAFE_MSG) | {"OPS_NOT_CANONICAL", "OPS_BAD_JSON", "OPS_BAD_HEADER", "OPS_UNKNOWN_OP"}


def key_forms(k):
    k = str(k)
    return (k, k[5:]) if k.startswith("tree:") else (k, "tree:" + k)


def key_hit(deny, k) -> bool:
    return any(deny.key_denied(x) for x in key_forms(k))


def _in_bbox(p, bb) -> bool:
    return bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3]


def _is_pt(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(type(c) is int for c in v)


def check_glb(glb: bytes, fid_keys: dict, deny) -> None:
    """every node of the GLB that is served is a feature of the checked feature table (feature_id known), its key is one of that
    feature's own keys, and no key, node name or extras string is denied"""
    try:
        if glb[:4] != b"glTF":
            raise ValueError
        n, kind = struct.unpack("<I4s", glb[12:20])
        if kind != b"JSON":
            raise ValueError
        doc = json.loads(glb[20:20 + n])
        nodes = doc.get("nodes", [])
        if not isinstance(nodes, list):
            raise ValueError
    except (ValueError, struct.error):
        raise PrivacyError("the visual product is not a readable GLB") from None
    for nd in nodes:
        ex = nd.get("extras") if isinstance(nd, dict) else None
        if not isinstance(ex, dict) or ex.get("feature_id") not in fid_keys or ex.get("key") not in fid_keys[ex["feature_id"]]:
            raise PrivacyError("the visual product has a node that is not a feature of the checked release")
        if key_hit(deny, ex["key"]) or key_hit(deny, nd.get("name", "")) or any(isinstance(v, str) and key_hit(deny, v) for v in ex.values()):
            raise PrivacyError("the visual product contains a denied feature")


def _digest_hex(d) -> str:
    return str(d).split(":")[-1]


def check_release(rel, region: dict, data_root, deny):
    """the release as the editor will serve it. Checks (fail closed, one pass over bytes read ONCE): identity of the release against
    the supplied region (name, bbox, source ids), the product bytes against the manifest digests, EVERY external key of EVERY feature,
    the positions of the listed features (inside the region, outside the private buffer), and the GLB nodes.
    -> (features dict as api.list_features, glb bytes, features.arrow bytes)."""
    import hashlib
    from .. import api
    from ... import product_formats as pf
    rel = Path(rel)
    try:
        manifest = json.loads((rel / "manifest.json").read_bytes())
        arrow = (rel / "features.arrow").read_bytes()
        glb = (rel / "visual.glb").read_bytes()
        prods = manifest["products"]
        for name, raw in (("features.arrow", arrow), ("visual.glb", glb)):
            if hashlib.sha256(raw).hexdigest() != _digest_hex(prods[name]["digest"]):
                raise PrivacyError("a product of the release does not match its manifest digest")
        cfg = manifest["config"]
        if manifest.get("region") != region.get("name") or cfg.get("bbox_mm") != list(region["bbox_mm"]):
            raise PrivacyError("the release is not the release of this region (name or window differ)")
        ops_names = {n for n, s in region["inputs"].items() if s.get("kind") == "ops"} | {"ops"}
        want = {n: s.get("source_id") for n, s in region["inputs"].items() if n not in ops_names}
        have = {i["name"]: i.get("source_id") for i in manifest["inputs"] if i["name"] not in ops_names}
        if want != have:
            raise PrivacyError("the release was built from other sources than this region declares")
        recs = pf.read_features_arrow(arrow)["features"]
    except PrivacyError:
        raise
    except Exception:
        raise PrivacyError("the release cannot be checked (unreadable or unexpected manifest or feature table)") from None
    fid_keys = {}
    for r in recs:
        ks = {k for _, k in r["external_keys"]}
        if any(key_hit(deny, k) for k in ks):
            raise PrivacyError("not a public-window release: it contains a denied feature")
        fid_keys[r["feature_id"]] = ks
    try:
        feats = api.list_features(rel, region, data_root, _arrow=arrow)
    except Exception:
        raise PrivacyError("the release features cannot be listed") from None
    bb = region["bbox_mm"]
    for f in feats["features"]:
        if key_hit(deny, f["key"]) or key_hit(deny, f.get("veg_key", "")):
            raise PrivacyError("not a public-window release: it contains a denied feature")
        g = f.get("geom")
        pts = [g["fp"]] if g else []
        if "at" in f:
            pts.append(f["at"])
        if any(not _is_pt(p) or not _in_bbox(p, bb) for p in pts):
            raise PrivacyError("a feature of the release lies outside the region window")
        if (g and deny.bbox_denied(g["bbox"])) or ("at" in f and deny.point_denied(*f["at"])):
            raise PrivacyError("not a public-window release: it contains a feature inside the private-zone buffer")
    check_glb(glb, fid_keys, deny)
    return feats, glb, arrow


def _op_points(op):
    t = op.get("target")
    if isinstance(t, dict) and "fp" in t:
        yield "pt", t["fp"]
    if "at" in op:
        yield "pt", op["at"]
    a = op.get("area")
    if isinstance(a, dict) and "bbox" in a:
        yield "bb", a["bbox"]
    g = op.get("geom")
    if isinstance(g, dict):
        for ring in [g.get("ring")] + list(g.get("holes") or []):
            for p in ring if isinstance(ring, list) else []:
                yield "pt", p


def check_ops(header: dict, ops: list, region: dict, deny) -> None:
    """the op log as a whole, before any of it is shown or compiled: region_mm only (a browser session never handles geographic
    coordinates), every coordinate inside the region window and outside the private buffer, no denied key as target, ekey or word of
    a free-text field"""
    if header.get("coords") != "region_mm" or header.get("region") != region.get("name"):
        raise PrivacyError("the layer must be in region millimetres and for this region")
    keys = sorted(deny.keys, key=len, reverse=True)
    rx = re.compile("(?<![A-Za-z0-9_/])(?:" + "|".join(re.escape(k) for k in keys) + ")(?![A-Za-z0-9_/])") if keys else None
    bb = region["bbox_mm"]
    for op in ops:
        if not isinstance(op, dict):
            raise PrivacyError("the layer holds an op that is not an object")
        t = op.get("target")
        ks = [t.get("key") if isinstance(t, dict) else None, op.get("ekey")]
        if any(isinstance(k, str) and key_hit(deny, k) for k in ks):
            raise PrivacyError(GENERIC_REFUSAL)
        for kind, v in _op_points(op):
            if kind == "pt":
                if not _is_pt(v):
                    raise PrivacyError(GENERIC_REFUSAL)
                if deny.point_denied(*v):
                    raise PrivacyError(GENERIC_REFUSAL)
                if not _in_bbox(v, bb):
                    raise OutsideWindow("a position is outside the region")
            else:
                if not (isinstance(v, list) and len(v) == 4 and all(type(c) is int for c in v)):
                    raise PrivacyError(GENERIC_REFUSAL)
                if deny.bbox_denied(v):
                    raise PrivacyError(GENERIC_REFUSAL)
                if not (_in_bbox(v[:2], bb) and _in_bbox(v[2:], bb)):
                    raise OutsideWindow("a position is outside the region")
        if rx is not None:
            for k in ("why", "source", "text", "intent"):
                if isinstance(op.get(k), str) and rx.search(op[k]):
                    raise PrivacyError(GENERIC_REFUSAL)


def safe_problems(problems, deny=None) -> list:
    """diagnostics for the browser: code and op id as they are, message by code (static text); a code outside the vetted set gets the
    generic text. Candidate lists, rebound keys and paths never pass."""
    out = []
    for p in problems or []:
        c = p.get("code") if isinstance(p, dict) else None
        out.append({"code": c if c in SAFE_COMPILE_CODES else "OPS_BAD_VALUE", "op": p.get("op") if isinstance(p, dict) and isinstance(p.get("op"), str) else None,
                    "message": SAFE_MSG.get(c, "the check did not pass")})
    return out


def scrub_check(res: dict, deny) -> dict:
    """a successful /api/check result for the browser: entries keep only vetted fields; a denied key anywhere in an entry refuses the
    whole result; candidate lists are dropped; skipped problems are reduced as safe_problems"""
    b = res.get("binding")
    if not isinstance(b, dict):
        return res
    keep = ("op", "status", "key", "old_key", "feature_key", "distance_mm", "edited", "generated", "warning", "note")
    ents = []
    for e in b.get("entries", []):
        for k in ("key", "old_key", "feature_key"):
            if isinstance(e.get(k), str) and key_hit(deny, e[k]):
                raise PrivacyError(GENERIC_REFUSAL)
        for k in e.get("candidates") or []:
            if key_hit(deny, k):
                raise PrivacyError(GENERIC_REFUSAL)
        ents.append({k: v for k, v in e.items() if k in keep})
    return dict(res, binding={"entries": ents, "skipped": safe_problems(b.get("skipped"), deny)})
