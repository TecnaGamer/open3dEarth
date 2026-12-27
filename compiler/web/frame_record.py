"""The georeference of a format-2 build: tiles/<area>/<build>/frame.json, the canonical bytes of its frame record.

The pinned manifest holds only the digest of the frame. A reader outside the browser needs the record itself to place the
site on the Earth. The digest certifies the file, so adding it to an already published build changes no build id and no pin.
New format-2 builds write it themselves. For an older build:

  <venv python> -m compiler.web.frame_record <site> <area> --release <release manifest.json> [--build BUILD]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from .. import canon
from . import manifest

NAME = "frame.json"


def check(data: bytes, digest: str) -> bytes:
    """The bytes, if they are the record the manifest names."""
    if canon.digest_bytes(data) != digest:
        raise ValueError("frame record differs from the frame of the manifest")
    return data


def record_bytes(record: dict) -> bytes:
    return canon.canonical_bytes(record)


def _pinned_frame(base: Path, build: str) -> str:
    """The frame digest of a build whose index still matches its pin."""
    index = manifest.loads((base / "index.json").read_bytes())
    pin = manifest.loads((base.parent / "latest.json").read_bytes())
    if pin["build"] != build:
        pin = manifest.loads((base / "pin.json").read_bytes())
    if pin != manifest.pointer(index) or pin["build"] != build:
        raise ValueError("the index differs from its pin")
    return index["manifest"]["frame"]


def write(site: Path, area: str, record: dict, *, build: str | None = None) -> Path:
    """Add the record to a published format-2 build (default: the current one). Refuses a record of another frame."""
    from . import chunks, object_store, stitch_cache
    site = Path(site).absolute()
    if not area or area.startswith(".") or "/" in area:
        raise ValueError("invalid site area")
    with stitch_cache.publisher(site):
        object_store.check_journals(site)
        if build is None:
            build = manifest.loads((site / "tiles" / area / "latest.json").read_bytes())["build"]
        if not re.fullmatch("[0-9a-f]{16}", build):
            raise ValueError("invalid build id")
        base = site / "tiles" / area / build
        path = base / NAME
        if any(p.is_symlink() for p in (site / "tiles", base.parent, base, path)):
            raise ValueError("symlink in site")
        data = check(record_bytes(record), _pinned_frame(base, build))
        if not path.exists() or path.read_bytes() != data:
            chunks.atomic_write(path, data)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("site", type=Path)
    parser.add_argument("area")
    parser.add_argument("--release", required=True, type=Path, help="manifest.json of the release the site was built from")
    parser.add_argument("--build", help="build id (default: the current build of the area)")
    args = parser.parse_args(argv)
    try:
        record = json.loads(args.release.read_bytes())["frame"]["record"]
        print(write(args.site, args.area, record, build=args.build))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"frame record not written: {exc!r}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
