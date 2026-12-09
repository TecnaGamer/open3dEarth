"""THE coordinate-transformation authority for real regions (GEO-1): national CRS + national height -> ETRS89 geocentric
int64 quanta. Every scene vertex (terrain, roads, NVDB/BGT/3D BAG derived heights, decks, bores) reaches ECEF through
Converter.to_ecef_q, called once per scene in pipeline_real.encode_scene; region CRS inputs in other CRSs (OSM WGS 84)
go through Wgs84ToRegion. No other module may build a PROJ transformer for scene geometry.

Ownership rule: a transformation is defined by a pinned PROFILE = EPSG-registered operation (description and accuracy
as PROJ 9.8.1's EPSG dataset reports them) + a pinned PROJ pipeline + pinned grid files (name, byte size, sha256,
licence). The pipeline is executed with ABSOLUTE grid paths after the bytes are verified, so PROJ can neither pick a
different copy from a search path nor silently fall back to a ballpark/Helmert operation. A missing or altered grid is
a hard GeodesyError. Network access is disabled before any transformer is built (offline compile).

Profiles (PUBLISHED: EPSG dataset via PROJ proj.db; grid licences: PROJ-data README + TIFFTAG_COPYRIGHT, CC BY 4.0):
  nl-rdnap2018    EPSG:7415 (RD New + NAP) -> EPSG:4937: RDNAPTRANS2018 "hybrid" variant (EPSG "Amersfoort to ETRS89
                  (9)" = nl_nsgi_rdtrans2018 NTv2-type grid, target ETRF2000 per grid metadata) + "ETRS89 to NAP height
                  (2)" (quasi-geoid NLGEO2018). EPSG accuracy 0.001 m (combined), horizontal step 0.0 m.
  no-utm3x-nn2000 EPSG:5972/5973 (ETRS89/UTM 32N/33N + NN2000) -> EPSG:4937: inverse UTM (conversion; EUREF89 is the
                  ETRS89 realization of the input) + "ETRS89-NOR [EUREF89] to NN2000 height (1)" (HREF2018B). EPSG
                  accuracy 0.02 m.
The EPSG accuracies describe the transformation relative to its own definition; they do NOT include the accuracy of
the input data (DTM, NVDB, BGT) and the declared vertical datum of each input is an adapter-level claim.
Then EPSG:4937 -> EPSG:4936 (geographic 3D -> geocentric conversion, GRS80) and coordinates.quantize_ecef.
"""
from __future__ import annotations

import dataclasses
import hashlib
import os
from pathlib import Path

import numpy as np

from .. import canon
from ..coordinates import CRSRecord, LocalFrame, frame_from_geodetic, quantize_ecef

GEODESY_VERSION = "geodesy@1"
STEP_NAME = "crs-transform"
# a published-model coordinate transformation keeps the evidence class of the transformed observation
STEP_EVIDENCE = {STEP_NAME: "PRESERVES"}
GRID_DIR_ENV = "O3E_PROJ_GRID_DIR"
DEFAULT_GRID_DIR = Path("/home/tecnagamer/open3dearth-data/cache/proj-data")
PROJ_EXPECTED = "9.8.1"       # pinned pipelines were taken from this PROJ's EPSG dataset (test cross-checks)


class GeodesyError(RuntimeError):
    pass


@dataclasses.dataclass(frozen=True)
class GridPin:
    name: str
    sha256: str
    size: int
    licence_id: str
    producer: str
    url: str
    version: str

    def to_record(self) -> dict:
        return {"name": self.name, "sha256": self.sha256, "bytes": self.size, "licence_id": self.licence_id,
                "producer": self.producer, "url": self.url, "version": self.version}


