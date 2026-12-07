# DESIGN TERR-3-V1: a thin corridor vertical slice inside the real compiler (Opus 5.5, 2026-12-07)

Status: opt-in (region param `corridor_v1`), Bergen profile only. Replaces nothing on the default path. The standalone
analytic corridor module (compiler/real/corridor/, R-TERR3*) is NOT extended; only its width resolver
(corridor/width.resolve_width) is reused.

## 1. Root invariant and the ONE mechanism
Level-0 surfaces already form one planar arrangement whose faces are draped by ONE pointwise height function,
`ground_z(x, y)` (scene.py: "one pointwise function, so shared vertices of neighbouring owners get identical heights").
That is the shared constraint. V1 changes only that function, inside declared corridor zones:

    Z(x, y) = ground_z(x, y)                                   outside every zone
    Z(x, y) = G + w(s) * (P(s, t) - G)                         on the platform  |t| <= hw
    Z(x, y) = G(x, y) + (1 - u) * (Z_edge - G_edge)            on the side ring hw < |t| <= hw + rw, u = (|t| - hw) / rw

G = ground_z (TIN + shore rule), (s, t) = projection on the stretch core line, Z_edge = the platform formula at the
platform-edge point on the same ray (proj + hw * (p - proj) / |p - proj|), G_edge = G there (so the ring carries the
edge displacement, decaying linearly to 0 at the outer edge, on top of the delivered ground's own shape), w(s) = min(1, s / Lt, (L - s) / Lt) the
longitudinal taper. Z is continuous and equals ground_z on the zone boundary and beyond, so:
- every owner (road, footway, terrain tile) draped with Z shares identical vertex heights on every shared edge: one
  ground/road boundary by construction, no conform pass, no second emitter, no T-junction;
- the platform edge, the ring outer edge and the core end caps are added as extra arrangement lines, so the ring is
  emitted as explicit triangles between the platform edge and the delivered ground (cut where G > Z_edge, fill where
  G < Z_edge);
- what replaces what: inside zones the draped DTM height is replaced by the platform; nothing else changes.

Platform P(s, t) = a(s) + b(s) t: per station (1 m), a least-squares plane z = a + b t + c ds fitted to G sampled on
|t| <= 0.8 hw, |ds| <= 1 m (the outer 20 % is excluded because the 1 m raster blurs the edge, DESIGN_TERR3 0.2).
a and b are INFERRED (R-TERR3V1): a local least-squares fit of the DTM, linearly interpolated between stations, is
explicit local smoothing of an observation, not a measurement of the pavement; they are labelled fitted centre
elevation and fitted crossfall. Linear interpolation between stations. No
smoothing beyond the 2 m x 1.6 hw fit window, no grade or crossfall clamp. NVDB centreline Z is reported against a(s)
(diagnostic), not used. Ring width rw per stretch = clamp(max |Z_edge - G_edge| / 0.667, 1, 4) m on a 0.5 m step
(0.667 = 1:1.5 fill/cut PRIOR, N200 [E]); a stretch needing more is rejected (`needs_retaining_wall`).

Coordinates (s, t) (R-TERR3V1 blocker 1, 2026-12-07): NOT nearest-point projection, which is discontinuous on the
inside of a bend (measured: 20 mm platform / 16 mm ring jump at 5.7 deg). The plane is cut by the angle bisector at every
interior core vertex (flat lines at the core ends); in the strip of segment i, t = signed distance to segment i's line and
s = cum_i + L_i d0 / (d0 + d1) (d0, d1 = distances to the strip's start / end bisector). Bisector points are equidistant
to both lines, so (s, t) is continuous; the contour |t| = r is exactly the MITRED buffer of the core, which is therefore
the zone and platform outline. A core whose neighbouring strips fold within |t| <= hw + rw is rejected (`strip_fold`).
Zones are never clipped by the region box (a clipped zone kept an active correction at the cut: 0.70 m step); cores keep
hw + rw_max + 1 m from the box edge (`region_edge`). The ring width rule is a sampled-displacement PRIOR (|Z_edge -
G_edge| / 0.667 at the stations), not a bound on the delivered ring slope.

## 2. Eligibility (narrow; everything else stays legacy with a recorded reason)
Per NVDB car segment part (after the existing tunnel/deck/z-filter cuts):
1. observed carriageway width: corridor/width.resolve_width over NVDB 838/583 Kjorebanebredde records mapped onto the
   segment by linear reference; the whole part must resolve to rank 1/2 sources (observed totals), one value within
   0.5 m (`no_observed_width`, `width_partial`, `width_varies`, `width_disagreement`);
2. core = part minus junction and structure neighbourhoods: other car-road polygons (buffer hw + 2 rw_max + 2 m),
   buildings / water (hw + rw_max + 1 m), decks, piers, tunnel cuts and bores (refline ext + hw + rw_max + 10 m);
   bends with radius < 2 (hw + rw_max) are cut out (projection ambiguity);
3. core pieces shorter than 2 Lt + 10 m are rejected (`short_after_trim`); zones of two stretches must not overlap.
The observed width is applied ONLY to segments that end with at least one treated stretch, and there ONLY on the
full-weight platform (core minus both tapers; width_rule `<source>(<w>mm)@platform+<legacy rule>`): where w(s) < 1 the
surface is still partly draped ground, so a widened strip there is drivable bank ([M] run 3: +6.3 m2 over-limit, all
in the 3 treated features at d = 3.4-3.8 m inside the tapers and on the draped ends). Outside the platform the legacy
footprint is kept, minus the inner zone; every other segment, including width-eligible ones whose core was trimmed away, keeps
its legacy polygon and lanes x 3.25 m width byte-for-byte. Zones are then re-checked against the FINAL car-road
footprints (`junction_recheck`): R-TERR3V1 blocker 2 - the final footprints (after restore and the platform rewrite) are
recomputed, a fresh index is built from them, and the check repeats until no stretch is removed (a removed stretch
restores a possibly wider legacy polygon). [M] The first opt-in compile applied the observed width to all 76 width-eligible
segments: 11 roads and 16 footways disappeared (wider car polygons swallowed neighbours), drivable area +11 000 m2,
bridge_end_steps 15 -> 18, road_headroom 25 -> 30 (out/terr3v1/ber_v1_bleed). That scope bleed is what this rule removes.
Option `join_continuations` (default off) merges eligible parts of equal width meeting end to end at a node where only two
car-road parts end, so only real junctions trim the core (dry run: 110 -> 155 m treated).

## 3. Ownership, labels, validation
No new owner type and no proof machinery: the EXISTING exact ownership gate (pipeline_real) and the release
validators judge the delivered mesh. Treated road features: z_rule `corridor_v1_platform`, height kind INFERRED (z_kind
already flags any vertex whose height differs from the field), provenance adds the width input and steps
`corridor-v1-width@1`, `corridor-v1-platform@1` (INFERS). Terrain/footway vertices moved by the ring are INFERRED by the
same rule; R-TERR3V1 blocker 3: every terrain tile and untreated road/footway with a vertex inside a zone ships
z_rule `dtm_field+corridor_v1_ring`, attr `corridor_v1` (stretch keys), the corridor steps and, when an OBSERVED-width
stretch is involved, the width inputs. Each stretch records `width_record_ids` (winning NVDB records). report.corridor_v1 lists every stretch (metres, width, rw, crossfall/grade stats) and every rejection reason
with metres.

## 4. Failure cases
- Platform far from ground (structure, wrong width): rw > 4 m -> rejected, never a wall.
- Projection ambiguity on tight bends: cut by the radius rule; any residual steep triangle is visible to validators
  (Z is a function, so no crack can arise).
- Shore: zones never touch water, so the shore raise and Z never compete.
- Decks/tunnels/refline sites read field.upper/lower and ground_z near structures: zones keep a margin larger than the
  refline extension, so no structure code reads a modified height.
- Buildings take base heights from field.sample: zones keep 1 m + rw from buildings.
- Determinism: stretch order = sorted segment keys; all inputs are digest-bound region inputs.
- Default output: every hook is behind `params.corridor_v1`; default region files are byte-identical (measured).

## 5. Acceptance (task brief)
Real Bergen opt-in compile passes the exact gate; no validator subcheck worse than out/reg4 (status, n_findings,
failing measures); report grade/crossfall before vs after on the treated area, coverage (metres treated, rejection
reasons), compile cost. Fail-first synthetic tests: compiler/tests/test_terr3v1.py.

## 6. Measured outcome (2026-12-07; handoffs/TERR-3-V1-final.md)
Bergen opt-in (run 4): exact gate PASS; no validator subcheck worse than out/reg4 (status, n_findings, failing measures);
treated 109.6 m (3 stretches, FV585); platform crossfall p50/p95 0.015/0.043 -> 0.006/0.023, area > 0.15 1.38 -> 0.14 m2;
default region output byte-identical to reg4. join_continuations (155 m) worsened road_vs_source
segments_below_cover_min 117 -> 118: kept off.
