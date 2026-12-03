# RESOURCES (potential compute; updated 2026-12-03)

| Machine | Status | Hardware | Notes |
|---|---|---|---|
| primary workstation (this host, CachyOS) | local, usable | Ryzen 7 5800XT (8c/16t), 64 GB RAM (~62 GiB visible), AMD Radeon RX 7900 XTX 24 GB (user-stated; not yet probed) | nvidia-smi failure is expected on AMD; GPU stack (ROCm/Vulkan) unverified. /home 99% full, ~68 GB free (user cleaning up). |
| remote NVIDIA workstation (SSH, LAN) | NOT CONNECTED | unknown GPU/OS/RAM/disk | No connection, install or experiment until user supplies connection info and authorization. |
| other LAN computers ("several others") | NOT CONNECTED | unknown | Same restriction. |

Rules: do not require all compiler components to share one GPU backend. Treat AMD-compatible and CUDA-dependent jobs as separate worker classes (research task R-016).
Do not change drivers or system settings. Do not probe GPU hardware beyond read-only listing until asked.
