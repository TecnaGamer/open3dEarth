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
import re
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

    def token_re(self):
        """one regex over all denied keys (None when there are none). EDIT-21 3: a key matches wherever it is not part of a longer
        identifier run (letters, digits, underscore), so `way/123`, `ref/way/123`, `/way/123/x`, `tree:k` and the bare form of a tree key all
        match, while `way/1234` does not. Case-insensitive; applied to NFKC-normalised text."""
        keys = sorted({k[5:] if k.startswith("tree:") else k for k in self.keys} | set(self.keys), key=len, reverse=True)
        keys = [_norm(k) for k in keys if k]
        return re.compile("(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(k) for k in keys) + ")(?![A-Za-z0-9_])", re.IGNORECASE) if keys else None

    def text_denied(self, text) -> bool:
        """True if any denied key occurs in `text` (str or bytes; bytes are decoded as UTF-8 and, when they are JSON, ALSO scanned
        decoded, so an escaped or non-ASCII spelling cannot hide a key). The ONE text rule of the gate."""
        rx = self.token_re()
        if rx is None:
            return False
        if isinstance(text, (bytes, bytearray)):
            raw = bytes(text)
            text = raw.decode("utf-8", "replace")
            if "\\" in text:                                   # escapes may hide a spelling: decode the JSON and scan every key and value
                try:
                    if self.obj_denied(json.loads(raw)):
                        return True
                except (ValueError, RecursionError):
                    pass
        return rx.search(_norm(text)) is not None

    def obj_denied(self, obj, depth=0) -> bool:
        """True if any decoded dict KEY or str VALUE (at any depth) contains a denied key. Exact identifier fields are covered because a
        whole-string match is a match."""
        rx = self.token_re()
        if rx is None:
            return False
        if depth > 64:
            return True                                            # absurd nesting is refused
        if isinstance(obj, str):
            return rx.search(_norm(obj)) is not None
        if isinstance(obj, dict):
            return any(self.obj_denied(k, depth + 1) or self.obj_denied(v, depth + 1) for k, v in obj.items())
        if isinstance(obj, (list, tuple)):
            return any(self.obj_denied(v, depth + 1) for v in obj)
        return False


def _norm(s: str) -> str:
    """NFKC (full-width and compatibility spellings fold to ASCII) with format/control characters removed (zero-width joiners cannot split a key)"""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKC", s) if unicodedata.category(c) not in ("Cf", "Cc") or c in "\n\t ")


# ======================================================================================================================
# EDIT-19: the SEALED PUBLIC WINDOW (research/places/edit19/DESIGN.md). One ownership rule instead of a gate per endpoint:
#   R1 the window is clear of every zone (Denylist.window_clear) and holds no denied key;
#   R2 the release is the release OF that window: manifest identity (region, bbox, CRS, vertical, profile, frame, conversion) and the
#      digest of every input are COMPARED with the sealed values, product bytes are read once and equal their manifest digests;
#   R3 every vertex of the feature table and of the served GLB lies inside the window (geometry, not labels); the GLB is parsed against
#      a closed vocabulary and its nodes tie 1:1 to the feature table;
#   R4 the op layer is checked as ONE document (window bounds on typed integers + one denied-token scan) on every read, on the
#      postimage of every write and on the compile snapshot;
#   R5 every JSON response passes one egress scan; diagnostics are built from codes, never from data.
# No value from the denylist or from a denied record ever appears in a message.
# ======================================================================================================================
import struct

from .. import schema as S

GENERIC_REFUSAL = "this feature or location cannot be edited here"
SAFE_MSG = {"OPS_ORPHAN": "the target is not in the source records", "OPS_AMBIGUOUS": "the target matches several source records",
            "OPS_STALE": "the target moved or changed since the edit was made", "OPS_NOT_REALISED": "the target is not in the built scene",
            "OPS_CONFLICT": "edits conflict on one target", "OPS_BAD_VALUE": "a value is not valid", "OPS_UNKNOWN_FIELD": "a field is not accepted",
            "OPS_OUTSIDE_REGION": "a position is outside the region", "OPS_NOT_ENABLED": GENERIC_REFUSAL,
            "OPS_NEIGHBOUR_CHANGED": "an edit changed a feature it does not target", "OPS_GATE_ATTRIBUTED": "the build rejected the edits",
            "OPS_PROFILE_UNSUPPORTED": "the region profile does not support edits", "OPS_REGION_MISMATCH": "the layer is for another region",
            # EDIT-32 (ground strokes): static sentences by code, like every other entry; nothing here depends on where the stroke is
            "OPS_TERRAIN_REFUSED": "a ground stroke cannot be applied there, or strokes share the layer with other kinds of edit",
            "OPS_TERRAIN_NEIGHBOUR_CHANGED": "the compile changed something outside the stroke area; nothing was published"}
