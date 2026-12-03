"""RD New + NAP -> ETRS89 geocentric quanta. Thin name-compatibility shim over geodesy.py (GEO-1), which is the ONE
transformation authority: RDNAPTRANS2018 grids (nl_nsgi_rdtrans2018 + nl_nsgi_nlgeo2018), verified by sha256 and
executed with absolute grid paths; a missing grid is a hard GeodesyError (no Helmert / constant-offset fallback).
"""
from __future__ import annotations

from .geodesy import GEODESY_VERSION, Converter

RD_VERSION = f"rd-nap-ecef@2+{GEODESY_VERSION}"


def RDConverter(root=None) -> Converter:
    return Converter("nl-rdnap2018", root)
