"""Ingestion adapters for the Norway profile (TASK M1-b): NVDB vegobjekter (Bru 60, Tunnelløp 67), NVDB vegnett
segments, Hoydedata DTM/DOM (via sources.load_dtm), OpenStreetMap Overpass JSON (buildings, highways, water).

Same contract as sources.py: each adapter reads ONE declared, sidecar-verified input and returns normalized source
records in the region CRS (EPSG:25833 metres; heights NN2000 where the source has them). Adapters never assign IDs,
never decide ownership and never invent geometry: NVDB centreline XYZ is returned as observed; widths/heights are
attributes. Buffering, Z rules and classification happen in scene_no.py where every inferred value is labelled.

Lifecycle: NVDB records with a `sluttdato` (ended version) are dropped; duplicated keys with different content are an
AdapterError (no silent pick). NVDB Z sentinels (<= -1000 m, seen as -999999 elsewhere in Bergen per DATA-3) make a
record unusable (dropped, counted). OSM has no lifecycle in this extract (snapshot at osm_base timestamp).
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import shapely
from shapely import wkt as shp_wkt

from ..adapters import AdapterError
from .sources import LoadReport, _str

Z_SENTINEL = -1000.0
NVDB_SRID = 5973          # ETRS89 / UTM 33N + NN2000 height


@dataclass
class NvdbObject:
    key: str                  # NVDB vegobjekt id
    type_id: int
    line: np.ndarray          # (n,3) observed centreline (whole object; may extend beyond the bbox)
    props: dict               # normalized egenskaper (str/int only; lengths in mm)
    refs: tuple               # ((veglenkesekvensid, start, end), ...) linear references
    vintage: str


@dataclass
class NvdbSegment:
    key: str                  # segment `referanse` (vlsid-veglenke-segment)
    line: np.ndarray          # (n,3)
    props: dict
    refs: tuple               # own reference + superstedfesting reference
    vintage: str


def _mm(v):
    return int(round(float(v) * 1000.0))


def _line_xyz(geom: dict, what: str) -> np.ndarray:
    if int(geom.get("srid", 0)) != NVDB_SRID:
        raise AdapterError(f"{what}: srid {geom.get('srid')} != {NVDB_SRID}")
    g = shp_wkt.loads(geom["wkt"])
    if g.geom_type != "LineString" or not g.has_z:
        return None
    return shapely.get_coordinates(g, include_z=True)


EGENSKAP_KEEP = {"Navn": "name", "Brukategori": "bru_kategori", "Byggverkstype": "byggverkstype", "Status": "status",
                 "Kategori": "kategori", "Tunnelprofil": "tunnelprofil", "Type tunnelløp": "type_tunnellop",
                 "Byggeår": "byggeaar", "Åpningsår": "aapningsaar", "Materialtype": "materialtype",
                 "Brutusnummer": "brutusnummer"}
EGENSKAP_MM = {"Bredde": "bredde_mm", "Høyde": "hoyde_mm", "Lengde": "lengde_mm", "Lengste spenn": "lengste_spenn_mm"}


def load_nvdb_objects(inp, bbox) -> tuple:
    doc = json.loads(inp.path.read_bytes())
    box = shapely.box(*bbox)
    rep = LoadReport()
    out = {}
    for o in doc["objekter"]:
        rep.total += 1
        md = o.get("metadata", {})
        if md.get("sluttdato") not in (None, ""):
            rep.dropped_ended += 1
            continue
        line = _line_xyz(o["geometri"], f"{inp.name} {o['id']}")
        if line is None or len(line) < 2:
            rep.dropped_empty += 1
            continue
        if (line[:, 2] <= Z_SENTINEL).any():
            rep.dropped_empty += 1
            rep.notes.append(f"{o['id']}: Z sentinel, dropped")
            continue
        if not shapely.intersects(shapely.linestrings(line[:, :2]), box):
            rep.dropped_outside += 1
            continue
        props = {}
        for e in o.get("egenskaper", []):
            n, v = e.get("navn"), e.get("verdi")
            if v is None:
                continue
            if n in EGENSKAP_KEEP:
                props[EGENSKAP_KEEP[n]] = _str(v).strip()
            elif n in EGENSKAP_MM:
                props[EGENSKAP_MM[n]] = _mm(v)
        sted = [s for s in o.get("lokasjon", {}).get("stedfestinger", []) if s.get("type", "Linje") == "Linje"]
        refs = tuple(sorted((int(s["veglenkesekvensid"]), float(s["startposisjon"]), float(s["sluttposisjon"]))
                            for s in sted))
        lanes = sorted({str(k) for s in sted for k in (s.get("kjørefelt") or [])})
        if lanes:
            props["kjorefelt"] = ",".join(lanes)
        rec = NvdbObject(str(o["id"]), int(md.get("type", {}).get("id", doc.get("vegobjekttype", 0))), line, props,
                         refs, f"{md.get('startdato', '')} v{md.get('versjon', '')}")
        if rec.key in out:
            a = out[rec.key]
            if (a.props, a.refs, a.line.tolist()) != (rec.props, rec.refs, rec.line.tolist()):
                raise AdapterError(f"{inp.name}: conflicting duplicates of NVDB object {rec.key}")
            continue
        out[rec.key] = rec
        rep.kept += 1
    return [out[k] for k in sorted(out, key=int)], rep


def load_nvdb_segments(inp, bbox) -> tuple:
    doc = json.loads(inp.path.read_bytes())
    box = shapely.box(*bbox)
    rep = LoadReport()
    out = {}
    for s in doc["objekter"]:
        rep.total += 1
        if s.get("metadata", {}).get("sluttdato") not in (None, ""):
            rep.dropped_ended += 1
            continue
        line = _line_xyz(s["geometri"], f"{inp.name} {s.get('referanse')}")
        if line is None or len(line) < 2:
            rep.dropped_empty += 1
            continue
        if not shapely.intersects(shapely.linestrings(line[:, :2]), box):
            rep.dropped_outside += 1
            continue
        refs = [(int(s["veglenkesekvensid"]), float(s["startposisjon"]), float(s["sluttposisjon"]))]
        sp = s.get("superstedfesting")
        if sp:
            refs.append((int(sp["veglenkesekvensid"]), float(sp["startposisjon"]), float(sp["sluttposisjon"])))
        vr = s.get("vegsystemreferanse", {})
        props = {"type_veg": _str(s.get("typeVeg")), "detaljniva": _str(s.get("detaljnivå")),
                 "segment_type": _str(s.get("type")), "lanes": len(s.get("feltoversikt") or []),
                 "felt": ",".join(s.get("feltoversikt") or []), "vegsystemreferanse": _str(vr.get("kortform")),
                 "adresse": _str((s.get("adresse") or {}).get("navn")),
                 "z_sentinel": int(bool((line[:, 2] <= Z_SENTINEL).any()))}
        rec = NvdbSegment(_str(s["referanse"]), line, props, tuple(refs), _str(s.get("metadata", {}).get("startdato")))
        if rec.key in out:
            a = out[rec.key]
            if (a.props, a.refs, a.line.tolist()) != (rec.props, rec.refs, rec.line.tolist()):
                raise AdapterError(f"{inp.name}: conflicting duplicates of segment {rec.key}")
            continue
        out[rec.key] = rec
        rep.kept += 1
    return [out[k] for k in sorted(out)], rep


def refs_overlap(a: tuple, b: tuple) -> bool:
    """True if two linear-reference sets share a veglenkesekvens interval of positive length."""
    for va, sa, ea in a:
        for vb, sb, eb in b:
            if va == vb and min(ea, eb) - max(sa, sb) > 1e-9:
                return True
    return False


# ---- OpenStreetMap (Overpass JSON, `out body geom`) -------------------------------------------------------------------
@dataclass
class OsmRecord:
    key: str                  # "way/<id>" | "relation/<id>"
    geom: object              # shapely geometry in the region CRS (2D), clipped to the bbox
    tags: dict


class LonLatToRegion:
    """WGS 84 lon/lat -> region CRS through geodesy.Wgs84ToRegion (the one transformation module). PROJ treats
    WGS 84 -> ETRS89 as a null/ballpark transformation (sub-metre offset in 2026, ESTIMATE ~0.9 m); recorded in the
    report, not hidden."""
    def __init__(self, epsg: int):
        from .geodesy import Wgs84ToRegion
        self.t = Wgs84ToRegion(epsg)
        self.description = self.t.description

    def __call__(self, pts: list) -> np.ndarray:
        lon = np.array([p["lon"] for p in pts], np.float64)
        lat = np.array([p["lat"] for p in pts], np.float64)
        x, y = self.t(lon, lat)
        return np.column_stack([x, y])


def _ring_poly(xy):
    if len(xy) < 4 or not np.allclose(xy[0], xy[-1]):
        return None
    p = shapely.make_valid(shapely.polygons(xy))
    polys = [g for g in shapely.get_parts(p) if g.geom_type == "Polygon" and g.area > 0]
    return shapely.union_all(polys) if polys else None


def _multipolygon(members, conv):
    outer = [shapely.linestrings(conv(m["geometry"])) for m in members
             if m.get("type") == "way" and m.get("role") in ("outer", "") and len(m.get("geometry") or []) >= 2]
    inner = [shapely.linestrings(conv(m["geometry"])) for m in members
             if m.get("type") == "way" and m.get("role") == "inner" and len(m.get("geometry") or []) >= 2]
    if not outer:
        return None
    o = shapely.polygonize(shapely.get_parts(shapely.line_merge(shapely.union_all(outer)))) if outer else None
    if o is None or o.is_empty:
        return None
    g = shapely.union_all(shapely.get_parts(o))
    if inner:
        i = shapely.polygonize(shapely.get_parts(shapely.line_merge(shapely.union_all(inner))))
        if not i.is_empty:
            g = shapely.difference(g, shapely.union_all(shapely.get_parts(i)))
    g = shapely.make_valid(g)
    return g if not g.is_empty and g.area > 0 else None


def load_osm(inp, bbox, epsg: int) -> tuple:
    """-> ({"building": [OsmRecord], "highway": [...], "water": [...], "coastline": [...]}, report)."""
    doc = json.loads(inp.path.read_bytes())
    conv = LonLatToRegion(epsg)
    box = shapely.box(*bbox)
    rep = LoadReport()
    out = {"building": {}, "highway": {}, "water": {}, "coastline": {}}
    skipped = {}

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1

    for e in doc["elements"]:
        rep.total += 1
        tags = {k: _str(v) for k, v in (e.get("tags") or {}).items()}
        key = f"{e['type']}/{e['id']}"
        if "building" in tags:
            cat = "building"
        elif tags.get("natural") == "coastline":
            cat = "coastline"
        elif tags.get("natural") == "water" and tags.get("amenity") != "fountain":
            cat = "water"
        elif "highway" in tags:
            cat = "highway"
        else:
            skip("other_tags")
            continue
        if e["type"] == "way":
            pts = e.get("geometry") or []
            if len(pts) < 2:
                skip("no_geometry")
                continue
            xy = conv(pts)
            if cat in ("building", "water"):
                g = _ring_poly(xy)
                if g is None:
                    skip(f"{cat}_unclosed")
                    continue
            else:
                g = shapely.linestrings(xy)
        elif e["type"] == "relation" and cat in ("building", "water") and tags.get("type") == "multipolygon":
            g = _multipolygon(e.get("members") or [], conv)
            if g is None:
                skip(f"{cat}_relation_unassembled")
                continue
        else:
            skip(f"{cat}_{e['type']}_unsupported")
            continue
        if cat != "coastline":
            g = shapely.intersection(g, box)
            if g.is_empty or (cat != "highway" and g.area <= 0):
                rep.dropped_outside += 1
                continue
        if key in out[cat]:
            raise AdapterError(f"{inp.name}: duplicate OSM element {key}")
        out[cat][key] = OsmRecord(key, g, tags)
        rep.kept += 1
    rep.notes.append(f"coordinate operation: {conv.description} (WGS 84 treated as ETRS89; sub-metre ESTIMATE)")
    rep.notes.extend(f"skipped {k}: {v}" for k, v in sorted(skipped.items()))
    return {c: [d[k] for k in sorted(d)] for c, d in out.items()}, rep


_NO = ("no", "")


def _structural(tags: dict) -> bool:
    """a way that can carry a bridge, tunnel or covered section, in any OSM family (road, rail, waterway, man_made, ...), buildings excluded:
    bridge / tunnel / covered with a yes-like value, a non-zero layer, location underground / indoor, man_made bridge / tunnel"""
    if "building" in tags:
        return False
    return (any(tags.get(k, "no") not in _NO for k in ("bridge", "tunnel", "covered"))
            or tags.get("layer", "0") not in ("0", "") or tags.get("location") in ("underground", "indoor")
            or tags.get("man_made") in ("bridge", "tunnel") or "bridge:structure" in tags or "tunnel:name" in tags)


def structure_survey(inp, epsg: int) -> tuple:
    """TERRAIN-3: the ONE structure query (bridges, tunnels, covered ways, rail structures, man_made=bridge) of a region's OSM document, shared by the
    compile and `ops check --region`. UNCLIPPED geometry (a structure that crosses the region edge keeps its outside part) in region metres.
    -> ([shapely geometry], unlocated: int). `unlocated` counts structural elements that have no usable geometry: their position is unknown, so
    the caller must refuse. Coverage of the document is the caller's concern (nothing beyond the region box is known)."""
    doc = json.loads(inp.path.read_bytes())
    conv = LonLatToRegion(epsg)
    geoms, unlocated = [], 0
    for e in doc["elements"]:
        tags = {k: _str(v) for k, v in (e.get("tags") or {}).items()}
        if not _structural(tags):
            continue
        if e["type"] == "way":
            parts = [e.get("geometry") or []]
        elif e["type"] == "relation":
            parts = [m.get("geometry") or [] for m in e.get("members") or [] if m.get("type") == "way"]
        elif e["type"] == "node" and "lat" in e and "lon" in e:
            geoms.append(shapely.Point(conv([{"lat": e["lat"], "lon": e["lon"]}])[0]))
            continue
        else:
            unlocated += 1
            continue
        got = False
        for pts in parts:
            if len(pts) >= 2:
                xy = conv(pts)
                g = shapely.linestrings(xy)
                if len(xy) >= 4 and tuple(xy[0]) == tuple(xy[-1]):
                    g = shapely.union(g, shapely.make_valid(shapely.polygons(xy)))
                geoms.append(g)
                got = True
        if not got:
            unlocated += 1
    return geoms, unlocated


