"""M3-V: vegetation, street furniture, instanced reusable assets (design: compiler/real/DESIGN_M3V.md)."""
from __future__ import annotations

from pathlib import Path

ASSETS_VERSION = "m3v-assets@1"


def code_digest() -> str:
    """This package lives outside compiler/real/*.py (pipeline_real.code_digest): key it explicitly."""
    from ... import canon
    d = Path(__file__).resolve().parent
    files = sorted(d.glob("*.py")) + [d.parent / "materials.py"]
    return canon.digest_obj([[p.name, canon.digest_bytes(p.read_bytes())] for p in files])