SAFE_COMPILE_CODES = set(SAFE_MSG) | {"OPS_NOT_CANONICAL", "OPS_BAD_JSON", "OPS_BAD_HEADER", "OPS_UNKNOWN_OP"}
WINDOW_TOL_M = 1.0                              # the compile clips to the bbox (measured overhang <= 2 mm); float32 and rounding stay far below this
TEXT_RE = re.compile(r"[A-Za-z0-9_.:+ /#~@|-]{0,120}\Z")


def key_forms(k):
    k = str(k)
    return (k, k[5:]) if k.startswith("tree:") else (k, "tree:" + k)


def key_hit(deny, k) -> bool:
    return any(deny.key_denied(x) for x in key_forms(k))


def _in_bbox(p, bb) -> bool:
    return bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3]


def _is_pt(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(type(c) is int for c in v)


def _no_dups_json(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate member")
        d[k] = v
    return d


def _digest_hex(d) -> str:
    return str(d).split(":")[-1]


class Window:
    """the region window in the release's local ENU frame (the frame, the conversion and the boundary come from the region alone)"""

    def __init__(self, region: dict, conv=None):
        import numpy as np
        import shapely
        from ...real import pipeline_real as PR
        try:
            self.conv = conv or PR.make_converter(region)
            self.frame = PR.region_frame(region, self.conv)
            b = [v / 1000.0 for v in region["bbox_mm"]]
            ts = np.linspace(0.0, 1.0, 64, endpoint=False)
            pts = ([(b[0] + t * (b[2] - b[0]), b[1]) for t in ts] + [(b[2], b[1] + t * (b[3] - b[1])) for t in ts]
                   + [(b[2] - t * (b[2] - b[0]), b[3]) for t in ts] + [(b[0], b[3] - t * (b[3] - b[1])) for t in ts])
            loc = self.frame.ecef_q_to_local(self.conv.to_ecef_q(np.array([[x, y, 0.0] for x, y in pts])))
            poly = shapely.Polygon(loc[:, :2])
            if not poly.is_valid or poly.area <= 0:
                raise ValueError("window polygon")
            self.poly = poly.buffer(WINDOW_TOL_M, join_style=2)
            shapely.prepare(self.poly)
        except Exception:
            raise PrivacyError("the region window cannot be placed in the release frame (coordinate conversion unavailable)") from None
        self.ident = {"name": region["name"], "bbox_mm": list(region["bbox_mm"]), "crs_epsg": region["crs_epsg"],
                      "vertical_epsg": region.get("vertical_epsg"), "profile": region.get("profile"), "frame": self.frame.digest}

    def contains_local(self, en) -> bool:
        """every row (e, n) of `en` (metres, local ENU) lies inside the window (+WINDOW_TOL_M)"""
        import numpy as np
        import shapely
        en = np.asarray(en, dtype=np.float64).reshape(-1, 2)
        if not len(en):
            return True
        if not np.isfinite(en).all():
            return False
        return bool(shapely.contains_xy(self.poly, en[:, 0], en[:, 1]).all())


def _only(d, allowed, what):
    if not isinstance(d, dict) or not set(d) <= set(allowed):
        raise PrivacyError(f"the visual product has an unexpected {what}")


# EDIT-31: z_rule is the compiler's rule LABEL, not free text: rule tokens joined by '+' (scene*.py, buildings_detail.py, kerbs.py),
# e.g. "lidar_roof_p70+step_lattice+osm_roof_shape_template" or "default_height(house)+step_lattice". EDIT-30's flat TEXT_RE refused the real
# labels that carry parentheses; widening the catch-all would also admit free text, so the label is parsed against a structure instead:
# <= ZRULE_MAX_TOKENS tokens of [A-Za-z0-9_] names (<= 48 chars, no digit run >= 6 = no OSM-id shape), the ONLY parametrised token is
# default_height(<OSM building=* value from the closed list below>), plus the one constant label the compiler writes with prose in it.
ZRULE_MAX_TOKENS = 8
ZRULE_NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_]{0,47}\Z")
ZRULE_CONSTANT = frozenset({"on_deck(>50% length over elevated BGT)"})        # scene.py: centreline on an elevated deck
ZRULE_PARAM = {"default_height": frozenset((             # OSM wiki building=* values (the compiler names the tag value it defaulted on)
    "yes apartments barracks bungalow cabin detached annexe dormitory farm ger hotel house houseboat residential semidetached_house static_caravan "
    "stilt_house terrace tree_house trullo commercial industrial kiosk office retail supermarket warehouse civic college fire_station government "
    "gatehouse hospital kindergarten museum public school toilets train_station transportation university barn conservatory cowshed farm_auxiliary "
    "greenhouse slurry_tank stable sty livestock grandstand pavilion riding_hall sports_hall stadium hangar hut carport garage garages parking "
    "digester service tech_cab transformer_tower water_tower storage_tank silo shed roof ruins construction bridge bunker church chapel mosque "
    "synagogue temple cathedral monastery shrine religious sports boathouse allotment_house").split())}
_ZRULE_DIGITS = re.compile(r"[0-9]{6}")


def zrule_ok(v) -> bool:
    if not isinstance(v, str) or len(v) > 120:
        return False
    if v == "" or v in ZRULE_CONSTANT:
        return True
    toks = v.split("+")
    if len(toks) > ZRULE_MAX_TOKENS:
        return False
    for t in toks:
        name, par, rest = t.partition("(")
        if not ZRULE_NAME_RE.match(name) or _ZRULE_DIGITS.search(t):
            return False
        if par and not (name in ZRULE_PARAM and rest.endswith(")") and rest[:-1] in ZRULE_PARAM[name]):
            return False
    return True


def _zrule(v):
    if not zrule_ok(v):
        raise PrivacyError("the visual product has an unexpected z_rule")
    return v


def _text(v, what="text"):
    if not (isinstance(v, str) and TEXT_RE.match(v)):
        raise PrivacyError(f"the visual product has an unexpected {what}")
    return v


def _closed_value(v, depth=0):
    """a material entry: numbers, bools and short vetted strings in lists/objects of bounded depth"""
    if depth > 4:
        raise PrivacyError("the visual product has an unexpected material")
    if isinstance(v, dict):
        for k, x in v.items():
            _text(k, "material")
            _closed_value(x, depth + 1)
    elif isinstance(v, list):
        if len(v) > 16:
            raise PrivacyError("the visual product has an unexpected material")
        for x in v:
            _closed_value(x, depth + 1)
    elif isinstance(v, str):
        _text(v, "material")
    elif not (isinstance(v, (bool, int, float)) or v is None):
        raise PrivacyError("the visual product has an unexpected material")


def check_glb(glb: bytes, table: dict, window: Window, deny, expected=None) -> None:
    """THE geometry gate. `table` = {feature_id: {class, kind, source, key}} of the checked feature table. The GLB is parsed against a
    closed vocabulary (anything unknown refuses it), every node ties 1:1 to a table row, the buffer is exactly the union of its
    accessors' views (no dark bytes), EVERY POSITION vertex is inside the window, each POSITION accessor's min/max equal the bytes, and
    (`expected`: the feature ids of the table rows that have geometry) the nodes are EXACTLY those rows: no node without a row, no
    renderable row without a node (EDIT-21 2)."""
    import numpy as np
    try:
        if len(glb) < 28 or glb[:4] != b"glTF":
            raise ValueError
        ver, total = struct.unpack("<II", glb[4:12])
        jn, jk = struct.unpack("<I4s", glb[12:20])
        if ver != 2 or total != len(glb) or jk != b"JSON":
            raise ValueError
        js = glb[20:20 + jn]
        bn, bk = struct.unpack("<I4s", glb[20 + jn:28 + jn])
        if bk != b"BIN\x00" or 28 + jn + bn != len(glb) or len(js) != jn:
            raise ValueError
        binary = glb[28 + jn:]
        doc = json.loads(js, object_pairs_hook=_no_dups_json)
    except (ValueError, struct.error):
        raise PrivacyError("the visual product is not a readable GLB") from None
    if deny.text_denied(js) or deny.obj_denied(doc):          # raw text AND decoded keys/values (escaped or non-ASCII spellings)
        raise PrivacyError("the visual product contains a denied feature")
    _only(doc, {"asset", "scene", "scenes", "nodes", "meshes", "materials", "accessors", "bufferViews", "buffers"}, "member")
    for k in ("asset", "scene", "scenes", "nodes", "meshes", "materials", "accessors", "bufferViews", "buffers"):
        if k not in doc:
            raise PrivacyError("the visual product is incomplete")
    nodes, meshes, mats, accs, views = doc["nodes"], doc["meshes"], doc["materials"], doc["accessors"], doc["bufferViews"]
    if not all(isinstance(x, list) for x in (nodes, meshes, mats, accs, views, doc["scenes"], doc["buffers"])):
        raise PrivacyError("the visual product has an unexpected shape")
    a = doc["asset"]
    _only(a, {"version", "generator", "extras"}, "asset")
    _text(a.get("generator", ""), "generator")
    ex = a.get("extras")
    _only(ex, {"o3e_frame", "o3e_axes", "o3e_max_error_mm", "o3e_line_offset_mm"}, "asset extras")
    if a.get("version") != "2.0" or ex.get("o3e_frame") != json.loads(json.dumps(window.frame.to_record())):
        raise PrivacyError("the visual product is not in the frame of this window")
    if ex.get("o3e_axes") != "glTF(x,y,z)=ENU(e,u,-n), metres" or any(type(ex.get(k)) is not int for k in ("o3e_max_error_mm", "o3e_line_offset_mm")):
        raise PrivacyError("the visual product has an unexpected asset record")
    if doc["scene"] != 0 or doc["scenes"] != [{"nodes": list(range(len(nodes)))}] or len(doc["buffers"]) != 1 \
            or doc["buffers"][0] != {"byteLength": len(binary)}:
        raise PrivacyError("the visual product has an unexpected scene or buffer")
    for m in mats:
        _only(m, {"name", "pbrMetallicRoughness", "doubleSided", "extras"}, "material")
        _closed_value(m)
    # views must tile the binary: every byte belongs to a referenced accessor or is zero padding
    ref_views = {}
    for i, ac in enumerate(accs):
        _only(ac, {"bufferView", "componentType", "count", "type", "min", "max"}, "accessor")
        for k in ("min", "max"):
            if k in ac and not (isinstance(ac[k], list) and len(ac[k]) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in ac[k])):
                raise PrivacyError("the visual product has an unexpected accessor")
        bv = ac.get("bufferView")
        if type(bv) is not int or not 0 <= bv < len(views) or bv in ref_views or type(ac.get("count")) is not int or ac["count"] < 1:
            raise PrivacyError("the visual product has an unexpected accessor")
        ref_views[bv] = i
    cursor = 0
    for i, v in enumerate(views):
        _only(v, {"buffer", "byteOffset", "byteLength", "target"}, "buffer view")
        if i not in ref_views or v.get("buffer") != 0 or type(v.get("byteOffset")) is not int or type(v.get("byteLength")) is not int \
                or v["byteOffset"] != cursor or v["byteLength"] < 1:
            raise PrivacyError("the visual product has an unexpected buffer view")
        end = v["byteOffset"] + v["byteLength"]
        pad = -end % 4
        if end + pad > len(binary) or any(binary[end:end + pad]):
            raise PrivacyError("the visual product has data outside its accessors")
        cursor = end + pad
    if cursor != len(binary):
        raise PrivacyError("the visual product has data outside its accessors")

    def data(ai, comp, typ, per, dtype):
        ac = accs[ai]
        v = views[ac["bufferView"]]
        if ac.get("componentType") != comp or ac.get("type") != typ or v["byteLength"] != ac["count"] * per * 4 or v["byteOffset"] % 4:
            raise PrivacyError("the visual product has an unexpected accessor")
        return np.frombuffer(binary, dtype, count=ac["count"] * per, offset=v["byteOffset"]).reshape(ac["count"], per) if per > 1 \
            else np.frombuffer(binary, dtype, count=ac["count"], offset=v["byteOffset"])

    used, seen_meshes, seen_ids, pos_acc = set(), set(), set(), set()
    for nd in nodes:
        _only(nd, {"name", "mesh", "extras"}, "node")
        ex = nd.get("extras")
        _only(ex, {"feature_id", "class", "kind", "material", "source", "key", "z_rule", "paint"}, "node extras")
        row = table.get(ex.get("feature_id"))
        mi = nd.get("mesh")
        if row is None or nd.get("name") != ex["feature_id"] or ex["feature_id"] in seen_ids or type(mi) is not int \
                or not 0 <= mi < len(meshes) or mi in seen_meshes or any(ex.get(k) != row[k] for k in ("class", "kind", "source", "key")):
            raise PrivacyError("the visual product has a node that is not a feature of the checked release")
        if key_hit(deny, ex["key"]):
            raise PrivacyError("the visual product contains a denied feature")
        seen_ids.add(ex["feature_id"])
        seen_meshes.add(mi)
        if "material" in ex:
            _text(ex["material"], "material")
        if "z_rule" in ex:
            _zrule(ex["z_rule"])
        if "paint" in ex:
            _only(ex["paint"], {"walls", "roof", "surface"}, "paint")
            for x in ex["paint"].values():
                if x is not None:
                    _text(x, "paint")
        mesh = meshes[mi]
        _only(mesh, {"name", "primitives"}, "mesh")
        if mesh.get("name") != ex["feature_id"] or not isinstance(mesh.get("primitives"), list) or not mesh["primitives"]:
            raise PrivacyError("the visual product has an unexpected mesh")
        for pr in mesh["primitives"]:
            _only(pr, {"attributes", "indices", "material", "mode"}, "primitive")
            at = pr.get("attributes")
            _only(at, {"POSITION", "NORMAL"}, "attribute")
            if "POSITION" not in at or pr.get("mode") not in (3, 4) or type(pr.get("material")) is not int or not 0 <= pr["material"] < len(mats):
                raise PrivacyError("the visual product has an unexpected primitive")
            for idx in list(at.values()) + ([pr["indices"]] if "indices" in pr else []):
                if type(idx) is not int or not 0 <= idx < len(accs):
                    raise PrivacyError("the visual product has an unexpected accessor reference")
                used.add(idx)
            pos_acc.add(at["POSITION"])
            pos = data(at["POSITION"], 5126, "VEC3", 3, "<f4")
            if not np.isfinite(pos).all() or not window.contains_local(np.stack([pos[:, 0], -pos[:, 2]], axis=1).astype(np.float64)):
                raise PrivacyError("the visual product has geometry outside the window")
            pac = accs[at["POSITION"]]                     # the declared bounds ARE the bytes (a viewer frames the scene by them)
            if "min" not in pac or "max" not in pac or not np.array_equal(np.asarray(pac["min"], np.float64).astype("<f4"), pos.min(axis=0)) \
                    or not np.array_equal(np.asarray(pac["max"], np.float64).astype("<f4"), pos.max(axis=0)):
                raise PrivacyError("the visual product declares bounds that its vertices do not have")
            if "NORMAL" in at:
                nrm = data(at["NORMAL"], 5126, "VEC3", 3, "<f4")
                if len(nrm) != len(pos) or not np.isfinite(nrm).all():
                    raise PrivacyError("the visual product has an unexpected normal accessor")
            if pr["mode"] == 4:
                if "indices" not in pr:
                    raise PrivacyError("the visual product has an unexpected primitive")
                ix = data(pr["indices"], 5125, "SCALAR", 1, "<u4")
                if len(ix) % 3 or (len(ix) and int(ix.max()) >= len(pos)):
                    raise PrivacyError("the visual product has an unexpected index accessor")
            elif "indices" in pr:
                raise PrivacyError("the visual product has an unexpected primitive")
    if len(seen_meshes) != len(meshes):
        raise PrivacyError("the visual product has meshes no node uses")
    if expected is not None and seen_ids != set(expected):
        raise PrivacyError("the visual product does not hold exactly the features of the checked release")
    for i, ac in enumerate(accs):                          # only POSITION accessors carry bounds
        if i not in pos_acc and ("min" in ac or "max" in ac):
            raise PrivacyError("the visual product has an unexpected accessor")
    # an unreferenced accessor is allowed only as a leftover index list (the painted split keeps the unsplit one); its values must be indices
    maxpos = max((accs[i]["count"] for i in used), default=0)
    for i in sorted(set(range(len(accs))) - used):
        ix = data(i, 5125, "SCALAR", 1, "<u4")
        if len(ix) and int(ix.max()) >= maxpos:
            raise PrivacyError("the visual product has accessors no node uses")