def sea_polygon(coast: list, bbox):
    """OSM coastline convention: land on the LEFT, water on the RIGHT of the way direction. Faces of the bbox split by
    the coastline are voted by points 0.3 m right (water) / left (land) of every coastline segment inside the bbox.
    Returns (sea geometry, votes record)."""
    sea, votes, _ = sea_polygon_ways(coast, bbox)
    return sea, votes


def sea_polygon_ways(coast: list, bbox):
    """EDIT-25 (finding 1 of the EDIT-23 review): ONE contributing set for geometry and provenance. Coastline records are exempt from
    loader clipping, so the list holds ways that lie wholly outside the window. Returns (sea geometry, votes record, keys of the ways whose
    clipped line has positive length inside the bbox, sorted by the input order): exactly the ways that enter the noding below, so the sea
    feature's `coastline_ways` can name nothing that did not shape the sea."""
    box = shapely.box(*bbox)
    if not coast:
        return shapely.Polygon(), {"faces": 0}, []
    lines = shapely.intersection(np.array([c.geom for c in coast], dtype=object), box)
    ways = [c.key for c, ln in zip(coast, lines) if any(p.geom_type == "LineString" and p.length > 0 for p in shapely.get_parts(ln))]
    segs = []
    for ln in lines:
        for part in shapely.get_parts(ln):
            if part.geom_type == "LineString" and part.length > 0:
                c = shapely.get_coordinates(part)
                segs.append(np.stack([c[:-1], c[1:]], axis=1))
    if not segs:
        return shapely.Polygon(), {"faces": 0}, ways
    s = np.concatenate(segs)
    d = s[:, 1] - s[:, 0]
    ln = np.hypot(d[:, 0], d[:, 1])
    s, d, ln = s[ln > 0.7], d[ln > 0.7], ln[ln > 0.7]
    mid = (s[:, 0] + s[:, 1]) / 2.0
    right = np.stack([d[:, 1], -d[:, 0]], axis=1) / ln[:, None]
    noded = shapely.union_all(np.concatenate([np.atleast_1d(lines), [shapely.boundary(box)]]))
    faces = list(shapely.get_parts(shapely.polygonize(shapely.get_parts(noded))))
    faces = sorted(faces, key=lambda f: (round(f.bounds[0], 3), round(f.bounds[1], 3), round(f.area, 3)))
    wpts, lpts = mid + 0.3 * right, mid - 0.3 * right
    sea, votes = [], []
    for f in faces:
        w = int(shapely.contains_xy(f, wpts[:, 0], wpts[:, 1]).sum())
        lnd = int(shapely.contains_xy(f, lpts[:, 0], lpts[:, 1]).sum())
        votes.append([int(round(f.area)), w, lnd])
        if w > lnd:
            sea.append(f)
    return (shapely.union_all(sea) if sea else shapely.Polygon()), {"faces": len(faces), "area_water_land_votes": votes}, ways
