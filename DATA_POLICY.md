# DATA_POLICY (draft v0, 2026-12-03; user-approved scope: policy establishment only)

General: large data and generated products live OUTSIDE Git and outside this repo tree. Git holds only code, docs, small manifests
(checksums, source IDs, licence records). `.gitignore` blocks common data formats. Nothing large is acquired until the user approves a
disk-budget report. Storage root: UNDECIDED (user is cleaning up /home; ask where).

## Classes
| Class | Examples | Location (proposed) | Reproducible? | Retention / eviction |
|---|---|---|---|---|
| Raw source datasets | OSM extracts, DEM, lidar, imagery | `$DATA_ROOT/raw/<source>/<version>/` read-only, content-hashed | re-downloadable if source versioned | keep while a frozen manifest references it; evict when none do and re-download is cheap |
| Download caches | HTTP caches, partial downloads | `$DATA_ROOT/dlcache/` | yes | LRU, size cap, clearable anytime |
| Shared model weights | CV/ML models | `$DATA_ROOT/models/` single shared copy | yes | only with user approval; no duplicates across projects |
| Temporary processing | scratch | `$SCRATCH_ROOT/<task>/` | n/a | deleted at task end |
| Experiment outputs | disposable prototypes | `$DATA_ROOT/experiments/<exp-id>/` + small summary in repo `experiments/` | yes by manifest | delete after conclusion recorded |
| Benchmark artifacts | measurements | summaries in repo `benchmarks/`; bulk outside | yes | keep summaries, evict bulk |
| Canonical world data | authoritative reconstruction | `$DATA_ROOT/canonical/` content-addressed, backed up | needs frozen inputs | never evicted without user approval |
| Compiled world products | tiles/packages | `$DATA_ROOT/products/` immutable, content-addressed | yes | evict old releases per policy |
| Regional packages | per-region bundles | `$DATA_ROOT/packages/` | derived | rebuildable, evict first |
| Published releases | atomic world releases | external, user-authorized only | n/a | none yet; outward action needs permission |

## Preflight before any download/experiment (must report to user)
expected download size; extracted size; temporary working space; output size; peak disk usage; free space after; licence/rights status; whether a shared cache can serve it.

## Sharing with BeamNG.Earth
Goal: avoid duplicate raw data and caches where source licences and reproducibility allow (read-only shared raw store keyed by source+version+hash).
Not yet investigated (R-022). No access to BNE caches/telemetry/reports/credentials is authorized; only explicitly named inputs.

## Privacy
No private data assumed absent. Only access explicitly authorized inputs. Never send private data to external model services. No credentials or SSH config reads.
