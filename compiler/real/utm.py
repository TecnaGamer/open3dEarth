"""ETRS89 / UTM (e.g. EPSG:25833) + national height (NN2000) -> authoritative int64 ECEF quanta (M0 coordinates API).

Horizontal: PROJ inverse UTM projection EPSG:25833 -> EPSG:4258 (ETRS89 geographic). This is a conversion, not a
datum transformation (EUREF89 == ETRS89 in Norway), so no horizontal approximation is added (DEDUCED from PROJ's
operation description "Inverse of UTM zone 33N").
Vertical: h_ellipsoidal = H_NN2000 + geoid_offset (CONSTANT, ESTIMATE). The HREF2018 geoid grid is not installed and
network access is disabled, so absolute ellipsoidal heights are uncertain by metres; relative heights inside a 1 km
slice are preserved exactly by a constant (geoid slope over 1 km is not modelled: ESTIMATE <= 0.1 m).
Geocentric: EPSG:4937 -> EPSG:4936 conversion, then coordinates.quantize_ecef.
Same interface as rd.RDConverter (geodetic, to_ecef_q, frame, record), so the region pipeline is CRS-agnostic.
"""
from __future__ import annotations

import dataclasses

import numpy as np

from ..coordinates import CRSRecord, LocalFrame, frame_from_geodetic, quantize_ecef

UTM_VERSION = "utm-nn2000-ecef@1"


def _pyproj():
    import pyproj
    pyproj.network.set_network_enabled(False)
    return pyproj


class ProjConverter:
    def __init__(self, src_epsg: int, geoid_offset_mm: int, vertical_name: str = "NN2000"):
        pyproj = _pyproj()
        self.src_epsg = int(src_epsg)
        self.geoid_offset_m = geoid_offset_mm / 1000.0
        self.vertical_name = vertical_name
        self._h = pyproj.Transformer.from_crs(f"EPSG:{self.src_epsg}", "EPSG:4258", always_xy=True)
        self._g = pyproj.Transformer.from_crs("EPSG:4937", "EPSG:4936", always_xy=True)
        self.record = {"source_crs": f"EPSG:{self.src_epsg}", "horizontal_operation": self._h.description,
                       "horizontal_accuracy_mm": int(round(self._h.accuracy * 1000))
                       if self._h.accuracy and self._h.accuracy > 0 else -1,
                       "geocentric_operation": self._g.description, "geoid_offset_mm": int(geoid_offset_mm),
                       "vertical_reference": vertical_name, "proj_version": pyproj.proj_version_str,
                       "pyproj": pyproj.__version__, "version": UTM_VERSION,
                       "label": f"APPROXIMATE vertical: no geoid grid for {vertical_name}; constant geoid offset "
                                "(ESTIMATE); horizontal is a projection inverse (no datum shift)"}

    def geodetic(self, x, y):
        lon, lat = self._h.transform(np.asarray(x, np.float64), np.asarray(y, np.float64), errcheck=True)
        return np.asarray(lat), np.asarray(lon)

    def to_ecef_q(self, xyz: np.ndarray) -> np.ndarray:
        a = np.asarray(xyz, dtype=np.float64).reshape(-1, 3)
        if not len(a):
            return np.zeros((0, 3), np.int64)
        lat, lon = self.geodetic(a[:, 0], a[:, 1])
        X, Y, Z = self._g.transform(lon, lat, a[:, 2] + self.geoid_offset_m, errcheck=True)
        return quantize_ecef(np.stack([X, Y, Z], axis=1))

    def frame(self, cx: float, cy: float, h: float = 0.0) -> LocalFrame:
        lat, lon = self.geodetic([cx], [cy])
        f = frame_from_geodetic(float(lat[0]), float(lon[0]), h + self.geoid_offset_m)
        crs = CRSRecord(crs_id="EPSG:4936-approx", horizontal_datum="ETRS89",
                        realization=f"unspecified (EPSG:{self.src_epsg} inverse projection, no datum shift)",
                        vertical_reference=f"ETRS89 ellipsoid = {self.vertical_name} + constant offset (ESTIMATE)",
                        unit="m", epoch="unspecified")
        return dataclasses.replace(f, crs=crs)
