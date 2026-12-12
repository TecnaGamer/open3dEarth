"""Ingestion adapters for real sources (AHN4 DTM, BGT, NWB, 3D BAG).

Each adapter reads ONE declared input (verified against its acquisition sidecar sha256) and returns normalized,
2D source records (RD New metres, heights m NAP where present) with a Provenance record. They never assign feature
IDs, never decide ownership and never invent heights; that is done in scene.py where every inferred value is labelled.

Lifecycle filtering (BGT, BAG-derived): a record is CURRENT iff eind_registratie is null/absent AND status is in
CURRENT_STATUS. Several versions of one lokaal_id may be present (history); after filtering exactly one must remain
(otherwise AdapterError, no silent pick).
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import shape

from ..adapters import AdapterError
from ..observations import Provenance, ProvenanceError

ADAPTER_VERSIONS = {"raster": "ahn-dtm@1", "bgt": "bgt-ogc@1", "nwb": "nwb-ogc@1", "3dbag": "3dbag-cityjson@1",
                    # M1-b (Norway profile, sources_no.py)
                    "hoydedata": "hoydedata-wcs@1", "nvdb_obj": "nvdb-vegobjekt@1", "nvdb_seg": "nvdb-vegnett@1",
                    "osm": "osm-overpass@1",
                    # M2-a: derived observation sidecar (PC-1 deck fits), consumed as data; never recomputed here
                    "deck_obs": "deck-fit-sidecar@1",
                    # M3-V: derived vegetation/pole observation document (compiler/real/assets/canopy.py)
                    "veg_obs": "vegetation-sidecar@1",
                    # M3-V2: BGT / OSM point objects (trees, lamps, benches, signs), read by assets/instances.py only
                    "furn_obs": "furniture-points@1",
                    # PLACE-2 (generic profile, scene_osm.py): a bare-earth DEM GeoTIFF read by load_dtm, and a derived
                    # lidar surface raster (max z of unclassified returns, compiler/real/places/derive.py)
                    "dem": "dem-geotiff@1", "lidar_surface": "lidar-surface-raster@1",
                    # KERB-1: derived curb-edge document (compiler/real/places/kerb_measure.py), read by kerb_osm.py
                    "kerb_obs": "kerb-obs-document@1",
                    # PIER-1: derived pier deck / quay band document (compiler/real/places/shore_measure.py)
                    "shore_obs": "shore-obs-document@1"}
# EDIT-3: local op layer (compiler/ops, research/places/edit3/DESIGN.md). Deliberately NOT in ADAPTER_VERSIONS: that table is
# written into every manifest, and a region without an ops input must keep its release hash.
EXTRA_ADAPTERS = {"ops": "ops-document@1"}
# Kinds whose payload digest MUST also be pinned in the region JSON (derived sidecars: the region declares exactly which
# derived document it was validated against; a regenerated sidecar is a new input, never silently picked up).
PINNED_KINDS = {"deck_obs", "veg_obs", "furn_obs", "lidar_surface", "kerb_obs", "shore_obs", "ops"}
BGT_CURRENT_STATUS = {"bestaand"}
BAG3D_CURRENT_STATUS = {"Pand in gebruik", "Pand in gebruik (niet ingemeten)", "Verbouwing pand",
                        "Bouw gestart", "Sloopvergunning verleend"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


@dataclass
class InputFile:
    name: str
    path: Path
    source_id: str
    kind: str
    digest: str
    size: int
    sidecar: dict
    sidecar_digest: str = ""   # sha256 of the acquisition sidecar bytes (bound into scene key and manifest, review-2 J)
    raw: bytes | None = None   # EDIT-3: kind "ops" only: the ONE read of the file; hash and parse use these same bytes

    def provenance(self, vintage: str | None = None, steps: tuple = ()) -> Provenance:
        s = self.sidecar
        return Provenance(source_id=self.source_id,
                          source_version=f"{s.get('source_version') or 'unversioned'}; {self.digest}",
                          vintage=vintage or s.get("source_version") or "unknown",
                          retrieved=s.get("retrieval_time_utc", "unknown"),
                          licence_id=terms_registry().licence_for_source(self.source_id), attribution=s["attribution"],
                          processing=(ADAPTER_VERSIONS.get(self.kind) or EXTRA_ADAPTERS[self.kind],) + tuple(steps),
                          terms=terms_registry().terms_for_source(self.source_id))


_TERMS = {}


def terms_registry():
    """The versioned terms registry (compiler/terms/registry.json); every real input must resolve to one record."""
    if "r" not in _TERMS:
        from ..terms import TermsRegistry
        _TERMS["r"] = TermsRegistry.load()
    return _TERMS["r"]


def check_sidecar_licence(name: str, source_id: str, sidecar_licence: str):
    """The provenance licence is the terms record's SPDX id (never sidecar free text). The acquisition sidecar's
    licence label must agree: equal to the record's licence_id, or listed verbatim in the record's
    `sidecar_licence_ids` (a reviewed mapping of a free-text label). Sources covered by no record pass here and fail
    later in the terms gate (UNKNOWN_TERMS)."""
    reg = terms_registry()
    cover = reg.covering(source_id)
    if len(cover) != 1:
        return
    rec = reg.records[cover[0]]
    if sidecar_licence != rec["licence_id"] and sidecar_licence not in rec.get("sidecar_licence_ids", []):
        raise AdapterError(f"input {name}: sidecar licence {sidecar_licence!r} does not match terms record "
                           f"{cover[0]} ({rec['licence_id']}) and is not a registered sidecar label")


class SnapshotRoot(type(Path())):
    """EDIT-3 INPUT SNAPSHOT: the data root of ONE compile. It is a Path (every consumer keeps working) that also carries
    the compile's snapshot: the ops file and its acquisition sidecar are read ONCE, on first use, and every later
    open_input of the same input (scene key, builders, provenance) returns that one InputFile. The lifetime is the object
    (one compile); there is no module-level state, so concurrent compiles cannot clear or share each other's snapshot."""
    def __init__(self, *args, snap=None):
        super().__init__(*args)
        self.snap = {} if snap is None else snap

    def with_segments(self, *segments):                    # derived paths are plain paths
        return type(Path())(*segments)


