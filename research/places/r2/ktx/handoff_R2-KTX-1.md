# R2-KTX checkpoint 1 (2026-12-16, kept in the assigned dir instead of handoffs/ because the dispatch limits writes)
- Done: census (census.json: 33 objects, 202 materials, 199 textures, 7,392,728 WebP bytes, 52.96 Mpx); scripts
  ktx_trial.py (encode/extract/metrics), contact.py (sheets), summarize.py (tables); determinism check (ETC1S q192 and
  UASTC RDO, --threads 1: identical sha256 on two runs, 1 texture); brick-tint check (per-channel affine R2 median 0.91).
- Running: `ktx_trial.py` on the 45-texture sample, log <data>/r2/ktx_trial/run_sample.log, output results.csv.
- Remaining: summarize.py, contact.py (check sizes < 1.5 MB), optionally `--all` for measured whole-set bytes,
  write research/places/r2/KTX_TRIAL.md (11 sections), hand back <= 8 lines.
- Assumptions: reference = decoded WebP; materials referenced = byte scan of .o3i (JSON arrays + FMAT palette, upper bound).
- 2026-12-16 update: COMPLETE. Sample + extra runs done (results.csv, results_extra.csv), tables.md/summary.json, 4 sheets
  (2.06 MB total), report research/places/r2/KTX_TRIAL.md (recommendation NOT-YET; ETC1S rejected for colour/normal).
  Not done: `--all` whole-set measured run (whole-set download bytes are ESTIMATE from per-role sample ratios).
