# DISK-1 final (read-only analyst, 2026-12-14)
Report: research/places/disk1/DELETE_LIST.md (per-dir tables, approval batches A-F, btrfs notes). Nothing deleted or moved.
- out/ 174.8 GiB: SAFE 121.3 (batch A identity/side-runs, B old milestone/demo dirs), REGENERABLE 38.8 (Fells chain steps, batch D), UNSURE 5.8 (m3b, perf1, pier1, demo4, demo35, cv9_r1), KEEP 9.0 (current, baseline, cv9, ref2, reg4, val2, m3v2, perf2, int1, reg3, brg4s2b).
- Outside out/: SAFE about 21 (build *_bytes/noflag, early build/tmp, verify7/9fells, rules5, terrainon_ident, tmp/e19-e21), UNSURE about 33 (envs torch/opensfm, mamba-root need downloads; build/tmp scripts), KEEP rest incl. private/.
- A-C = about 142 GiB; A-D about 181 GiB. Do not clear build/tmp/<task> if its out/<task> may be rebuilt (chain scripts live there).
- btrfs: no snapper configs, no /home/.snapshots (LOCAL-MEASURED); other snapshots UNKNOWN (subvolume list needs root). btrfs filesystem du shows copies are not reflinked.
- Caveat: bridges/real.py globs out/*/<region>/build/releases/*; run test_brg1/test_m2a/test_brg2 after batch B. tmp/tmp5fvq0kmd modified today: excluded.
Open: owner to confirm demo zips (demo6..33) are not the only copy of levels they installed.