GRIDS = {g.name: g for g in (
    GridPin("nl_nsgi_rdtrans2018.tif", "7653831191b424e715a906468962fc60071cfb71a3186b2a58f098bab8bf41de", 278218,
            "CC-BY-4.0", "NSGI (via PROJ-data)", "https://cdn.proj.org/nl_nsgi_rdtrans2018.tif",
            "rdtrans2018.gsb 2018-11-22; PROJ-data GeoTIFF 2022-02-07"),
    GridPin("nl_nsgi_nlgeo2018.tif", "f8e32c56bf8940fc3fefbc0e413eb4546633ed598b669c63856cddf8328992c0", 246181,
            "CC-BY-4.0", "NSGI (via PROJ-data)", "https://cdn.proj.org/nl_nsgi_nlgeo2018.tif",
            "nlgeo2018.gtx 2019-03-22; PROJ-data GeoTIFF 2022-02-07"),
    GridPin("no_kv_HREF2018B_NN2000_EUREF89.tif", "112a42506e079a9c3f7a7a134729e4160494b101f5a9a8bcd6f5e99852b52275",
            269504, "CC-BY-4.0", "Kartverket (via PROJ-data)", "https://cdn.proj.org/no_kv_HREF2018B_NN2000_EUREF89.tif",
            "HREF2018B_NN2000_EUREF89.gtx; PROJ-data GeoTIFF 2020-09-25"),
    # PLACE-2: sha256 is trust-on-first-use (computed on the 2026-12-08 download; no published checksum found).
    # Licence: PROJ-data us_noaa_README.txt "License: Public Domain" + TIFFTAG_COPYRIGHT "Derived from work by NOAA.
    # Public Domain" (PUBLISHED, read locally).
    GridPin("us_noaa_g2018u0.tif", "fa9a407ac7ee3f5a3694008e4bcd09ce9cc250452f0c3b11700a4960340abce2", 16742155,
            "LicenseRef-US-NOAA-PD", "NOAA NGS (via PROJ-data)", "https://cdn.proj.org/us_noaa_g2018u0.tif",
            "GEOID18 g2018u0.gtx 2019-12-11; PROJ-data GeoTIFF 2019-12-27"),
)}


@dataclasses.dataclass(frozen=True)
class Profile:
    id: str
    source_crs: str
    epsg_operation: str          # PROJ/EPSG description of the registered operation the pipeline reproduces
    pipeline: str                # PROJ pipeline; {grid-name} placeholders are replaced by verified absolute paths
    grids: tuple
    accuracy_h_mm: int           # EPSG dataset accuracy of the horizontal part (0 = exact by definition)
    accuracy_v_mm: int           # EPSG dataset accuracy of the height part / combined operation
    realization: str
    vertical_name: str
    residuals: tuple
    # PLACE-2: datum of the target. Defaults = the ETRS89 values every nl/no profile used before, so their conversion
    # records (and the crs-transform step digests in every feature's provenance) are unchanged.
    geographic3d: str = "EPSG:4937"
    geocentric: str = "EPSG:4936"
    datum: str = "ETRS89"
    target_label: str = "EPSG:4936 (ETRS89 geocentric) via EPSG:4937 (ETRS89 geographic 3D)"
    ellipsoid_label: str = "ETRS89 ellipsoid (GRS80)"
    epoch: str = "unspecified"


_STEREA_RD = ("+step +inv +proj=sterea +lat_0=52.1561605555556 +lon_0=5.38763888888889 +k=0.9999079 +x_0=155000 "
              "+y_0=463000 +ellps=bessel")
_TO_DEG = "+step +proj=unitconvert +xy_in=rad +xy_out=deg"


def _no_profile(zone: int, epsg: int) -> Profile:
    return Profile(
        id=f"no-utm{zone}-nn2000", source_crs=f"EPSG:{epsg} (ETRS89 / UTM zone {zone}N + NN2000 height)",
        epsg_operation=f"Inverse of UTM zone {zone}N + Inverse of ETRS89-NOR [EUREF89] to NN2000 height (1)",
        pipeline=(f"+proj=pipeline +step +inv +proj=utm +zone={zone} +ellps=GRS80 "
                  "+step +proj=vgridshift +grids={no_kv_HREF2018B_NN2000_EUREF89.tif} +multiplier=1 " + _TO_DEG),
        grids=("no_kv_HREF2018B_NN2000_EUREF89.tif",), accuracy_h_mm=0, accuracy_v_mm=20,
        realization="EUREF89 (ETRS89-NOR), the Norwegian ETRS89 realization of the input CRS",
        vertical_name="NN2000",
        residuals=("horizontal: inverse UTM is a conversion (no datum shift); 0 = exact by definition",
                   "vertical: EPSG accuracy 0.02 m of HREF2018B; Kartverket has since published HREF2025A for "
                   "NN2000:2025 (not in this PROJ's EPSG dataset; not used, difference unquantified)",
                   "input heights are assumed NN2000 (NVDB srid 5973: PUBLISHED; Hoydedata WCS DTM: HYPOTHESIS)"))


