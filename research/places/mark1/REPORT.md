# RESEARCH REPORT: MARK-1, US road-marking rules for OSM-driven generation (Fells Point, Baltimore)

- Task: MARK-1   Workstream: ground-level realism   Author model: Sonnet 5.5   Date: 2026-12-10
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION

## 1. Executive summary
- PUBLISHED: MUTCD 11th Edition (Dec 2023) Part 3 and Chapter 9E give most dimensions needed. Text was read from the FHWA PDF (text extraction, figures only partly legible). FHWA now lists "11th Edition with Revision 1, Dec 2025"; Revision 1 was NOT read, so numbers below may have been touched by it (unverified).
- Hard numbers exist for: line widths, centreline/lane-line dash pattern, crosswalk styles, stop-line width and setback, shared-lane marking placement, bike symbol size, parallel-stall length.
- NOT in MUTCD: angled-stall angle, stall depth/width for angled bays, bike lane width, sharrow symbol drawing, stop-line width default. Those are ESTIMATE defaults here. Baltimore DOT has an angle-parking line dataset (lead only, licence agreement required).
- Whether a mark exists at all (centreline, edge line, crosswalk, stop line) is mostly engineering judgement; OSM only gives partial signals. Output should be flagged "inferred" per feature.
- Maryland: only a 2011 MdMUTCD page was found; adoption of the 11th Edition by Maryland is unconfirmed (federal deadline 2026-01-18). Treat the federal text as the baseline; a Maryland difference is possible and unchecked.
- CC0 paint-wear assets exist on ambientCG (Road007 and others, CC0 per its licence page).

## 2. Requirements and problem IDs
GROUND-1 finding 2: Fells Point has no markings (compiler/real/markings supports NO/NL only; the BeamNG adapter draws zebra paint only for crossing:markings=zebra/crossing=zebra). Invariant: every feature carries source and an "inferred vs observed" flag; geometry placed against lidar kerb lines; no per-place hand work. OSM-derived output is ODbL (publication blocked until ODBL-1).

## 3. Existing research and implementations (sources, all read 2026-12-10)
- MUTCD 11th Ed. Part 3 (sections 3A.03, 3A.04, 3B.01-3B.03, 3B.06, 3B.09, 3B.10, 3B.19, 3B.23, 3B.27, 3C.02-3C.08) and Part 9 chapter 9E (9E.01, 9E.06, 9E.09), https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/part3.pdf and part9.pdf. Federal publication; the FHWA pages read state no copyright or reuse terms (insufficient evidence for a formal licence statement; US federal works are generally not copyrightable under 17 USC 105, DEDUCED, non-advice). Paraphrased here only.
- Maryland: https://roads.maryland.gov/mdotsha/pages/index.aspx?PageId=835 titles the manual "2011 Edition"; MDOT presentation (cav.mdot.maryland.gov, Aug 2024) says Maryland planned to review/adopt the 11th Edition. SHA Bicycle Guidelines May 2026 PDF returned HTTP 403 (not read).
- Baltimore: Baltimore DOT "Angle Parking" ArcGIS layer metadata (services3.arcgis.com/ZTvQ9NuONePFYofE ... AngleParking) lists angle-parking street segments, 2011 vintage, "License agreement required", extent covers the city. No published Baltimore marking standard or Book of Standards text was retrieved.
- Baltimore pavement-messages layer already noted in ground2 report (downtown, licence unproven).

## 4. Candidate approaches
A. Rule-based generation from OSM tags with MUTCD defaults (this report). B. Observation (imagery/orthophoto detection) for presence; not available worldwide, out of scope. Recommended: A for geometry and style, with B-style observation overriding where later available.

## 5. Machine-usable rule table
Conversions: 1 in = 0.0254 m, 1 ft = 0.3048 m. "Src" is the MUTCD section; ESTIMATE rows are not in MUTCD.

