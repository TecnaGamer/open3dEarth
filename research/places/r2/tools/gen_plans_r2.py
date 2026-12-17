"""R2-3a early JS-only window. Pass a plans directory to stage fixtures."""
import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "open3dearth-data/r0/plans"


def fly(tag, speed=30, mode="stream", variant="base", extra=""):
    return {"id": f"{tag}_street{speed}_{mode}_{variant}", "kind": "fly", "timeout": 400,
            "q": f"fly=street&speed={speed}&flymode={mode}&core=0&bake=0{extra}"}


def write(name, runs):
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}.json"
    target.write_text(json.dumps(runs, indent=1) + "\n")
    print(target, len(runs))


write("r2_smoke", [fly("r2smoke", mode=mode, extra="&dur=6") for mode in ("oracle", "stream")] +
      [fly("r2smoke", variant="prof", extra="&dur=6&sms=1&prof=1")])
write("r2_failfirst", [fly("r2ff", mode="oracle", extra="&dur=8"),
                       fly("r2ff", extra="&dur=8&inject=stall@3,late@5")])
write("r2_m1_js", [fly("r2m1", speed, variant="js", extra="&sms=1.5&prof=1") for speed in (13.9, 30, 82)])