def _us_profile(zone: int) -> Profile:
    """NAD83(2011) / UTM zone N (EPSG:6329 + zone, zones 10-19 in proj.db) + NAVD88 height -> NAD83(2011) geographic 3D
    (EPSG:6319) -> geocentric (EPSG:6317). EPSG "NAD83(2011) to NAVD88 height (3)" = GEOID18 CONUS, accuracy 0.015 m
    (PROJ 9.8.1 proj.db, LOCAL-MEASURED via TransformerGroup on 2026-12-08)."""
    return Profile(
        id=f"us-utm{zone}-navd88-geoid18",
        source_crs=f"EPSG:{6329 + zone} (NAD83(2011) / UTM zone {zone}N) + EPSG:5703 (NAVD88 height)",
        epsg_operation=f"Inverse of UTM zone {zone}N + Inverse of NAD83(2011) to NAVD88 height (3)",
        pipeline=(f"+proj=pipeline +step +inv +proj=utm +zone={zone} +ellps=GRS80 "
                  "+step +proj=vgridshift +grids={us_noaa_g2018u0.tif} +multiplier=1 " + _TO_DEG),
        grids=("us_noaa_g2018u0.tif",), accuracy_h_mm=0, accuracy_v_mm=15,
        realization="NAD83(2011) epoch 2010.00 (the frame GEOID18 is defined in, per PROJ-data us_noaa_README)",
        vertical_name="NAVD88",
        residuals=("horizontal: inverse UTM is a conversion (no datum shift); 0 = exact by definition",
                   "vertical: EPSG accuracy 0.015 m of GEOID18 (excludes input data accuracy)",
                   "input heights are assumed NAVD88 via GEOID18 (USGS LPC header: PUBLISHED; USGS 1 m DEM: DEDUCED "
                   "from the same project, checked against lidar ground points)",
                   "geocentric quanta of this profile are NAD83(2011), a different datum from the European profiles"),
        geographic3d="EPSG:6319", geocentric="EPSG:6317", datum="NAD83(2011)",
        target_label="EPSG:6317 (NAD83(2011) geocentric) via EPSG:6319 (NAD83(2011) geographic 3D)",
        ellipsoid_label="NAD83(2011) ellipsoid (GRS80)", epoch="2010.0")


PROFILES = {
    "nl-rdnap2018": Profile(
        id="nl-rdnap2018", source_crs="EPSG:7415 (Amersfoort / RD New + NAP height)",
        epsg_operation="Inverse of RD New + Amersfoort to ETRS89 (9) + Inverse of ETRS89 to NAP height (2)",
        pipeline=("+proj=pipeline " + _STEREA_RD + " +step +proj=hgridshift +grids={nl_nsgi_rdtrans2018.tif} "
                  "+step +proj=vgridshift +grids={nl_nsgi_nlgeo2018.tif} +multiplier=1 " + _TO_DEG),
        grids=("nl_nsgi_rdtrans2018.tif", "nl_nsgi_nlgeo2018.tif"), accuracy_h_mm=0, accuracy_v_mm=1,
        realization="ETRF2000 (target of nl_nsgi_rdtrans2018 per its metadata, EPSG:9067)", vertical_name="NAP",
        residuals=("RDNAPTRANS2018 hybrid variant (rdtrans2018 grid includes the datum shift); NSGI recommends "
                   "variant 1 (3D similarity + rdcorr2018); GEO-1 measured the two variants against each other",
                   "EPSG accuracy 0.001 m is the transformation vs its definition (RD/NAP are defined through it); "
                   "it excludes AHN/BGT/3D BAG data accuracy",
                   "ETRS89 epoch of the ETRF2000 coordinates is not recorded by the grid; frame epoch 'unspecified'")),
    "no-utm32-nn2000": _no_profile(32, 5972),
    "no-utm33-nn2000": _no_profile(33, 5973),
}
PROFILES.update({p.id: p for p in (_us_profile(z) for z in range(10, 20))})
NO_PROFILE_BY_EPSG = {25832: "no-utm32-nn2000", 25833: "no-utm33-nn2000"}
# PLACE-2: the `generic` region profile chooses its transformation by (horizontal EPSG, vertical EPSG), never by
# country. EPSG:5709 NAP, 5941 NN2000, 5703 NAVD88.
PROFILE_BY_CRS = {(28992, 5709): "nl-rdnap2018", (25832, 5941): "no-utm32-nn2000", (25833, 5941): "no-utm33-nn2000",
                  **{(6329 + z, 5703): f"us-utm{z}-navd88-geoid18" for z in range(10, 20)}}