def _read_contained(root: Path, rel: str, cap: int) -> bytes:
    """Read root/rel without ever following a symlink inside rel: every component is opened with O_NOFOLLOW relative to the
    directory descriptor of its parent, so there is no check-then-open gap (a symlink swapped in later fails the open)."""
    parts = Path(rel).parts
    if not parts or Path(rel).is_absolute() or ".." in parts or "." in parts:
        raise AdapterError(f"{rel}: must be a relative path inside the data root (no '..')")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for k, part in enumerate(parts):
            last = k == len(parts) - 1
            nfd = os.open(part, os.O_RDONLY | os.O_NOFOLLOW | (os.O_NONBLOCK if last else os.O_DIRECTORY), dir_fd=fd)
            os.close(fd)
            fd = nfd
        from ..ops import safeio
        owned, fd = fd, -1                                              # read_regular_fd owns (and closes) the descriptor
        return safeio.read_regular_fd(owned, cap, True)                 # the ONE reader: regular file, nlink 1, size before read
    finally:
        if fd >= 0:
            os.close(fd)


def open_input(name: str, spec: dict, data_root: Path) -> InputFile:
    if spec.get("kind") == "ops" and isinstance(data_root, SnapshotRoot):
        key = (name, json.dumps(spec, sort_keys=True))
        if key not in data_root.snap:
            data_root.snap[key] = _open_input(name, spec, data_root)
        return data_root.snap[key]
    return _open_input(name, spec, data_root)


def _open_input(name: str, spec: dict, data_root: Path) -> InputFile:
    p = Path(data_root) / spec["path"]
    side = p.with_name(p.name + ".provenance.json")
    if not p.exists():
        raise AdapterError(f"input {name}: missing file {p}")
    if not side.exists():
        raise AdapterError(f"input {name}: missing provenance sidecar {side}")
    raw = None
    if spec["kind"] == "ops":                    # EDIT-3: O_NOFOLLOW contained reads, size cap, ONE read per file (hash == parsed)
        cap = 8 << 20
        try:
            side_bytes = _read_contained(Path(data_root), spec["path"] + ".provenance.json", cap)
            raw = _read_contained(Path(data_root), spec["path"], cap)
        except OSError as e:
            raise AdapterError(f"input {name}: an ops layer and its sidecar must be regular files inside the data root "
                               f"(no symlinks, relative path): {e.strerror or e}") from None
        if len(raw) > cap or len(side_bytes) > cap:
            raise AdapterError(f"input {name}: ops file or sidecar is above the {cap} byte limit")
    else:
        side_bytes = side.read_bytes()
    sc = json.loads(side_bytes)
    for k in ("licence_id", "attribution", "sha256"):
        if not sc.get(k):
            raise AdapterError(f"input {name}: sidecar lacks {k}")
    if spec["kind"] == "ops":
        d = "sha256:" + hashlib.sha256(raw).hexdigest()
    else:
        d = sha256_file(p)
    if d != "sha256:" + sc["sha256"]:
        raise AdapterError(f"input {name}: sha256 {d} does not match acquisition sidecar {sc['sha256']}")
    pin = spec.get("sha256")
    if spec["kind"] in PINNED_KINDS and not pin:
        raise AdapterError(f"input {name}: kind {spec['kind']} requires a sha256 pinned in the region JSON")
    if pin and d != (pin if pin.startswith("sha256:") else "sha256:" + pin):
        raise AdapterError(f"input {name}: sha256 {d} does not match the region pin {pin}")
    check_sidecar_licence(name, spec["source_id"], sc["licence_id"])
    try:
        terms_registry().check_product(spec["source_id"], d, f"input {name}")
    except ProvenanceError as e:
        raise AdapterError(str(e)) from None
    return InputFile(name, p, spec["source_id"], spec["kind"], d, len(raw) if raw is not None else p.stat().st_size, sc,
                     "sha256:" + hashlib.sha256(side_bytes).hexdigest(), raw)


