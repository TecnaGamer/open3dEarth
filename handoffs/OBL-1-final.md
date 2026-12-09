# OBL-1 final hand-off (2026-12-09)

- Task: OBL-1   Role: researcher   Model: claude-opus-5-5. Helper OBL-1b (claude-sonnet, read-only, benchmark
  licences).
- Report: `research/places/OBLIQUE_SURVEY.md` (REPORT_TEMPLATE, 11 sections, evidence labels). Checkpoint:
  `handoffs/OBL-1-1.md`.

## Done
- Surveyed open and commons sources, government oblique programmes and city meshes in 13 countries and cities, and
  12 research benchmarks. Each has a licence reading and a label.
- Checked coverage of both test places:
  - OpenAerialMap: 0 images in each (LOCAL-MEASURED).
  - Maryland: obliques are a licensed buy-up. Netherlands: no open oblique product found.
  - Commons: 1 Fells Point drone oblique and 5 Rotterdam elevated views, all licence-clear.
- Fetched those 6 Commons images (25 MB) to `<data>/raw/oblique_2026-12-09/`, with a MANIFEST (sha256 plus Commons
  sha1 check, all ok), README and raw API JSON. MANIFEST sha256 `964ad90a...e697`. Nothing executed.

## Key findings
1. No open posed obliques exist at either test place. Approach B (solving the camera for an unposed photo against
   lidar) is the only near-term route there.
2. Danish Skråfoto is the best open national programme. Terms allow commercial use with a credit line (PUBLISHED,
   PDF read). The STAC API returns 401 without a token, so a free account is needed (user decision).
3. TUM2TWIN (Munich UAV obliques with RTK poses and LoD3 truth) is CC BY 4.0 per its repo page. The LICENSE text and
   repo revision were not read. The UAV part is about 6 GB, so a fetch needs approval.
4. Explicitly restricted, out of the main world: UrbanBIS, UrbanScene3D, UseGeo, and the 3drotterdam.nl textures.

## Assumptions and caveats
- Many government rows rest on search excerpts or model page summaries. Re-read the primary pages before any licence
  decision.
- The Danish orientation metadata is a HYPOTHESIS.
- Licence readings are not legal advice.
- The Fells Point image is a sunset shot, so colour is biased.
- Acceptance thresholds in section 8 are proposals, not run.

## Failed attempts
- Commons API with a Python client and a generic user agent: HTTP 429. Plain curl worked later.
- Pages that failed: beeldmateriaal.nl/data-room (404), dataforsyningen.dk/data/981 (404),
  the docs STAC page (404), and the hri.fi and avoindata HTML pages (403). The CKAN API worked instead.

## Open questions for the coordinator or user
- Approve a free Dataforsyningen account (token) for E2?
- Approve a TUM2TWIN subset fetch (size to be listed first)?
- Approve the ISPRS/EuroSDR registration form?

## Exact continuation
- E1: solve the camera of the Fells Point image against the held 2024 lidar and footprints. The pass criteria are in
  report section 8.
- Then E2, E3 and E4 per the staged plan in section 9.
- No commits were made. No GPU was used.