PACKAGE = ("manifest.json", "features.arrow", "visual.glb")      # EDIT-21 2: THE shareable package of a release. The session reads, verifies,
#   serves and retains exactly these files and nothing else of a release directory (companion products, the job's store, the ops report with
#   `generated`, ledgers and caches are never read by the editor and never retained).


class Verified:
    """what one successful check of one release produced: the listed features, the two product byte strings (read once) and an identity
    digest of the (window, inputs, release) triple. Immutable by use; a compile job gets its OWN, the startup one is never replaced."""

    def __init__(self, name, feats, glb, arrow, digest):
        self.name, self.features, self.glb, self.arrow, self.digest = name, feats, glb, arrow, digest


def _frozen_record(rec):
    return json.loads(json.dumps(rec))


class Seal:
    """the sealed public window of one editor session: built once from the region, the denylist and the data root; every release the
    session will ever serve (the startup one and each compile job's) must pass a check against it. EDIT-21 5: after `bind_startup` the
    seal never changes; each check returns its own `Verified` (separate release identities)."""

    def __init__(self, region: dict, region_bytes: bytes, data_root, deny, window: Window | None = None):
        from ...real import sources
        from ...real import pipeline_real as PR
        self.region, self.deny, self.data_root = region, deny, Path(data_root)
        if not deny.window_clear(region["bbox_mm"]):                                 # R1
            raise PrivacyError("not a public-window release: the region window reaches the private-zone buffer; compile a smaller "
                               "window that excludes it and serve that")
        self.window = window or Window(region)
        self.ops_names = {n for n, s in region["inputs"].items() if s.get("kind") == "ops"}
        self.inputs = {}
        for n, s in sorted(region["inputs"].items()):
            if s.get("kind") == "ops":
                continue
            try:
                f = sources.open_input(n, s, self.data_root)
            except Exception:
                raise PrivacyError("an input of the region cannot be verified against its pin") from None
            self.inputs[n] = {"digest": f.digest, "source_id": f.source_id}
        try:                                                   # the derived-product inputs (markings, bridge records) are inputs too
            self.derived = self._derived_view(PR._derived_section(region, self.data_root))
        except Exception:
            raise PrivacyError("a derived-product input of the region cannot be verified against its pin") from None
        self.region_sha = hashlib.sha256(region_bytes).hexdigest()
        self._startup = None

    @staticmethod
    def _derived_view(sec) -> dict:
        """identity of the derived-product inputs: options and (name, source id, digest) of every input file; NOT the builder code digest
        (a release built by another version of the same pinned inputs is still the release of this window)"""
        if not isinstance(sec, dict):
            raise ValueError
        return {p: {"options": v.get("options"), "inputs": sorted((i["name"], i["source_id"], i["digest"]) for i in v["inputs"])} for p, v in sec.items()}

    def bind_startup(self, name: str) -> None:
        if self._startup is not None:
            raise PrivacyError("the startup release is already bound")
        self._startup = name

    def check_startup(self, rel, layer_sha: str | None = None) -> Verified:
        """the CURRENT release at start. Its ops inputs, if any, must be the layer this session starts with (already gated)."""
        ops = {n: (layer_sha, None) for n in self.ops_names} if layer_sha else {}
        return self._check(rel, None, ops, optional=True)

    def check_job(self, rel, name: str, layer_sha: str, sidecar_digest: str) -> Verified:
        """a compile job's release: built from the window's inputs plus EXACTLY the checked layer (bytes and acquisition sidecar)"""
        return self._check(rel, name, {"ops": (layer_sha, sidecar_digest)}, optional=False)

    def check_release(self, rel, ops_sha: str | None = None, name: str | None = None):      # compatibility shim for callers that want the old tuple
        v = self._check(rel, name, {"ops": (ops_sha, None)} if ops_sha else {}, optional=ops_sha is None)
        return v.features, v.glb, v.arrow

    def _check(self, rel, name, ops: dict, optional: bool) -> Verified:
        """the release as the editor will serve it (R1-R3). The package files are read ONCE. Fails closed with a fixed message."""
        import numpy as np
        from .. import api
        from ... import product_formats as pf
        rel, w = Path(rel), self.window
        try:
            from ... import canon
            from ...workspace import RELEASE_NAME_RE
            mbytes = (rel / "manifest.json").read_bytes()
            m = RELEASE_NAME_RE.fullmatch(name or rel.name)
            if not m or canon.hex_of(canon.digest_bytes(mbytes)) != m.group(1):
                raise PrivacyError("the release manifest does not match its name")
            manifest = json.loads(mbytes, object_pairs_hook=_no_dups_json)
            if self.deny.text_denied(mbytes) or self.deny.obj_denied(manifest):
                raise PrivacyError("not a public-window release: it contains a denied feature")
            arrow = (rel / "features.arrow").read_bytes()
            glb = (rel / "visual.glb").read_bytes()
            prods = manifest["products"]
            for pname, raw in (("features.arrow", arrow), ("visual.glb", glb)):
                if hashlib.sha256(raw).hexdigest() != _digest_hex(prods[pname]["digest"]):
                    raise PrivacyError("a product of the release does not match its manifest digest")
            cfg = manifest["config"]
            idn = w.ident
            fr = manifest.get("frame") or {}
            if manifest.get("region") != idn["name"] or list(cfg.get("bbox_mm")) != idn["bbox_mm"] or cfg.get("crs_epsg") != idn["crs_epsg"] \
                    or cfg.get("vertical_epsg") != idn["vertical_epsg"] or cfg.get("profile") != idn["profile"] \
                    or fr.get("digest") != idn["frame"] or fr.get("record") != _frozen_record(w.frame.to_record()) \
                    or cfg.get("coordinate_conversion") != w.conv.record:
                raise PrivacyError("the release is not the release of this window (name, bbox, CRS, vertical datum, profile or frame differ)")
            got_derived = cfg.get("derived_products") or {}
            if self._derived_view(got_derived) != self.derived:
                raise PrivacyError("the release was built from other derived-product inputs than this window pins")
            ins = manifest["inputs"]
            names = [i["name"] for i in ins]
            if len(set(names)) != len(names):                       # the dependency record must be unambiguous
                raise PrivacyError("the release records one input name more than once")
            have = {i["name"]: i for i in ins}
            for n, want in self.inputs.items():
                h = have.get(n)
                if h is None or h.get("digest") != want["digest"] or h.get("source_id") != want["source_id"]:
                    raise PrivacyError("the release was built from other inputs than this window pins")
            extra = set(have) - set(self.inputs)
            if (not optional and extra != set(ops)) or (optional and not extra <= set(ops)):
                raise PrivacyError("the release was built from other inputs than this window pins")
            for n in extra:
                dg, sc = ops[n]
                if dg is None or have[n].get("digest") != "sha256:" + dg or (sc is not None and have[n].get("sidecar") != sc):
                    raise PrivacyError("the release was not built from the checked layer")
            parsed = pf.read_features_arrow(arrow)
            recs = parsed["features"]
            if parsed.get("frame_record") != _frozen_record(w.frame.to_record()):
                raise PrivacyError("the feature table is not in the frame of this window")
        except PrivacyError:
            raise
        except Exception:
            raise PrivacyError("the release cannot be checked (unreadable or unexpected manifest or feature table)") from None
        table, expected = {}, set()
        for r in recs:
            ks = [k for _, k in r["external_keys"]]
            meta = {k: v for k, v in r.items() if k not in ("positions_q", "triangles")}
            if any(key_hit(self.deny, k) for k in ks) or self.deny.obj_denied(meta):
                raise PrivacyError("not a public-window release: it contains a denied feature")
            try:
                local = w.frame.ecef_q_to_local(np.asarray(r["positions_q"], dtype=np.int64))
            except Exception:
                raise PrivacyError("a feature of the release lies outside the window") from None
            if not w.contains_local(local[:, :2]):
                raise PrivacyError("a feature of the release lies outside the region window")
            if len(local):
                expected.add(r["feature_id"])
                if not r["external_keys"]:
                    raise PrivacyError("the release has a renderable feature without a source key")
            if r["external_keys"]:
                table[r["feature_id"]] = {"class": r["class"], "kind": r["kind"], "source": r["external_keys"][0][0], "key": r["external_keys"][0][1]}
        try:
            feats = api.list_features(rel, self.region, self.data_root, _arrow=arrow)
        except Exception:
            raise PrivacyError("the release features cannot be listed") from None
        bb = self.region["bbox_mm"]
        for f in feats["features"]:
            if key_hit(self.deny, f["key"]) or key_hit(self.deny, f.get("veg_key", "")):
                raise PrivacyError("not a public-window release: it contains a denied feature")
            g = f.get("geom")
            pts = [g["fp"]] if g else []
            if "at" in f:
                pts.append(f["at"])
            if any(not _is_pt(p) or not _in_bbox(p, bb) for p in pts):
                raise PrivacyError("a feature of the release lies outside the region window")
            # a second, independent test of R1 on the actual content (exact zone distance), cheap and in this one function
            if (g and self.deny.bbox_denied(g["bbox"])) or ("at" in f and self.deny.point_denied(*f["at"])):
                raise PrivacyError("not a public-window release: it contains a feature inside the private-zone buffer")
        check_glb(glb, table, w, self.deny, expected)
        rname = (name or rel.name)
        dg = hashlib.sha256(json.dumps({"window": w.ident, "inputs": self.inputs, "derived": self.derived, "region": self.region_sha, "release": rname,
                                        "products": {k: _digest_hex(prods[k]["digest"]) for k in ("features.arrow", "visual.glb")}},
                                       sort_keys=True).encode()).hexdigest()
        return Verified(rname, feats, glb, arrow, dg)

    @property
    def digest(self) -> str:
        """the identity of the SESSION's seal: window, inputs, region file and the startup release bound at start (never changes)"""
        return hashlib.sha256(json.dumps({"window": self.window.ident, "inputs": self.inputs, "derived": self.derived, "region": self.region_sha,
                                          "release": self._startup}, sort_keys=True).encode()).hexdigest()

    # ---- R4: the layer as ONE document ---------------------------------------------------------------------------------
    def check_layer(self, header: dict, ops: list) -> None:
        """called on every read, on the postimage of every write and on the compile snapshot. Typed integers only (nothing here does
        arithmetic on a value that was not checked to be an int), window bounds, then ONE denied-token scan of the canonical bytes."""
        if not isinstance(header, dict) or not isinstance(ops, list) or header.get("coords") != "region_mm" or header.get("region") != self.region.get("name"):
            raise PrivacyError("the layer must be in region millimetres and for this region")
        bb = self.region["bbox_mm"]
        for op in ops:
            if not isinstance(op, dict):
                raise PrivacyError("the layer holds an op that is not an object")
            for kind, v in _op_points(op):
                if kind == "pt":
                    if not _is_pt(v):
                        raise PrivacyError(GENERIC_REFUSAL)
                    if not _in_bbox(v, bb):
                        raise OutsideWindow("a position is outside the region")
                else:
                    if not (isinstance(v, list) and len(v) == 4 and all(type(c) is int for c in v)):
                        raise PrivacyError(GENERIC_REFUSAL)
                    if not (_in_bbox(v[:2], bb) and _in_bbox(v[2:], bb)):
                        raise OutsideWindow("a position is outside the region")
            if op.get("op") == "terrain.sculpt":                     # TERRAIN-3: the stroke's support + margin (outward-rounded integer box) vs the zones
                from .. import sculpt as SC
                from ...real import terrain as T
                if SC.check_op(op):
                    raise PrivacyError(GENERIC_REFUSAL)
                P = self.region.get("params") or {}
                if self.deny.bbox_denied(SC.private_box_mm(op, int(P.get("drape_cell_mm", SC.DEFAULT_CELL_MM)), T.sculpt_reach_mm(P))):
                    raise PrivacyError(GENERIC_REFUSAL)
        try:
            text = S.canonical_bytes(S.Document(header, ops))
        except Exception:
            raise PrivacyError(GENERIC_REFUSAL) from None
        if self.deny.text_denied(text) or self.deny.obj_denied(header) or self.deny.obj_denied(ops):     # raw text AND decoded keys/values
            raise PrivacyError(GENERIC_REFUSAL)

    def keep(self, key, x_mm=None, y_mm=None) -> bool:
        """a source record may take part in binding only if its key is allowed and (when it has a position) it lies in the window"""
        if key_hit(self.deny, key):
            return False
        if x_mm is not None and y_mm is not None:
            bb = self.region["bbox_mm"]
            return bb[0] <= x_mm <= bb[2] and bb[1] <= y_mm <= bb[3]
        return True

    # ---- R5: egress ---------------------------------------------------------------------------------------------------
    def egress(self, body: bytes) -> bytes:
        """every response body: raw text and (it is JSON) every decoded key and value; a hit is one generic refusal"""
        if self.deny.text_denied(body):
            raise PrivacyError(GENERIC_REFUSAL)
        try:
            if self.deny.obj_denied(json.loads(body)):
                raise PrivacyError(GENERIC_REFUSAL)
        except ValueError:
            pass
        return body


