# PAV-1 checkpoint 2 (design note written and hashed; no code, build or render yet), 2026-12-10

- compiler/adapters/beamng/DESIGN_PAV1.md sections 1-5 (through the "Stop rule" line) hashed before any code:
  sha256 e1cd51318615c070611eef30913bf4cf3412580c653a0dfa3c90bfdf1be42d2a
  (`<data>/build/tmp/pav1/prereg_s1-5.txt`, `prereg.sha256`). Results will be appended as section 6.
- Next: pavilion.py (producer + builder), paving.py, build.py/run.py hooks (flags --pavilion-order OBS,
  --pavilion-facts FILE, --plaza-paving SPEC), roof_elements skip set, compiler/tests/test_pav1.py.
- Assumptions: the release footprint is the authority for walls/collision; lidar gives roof form only (2 m offset
  recorded, not corrected). Owner fact lives only in `<data>/derived/pav1_2026-12-10/`.
