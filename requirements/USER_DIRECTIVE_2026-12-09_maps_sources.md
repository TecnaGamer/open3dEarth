# User decisions after MAPS-1 (2026-12-09)

User words (abridged): "for 1 look at mapillary.com/terms number 12 specifically, I'd like to use Mapillary if possible and here it says we may use it for commercial use. 2 I'm not sure what this means. 3 I approve." Also pointed to the Mapillary API documentation, OpenSfM, the Mapillary Vistas dataset and the Mapillary traffic sign dataset as related tools.

1. Mapillary: the owner wants to use it. Terms effective 2024-02-15, read 2026-12-09: section 12 lists permitted commercial purposes (improvement, training and development of products, maps, datasets, algorithms; services for clients) on conditions
   (no re-identification or unblurring of people or plates, processes against inadvertent disclosure of Content, incident notice to the address the Terms name). Section 11: attribute data taken via the API (Mapillary logo and link). Section 5.1: only published interfaces,
   no unapproved scraping, obey robots.txt. Our practice (official API with token, small boxes, images kept private, facts only) fits; the owner's reading and the quoted text are the basis. Not legal advice.
   Operating rules from now: never unblur or re-identify; images stay in the private data directory; attribution with logo/link where API-derived facts ship; keep to API limits and the bbox limit; no redistribution of images.
2. Share-alike: owner unsure; explained in plain words by the coordinator; default stays "no BY-SA image adaptations in the main world" until the owner decides after the explanation.
3. ODbL (OSM, Overture): owner approves. Coordinator reads this as approval to include ODbL data in the main world with a compliant packaging design (credit, notices, an offer of the underlying database); the design is still to be written and shown before release.

4. ODbL packaging direction (owner answer to a direct question, 2026-12-09): "License everything OSM-derived as ODbL". After two Codex reviews of the classification-based design returned CHANGES-REQUIRED, the owner chose this
   simpler rule: every released file whose build lineage includes OSM (or Overture ODbL themes) is released under ODbL 1.0 together with the full machine-readable database offer; MIT code and separately licensed assets stay outside as separate files;
   inputs that cannot be bound by ODbL stay out of the public build. Design: research/places/odbl1/DESIGN.md (round 3). Still a design: nothing is released; Codex review of round 3 pending. Not legal advice.

5. G6-1 shell regeneration owner decisions (2026-12-10): (1) approve a fifth independent review (different model family) before any code; (2) RETIRE old-format (v2) shell files, no need to support old data or levels yet; (3) strict refusal when a shell digest differs across machines: world generation must be deterministic across different machines. Design: compiler/adapters/beamng/DESIGN_G6_REGEN.md.

6. G6-1 outcome (owner, 2026-12-10): after five reviews of the shell-regeneration design (last: reviews/G6-1-REVIEW-codex-r2.md, CHANGES-REQUIRED, stop rule D2), PARK the redesign (compiler/adapters/beamng/DESIGN_G6_REGEN.md stays on file; resume only if shell-level accuracy becomes a priority) AND do the scope-cut: add a per-building observed HEIGHT fact path (labelled OBSERVED, evidence-backed) via the existing observation-facts mechanism, without touching G6 or lidar_shapes.py.

7. Owner decisions 2026-12-10 (answers to four direct questions):
   (a) Colour numbers measured from the private CC BY-SA street photos may go into a public colour table as numbers only (never the photos, never as texture).
   (b) The city edge-of-pavement layer stays evaluation-only for sidewalk and road shape (its source dates from 2000-2011); never a build input.
   (c) The 18-walk brick inference near the plaza (PAV-1) is to be checked against aerial imagery first; it stays off in any build until the check.
   (d) Street trees: keep the 18 OSM-confirmed trees for now. The canopy height map (TREE-2) is measured but nothing from it enters a build until its licence is settled in writing; no weaker lidar rule.
   (e) Standing instruction: when the owner must decide something, post it as a question.

