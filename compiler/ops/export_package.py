"""EDIT-25: the shareable PACKAGE of a release, BUILT from a closed projection and scanned as a whole (research/places/edit25/DESIGN.md).

Scope rule (owner decision, item 33d): the live editor session is not a sharing boundary; sharing goes through a fresh CLOSED package that
is built, not filtered, and only that package is privacy-scanned. THE ONE builder is `build_package`; THE ONE scanner is `scan_package`
(the builder runs it on its own output, the CLI runs it again on the bytes it wrote, a reader can run it on any package directory).

A package holds exactly three files and nothing else:
  manifest.json   o3e.package/1: an ALLOWLISTED projection (region identity, frame, products digests, input identity, tool versions). No scene
                  report, no companion product references, no ledger, no ops layer.
  features.arrow  regenerated CANONICALLY from the decoded records (schema + field metadata are the product_formats ones; an unexpected
                  schema, field or batch metadata entry in the SOURCE is refused, never carried); source-id provenance attributes dropped.
  visual.glb      verified by privacy.check_glb (closed vocabulary, 1:1 with the table, every vertex in the window) plus an EXACT float64
                  accessor-bound check (check_glb narrows declared bounds to float32).
Every string of the package is scanned after NFKC + removal of format/control characters + full Unicode case folding; the denylist is folded
identically (straße == strasse). OSM-shaped identifiers (way/N, node/N, relation/N) may appear only as external keys of features that are IN the
package. Nothing from the denylist or a denied record appears in a message."""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
import unicodedata
from pathlib import Path

from .. import canon
from .. import product_formats as pf
from . import safeio
from .ui import privacy

PACKAGE_SCHEMA, PACKAGE_VERSION = "o3e.package", 1
FILES = ("manifest.json", "features.arrow", "visual.glb")
MANIFEST_KEYS = {"schema", "schema_version", "region", "bbox_mm", "crs_epsg", "vertical_epsg", "profile", "frame", "compiler", "builders",
                 "inputs", "products"}
INPUT_KEYS = {"name", "source_id", "licence_id", "digest"}
# attributes that carry SOURCE identifiers (provenance of a feature, not its content): never shared. coastline_ways lists OSM ways (EDIT-23 1);
# the others list source records that took part in a feature's construction.
DROP_ATTRS = frozenset({"coastline_ways", "corridor_v1", "removed_on_structures", "nvdb_portal_structures", "bag3d_part_ids"})
ID_TOKEN = re.compile(r"(?<![a-z0-9_])((?:way|node|relation)/[0-9]+)(?![a-z0-9_])")
SAFE_TEXT = re.compile(r"[A-Za-z0-9_.:+ /#~@|-]{0,200}\Z")
CAP = 1 << 31


class Refused(privacy.PrivacyError):
    """the package cannot be built or does not pass the scan; the message is fixed text (never data)"""


# ---- the text rule: NFKC + full case fold, applied identically to the denylist and to every scanned string -------------------------------
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s))
    s = "".join(c for c in s if unicodedata.category(c) not in ("Cf", "Cc") or c in "\n\t ")
    return unicodedata.normalize("NFKC", s.casefold())


class FoldedDenylist(privacy.Denylist):
    """the pinned denylist with the ONE folding text rule of this module (key, text and decoded-object tests). privacy.check_glb takes it
    as `deny`, so the GLB is scanned by the same rule."""

    @classmethod
    def of(cls, d):
        return d if isinstance(d, cls) else cls(d.keys, d.discs, d.polys, d.crs)

    def _forms(self):
        out = set()
        for k in self.keys:
            out.add(fold(k))
            out.add(fold(k[5:]) if k.startswith("tree:") else fold("tree:" + k))
        return {f for f in out if f}

    def token_re(self):
        forms = sorted(self._forms(), key=len, reverse=True)
        return re.compile("(?<![a-z0-9_])(?:" + "|".join(re.escape(k) for k in forms) + ")(?![a-z0-9_])") if forms else None

    def key_denied(self, key: str) -> bool:
        return fold(key) in self._forms()

    def text_denied(self, text) -> bool:
        rx = self.token_re()
        if rx is None:
            return False
        if isinstance(text, (bytes, bytearray)):
            raw = bytes(text)
            text = raw.decode("utf-8", "replace")
            if "\\" in text:
                try:
                    if self.obj_denied(json.loads(raw)):
                        return True
                except (ValueError, RecursionError):
                    pass
        return rx.search(fold(text)) is not None

    def obj_denied(self, obj, depth=0) -> bool:
        rx = self.token_re()
        if rx is None:
            return False
        if depth > 64:
            return True
        if isinstance(obj, str):
            return rx.search(fold(obj)) is not None
        if isinstance(obj, dict):
            return any(self.obj_denied(k, depth + 1) or self.obj_denied(v, depth + 1) for k, v in obj.items())
        if isinstance(obj, (list, tuple)):
            return any(self.obj_denied(v, depth + 1) for v in obj)
        return False