| Feature | Applies when (OSM) | Geometry (m) with source value | Colour / material | Label |
|---|---|---|---|---|
| Normal line width | all longitudinal lines | 0.10-0.15 (4-6 in, 3A.04 para 2A). Default 0.10 local, 0.15 arterial | white/yellow, thermoplastic or paint | PUBLISHED range; default ESTIMATE |
| Wide line | channelising, emphasis | >= 2 x normal (3A.04) = 0.20-0.30 | as line | PUBLISHED |
| Double line | two-direction no-passing | two normal lines, gap visible, gap <= 2 x line width (3A.04 para 3) => 0.10-0.30 | yellow | PUBLISHED |
| Yellow centreline, broken | two-way (oneway not set), lanes=2 or unset on highway=primary/secondary/tertiary/unclassified with carriageway >= 6.1 m (20 ft) | dash 3.05 (10 ft), gap 9.14 (30 ft) (3A.04 para 6, 10:30 ratio allowed) | yellow | PUBLISHED pattern; whether to mark: ESTIMATE |
| Centreline warrant | urban arterial/collector, traveled way >= 20 ft and ADT >= 6,000 (shall) or >= 4,000 (should); any 3+ lane two-way street (shall) (3B.02) | n/a | n/a | PUBLISHED rule; ADT NOT in OSM; ESTIMATE: arterial/collector classes yes, residential only if width >= 4.9 m (16 ft, "may" 3B.02 para 4), else none |
| Four or more lanes two-way undivided | lanes>=4, no oneway | two solid yellow, no dashes (3B.01 para 6) | yellow | PUBLISHED |
| Two-way left-turn lane | lanes:both_ways=1 or turn:lanes middle "left" | solid+broken yellow each side (3B.05; not quoted) | yellow | PUBLISHED (section named, dims not extracted) |
| No-passing at crosswalks | approach to crosswalk on a two-way street with centreline | switch dashed to double solid on approach (3B.03 para 2D). Length is engineering judgement; no value read | yellow | PUBLISHED rule; length ESTIMATE |
| Lane line | oneway=yes or carriageway with >=2 same-direction lanes, lanes>=2 | broken 3.05 / 9.14; solid where turn lane begins (3B.06) | white | PUBLISHED |
| Edge line (right) | only where no kerb or parking edge (3B.10 para 5 allows omit where kerb/parking delineates) | 0.10-0.15 | white (right), yellow (left edge of one-way) (3B.09) | PUBLISHED; for kerbed urban streets default NONE (DEDUCED) |
| Parking space marking | parking:*=lane and parking:*:orientation=parallel | white T/ticks: stall length 22-26 ft = 6.7-7.9 m, end space about 6.1 m (20 ft); tick 4-6 in; figure labels 8 ft (2.44 m, reading of extracted figure, low confidence) (Fig 3B-23, 3B.27 para 1) | white | PUBLISHED length; many streets have no stall paint (ESTIMATE: mark only if parking:*:markings=yes or unknown on commercial streets) |
| Angled stall | parking:*:orientation=diagonal/perpendicular | MUTCD 11th Part 3 gives no angled dimensions (grep of Part 3 found none). Default stall width 2.74 m (9 ft), depth 5.5 m (18 ft) perpendicular, 45 or 60 degree diagonal; line width 0.10 | white | ESTIMATE; angle available from Baltimore DOT AngleParking layer (licence agreement) |
| Disabled stall | amenity=parking_space + capacity:disabled / wheelchair | blue supplementary lines allowed (3A.03 para 6, 3B.27 para 3) | white + blue | PUBLISHED rule; location needs observation |
| Crosswalk: transverse | crossing:markings=lines, or crossing=marked/uncontrolled without style, at signal or stop-controlled approach (3C.04) | two lines each 0.15-0.61 (6-24 in); default 0.30 (12 in). Crosswalk width >= 1.83 (6 ft); >= 2.44 (8 ft) midblock when speed >= 40 mph (3C.03) | white | PUBLISHED limits; default ESTIMATE |
| Crosswalk: longitudinal bar ("zebra"/"continental") | crossing:markings=zebra | bars parallel to traffic, bar width 0.30-0.61 (12-24 in), lateral gap 0.30-1.52 (12-60 in) and <= 2.5 x bar width; min 3 bars; crosswalk width >= 1.83 (3C.05, 3C.06). Defaults bar 0.46, gap 0.46 | white | PUBLISHED limits; defaults ESTIMATE |
| Crosswalk: ladder | crossing:markings=ladder (and ladder:skewed) | two transverse lines 0.15-0.61 plus interior bars 0.30-0.61 wide, gaps 0.30-1.52 and <= 2.5 x bar (3C.07); skewed: bars may rotate up to 45 degrees (3C.07 para 7) | white | PUBLISHED |
| Crosswalk: bar pair | not in OSM vocabulary | each bar 0.20-0.30 (8-12 in), gap = bar width, pair spacing 0.61-1.52, no transverse lines (3C.08) | white | PUBLISHED; never inferred |
| Crosswalk presence | highway=crossing node/way, crossing:markings not no | at non-intersection locations high-visibility should be used (3C.03 para 7); at uncontrolled approaches an engineering study is needed (3C.02 para 4) | white | PUBLISHED; style default if style unknown: `lines` at signals/stops, bar at others (ESTIMATE) |
| Curb ramps within crosswalk | any marked crosswalk with ramps | marking must be located so ramps lie within the extension of the crosswalk markings (3C.03 para 9) | n/a | PUBLISHED; use GROUND-1 ramp sites to snap crossing axis |
| Stop line | node highway=stop or traffic_signals on the approach, direction known | solid white, width 0.30-0.61 (12-24 in) (3B.19 para 5, guidance); default 0.46; placed >= 1.22 m (4 ft) before nearest crosswalk line; if no crosswalk, 1.22-9.14 m (4-30 ft) from the intersecting traveled way edge (para 13) | white | PUBLISHED; width default ESTIMATE |
| Stop line not used | give_way, or uncontrolled approach where state law requires yielding to pedestrians (3B.19 para 3) | none | n/a | PUBLISHED |
| Yield line | highway=give_way | row of white isosceles triangles, base 0.30-0.61, height 1.5 x base, gap 0.08-0.30 (3B.19 para 12) | white | PUBLISHED |
| Advance stop line, multi-lane uncontrolled crosswalk | lanes>=2 per direction at an unsignalised marked crossing | line 6.1-15.2 m (20-50 ft) before crosswalk (3B.19 para 15) | white | PUBLISHED; usually has signs, needs observation |
| Bike lane | cycleway=lane / cycleway:right=lane | line normal width white; width NOT in text read. Default 1.52 m (5 ft), 1.22 m (4 ft) where narrow. Symbol and word legends sized 72 in (1.83 m) long (Fig 9E-1, 9E.01) | white; green paint optional (3H.06, not read) | symbol PUBLISHED; width ESTIMATE |
| Bike lane buffer | cycleway:*:buffer or separation=* | buffer bounded by solid white both sides; width >= 3 x line width; chevrons or diagonals if buffer wider than 3 ft (9E.06) | white | PUBLISHED |
| Shared-lane marking (sharrow) | cycleway=shared_lane, maxspeed < 40 mph | centre >= 3.66 m (12 ft) from kerb face with parallel parking, else >= 1.22 m (4 ft) from kerb if outer lane < 14 ft; spacing 15.2-76.2 m (50-250 ft); first marking <= 15.2 m (50 ft) after an intersection (9E.09 paras 3, 7-10). Not in bike lanes, shoulders | white, optional black background | PUBLISHED placement; symbol outline in "Standard Highway Signs" (not read) |
| Lane-use arrows | turn:lanes with left/right/through values | in exclusive turn lanes at least two arrows, one at upstream end and one nearer the stop line (3B.23 para 4); arrow size/spacing not read | white | PUBLISHED rule; shape ESTIMATE |
| Speed hump markings | traffic_calming=hump/table | 3B.29 (not read) | white | insufficient evidence |
| Curb paint | parking regulations | local colours allowed (3B.18) | local | not derivable |
| Colours | n/a | white = same-direction separation and right edge; yellow = opposing separation and left edge of one-way (3A.03); optional black contrast | | PUBLISHED |

