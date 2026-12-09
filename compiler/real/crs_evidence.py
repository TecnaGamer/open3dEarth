"""The one rule for what an elevation input of a `generic` region is (DESIGN_PLACE2.md 3.5; DEMO-REV4 finding 1).

Horizontal CRS, vertical datum, geoid model and survey identity are each established from the file's own metadata or
from a declaration in the region JSON that names the file's sha256. Nothing is taken from overlap of coordinates, from
a path or from free text, and anything that cannot be established is refused.

  * a statement in the file is never overruled. The single exception is a horizontal REALIZATION relabel listed in
    REALIZATIONS (same projection, generic datum label -> the realization), which the declaration must make explicitly
    by naming both the code the file states (file_crs_epsg) and the region code (crs_epsg);
  * where the file is silent the declaration must state the value;
  * a value the declaration states must equal the region's;
  * survey identity is in no file this project reads, so it is always declared;
  * `basis` records why the declarer believes it (required, never authorizes anything by itself).
"""
from __future__ import annotations

import re

from ..adapters import AdapterError

# (code a file states) -> (region code): NAD83 / UTM zone NN (EPSG:269NN) -> NAD83(2011) / UTM zone NN, zones 10..19
REALIZATIONS = {(26900 + z, 6329 + z) for z in range(10, 20)}
DECLARATION_KEYS = {"sha256", "survey", "crs_epsg", "file_crs_epsg", "vertical_epsg", "geoid", "basis", "product",
                    "acquisition", "derived_from"}
_GEOID = re.compile(r"geoid[ _-]?(\d{2}[a-z]?)", re.I)


def wanted(region: dict) -> dict:
    """What the region requires of every elevation input."""
    from . import geodesy
    for k in ("crs_epsg", "vertical_epsg", "survey"):
        if not region.get(k):
            raise AdapterError(f"region {region.get('name')}: {k} is required to verify elevation inputs")
    m = _GEOID.search(geodesy.profile_for_region(region))
    return {"crs_epsg": int(region["crs_epsg"]), "vertical_epsg": int(region["vertical_epsg"]),
            "geoid": "GEOID" + m.group(1).upper() if m else None, "survey": region["survey"]}


def _code(crs, what: str):
    """EPSG code of a CRS, only if its definition really is that code's (a WKT can carry a wrong AUTHORITY)."""
    import pyproj
    code = crs.to_epsg()
    if code is None or not crs.equals(pyproj.CRS.from_epsg(code), ignore_axis_order=True):
        raise AdapterError(f"{what}: the CRS stated in the file ({crs.name!r}) is not a registered definition")
    return code


def crs_statements(wkt: str | None, what: str) -> dict:
    """What a file says: {"h": EPSG or None, "v": EPSG or None, "geoid": str or None}."""
    out = {"h": None, "v": None, "geoid": None}
    if not wkt:
        return out
    import pyproj
    try:
        crs = pyproj.CRS.from_wkt(wkt)
    except pyproj.exceptions.CRSError as e:
        raise AdapterError(f"{what}: unreadable CRS metadata: {e}") from None
    subs = list(crs.sub_crs_list) if crs.is_compound else [crs]
    h = subs[0].source_crs if subs[0].is_bound else subs[0]
    if len(subs) == 1 and len(h.axis_info) == 3:
        raise AdapterError(f"{what}: the file states ellipsoidal heights ({h.name!r}), not the region's vertical datum")
    if len(subs) > 2:
        raise AdapterError(f"{what}: horizontal CRS and vertical datum cannot be told apart")
    try:
        out["h"] = _code(h, what)
    except AdapterError as e:
        raise AdapterError(f"{e} (horizontal)") from None
    if len(subs) == 2:
        v = subs[1].source_crs if subs[1].is_bound else subs[1]
        try:
            out["v"] = _code(v, what)
        except AdapterError as e:
            raise AdapterError(f"{e} (vertical)") from None
    geoids = {"GEOID" + g.upper() for g in _GEOID.findall(wkt)}
    if len(geoids) > 1:
        raise AdapterError(f"{what}: the file names several geoid models {sorted(geoids)}")
    out["geoid"] = geoids.pop() if geoids else None
    return out


def establish(what: str, sha256: str, stated: dict, decl, want: dict) -> dict:
    """-> {item: [value, "file" | "declared" | "declared realization"]}; AdapterError if anything is unproven."""
    def no(msg):
        raise AdapterError(f"{what}: {msg}")
    if not isinstance(decl, dict):
        no("no checksum-bound declaration (survey identity, CRS and vertical datum are never assumed)")
    if set(decl) - DECLARATION_KEYS:
        no(f"unknown declaration keys {sorted(set(decl) - DECLARATION_KEYS)}")
    if str(decl.get("sha256", "")).removeprefix("sha256:") != sha256.removeprefix("sha256:"):
        no(f"the declaration is for sha256 {decl.get('sha256')!r}, the file is {sha256}")
    if not str(decl.get("basis", "")).strip():
        no("the declaration gives no basis")
    if decl.get("survey") != want["survey"]:
        no(f"survey identity: declared {decl.get('survey')!r}, region {want['survey']!r}")
    for k in ("crs_epsg", "vertical_epsg", "geoid"):
        if k in decl and decl[k] != want[k]:
            no(f"declared {k} {decl[k]!r} differs from the region's {want[k]!r}")
    if "file_crs_epsg" in decl and decl["file_crs_epsg"] != stated["h"]:
        no(f"horizontal CRS: declaration says the file states EPSG:{decl['file_crs_epsg']}, it states {stated['h']}")
    out = {"survey": [want["survey"], "declared"]}
    for item, key, label in (("h", "crs_epsg", "horizontal CRS"), ("v", "vertical_epsg", "vertical datum"),
                             ("geoid", "geoid", "geoid model")):
        have, need = stated[item], want[key]
        if need is None:
            continue
        if have is None:
            if decl.get(key) != need:
                no(f"{label}: not stated by the file and not declared")
            out[key] = [need, "declared"]
        elif have == need:
            out[key] = [need, "file"]
        elif item == "h" and (have, need) in REALIZATIONS and decl.get("file_crs_epsg") == have \
                and decl.get("crs_epsg") == need:
            out[key] = [need, "declared realization"]
        else:
            no(f"{label}: the file states {have}, the region needs {need}")
    return out


# inputs of a generic region whose coordinates or heights are used as the region's
ELEVATION_INPUTS = ("dtm", "lidar_surface", "veg_obs", "kerb_obs",     # kerb_obs: KERB-1 (lidar curb edges)
                    "shore_obs")                                        # shore_obs: PIER-1 (deck / quay band)


def verify_input(region: dict, name: str, inp) -> dict:
    """Verify one opened compile input (sources.InputFile) against its declaration in the region JSON."""
    decl = region["inputs"][name].get("declaration")
    wkt = None
    if inp.path.suffix.lower() in (".tif", ".tiff"):
        import rasterio
        with rasterio.open(inp.path) as ds:
            wkt = ds.crs.to_wkt() if ds.crs else None
    rec = establish(f"input {name}", inp.digest, crs_statements(wkt, f"input {name}"), decl, wanted(region))
    ups = inp.sidecar.get("inputs")
    if ups:                                   # a derived product: bound to the declared source files it came from
        sources_ = region.get("source_declarations", {})
        got = {k: v.get("sha256") for k, v in ups.items()}
        if decl.get("derived_from") != got or any(sources_.get(k, {}).get("sha256") != v for k, v in got.items()):
            raise AdapterError(f"input {name}: derived_from does not match the sidecar's inputs and the region's "
                               "source_declarations")
    return rec
