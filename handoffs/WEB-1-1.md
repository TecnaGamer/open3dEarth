# WEB-1 checkpoint 1 (PAUSE for the Earth gate, 2026-12-14)

## Done
- Read AGENTS.md, USER_DIRECTIVE_2026-12-14_baltimore_demo.md, research/places/demo30/PLAN.md.
- Surveyed: tools/beamng/web_view.py (DAE subset reader `read_tile`, texture encoding, look JS), compiler/ops/ui/privacy.py
  (Denylist load/pin rules), compiler/ops/export_package.py (FoldedDenylist text rule), compiler/attribution.py
  (`build(..., distributable=True)` fails closed on PRIVATE facts; DISTRIBUTION_STATUS constant BLOCKED), tools/check_public_text.py
  (lives in tools/, not compiler/), editor3d.js look (applyLook/makeEnv are closure-private).
- Found the cv9 (29g) build is NOT open-only: height facts open_only false, waterfront licence_class PRIVATE, pavilion facts and
  plaza paving spec licence_class PRIVATE, roof colour from MD iMAP 3-inch imagery (plan: EXCLUDED source).
- Wrote `<data>/web1/build_open.sh`: cv9 run9.sh flag set on the same release 88c56ad7 with `--facade-observations-open-only`,
  WITHOUT --waterfront, --pavilion-facts, --plaza-paving, --roof-colour-facts, with --no-zip, level o3e_fellspoint_web1.
- Started it; killed it on PAUSE (own pids 1882326/32/34/35). Nothing written (<data>/web1 is 4 KB).

## Plan (unchanged)
1. Run build_open.sh (about 5 min, 1 core, flock /tmp/o3e-heavy.lock).
2. compiler/web/: DAE->GLB converter (reuse web_view.read_tile logic, copied into compiler/web), quantised GLB per 128 m tile (L2),
   L1/L0 from the release visual.glb (coarser), packs per 1 km block (deflate + header index) with per-tile fallback if no Range,
   shared texture library (JPEG/PNG by sha256), denylist zone (zone + 45 m buffer, BUF_POINT_MM) replaced by release-only flat massing,
   tile scanner (text rule + zone geometry rule), open-only gate over build_report, credits page from attribution.build(distributable=True).
3. Reader: compiler/web/static (index.html, reader.js, view.js), vendored three r147 copied from <data>/cache.
4. Tests compiler/tests/test_web1*.py; browser check; screenshots research/places/web1/shots/.

## Continuation
Wait for coordinator 'clear', then `sh <data>/web1/build_open.sh > <data>/web1/build_open.log 2>&1` (background) and continue step 2.

## Update during PAUSE (code written, nothing run except import/syntax checks)
- New: compiler/web/{__init__,__main__,build,dae_read,gltf,scan,zone}.py, compiler/web/static/{index.html,reader.js,view.js,reader.css},
  compiler/tests/test_web1.py, research/places/web1/DESIGN_NOTES.md. `python -I -B -c "import compiler.web.build..."` OK; `node --check` OK.
- Next after 'clear': run test_web1 (light), then build_open.sh, then `python -I -B -m compiler.web build --build <data>/web1/build
  --release <cv9 release> --region compiler/real/regions/fellspoint_place3_cv9r.json --out <data>/web1/site`, then serve + Chrome.
