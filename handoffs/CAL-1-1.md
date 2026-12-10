# CAL-1 checkpoint 1 (2026-12-10)
Role: implementation + measurement (Claude Sonnet 5.5). CPU only, nothing committed.

## Done
- E0: compiler/calibration/{__init__,registry}.py, registry.json (209 entries: 147 module constants in 7 files, 62 region param keys), compiler/tests/test_cal0.py (7 OK, includes invalid fixtures). No generator code touched.
- Pre-registration: research/places/cal1/PREREG.md, sha256 5cdd49c56e8d85206bfa90c8b3db8af46f7ef368f21c6e6dad2040803b042746, hashed 2026-12-10T20:56:03Z, BEFORE any prediction-versus-truth number. Only counts and schemas were looked at.
  Exposure declared in PREREG section 0 (osm1 3.4 whole-Fells numbers; ACC-1 width).

## Remaining
- tools/eval/cal1_heights.py (E1), tools/eval/cal1_streets.py (E2), under flock; outputs under <data>/derived/cal1_2026-12-10/; facts file compiler/calibration/facts/cal1_facts.json; report research/places/cal1/REPORT.md; handoffs/CAL-1-final.md; check_public_text.
## Continuation
Re-verify `sha256sum research/places/cal1/PREREG.md` equals the hash above; do not edit it.
