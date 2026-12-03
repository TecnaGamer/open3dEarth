"""ETRS89 / UTM + NN2000 -> ETRS89 geocentric quanta. Thin name-compatibility shim over geodesy.py (GEO-1), the ONE
transformation authority: inverse UTM (conversion) + Kartverket HREF2018B height reference model grid, verified by
sha256 and executed with an absolute grid path; a missing grid is a hard GeodesyError (no constant-offset fallback).
"""
from __future__ import annotations

from .geodesy import GEODESY_VERSION, NO_PROFILE_BY_EPSG, Converter, GeodesyError

UTM_VERSION = f"utm-nn2000-ecef@2+{GEODESY_VERSION}"


def ProjConverter(src_epsg: int, vertical_name: str = "NN2000", root=None) -> Converter:
    if vertical_name != "NN2000" or int(src_epsg) not in NO_PROFILE_BY_EPSG:
        raise GeodesyError(f"no geodesy profile for EPSG:{src_epsg} + {vertical_name}")
    return Converter(NO_PROFILE_BY_EPSG[int(src_epsg)], root)