## 6. Failure modes and limitations
- Text extracted from PDF; figure dimensions (Fig 3B-23, 3C-1) cross-checked against body text only partly. Revision 1 (Dec 2025) unread. Maryland or Baltimore supplements could change defaults (UNVERIFIED).
- OSM tags are sparse: crossing:markings missing on 59 of 127 nodes is explicit "no" in this area, but unset tags are common elsewhere. Defaults will paint marks that may not exist.
- Dashed pattern phase against intersections, driveways, parking pockets requires route-level logic not given by MUTCD.

## 7. Cross-system dependencies
compiler/real/markings (conventions registry has NO/NL only; add a US profile), BeamNG adapter paint path (draped at +0.02 m, zebra only), kerb_osm ramp sites (snap crossing axis), ODBL-1 gate (OSM-derived geometry). This report writes nothing to compiler.

## 8. Recommended experiments and acceptance criteria (set before running)
1. Generate markings for 10 Fells Point blocks, compare visually with owner-supplied reference views (Broadway Square angled parking). Accept if every crossing with crossing:markings in {lines, ladder, zebra, yes} has a mark of the right style and no mark overlaps a kerb ramp or sits outside the carriageway.
2. Validate against deliberately invalid fixtures: crosswalk < 1.83 m, bar gap > 2.5 x width, stop line < 1.22 m from crosswalk, double line gap > 2 x width must all be rejected.
3. Spot-check 20 locations against free street-level imagery (observation, not ingestion) to measure precision of the "mark if tag-implied" default per feature class.

