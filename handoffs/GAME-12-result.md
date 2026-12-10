# Game check of o3e_fellspoint_12 (TEX-1 textures), summary relayed 2026-12-10 03:01 by the Earth main session

Source: runner A's REPORT.md (held in the other session's test folder; shots and montages there). Labels: LOCAL-MEASURED unless noted.

- Load, cold: 17.7 s (fp10 control 17.2 s). FPS cam03 350 vs 352; cam06 397 vs 390 (same session, within about 2%). The old 677/534 fps is not reproducible today (GPU was 99-100% busy at about 2.8-3.0 GHz with a browser renderer at about 40% of a core; cause of the lower level not identified): today's control rows are the baseline for today's machine only.
- Lane drive: same as fp10 (1395/1398 points, min z 1.704, max z step 0.032, max lateral 1.48).
- Log: 3 E/W lines, none naming our textures/materials. CORRECTION (3:03): the fp10 control shows the same 3 E/W lines, so the old 67-error count is not comparable. Do NOT claim fp12 fixed errors.
- Memory: game RSS max 2.26 GB.
- Look (runner's judgement from pictures, not measured): brick clearly better than untextured; no stretching on tall facades; no pink/black; stone courses good; cobble/sett roads and brick sidewalks tile regularly with a visible repeat at distance; roofs flat grey with chimneys attached; a few facades flat or over-saturated; one close brick shot too dark.
- Piers (indicative only: the pier rays used a rebuilt method, not fp10's): NOT solved (same as fp10: deck point reads fine; centroid ray hits the owning building's roof 0.35 m below; west built-up pier reads 0.00 from a low start).
- Not done: kerb shots, flicker bursts, roof-vs-lane raycast, plan view (black), Pendry north front, GPU clocks. Close-up wall shots came out vertically flipped (free-cam roll quirk).
- fellspoint_13 (GEN-4 civic order) check is queued behind a timing-sensitive test gate and a profiling run on that PC.

- fp10 zip full sha256: 538028da9dc308dc1fa29c69f1e1b12abc2899d365c953f21eb3138d56ab10bb.