# datum named in the WGS 84 -> region record (the null/ballpark operation PROJ picks is recorded, not hidden)
WGS84_LABEL_BY_EPSG = {6329 + z: "NAD83(2011)" for z in range(10, 20)}


def grid_dir(explicit=None) -> Path:
    if explicit is not None:
        return Path(explicit)
    env = os.environ.get(GRID_DIR_ENV)
    return Path(env) if env else DEFAULT_GRID_DIR


def grid_path(name: str, root=None) -> Path:
    """One layout rule: <grid dir>/<grid stem>/<grid name> (each download in its own directory)."""
    return grid_dir(root) / Path(name).stem / name


def verify_grid(name: str, root=None) -> Path:
    pin = GRIDS.get(name)
    if pin is None:
        raise GeodesyError(f"GRID_NOT_PINNED: {name!r} has no pinned digest")
    p = grid_path(name, root)
    if not p.is_file():
        raise GeodesyError(f"GRID_MISSING: required transformation grid {p} is absent (fetch {pin.url}, "
                           f"sha256 {pin.sha256}); the compiler never falls back to a ballpark transformation")
    data = p.read_bytes()
    got = hashlib.sha256(data).hexdigest()
    if len(data) != pin.size or got != pin.sha256:
        raise GeodesyError(f"GRID_DIGEST_MISMATCH: {p} has {len(data)} B sha256 {got}; pinned {pin.size} B "
                           f"{pin.sha256}")
    return p


def _pyproj():
    import pyproj
    pyproj.network.set_network_enabled(False)
    return pyproj


def profile_for_region(region: dict) -> str:
    prof = region.get("profile", "nl")
    if prof == "nl":
        return "nl-rdnap2018"
    if prof == "no":
        pid = NO_PROFILE_BY_EPSG.get(int(region["crs_epsg"]))
        if pid is None:
            raise GeodesyError(f"no geodesy profile for EPSG:{region['crs_epsg']} + NN2000")
        return pid
    if prof == "generic":
        key = (int(region.get("crs_epsg", 0)), int(region.get("vertical_epsg", 0)))
        pid = PROFILE_BY_CRS.get(key)
        if pid is None:
            raise GeodesyError(f"no geodesy profile for EPSG:{key[0]} + vertical EPSG:{key[1]}")
        return pid
    raise GeodesyError(f"unknown region profile {prof!r}")