## 9. Recommendations supported by evidence
- Implement a US profile using the PUBLISHED ranges as hard validators and the ESTIMATE defaults as tunable, each marking carrying `source=osm-tag-inferred` and `rule=MUTCD-<section>`.
- Priority order by evidence strength: crosswalks from crossing:markings, stop lines at stop/signal nodes, lane lines, parking stalls, centrelines, bike/sharrows.
- NOT derivable without imagery: whether stall paint, centreline, edge line or stop line actually exist; crosswalk style where tag missing; stall angle for individual blocks (OSM orientation only), stall width; bike lane width and colour (green paint); arrow shapes and positions; legends (STOP/ONLY/BIKE); paint wear; curb colours; speed-hump markings; Revision 1 deltas.

## 10. Unresolved questions
Maryland MdMUTCD edition in force; Baltimore DOT marking standard and the angle-parking layer licence terms; bike lane width standard (SHA 2026 guide 403); sharrow symbol dimensions; Revision 1 changes.

## 11. Primary-source references (accessed 2026-12-10)
- FHWA MUTCD 11th Ed. Part 3: https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/part3.pdf (federal publication; FHWA pages state no reuse terms)
- FHWA MUTCD 11th Ed. Part 9: https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/part9.pdf
- Revision 1 notice: https://mutcd.fhwa.dot.gov/kno_11th_Editionr1.htm (not read in detail)
- MDOT SHA MdMUTCD page: https://roads.maryland.gov/mdotsha/pages/index.aspx?PageId=835
- MDOT presentation: https://cav.mdot.maryland.gov/wp-content/uploads/2024/08/MUTCD-Review-_-Adoption-11th-Edition-MKim.pdf (search snippet only)
- Baltimore AngleParking metadata: https://services3.arcgis.com/ZTvQ9NuONePFYofE/ArcGIS/rest/services/AngleParking/FeatureServer/info/metadata ("License agreement required")
- ambientCG licence: https://docs.ambientcg.com/license/ (CC0 1.0 Universal, no attribution needed, commercial use allowed). Assets from the API query https://ambientcg.com/api/v2/full_json (read 14 of 51 results): Road007 (centre dashed line markings), Road008A, Road011A (yellow striped), Road012B/C, Road009C, Road013A, Road015C (cracked/worn asphalt), Asphalt033. Each asset page was not individually opened; they fall under the site licence page. Paid sets (Poliigon, aitextured, CGTrader) excluded. Several OpenGameArt items are CC0 but unverified per page.
