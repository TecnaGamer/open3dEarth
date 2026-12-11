# RESEARCH REPORT: CV-2 E1 PAV-CHECK and E2 SURF-NL, stopped at the E1 registration gate

- Task: CV-2   Workstream: places / perception   Author model: Claude Sonnet 5.5 (measurement agent)   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION

1. **Executive summary**
   - Pre-registration: research/places/cv2/PREREG.md, sha256 9a3c7af5352b5407c17d45928b765050abc5d2914073897782290ae5fff0faaa, written before any score.
   - E1 registration gate FAILED (LOCAL-MEASURED): median |offset| between lidar building edges and the MD 2025 ortho is 1.81 m, bar <= 0.5 m (34 building components, p90 2.70 m, median vector (-0.20, -0.04) m).
   - Per the common rule the run stopped. No cards, no reader labels, no brick rule score, no E2 run.
   - Nothing left the machine: zero crops sent to Codex or any service. Nothing was fetched.
   - Post-hoc diagnostic (not the gate): 12 of 34 components are within 0.5 m; 13 of 34 sit on the +-2.0 m search boundary. The distribution is bimodal, so the failure is partly the method (merged blocks, edge ambiguity, roof lean in a non-true ortho) and not necessarily a global shift (HYPOTHESIS).
2. **Requirements and problem IDs**: cv1 section 8 rules; owner decision 2026-12-10 item 11; private exclusion mask applied first (25 of 367 walks masked, 0 of the 21 tag-learning walks; the 40 m buffer was applied to buildings too).
3. **Existing research**: see research/places/cv1/REPORT.md.
4. **Candidate approaches**: the registration measure used was whole-component edge-strength matching (PREREG s1).
5. **Comparative evaluation**: not reached.
6. **Failure modes**: components include whole row-house blocks and complexes; roof edges of 10-25 m buildings in a three-inch ortho lean by about 1-3 m if the product is not a true ortho (DEDUCED, unchecked); NAD83 realisation difference unmeasured separately; the 0.5 m lidar grid biases edges by up to 0.25 m per side.
7. **Dependencies**: PAV-1 decision 7c stays open: the 18-walk brick inference stays OFF (no aerial check done).
8. **Experiments**: E1 and E2 as pre-registered; scripts in `<data>/build/tmp/cv2/` (prep_walks.py, common.py, reg_check.py, result reg_result.json). Walk table: 367 walks, the PAV-1 18 = 21 tag-learning picks minus ways 277742996, 277742999, 819475930 that the waterfront file already decides.
9. **Recommendations**: insufficient evidence on brick. Before any retry, the owner or coordinator should choose: (a) a new pre-registered registration measure that is robust to lean (ground-level features such as kerb lines from lidar ground class, or single-building segments with the roof-to-eave correction), and keep the 0.5 m bar; or (b) accept the gate as a per-region check and run E2 on Rotterdam with its own pre-registered gate against BGT building outlines or AHN. The bar was not weakened here.
10. **Unresolved**: whether the MD three-inch product is a true ortho; whether E2 should run despite the E1 stop (it uses a different ortho; I stopped because the common rule says stop).
11. **References**: local only (data manifests under `<data>/raw/ortho_fellspoint_2026-12-08`, `derived/lidar1_2026-12-08`). Licence statements for the MD ortho ("State of Maryland" acknowledgement) and PDOK CC BY 4.0 were not re-read this round.
