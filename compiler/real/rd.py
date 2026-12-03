"""RD New (EPSG:28992) + NAP height -> authoritative int64 ECEF quanta, via the M0 public coordinates API.

Horizontal: PROJ operation EPSG:28992 -> EPSG:4258 (ETRS89 2D). Without the RDNAPTRANS2018 grid (not installed, network
disabled) PROJ uses "Amersfoort to ETRS89 (8)" (Helmert; accuracy 0.25 m per the EPSG database as reported by PROJ).
Vertical: h_ellipsoidal = H_NAP + geoid_offset (CONSTANT, ESTIMATE; NLGEO2018 grid unavailable). Relative heights inside
the slice are preserved exactly by a constant; absolute ellipsoidal heights are uncertain by metres.
Geocentric: EPSG:4937 -> EPSG:4936 conversion (no datum change), then coordinates.quantize_ecef.
The frame CRS record is labelled honestly (ETRS89 realization unspecified, approximate) instead of the M0 default label.
Determinism: PROJ output is deterministic on one host/toolchain; cross-platform identity is a residual (PROJ uses libm).
"""
from __future__ import annotations

import dataclasses

import numpy as np

from ..coordinates import CRSRecord, LocalFrame, frame_from_geodetic, quantize_ecef

RD_VERSION = "rd-nap-ecef@1"


def _pyproj():
    import pyproj
    pyproj.network.set_network_enabled(False)
    return pyproj


class RDConverter:
    def __init__(self, geoid_offset_mm: int):
        pyproj = _pyproj()
        self.geoid_offset_m = geoid_offset_mm / 1000.0
        self._h = pyproj.Transformer.from_crs("EPSG:28992", "EPSG:4258", always_xy=True)
        self._g = pyproj.Transformer.from_crs("EPSG:4937", "EPSG:4936", always_xy=True)
        self.record = {"horizontal_operation": self._h.description, "horizontal_accuracy_mm":
                       int(round(self._h.accuracy * 1000)) if self._h.accuracy and self._h.accuracy > 0 else -1,
                       "geocentric_operation": self._g.description, "geoid_offset_mm": int(geoid_offset_mm),
                       "proj_version": pyproj.proj_version_str, "pyproj": pyproj.__version__, "version": RD_VERSION,
                       "label": "APPROXIMATE: no RDNAPTRANS2018/NLGEO2018 grids; constant geoid offset (ESTIMATE)"}

    def geodetic(self, x, y):
        lon, lat = self._h.transform(np.asarray(x, np.float64), np.asarray(y, np.float64), errcheck=True)
        return np.asarray(lat), np.asarray(lon)

    def to_ecef_q(self, xyz_rd: np.ndarray) -> np.ndarray:
        a = np.asarray(xyz_rd, dtype=np.float64).reshape(-1, 3)
        if not len(a):
            return np.zeros((0, 3), np.int64)
        lat, lon = self.geodetic(a[:, 0], a[:, 1])
        X, Y, Z = self._g.transform(lon, lat, a[:, 2] + self.geoid_offset_m, errcheck=True)
        return quantize_ecef(np.stack([X, Y, Z], axis=1))

    def frame(self, cx: float, cy: float, h_nap: float = 0.0) -> LocalFrame:
        lat, lon = self.geodetic([cx], [cy])
        f = frame_from_geodetic(float(lat[0]), float(lon[0]), h_nap + self.geoid_offset_m)
        crs = CRSRecord(crs_id="EPSG:4936-approx", horizontal_datum="ETRS89",
                        realization="unspecified (RD->ETRS89 Helmert 'Amersfoort to ETRS89 (8)', ~0.25 m)",
                        vertical_reference="ETRS89 ellipsoid = NAP + constant offset (ESTIMATE)",
                        unit="m", epoch="unspecified")
        return dataclasses.replace(f, crs=crs)
