# CV-2 final: STOPPED at the E1 registration gate, 2026-12-10
- Pre-reg hash 9a3c7af5352b5407c17d45928b765050abc5d2914073897782290ae5fff0faaa (research/places/cv2/PREREG.md).
- Gate: median |offset| 1.81 m (bar 0.5), n=34, p90 2.70, median vector (-0.20,-0.04) m: FAIL. Post-hoc: 12/34 within 0.5 m, 13/34 at the search edge.
- Stopped per rule. No cards, readers, rule scores or E2 run. Zero crops left the machine; nothing fetched.
- Files: research/places/cv2/{PREREG,REPORT}.md; `<data>/build/tmp/cv2/{prep_walks,common,reg_check}.py, reg_result.json, walks_table*.json`.
- Open: decision whether to re-register a lean-robust gate and whether E2 runs on its own gate. Nothing committed.

## Addendum (same day)
Both amended gates also failed; see research/places/cv2/REPORT_ADDENDUM.md. Still nothing run past the gates, no crop sent out, nothing fetched.

## Addendum 2 (same day)
AMEND3 (sha bd7e7e262bd154d372067cf1545b13ffee2800364158185b13efcc2f817f6cb6): E1 gate failed again (2.08 m, 4 blocks), E1 stopped, zero crops sent out. E2 gate passed on global shift (0.226 m); E2 run: surface BA 0.538 (A) / 0.612 (B), footway-carriageway 0.581 / 0.567, vegetation IoU 0.623 / 0.526; all three bars MISSED; B not adopted; byte-equal OK. Details in research/places/cv2/REPORT_ADDENDUM.md.
