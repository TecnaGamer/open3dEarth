# CITY-2 | checkpoint 2 | second dispatch | Codex implementer | 2026-12-17

LOCAL-MEASURED. Current writer completed Fells in 31.42 s and the surrounding square in 94.57 s at
3,386,308 / 3,386,724 KiB peak Python RSS. Lock integration first failed because diskbudget.run_lock
yields no fd. The writer now retains its own flock across the decoder subprocess. All 45 CITY-2,
CITY-1 and DATA-2 unit tests passed. The held-window check found 0 differing DEM / surface pixels
in both windows. OSM matched before chunk building removal. Direct shore matched all 4,222 deck and
2,012 quay cells. Strict held comparison after square crop failed for 277 deck cells on three truncated
piers, five extra quay observations near the south edge. Independent reference in progress using the
original PIER-1 measurement, same square, separate extraction. Do not silently accept a tolerance.

DEDUCED. Clipping before fitting changes robust plane, local and global median fills. Need to compare
the independent reference exactly and account for differences after reindexing. No changes to the
other CITY-2 session's verification files or appended checkpoint. No contact, commit or registry edit.
Exact continuation from repo root with D and S as in checkpoint 1, same nice/affinity and Python -I -B.
Run compiler/tests/city2_reference.py "$D" "$S/proof-square", then compiler/tests/test_city2_windows.py
"$D" "$S/proof-fells" "$S/proof-square". Check repeated writer commands against existing receipts,
test public text, finish self-review and write CITY-2-stage2.md with city command, estimates and gates.
