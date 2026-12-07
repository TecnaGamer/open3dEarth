"""TERR-3 S1a: corridor height law, width provenance, ground-displacement outcome and earthwork envelope.
Pure functions, standalone: NOT imported by the pipeline, no default-output effect (DESIGN_TERR3 rev 2, 3.3 / 3.5).
S1a-2: every check is exact or conservative on piecewise-linear surfaces (plgeom; see DESIGN_VERIFY.md)."""
from . import plgeom, xsec, width, envelope, displacement  # noqa: F401