def _op_points(op):
    t = op.get("target")
    if isinstance(t, dict) and "fp" in t:
        yield "pt", t["fp"]
    if "at" in op:
        yield "pt", op["at"]
    if op.get("op") == "terrain.sculpt":
        p = op.get("path")
        if not isinstance(p, list):
            yield "pt", None
        else:
            for q in p:
                yield "pt", q
    a = op.get("area")
    if isinstance(a, dict) and "bbox" in a:
        yield "bb", a["bbox"]
    g = op.get("geom")
    if g is not None:
        if not isinstance(g, dict):
            yield "pt", None
            return
        rings = [g.get("ring")]
        h = g.get("holes")
        if h is not None:
            if not isinstance(h, list):
                yield "pt", None
                return
            rings += h
        for ring in rings:
            if not isinstance(ring, list):
                yield "pt", None
                return
            for p in ring:
                yield "pt", p


def safe_problems(problems) -> list:
    """diagnostics for the browser: code and op id (only when it is a well-formed id), message chosen by CODE (static text); a code
    outside the vetted set gets the generic one. Candidate lists, rebound keys, paths and source text never pass."""
    out = []
    for p in problems or []:
        c = p.get("code") if isinstance(p, dict) else None
        oid = p.get("op") if isinstance(p, dict) else None
        out.append({"code": c if c in SAFE_COMPILE_CODES else "OPS_BAD_VALUE", "op": oid if isinstance(oid, str) and S.ID_RE.match(oid) else None,
                    "message": SAFE_MSG.get(c, "the check did not pass")})
    return out


