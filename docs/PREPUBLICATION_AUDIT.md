# Pre-publication audit (2026-12-04, commit at HEAD of main; 122 commits, 583 tracked files, .git 23 MB)
Method: pattern scans of all reachable history and HEAD (counts only, nothing printed), blob-size ranking, extension census, manual review of risky directories. LOCAL-MEASURED unless noted. Not a legal opinion.

| Area | Finding | Severity | Action |
|---|---|---|---|
| Credentials/tokens/keys | No hits for AWS/GitHub/OpenAI/Slack tokens, PEM keys or key=value secrets in any reachable commit. No .env/.pem/.key/.ssh paths ever tracked. Secret-like words appear only in policy text (AGENTS.md, DATA_POLICY.md). | none | none |
| Private info | All 122 commits are authored with the user's personal email address (it becomes public on push). 118 commit messages carry a claude.ai session URL. 92 tracked files contain absolute paths under /home/tecnagamer (username only, no secrets). No IPs/hostnames. | **privacy decision** | needs user choice (below). No history rewritten. |
| Telemetry | `datasets/bne_workload/REPORT_public_v0.md` holds aggregates from BNE's *public* stats endpoints; no install IDs, player data or credentials. REQUEST.md documents what must never be collected. No private dashboard data present. | low | user may prefer to keep the BNE aggregate report private; say so and it is removed from the public tree |
| Restricted geographic data | No raw data, point clouds, rasters, tiles, glb/arrow/o3col or archives tracked, now or in history (extension scan). | none | .gitignore hardened to keep it so |
| Generated world products | None tracked. 64 renders (9.3 MB) in docs/screens derive from open data with attribution duties (see docs/DATA_LICENSING.md); 933 Rotterdam / 1,045 Bergen features in the renders carry OSM (ODbL) terms. | low-medium | attribution file added; user to confirm renders are acceptable |
| Real-data fixtures | `compiler/tests/fixtures_brg1/real_*.json` (3 files, 3-8 KB): NVDB facts (NLOD) and a few OSM-derived facts (ODbL, small) and an AHN-derived measurement. `compiler/real/regions/*.json` are bbox/config only. | low | keep with attribution; revisit with the ODbL decision |
| Large binaries | Largest blob 6.5 MB (experiments/XP-02/results.json), then 2.7 MB CSVs and 0.4 MB images. Nothing over 7 MB. | none | none |
| Machine-specific config | Absolute home paths in docs/scripts (92 files); `tools/eval/*.sh` hardcode them. | low | cosmetic; can be replaced by `$O3E_DATA` later |
| Third-party code | No vendored code. 28 pinned PyPI deps, all permissive (MPL-2.0 certifi is file-level). three.js is loaded from a local copy, not included. GPL tools (3dfier etc.) only invoked, never vendored. BNE ideas logged in research/BNE_REUSE.md, no BNE code copied. | none | THIRD_PARTY.md added |
| Software licence | **No LICENSE file exists. Nothing in the repo establishes a software licence.** | **blocker for "explicitly established"** | user decision needed |
| Research docs | Reviewed headings/greps: no private infra details beyond the BNE public endpoint name, no credentials, no private telemetry. Provider price research (R-024) is public information. | low | none |
| .gitignore | Previously only data/cache/*.tif etc.; now also builds, outputs, releases, envs, archives, glb/arrow/o3col, .env/keys, editor/agent dirs. 0 tracked files match the new ignores. | fixed | committed |

## Readiness
Added: README.md, CONTRIBUTING.md, SECURITY.md, THIRD_PARTY.md, docs/DATA_LICENSING.md, issue/PR templates, .github/workflows/tests.yml (manual or PR only, synthetic-fixture tests only, no data downloads, 20 min cap, read-only token). CI test selection verified locally: 63 tests pass without any data.
Not done (needs approval): creating the GitHub repository, adding a remote, pushing, enabling GitHub security features (secret scanning, push protection, Dependabot alerts, private vulnerability reporting, branch protection) which can only be set after the repo exists.