def _strings(obj, depth=0):
    if depth > 64:
        raise Refused("the package has absurd nesting")
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k, depth + 1)
            yield from _strings(v, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v, depth + 1)


def _no_dups(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate member")
        d[k] = v
    return d


def _read(dirp: Path, name: str) -> bytes:
    try:
        fd = os.open(dirp / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        return safeio.read_regular_fd(fd, CAP, False)
    except OSError:
        raise Refused("a file of the release or package is missing, unreadable, or not a regular file") from None


# ---- Arrow: approved metadata only ------------------------------------------------------------------------------------------------------
def arrow_metadata_problem(data: bytes, frame_record: dict) -> str | None:
    """None if the Arrow IPC file carries EXACTLY the approved schema, schema metadata, field metadata and no batch custom metadata (what
    product_formats.features_arrow writes); else a fixed description. `product_formats` accepts extra metadata (the reader only requires
    the o3e.* keys it knows), so this is the check that closes it."""
    import pyarrow as pa
    try:
        rd = pa.ipc.open_file(pa.py_buffer(data))
        ref = pa.ipc.open_file(pa.py_buffer(pf.features_arrow([], frame_record))).schema
    except (pa.ArrowException, OSError, ValueError):
        return "the feature table is not a readable Arrow file"
    if dict(rd.schema.metadata or {}) != dict(ref.metadata or {}):
        return "the feature table carries schema metadata other than the approved set"
    if not rd.schema.equals(ref, check_metadata=True):
        return "the feature table carries field metadata or a layout other than the approved one"
    for i in range(rd.num_record_batches):
        _, cm = rd.get_batch_with_custom_metadata(i)
        if cm is not None:
            return "the feature table carries batch metadata"
    return None


def canonical_arrow(parsed: dict, drop=frozenset()) -> bytes:
    """the Arrow bytes regenerated from decoded records (attributes in `drop` removed)"""
    blobs = []
    for f in parsed["features"]:
        r = json.loads(pf.feature_record_bytes(f))
        r["attributes"] = [[k, v] for k, v in r["attributes"] if k not in drop]
        blobs.append(canon.canonical_bytes(r))
    return pf.features_arrow(blobs, parsed["frame_record"])


# ---- GLB: exact bounds (float64) ------------------------------------------------------------------------------------------------------------
def exact_bounds_problem(glb: bytes) -> str | None:
    """privacy.check_glb compares declared min/max after narrowing them to float32; here the declared JSON numbers must EQUAL the float64 of
    the float32 vertex extremes bit for bit (the writer emits float(float32)). Structure was already verified by check_glb."""
    import struct
    import numpy as np
    jn = struct.unpack("<I", glb[12:16])[0]
    doc = json.loads(glb[20:20 + jn])
    binary = glb[28 + jn:]
    for ac in doc["accessors"]:
        if "min" not in ac and "max" not in ac:
            continue
        v = doc["bufferViews"][ac["bufferView"]]
        pos = np.frombuffer(binary, "<f4", count=ac["count"] * 3, offset=v["byteOffset"]).reshape(-1, 3)
        for k, ext in (("min", pos.min(axis=0)), ("max", pos.max(axis=0))):
            if k not in ac or not np.array_equal(np.asarray(ac[k], dtype=np.float64), ext.astype(np.float64)):
                return "the visual product declares bounds that are not exactly its vertex extremes"
    return None


# ---- the scanner ------------------------------------------------------------------------------------------------------------------------------
def _manifest_check(m, window, deny, non_ops_inputs, files) -> None:
    if not isinstance(m, dict) or set(m) != MANIFEST_KEYS:
        raise Refused("the package manifest is not the closed projection")
    idn = window.ident
    if m["schema"] != PACKAGE_SCHEMA or m["schema_version"] != PACKAGE_VERSION or m["region"] != idn["name"] \
            or m["bbox_mm"] != idn["bbox_mm"] or m["crs_epsg"] != idn["crs_epsg"] or m["vertical_epsg"] != idn["vertical_epsg"] \
            or m["profile"] != idn["profile"] or m["frame"] != {"digest": idn["frame"], "record": json.loads(json.dumps(window.frame.to_record()))}:
        raise Refused("the package is not the package of this window")
    for k in ("compiler",):
        if not (isinstance(m[k], str) and SAFE_TEXT.match(m[k])):
            raise Refused("the package manifest has an unexpected tool record")
    if not (isinstance(m["builders"], dict) and all(isinstance(k, str) and SAFE_TEXT.match(k) and isinstance(v, str) and SAFE_TEXT.match(v)
                                                      for k, v in m["builders"].items())):
        raise Refused("the package manifest has an unexpected tool record")
    names = []
    for i in m["inputs"] if isinstance(m["inputs"], list) else [None]:
        if not (isinstance(i, dict) and set(i) == INPUT_KEYS and all(isinstance(v, str) and SAFE_TEXT.match(v) for v in i.values())):
            raise Refused("the package manifest has an unexpected input record")
        names.append(i["name"])
    if len(set(names)) != len(names) or (non_ops_inputs is not None and not set(names) <= non_ops_inputs):
        raise Refused("the package manifest names an input the region does not have")
    pr = m["products"]
    if not (isinstance(pr, dict) and set(pr) == {"features.arrow", "visual.glb"}):
        raise Refused("the package manifest has an unexpected product list")
    for n, e in pr.items():
        if not (isinstance(e, dict) and set(e) == {"sha256", "size"} and e["sha256"] == hashlib.sha256(files[n]).hexdigest()
                and e["size"] == len(files[n])):
            raise Refused("a product of the package does not match its manifest entry")


def scan_package(files: dict, region: dict, deny, window=None, ops_names=None) -> dict:
    """THE package scan. `files` = {name: bytes} of exactly the three package files. Raises Refused; returns {"features": n, "sha256": id}.
    Everything is judged from the package bytes alone (plus the region and the denylist): a package passes or fails on its own."""
    import numpy as np
    deny = FoldedDenylist.of(deny)
    if set(files) != set(FILES):
        raise Refused("a package is exactly manifest.json, features.arrow and visual.glb")
    if not deny.window_clear(region["bbox_mm"]):
        raise Refused("not a public-window package: the region window reaches the private-zone buffer")
    w = window or privacy.Window(region)
    non_ops = {n for n, s in region["inputs"].items() if s.get("kind") != "ops"}
    try:
        manifest = json.loads(files["manifest.json"], object_pairs_hook=_no_dups)
    except ValueError:
        raise Refused("the package manifest is not valid JSON") from None
    _manifest_check(manifest, w, deny, non_ops, files)
    if deny.text_denied(files["manifest.json"]) or deny.obj_denied(manifest):
        raise Refused("the package contains a denied feature")
    arrow = files["features.arrow"]
    try:
        parsed = pf.read_features_arrow(arrow)
    except Exception:
        raise Refused("the feature table is not a readable o3e.features table") from None
    fr = json.loads(json.dumps(w.frame.to_record()))
    if parsed["frame_record"] != fr:
        raise Refused("the feature table is not in the frame of this window")
    prob = arrow_metadata_problem(arrow, fr)
    if prob:
        raise Refused(prob)
    if canonical_arrow(parsed) != arrow:
        raise Refused("the feature table is not in canonical form")
    own = {fold(k) for f in parsed["features"] for _, k in f["external_keys"]}
    table, expected = {}, set()
    for r in parsed["features"]:
        meta = {k: v for k, v in r.items() if k not in ("positions_q", "triangles")}
        if any(k in DROP_ATTRS for k, _ in r["attributes"]):
            raise Refused("the feature table carries source-identifier provenance")
        if deny.obj_denied(meta) or any(privacy.key_hit(deny, k) for _, k in r["external_keys"]):
            raise Refused("the package contains a denied feature")
        for s in _strings({k: v for k, v in meta.items() if k != "external_keys"}):
            for tok in ID_TOKEN.findall(fold(s)):
                if tok not in own:
                    raise Refused("the feature table names a source record that is not a feature of the package")
        try:
            local = w.frame.ecef_q_to_local(np.asarray(r["positions_q"], dtype=np.int64))
        except Exception:
            raise Refused("a feature of the package lies outside the window") from None
        if not w.contains_local(local[:, :2]):
            raise Refused("a feature of the package lies outside the region window")
        if len(local):
            expected.add(r["feature_id"])
            if not r["external_keys"]:
                raise Refused("the package has a renderable feature without a source key")
        if r["external_keys"]:
            table[r["feature_id"]] = {"class": r["class"], "kind": r["kind"], "source": r["external_keys"][0][0], "key": r["external_keys"][0][1]}
    try:
        privacy.check_glb(files["visual.glb"], table, w, deny, expected)
    except privacy.PrivacyError as e:
        raise Refused(str(e)) from None
    prob = exact_bounds_problem(files["visual.glb"])
    if prob:
        raise Refused(prob)
    return {"features": len(parsed["features"]), "sha256": hashlib.sha256(files["manifest.json"]).hexdigest()}


# ---- the builder ------------------------------------------------------------------------------------------------------------------------------
def build_package(release_dir, region: dict, deny, window=None) -> dict:
    """{name: bytes} of the package of the release in `release_dir` (a compile result of `region`); the output has passed `scan_package`.
    The SOURCE release is not scanned as a whole (it is not shared): it must be the release of this window, carry products that equal their
    manifest digests and approved Arrow metadata; everything shared is rebuilt from decoded records."""
    deny = FoldedDenylist.of(deny)
    rel = Path(release_dir)
    if not deny.window_clear(region["bbox_mm"]):
        raise Refused("not a public-window release: the region window reaches the private-zone buffer")
    w = window or privacy.Window(region)
    from ..workspace import RELEASE_NAME_RE
    mbytes = _read(rel, "manifest.json")
    m = RELEASE_NAME_RE.fullmatch(rel.name)
    if not m or canon.hex_of(canon.digest_bytes(mbytes)) != m.group(1):
        raise Refused("the release manifest does not match its name")
    try:
        sm = json.loads(mbytes, object_pairs_hook=_no_dups)
        arrow, glb = _read(rel, "features.arrow"), _read(rel, "visual.glb")
        for n, raw in (("features.arrow", arrow), ("visual.glb", glb)):
            if hashlib.sha256(raw).hexdigest() != str(sm["products"][n]["digest"]).split(":")[-1]:
                raise Refused("a product of the release does not match its manifest digest")
        cfg, idn, fr = sm["config"], w.ident, sm.get("frame") or {}
        if sm.get("region") != idn["name"] or list(cfg.get("bbox_mm")) != idn["bbox_mm"] or cfg.get("crs_epsg") != idn["crs_epsg"] \
                or cfg.get("vertical_epsg") != idn["vertical_epsg"] or cfg.get("profile") != idn["profile"] or fr.get("digest") != idn["frame"] \
                or fr.get("record") != json.loads(json.dumps(w.frame.to_record())) or cfg.get("coordinate_conversion") != w.conv.record:
            raise Refused("the release is not the release of this window (name, bbox, CRS, vertical datum, profile or frame differ)")
        ops = {n for n, s in region["inputs"].items() if s.get("kind") == "ops"}
        inputs = [{k: i[k] for k in sorted(INPUT_KEYS)} for i in sm["inputs"] if i["name"] not in ops]
        parsed = pf.read_features_arrow(arrow)
        builders = {k: v for k, v in sm["builders"].items() if k in ("features", "visual")}
        compiler = sm["compiler"]
    except Refused:
        raise
    except Exception:
        raise Refused("the release cannot be read (unreadable or unexpected manifest, feature table or key)") from None
    fr = json.loads(json.dumps(w.frame.to_record()))
    if parsed["frame_record"] != fr:
        raise Refused("the feature table is not in the frame of this window")
    prob = arrow_metadata_problem(arrow, fr)
    if prob:
        raise Refused(prob)
    if canonical_arrow(parsed) != arrow:
        raise Refused("the feature table of the release is not in canonical form")
    new_arrow = canonical_arrow(parsed, DROP_ATTRS)
    files = {"features.arrow": new_arrow, "visual.glb": glb}
    proj = {"schema": PACKAGE_SCHEMA, "schema_version": PACKAGE_VERSION, "region": idn["name"], "bbox_mm": idn["bbox_mm"],
            "crs_epsg": idn["crs_epsg"], "vertical_epsg": idn["vertical_epsg"], "profile": idn["profile"],
            "frame": {"digest": idn["frame"], "record": fr}, "compiler": compiler, "builders": builders, "inputs": inputs,
            "products": {n: {"sha256": hashlib.sha256(files[n]).hexdigest(), "size": len(files[n])} for n in ("features.arrow", "visual.glb")}}
    files["manifest.json"] = json.dumps(proj, sort_keys=True, separators=(",", ":")).encode()
    scan_package(files, region, deny, w)
    return {n: files[n] for n in FILES}


def read_package(path) -> dict:
    p = Path(path)
    try:
        names = set(os.listdir(p))
    except OSError:
        raise Refused("the package directory cannot be read") from None
    if names != set(FILES):
        raise Refused("a package directory holds exactly manifest.json, features.arrow and visual.glb")
    return {n: _read(p, n) for n in FILES}


def verify_package(path, region: dict, deny) -> dict:
    """scan a package directory as it is on disk"""
    return scan_package(read_package(path), region, deny)


def write_package(files: dict, dest) -> Path:
    """create the NEW directory `dest` holding the package: written under a hidden temporary name in the same parent, then renamed (an
    interrupted write leaves no directory under the final name). Refuses an existing destination."""
    dest = Path(os.path.abspath(dest))
    pfd = safeio.open_dir(dest.parent)
    try:
        safeio._check_name(dest.name)
        try:
            os.stat(dest.name, dir_fd=pfd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise Refused("the package destination already exists")
        tmp = f".{dest.name}.{secrets.token_hex(8)}.tmp"
        tfd = safeio.mkdir_excl(pfd, tmp)
        try:
            try:
                for n in FILES:
                    safeio.write_in_dir(tfd, n, files[n])
            finally:
                os.close(tfd)
            os.rename(tmp, dest.name, src_dir_fd=pfd, dst_dir_fd=pfd)
            os.fsync(pfd)
        except BaseException:
            shutil.rmtree(tmp, dir_fd=pfd, ignore_errors=True)
            raise
    finally:
        os.close(pfd)
    return dest


def export(region_path, build_dir, dest, data_root, denylist_path=None) -> dict:
    """CURRENT release of `build_dir` -> package directory `dest`: build, write, re-read the bytes written and scan them again. A package that
    does not pass is removed. -> {"package", "sha256" (of the package manifest), "features"}"""
    from ..build import current_release
    region_raw = Path(region_path).read_bytes()
    region = json.loads(region_raw)
    dpath = Path(denylist_path) if denylist_path else Path(data_root) / "private" / "denylist.json"
    deny = FoldedDenylist.of(privacy.Denylist.load(dpath, int(region["crs_epsg"])))
    rel = current_release(build_dir)
    files = build_package(rel, region, deny)
    out = write_package(files, dest)
    try:
        info = verify_package(out, region, deny)
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)
        raise
    return {"package": str(out), **info}
