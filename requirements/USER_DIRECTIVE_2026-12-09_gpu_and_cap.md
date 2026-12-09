# User decisions 2026-12-09: GPU use and data cap

Answers to two questions asked by the coordinator (verbatim option labels):

1. May a GPU build of PyTorch be installed (about 5 GB, public PyTorch site, project-only folder, no sudo, no
   account) and model jobs run at low priority, pausing whenever a game test is running?
   Answer: "Yes, install it (Recommended)".
2. Data folder at 128 of 150 GB; what to do?
   Answer: "Raise the cap to 250 GB".

Rules that follow: the data root cap is now 250 GB aggregate (disk is shared; keep `df -h /home` above 100 GB free).
GPU jobs: nice 19, one at a time, never while a game test or another session's GPU job runs (ask the BeamNG.Earth
coordinator for its GPU signal); isolated env only; weights only from public no-account sources with licences that allow
any use of outputs.
