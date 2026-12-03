# PROJECT_STATE (updated 2026-12-03)

- Phase: 1 (independent research) authorized 2026-12-03, wave 1. Production implementation NOT authorized. Local git only; no remote/push/publish. Name provisional (OSM-like open-source identity under consideration; no public branding).
- User limits: max 4 research + 2 review agents; no purchases, large downloads, model downloads, dependency installs; no SSH/remote/GPU experiments until user supplies info; no storage-heavy work while user cleans disk.
- Hardware (user): primary = Ryzen 7 5800XT, 64 GB, RX 7900 XTX 24 GB (AMD; nvidia-smi irrelevant). Remote NVIDIA + other LAN machines unspecified. See RESOURCES.md, DATA_POLICY.md.
- Correction: issue count is 46 (not 56); fixed.
- Coordinator: Claude Sonnet 5.5. Context target 200k.
- Repo: /home/tecnagamer/Documents/open3dearth, local git repo (no remote). Name: undecided.
- Records created: AGENTS, VISION, REQUIREMENTS, GLOSSARY, TASKS, DECISIONS, RISKS, requirements/traceability (46 issues), research/BACKLOG, research/templates/REPORT_TEMPLATE, requirements/source (frozen BNE report).
- Accepted decisions: none. Active tasks: T-000 (awaiting-user). Blocked: none. Agents running: none.
- Tooling found: Codex CLI 0.169.0 at ~/.local/bin/codex (plugin skills codex:setup/rescue available; model names unverified); Antigravity `agy` 1.5.18 present, gemini CLI absent; Claude subagent models: sonnet, opus, haiku, fable.
- Machine: 16 cores, 62 GB RAM (~34 GB available), /home 99% full (68 GB free), GPU is AMD RX 7900 XTX (nvidia-smi N/A).
- Standing external-action permissions: none.

## Model routing (initial, capability-based)
Research: Haiku (surveys of standards), Sonnet (general research), Opus/Fable (math, geometry, architecture). Design: Opus + Codex independently.
Implementation: n/a yet. Measurement: Haiku/Sonnet. Review: different family from author; Codex reviews Claude work and vice versa; max 2 reviewers concurrent.

## Next actions (need user)
1. Authorize wave 1 (8 tasks in TASKS.md) and review T-000.
2. Answer parameters below.