# ---- vector records ------------------------------------------------------------------------------------------------
@dataclass
class VectorRecord:
    key: str                       # source-scoped external key (lokaal_id, wvk_id, BAG id)
    geom: object                   # shapely geometry, RD New metres (2D)
    level: int                     # BGT relatieveHoogteligging (0 if absent)
    props: dict                    # selected normalized attributes (str/int only)
    vintage: str


@dataclass
class LoadReport:
    total: int = 0
    kept: int = 0
    dropped_ended: int = 0
    dropped_status: int = 0
    dropped_outside: int = 0
    dropped_empty: int = 0
    notes: list = field(default_factory=list)

    def to_record(self) -> dict:
        return {"total": self.total, "kept": self.kept, "dropped_ended": self.dropped_ended,
                "dropped_status": self.dropped_status, "dropped_outside": self.dropped_outside,
                "dropped_empty": self.dropped_empty, "notes": list(self.notes)}


def _str(v):
    return "" if v is None else str(v)


def is_current_bgt(props: dict) -> tuple:
    """(current?, reason). Ended registration or a non-current status means a historic/planned version."""
    if props.get("eind_registratie") not in (None, ""):
        return False, "ended"
    if props.get("termination_date") not in (None, ""):
        return False, "ended"
    if props.get("status") not in BGT_CURRENT_STATUS:
        return False, "status"
    return True, ""


BGT_KEEP = ("functie", "fysiek_voorkomen", "type", "plus_type", "type_overbruggingsdeel", "bag_pnd",
            "overbrugging_is_beweegbaar", "hoort_bij_typeoverbrugging", "bronhouder")


def load_bgt(inp: InputFile, bbox) -> tuple:
    """BGT collection -> [VectorRecord] clipped to bbox (RD metres), current versions only."""
    doc = json.loads(inp.path.read_bytes())
    if doc.get("crs_epsg") not in (28992, "28992", None):
        raise AdapterError(f"{inp.name}: unexpected CRS {doc.get('crs_epsg')}")
    box = shapely.box(*bbox)
    rep = LoadReport()
    out = {}
    for f in doc["features"]:
        rep.total += 1
        p = f["properties"]
        ok, why = is_current_bgt(p)
        if not ok:
            if why == "ended":
                rep.dropped_ended += 1
            else:
                rep.dropped_status += 1
            continue
        if not f.get("geometry"):
            rep.dropped_empty += 1
            continue
        g = shapely.make_valid(shape(f["geometry"]))
        g = shapely.intersection(g, box)
        if g.is_empty:
            rep.dropped_outside += 1
            continue
        key = p["lokaal_id"]
        if key in out:
            raise AdapterError(f"{inp.name}: two current versions of {key} (history not resolvable)")
        props = {k: _str(p.get(k)) for k in BGT_KEEP if k in p}
        lvl = p.get("relatieve_hoogteligging")
        out[key] = VectorRecord(key, g, int(lvl) if lvl is not None else 0, props, _str(p.get("tijdstip_registratie")))
        rep.kept += 1
    return [out[k] for k in sorted(out)], rep


