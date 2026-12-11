# CV-6 final: hand control points, 2026-12-11
- Prereg sha256 389b20b813c9e11068903848f261e9d760335de96c491e2a0f18810a986d9c92 (hashed before; amendments A1-A4 labelled, file hash f1144fb3...b1e2). Report research/places/cv6/REPORT.md; points research/places/cv6/points.json sha256 3dcaf155659a6bed4c854b977b41ffde4b051044147a6071d97d9f35d8aec5ee.
- 21 points, outside private zone, R1 = me, R2 = Codex CLI (blind, crops+definitions only). Agreement median 0.08 m, p90 0.18, max 0.33: bar MET.
- Ortho minus geometry (OSM footprint corner vertex): mean E 0.00 N -0.01 m (95 % CI +-0.15), median vec E +0.06 N +0.01, |v| median 0.28, p90 0.75, max 1.46. No global shift, no warp (LOO affine no better), pure scatter.
- Prereg verdict: shift bar p90 0.50 not met (0.80), warp not met; branch GEOMETRY-OR-ORTHO SCATTER, but median already < 0.3 m with no correction. CV-3 0.84 m and CV-4 +-4 m are not reproduced: those were method/lidar-feature failures (DEDUCED).
- Limits: reference is OSM xy not lidar; all points roof-outline corners (no ground-level points); R1 glimpsed R2 for P04-P07; n=21 detects shift >~0.2 m. Nothing applied, nothing committed.
- Owner: D1 drop ortho-misregistration hypothesis; D2 lidar-vs-ortho needs a lidar-based hand set if still wanted; D3 ortho facts regional with 0.3/0.75/1.5 m allowance.