class Converter:
    """National CRS + height -> ETRS89 geodetic / geocentric quanta for one pinned profile."""

    def __init__(self, profile_id: str, root=None):
        if profile_id not in PROFILES:
            raise GeodesyError(f"unknown geodesy profile {profile_id!r}")
        pyproj = _pyproj()
        self.profile = pr = PROFILES[profile_id]
        paths = {g: verify_grid(g, root) for g in pr.grids}
        pipe = pr.pipeline
        for g, p in paths.items():
            if " " in str(p):
                raise GeodesyError(f"grid path {p} contains a space (unsupported in a PROJ pipeline string)")
            pipe = pipe.replace("{" + g + "}", str(p))
        if "{" in pipe:
            raise GeodesyError(f"unresolved grid placeholder in pipeline of {profile_id}")
        try:
            self._t = pyproj.Transformer.from_pipeline(pipe)
        except Exception as e:                                       # pyproj.exceptions.ProjError
            raise GeodesyError(f"PROJ rejected pipeline of {profile_id}: {e}") from e
        self._g = pyproj.Transformer.from_crs(pr.geographic3d, pr.geocentric, always_xy=True)
        self.record = {
            "version": GEODESY_VERSION, "profile": pr.id, "source_crs": pr.source_crs,
            "target_crs": pr.target_label,
            "epsg_operation": pr.epsg_operation, "pipeline": pr.pipeline,
            "grids": [GRIDS[g].to_record() for g in pr.grids],
            "accuracy_mm": {"horizontal": pr.accuracy_h_mm, "vertical": pr.accuracy_v_mm,
                            "basis": "EPSG dataset accuracy of the operation (PROJ proj.db); excludes input data "
                                     "accuracy"},
            "geocentric_operation": self._g.description, "realization": pr.realization,
            "vertical_reference": pr.vertical_name, "residuals": list(pr.residuals),
            "proj_version": pyproj.proj_version_str, "pyproj": pyproj.__version__}
        self.digest = canon.hex_of(canon.digest_obj(self.record))
        # per-feature provenance step: names the profile and content-addresses the full record (manifest
        # config.coordinate_conversion carries the record itself)
        self.step = f"{STEP_NAME}@{pr.id}:{self.digest[:16]}"

    def geodetic3(self, x, y, h):
        lon, lat, he = self._t.transform(np.asarray(x, np.float64), np.asarray(y, np.float64),
                                         np.asarray(h, np.float64), errcheck=True)
        lon, lat, he = (np.asarray(v, np.float64) for v in (lon, lat, he))
        if not (np.isfinite(lon).all() and np.isfinite(lat).all() and np.isfinite(he).all()):
            raise GeodesyError(f"{self.profile.id}: non-finite transformation result (point outside grid extent?)")
        return lat, lon, he

    def geodetic(self, x, y):
        x = np.asarray(x, np.float64)
        lat, lon, _ = self.geodetic3(x, y, np.zeros_like(x))
        return lat, lon

    def ellipsoidal_height(self, x, y, H):
        return self.geodetic3(x, y, H)[2]

    def to_ecef_q(self, xyz: np.ndarray) -> np.ndarray:
        a = np.asarray(xyz, dtype=np.float64).reshape(-1, 3)
        if not len(a):
            return np.zeros((0, 3), np.int64)
        lat, lon, h = self.geodetic3(a[:, 0], a[:, 1], a[:, 2])
        X, Y, Z = self._g.transform(lon, lat, h, errcheck=True)
        return quantize_ecef(np.stack([X, Y, Z], axis=1))

    def frame(self, cx: float, cy: float, h: float = 0.0) -> LocalFrame:
        lat, lon, he = self.geodetic3([cx], [cy], [h])
        f = frame_from_geodetic(float(lat[0]), float(lon[0]), float(he[0]))
        crs = CRSRecord(crs_id=self.profile.geocentric, horizontal_datum=self.profile.datum,
                        realization=self.profile.realization,
                        vertical_reference=self.profile.ellipsoid_label, unit="m", epoch=self.profile.epoch)
        return dataclasses.replace(f, crs=crs)


def converter_for_region(region: dict, root=None) -> Converter:
    return Converter(profile_for_region(region), root)


class Wgs84ToRegion:
    """WGS 84 lon/lat (OSM) -> region CRS 2D. PROJ applies a null/ballpark WGS 84 -> ETRS89 operation (no epoch
    transformation; ~0.9 m in 2026, ESTIMATE): far below OSM digitising accuracy, but recorded, not hidden."""

    def __init__(self, epsg: int):
        pyproj = _pyproj()
        self.t = pyproj.Transformer.from_crs("EPSG:4326", f"EPSG:{int(epsg)}", always_xy=True)
        self.description = self.t.description
        datum = WGS84_LABEL_BY_EPSG.get(int(epsg))
        label = ("WGS 84 treated as ETRS89 (ballpark; ESTIMATE ~0.9 m, below OSM accuracy)" if datum is None else
                 f"WGS 84 -> {datum} by the operation named here (EPSG accuracy 2 m; OSM alignment checked locally)")
        self.record = {"version": GEODESY_VERSION, "source_crs": "EPSG:4326", "target_crs": f"EPSG:{int(epsg)}",
                       "operation": self.description, "accuracy_mm": -1,
                       "label": label,
                       "proj_version": pyproj.proj_version_str}

    def __call__(self, lon, lat):
        x, y = self.t.transform(np.asarray(lon, np.float64), np.asarray(lat, np.float64), errcheck=True)
        return np.asarray(x), np.asarray(y)