def load_nwb(inp: InputFile, bbox) -> tuple:
    doc = json.loads(inp.path.read_bytes())
    box = shapely.box(*bbox)
    rep = LoadReport()
    out = {}
    for f in doc["features"]:
        rep.total += 1
        p = f["properties"]
        g = shapely.intersection(shape(f["geometry"]), box)
        if g.is_empty:
            rep.dropped_outside += 1
            continue
        key = str(p["wvk_id"])
        if key in out:
            raise AdapterError(f"{inp.name}: duplicate wvk_id {key}")
        rh = p.get("rel_hoogte")
        props = {"stt_naam": _str(p.get("stt_naam")), "alt_naam": _str(p.get("alt_naam")), "bst_code": _str(p.get("bst_code")),
                 "rijrichtng": _str(p.get("rijrichtng")), "wegbehsrt": _str(p.get("wegbehsrt")),
                 "rel_hoogte": "" if rh is None else str(rh), "jte_id_beg": _str(p.get("jte_id_beg")),
                 "jte_id_end": _str(p.get("jte_id_end")), "geobron_nm": _str(p.get("geobron_nm"))}
        out[key] = VectorRecord(key, g, int(rh) if rh is not None else 0, props, _str(p.get("wvk_begdat")))
        rep.kept += 1
    rep.notes.append("rel_hoogte null treated as level 0 (NWB has no explicit bridge/tunnel flag read here)")
    return [out[k] for k in sorted(out)], rep


@dataclass
class BuildingHeights:
    bag_id: str          # 16-digit BAG pand id
    h_ground_mm: int     # b3_h_maaiveld (m NAP) -> mm
    h_roof70_mm: int     # b3_h_dak_70p (m NAP) -> mm
    h_roofmax_mm: int
    status: str
    extrusion: str


def load_3dbag(inp: InputFile) -> tuple:
    """3D BAG CityJSON pages -> {bag_id: BuildingHeights}. Heights are 3D BAG attributes (derived by 3D BAG from AHN
    point clouds), absolute m NAP. Geometry is not used in M1-a (footprints come from BGT)."""
    rep = LoadReport()
    out = {}
    for line in inp.path.read_text().splitlines():
        if not line.strip():
            continue
        page = json.loads(line)
        for feat in page.get("features", []):
            for oid, o in feat["CityObjects"].items():
                if o.get("type") != "Building":
                    continue
                rep.total += 1
                a = o.get("attributes", {})
                if a.get("eindregistratie") not in (None, ""):
                    rep.dropped_ended += 1
                    continue
                if a.get("status") not in BAG3D_CURRENT_STATUS:
                    rep.dropped_status += 1
                    continue
                bag = oid.rsplit(".", 1)[-1]
                vals = [a.get(k) for k in ("b3_h_maaiveld", "b3_h_dak_70p", "b3_h_dak_max")]
                if any(v is None for v in vals):
                    rep.dropped_empty += 1
                    continue
                mm = [int(round(float(v) * 1000.0)) for v in vals]
                rec = BuildingHeights(bag, mm[0], mm[1], mm[2], _str(a.get("status")), _str(a.get("b3_extrusie")))
                if bag in out and out[bag] != rec:
                    raise AdapterError(f"{inp.name}: conflicting duplicates for {bag}")
                out[bag] = rec
                rep.kept += 1
    return dict(sorted(out.items())), rep


# ---- raster --------------------------------------------------------------------------------------------------------
@dataclass
class DTM:
    z: np.ndarray            # (rows, cols) float64 m NAP, NaN = nodata; row 0 = north
    x0: float                # west edge (m RD)
    y1: float                # north edge
    res: float               # cell size (m)
    nodata_share_permille: int


def load_dtm(inp: InputFile, bbox, epsg: int = 28992) -> DTM:
    import rasterio
    with rasterio.open(inp.path) as ds:
        if ds.crs is None or ds.crs.to_epsg() != epsg:
            raise AdapterError(f"{inp.name}: CRS must be EPSG:{epsg}")
        t = ds.transform
        if t.b != 0 or t.d != 0 or t.a != -t.e:
            raise AdapterError(f"{inp.name}: rotated or non-square raster")
        a = ds.read(1).astype(np.float64)
        nd = ds.nodata
    if nd is not None:
        a[a == np.float64(np.float32(nd))] = np.nan
    a[~np.isfinite(a)] = np.nan
    a[(a < -100) | (a > 1000)] = np.nan
    if (t.c, t.f) != (bbox[0], bbox[3]):
        raise AdapterError(f"{inp.name}: raster origin {(t.c, t.f)} != bbox corner {(bbox[0], bbox[3])}")
    share = int(round(1000.0 * np.isnan(a).sum() / a.size))
    return DTM(a, float(t.c), float(t.f), float(t.a), share)
