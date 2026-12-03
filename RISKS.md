# RISKS (initial register, 2026-12-03)

| ID | Risk | Sev | Mitigation / owner |
|---|---|---|---|
| RK01 | Data licensing blocks redistribution of compiled products (OSM ODbL share-alike, imagery, lidar, Overture mix) | H | WS14 first; per-source rights matrix; unclear = blocked |
| RK02 | Storage/bandwidth cost of true-3D planetary products unaffordable | H | WS17 measured density per environment; tiered quality |
| RK03 | Single-owner geometry impossible with inconsistent sources (A1/A3 repeat) | H | WS01/03 invariants; synthetic ground truth before real data |
| RK04 | Floating-point determinism across CPUs/GPUs | M | WS16 contract; cross-arch diff experiment |
| RK05 | Scope: whole-planet ambition vs one-person resources | H | Phase gates; user decides scope cuts |
| RK06 | Local disk: /home 99% full (68 GB free); no working NVIDIA GPU driver (nvidia-smi fails) | M | No large downloads without approval; GPU experiments blocked until user confirms |
| RK07 | Agent consensus from shared sources mistaken for evidence | M | AGENTS.md rule 4; independent families |
| RK08 | Reuse of BNE ideas imports its architecture by accident | M | Treat BNE as requirements only; ADR for every cross-system choice |
| RK09 | Agent tooling gaps: gemini CLI absent; Codex model names/limits unverified | L | Verify via codex:setup before dispatch |
| RK10 | Unverified BNE numbers (statuses are as of memory-file dates, possibly stale) | L | Treat as regression cases, re-measure |