def scrub_check(res: dict) -> dict:
    """a successful /api/check result for the browser: entries keep only vetted fields (candidate lists dropped), skipped problems by code"""
    b = res.get("binding")
    if not isinstance(b, dict):
        return res
    keep = ("op", "status", "key", "old_key", "feature_key", "distance_mm", "edited", "generated", "warning", "note")
    return dict(res, binding={"entries": [{k: v for k, v in e.items() if k in keep} for e in b.get("entries", [])],
                              "skipped": safe_problems(b.get("skipped"))})


PREVIEW_STATUS = ("roof", "flat", "error")
PREVIEW_REASONS = ("invalid_footprint", "shape_flat", "rise_below_0.3m", "footprint_not_rectangular_enough")


def typed_preview(res: dict, bbox_mm) -> dict:
    """the roof preview as a typed record: vetted keys, integer arrays, vertices inside the window, reason from a fixed list"""
    if not isinstance(res, dict) or res.get("status") not in PREVIEW_STATUS:
        raise PrivacyError(GENERIC_REFUSAL)
    reason = res.get("reason")
    out = {"status": res["status"]}
    if reason is not None:
        r = str(reason)
        out["reason"] = r if r in PREVIEW_REASONS else ("the roof model was refused" if res["status"] == "error" else "shell_check_failed")
    for k in ("eave_mm", "ridge_mm"):
        if k in res:
            if type(res[k]) is not int:
                raise PrivacyError(GENERIC_REFUSAL)
            out[k] = res[k]
    for k in ("rule", "template"):
        if res.get(k) is not None:
            out[k] = _text(res[k], k)
    if "V" in res:
        V, T = res["V"], res.get("T", [])
        if not (isinstance(V, list) and isinstance(T, list) and all(isinstance(v, list) and len(v) == 3 and all(type(c) is int for c in v) for v in V)
                and all(isinstance(t, list) and len(t) == 3 and all(type(c) is int and 0 <= c < len(V) for c in t) for t in T)):
            raise PrivacyError(GENERIC_REFUSAL)
        if any(not _in_bbox(v[:2], bbox_mm) for v in V):
            raise PrivacyError(GENERIC_REFUSAL)
        out["V"], out["T"] = V, T
    return out
