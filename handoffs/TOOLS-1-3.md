# TOOLS-1 checkpoint 3 (final, 2026-12-03)
Done: research/tools/TOOLS-1.md written (decision table, measurements, licences, failure modes, accounting).
City4CFD 0.8.2 source build OK (310 s); run 49.6 s / 1.39 GB, 113 buildings, two runs differ (OpenMP; OMP_NUM_THREADS not set: possible >6 threads, noted).
Verdicts: PDAL REUSE (with grid guards); val3dity REUSE (CI oracle, GPL external); Roofer DEFER (Norway); 3dfier REJECT; City4CFD REJECT;
CGAL DEFER; SUMO netconvert DEFER; ASAM QC DEFER (not attempted).
Open/continuation: Roofer param tuning vs 3D BAG RMSE; City4CFD with OMP_NUM_THREADS=1; Bergen point cloud (Hoydedata) to test PDAL/Roofer
in Norway; GEO-1 to consume the reproj findings. No commits made. No processes left running.