8. Owner decision 2026-12-10: GROUND-4 worst-tile walk-height bar (A2.4, +/-0.06 m; measured +0.074 m deficit mode, +0.0612 m station escalation) is ACCEPTED as a residual. Median error is within 0.025 m. No further tuning of it now; a per-way kerb-height correction (150 mm default vs measured median 125 mm) stays a possible later task.

9. Owner decisions 2026-12-10 (answers to four direct questions after the ML-1 strategy report, research/places/ml1/REPORT.md):
   (a) Natural environments: target is STATISTICALLY right (cover, height and density distributions match reality; individual trees invented), not instance-right.
   (b) One-off GPU training runs on private LAN hardware are allowed; inference and verification stay CPU-reference with results baked into pinned facts files; the shared main-PC GPU window rules are unchanged. No hardware details go in the public repo.
   (c) A data download budget of up to 1 GB in total is approved for the first learned-component and natural-environment experiments (public open data only, each download in its own empty directory, size estimated first, each licence re-read on its primary page first).
   (d) Priors trained on OSM features MAY ship inside the instruction set as ODbL material (the owner chose this over "baked facts only"); the ODBL-1 packaging design (parked) must cover it before any distribution. Not legal advice.

10. Owner decision 2026-12-10 on licences, in the owner's words: "I don't really care what the license is. As long as we're allowed to use it." Reading (coordinator, confirmed with the owner by a direct question): licence TYPE is not a criterion. Attribution, notice and share-alike conditions are accepted and are complied with and recorded; a source is usable when its terms permit our use. The owner further decided: the project STAYS NON-COMMERCIAL (free, never sold), so non-commercial (NC) licences count as allowed. Consequences to apply: (a) this supersedes the older "main world uses only data that allows any use" rule in research/places/LICENCES_BALTIMORE.md section 5 for NC data; (b) sources earlier set aside only for NC terms (for example GlobalBuildingAtlas, WorldClim, FABDEM, MERIT's NC option) may be reconsidered, each after its terms are read on the primary page; (c) every NC-derived output MUST carry its NC lineage in the terms registry so the NC restriction stays visible to downstream users; (d) unclear terms (for example Copernicus GLO-30's two licences, a source with no stated licence) still block until read and resolved: "allowed to use" must be shown, not assumed; (e) nothing else changes: no spending, no accounts, no outward contact, photos remain measurement-only. Not legal advice.

11. Owner decisions 2026-12-10 (answers to four direct questions after the CV-1 report, research/places/cv1/REPORT.md; the owner also asked for computer vision on satellite/aerial and, where allowed, street imagery):
   (a) Facts measured from the Maryland 2025 three-inch orthophoto (surface class, roof colour, paint) MAY be public, facts only (never the photo), carrying the "State of Maryland" acknowledgement the item licence asks for.
   (b) Models or data marked "research/academic purposes only" (SAM 2.1 via SA-1B, SegFormer, Depth Pro, LoveDA, ADE20K, eTRIMS) are NOT allowed; use permissively licensed models (for example DINOv2, Apache-2.0). Their wording stays ambiguous, so "allowed" is not shown.
   (c) Small crops of public orthophotos (Maryland, PDOK) MAY be sent to a non-Claude model service (Codex or Gemini) for blind second-reader labelling. Public imagery only; never any private area; no credentials.
   (d) Fetches within the 1 GB budget approved: DINOv2-S weights (about 85 MB), NAIP windows for the two NAT-1 tiles (10-25 MB), one Maryland six-inch second-date window (10-15 MB); each size-checked first, own empty folder, primary-page licence re-read first.
   Google Street View / Maps imagery: no allowed path was found; the AERIAL-1 Google observations stay evaluation-only. Not legal advice.

12. Owner decision 2026-12-10 (direct question after GROUND-6): ramp recall is REDEFINED. Kerb-position nodes (barrier=kerb and similar) are scored by recall of a generated ramp site; `highway=crossing`+`kerb=lowered` nodes lying on a car-way centreline (they tag a crossing, not a kerb position) are scored by "a ramp exists along that crossing way within 6 m". The new metric is pre-registered and labelled as a redefinition; the earlier 0.90 recall failures (GROUND-5, GROUND-6, max reachable 0.82) stay on record and are not erased.
