"""BNE-1: whole-Earth size model for the instruction files (STORAGE.md sections 0 and 2). Every result is an ESTIMATE.
Inputs: "study" = a test described in STORAGE.md; "memory" = recalled, not looked up; else the repo document named beside it.
Usage: python3 storage_model.py [OUT.json]   (standard library only; writes nothing without OUT.json)"""
import json
import sys
TB = 1e12
F = 0.375                                   # Fells km2 (instr1 DESIGN.md:9)
# ---- 1. Fells today (format 2; class split only exists for format 1, scaled per level) -------------------------------
L2 = dict(roads_surface=964849, kerbs=851313, roofs=542041, markings=126590, waterfront=100013, water=34576, trees=25689, soil=23354, furniture=22585, pavilions=18142)
FAC1, L1_1, L0_1, HG = 1144092, 1286872, 65310, 2407                            # instr4 DESIGN_NOTES.md:178-191
S2, S1_ = 2332742 / sum(L2.values()), 1162282 / L1_1                            # instr5 DESIGN_NOTES.md:96 (format 2 per level)
tri1 = dict(building=157940, terrain=90793, roads=82976, footways=36427, kerbs=25486, water=11601, quay=2642)   # instr5:51
f2 = {k: v * S2 for k, v in L2.items()}; l1 = {k: 1162282 * v / sum(tri1.values()) for k, v in tri1.items()}
tot = 4706571; parts = FAC1 + sum(f2.values()) + 1162282 + 69520
print('check: L2 classes sum', sum(L2.values()), '= 2,709,152; all format 1', sum(L2.values()) + FAC1 + L1_1 + L0_1 + HG, '= 5,207,833; format 2 parts', round(parts), 'vs served', tot)
print('format 2 MB/km2 %.2f; parametric share %.1f %%' % (tot / F / 1e6, 100 * (FAC1 + HG) / tot))
rows = [('facades (records)', FAC1)] + sorted(((k + ' L2', v) for k, v in f2.items()), key=lambda t: -t[1]) + [('L1 (all, triangles)', 1162282), ('L0', 69520)]
for k, v in rows: print(f'  {k:24s} {v/1e3:8.0f} KB  {v/F/1e6:6.2f} MB/km2  {100*v/tot:5.1f} %')
NB = 1179
b_fac, b_roof, b_l1, b_l0 = FAC1 / 1177, f2['roofs'] / NB, l1['building'] / NB, 67113 / NB
b_today = b_fac + b_roof + b_l1 + b_l0
road_today = (f2['roads_surface'] + f2['kerbs'] + f2['markings'] + f2['soil'] + l1['roads'] + l1['footways'] + l1['kerbs']) / F
print('per building today: facade %.0f + roof %.0f + L1 %.0f + L0 %.0f = %.0f B; street surface today %.2f MB/km2 (Fells)' % (b_fac, b_roof, b_l1, b_l0, b_today, road_today / 1e6))
bt1 = 1162282 / 407865; bt2 = 2332742 / 506599
terr_today = 391569 * (bt1 + bt2)
print('B per stored triangle: L1 %.2f, L2 %.2f; Bergen terrain 391,569 tri/km2 (STORAGE_BASELINE.md:58) at both levels = %.2f MB/km2' % (bt1, bt2, terr_today / 1e6))

# ---- 2. land classes (million km2), buildings per km2, km of way per km2 ---------------------------------------------
# land 151.7, desert BW 27.1, ice 14.2, sea 358.4: study. built-up 3.0: docs/ROADMAP_PHASES.md:13. rest memory.
C = {  # area, bld/km2, road km/km2, today's street MB per km2 of land
 'dense urban':     (0.15, 2500, 25.0, road_today / 1e6),
 'suburban':        (0.65, 1000, 12.0, road_today / 1e6 * 12 / 25 * 0.7),
 'rural built':     (2.20,  700,  4.0, 4.0 * 0.03),
 'farmland':        (48.0,    3,  0.35, 0.35 * 0.015),
 'forest':          (40.6,  0.3,  0.15, 0.15 * 0.015),
 'desert':          (27.1,  0.1,  0.05, 0.05 * 0.015),
 'other open land': (18.8,  0.5,  0.10, 0.10 * 0.015),
 'ice':             (14.2,    0,  0.0, 0.0),
 'ocean':           (358.4,   0,  0.0, 0.0)}
land = [k for k in C if k != 'ocean']
A = sum(C[k][0] for k in land); B = sum(C[k][0] * C[k][1] for k in C) / 1e3; W = sum(C[k][0] * C[k][2] for k in C)
print('\nland %.1f M km2, buildings %.2f billion, ways %.1f M km' % (A, B, W))
OV2, IDX = 325, 642                         # brotli'd container of 6 chunks (study), index bytes per node (reader2 REVIEW.md 3.2-14)
def table(name, fn):
    print('\n' + name); T = [0, 0, 0]; agg = {}
    for k, v in C.items():
        r = [fn(k, v, i) for i in range(3)]; s = [sum(x.values()) for x in r]
        for i in range(3): T[i] += s[i]
        for l, x in r[1].items(): agg[l] = agg.get(l, 0) + x
        print(f'  {k:16s} {v[0]:6.2f} M km2  low {s[0]/TB:9.3f}  mid {s[1]/TB:9.3f}  high {s[2]/TB:9.3f} TB   mid {s[1]/v[0]/1e6/1e3:9.2f} KB/km2')
    print('  TOTAL low %.2f mid %.2f high %.2f TB' % tuple(t / TB for t in T)); print('  mid by layer (TB):', {l: round(x / TB, 3) for l, x in sorted(agg.items(), key=lambda t: -t[1])})
    return dict(total=[t / TB for t in T], layers={l: x / TB for l, x in agg.items()})
R = {}
# ---- A. today's format everywhere ------------------------------------------------------------------------------------
def today(k, v, i):
    a = v[0] * 1e6
    if k == 'ocean': return {'tiles': a / 4.194 * (133 + IDX)}                  # one tiny L0 object per 2,048 m tile, no mesh
    t = (0.35, 1.0, 1.3)[i] * terr_today * (0.3 if k == 'ice' else 1)             # low: gentle land needs a third of Bergen's triangles
    if k in ('dense urban', 'suburban'): t = l1['terrain'] / F                    # the city ground is in the street bytes; L1 TIN on top
    return {'buildings': a * v[1] * b_today * (0.6, 1, 1.2)[i], 'streets': a * v[3] * 1e6 * (0.5, 1, 1.5)[i], 'terrain': a * t, 'tiles': a / 0.016384 * (OV2 + IDX)}
R['A'] = table("A. TODAY'S FORMAT everywhere (stored triangles, 1 mm, one 128 m object per tile, no trees)", today)
# ---- B. the parametric rules planned in instr1 7 / reader2 R2, R4, nothing else changed --------------------------------
def planned(k, v, i):
    a = v[0] * 1e6
    if k == 'ocean': return {'tiles': a / 4.194 * (133 + IDX)}
    t = (61914, 61914, 160482)[i] / F * (0.5, 1, 1)[i]                            # 2 m or 1 m grid at 1 mm (instr1 DESIGN.md:54)
    return {'buildings': a * v[1] * (b_fac + (60, 100, 200)[i] + 70), 'streets': a * v[2] * (400, 1000, 4000)[i], 'terrain': a * t, 'tiles': a / 0.016384 * (OV2 + 32)}
R['B'] = table('B. PLANNED RULES (facade records kept, roofs/roads/kerbs/markings as records, 1-2 m height grid at 1 mm)', planned)
# ---- C. recipes + corrections ------------------------------------------------------------------------------------------
LIDAR = 18.37 / 137.5                       # share of ice-free land with any national DEM (study, upper bound)
def recipe(k, v, i):
    a = v[0] * 1e6
    if k == 'ocean': return {'terrain': a * (20, 60, 200)[i]}                      # sea floor / coast, coarse
    fine = (13700, 41800, 111700)[i]        # B/km2, 2 m posts: 1 m, 10 cm, 1 cm quantum, mean of 27 real windows (study, pyramid)
    coarse = (170, 1300, 2400)[i]           # 16 m posts at 25 cm (mid) / 5 cm (high); low: 32 m posts at 50 cm (DEDUCED: quarter of 16 m rate)
    sh = 0 if k == 'ice' else {'dense urban': .3, 'suburban': .3, 'rural built': .25}.get(k, LIDAR)
    if i == 2 and k != 'ice': sh = 1.0      # high: fine lidar for ALL ice-free land one day
    seen = (0.02, 0.10, 0.5)[i]             # share of buildings with observed corrections
    return {'terrain': a * (sh * fine + (1 - sh) * coarse), 'building recipe': a * v[1] * (20, 40, 80)[i], 'building corrections': a * v[1] * seen * (200, 400, b_fac)[i],
            'roads': a * v[2] * (250, 600, 2000)[i], 'land cover + vegetation fields': 0 if k == 'ice' else a * (150, 500, 2000)[i], 'stable ids': a * (v[1] + v[2] * 12) * (0, 8, 16)[i]}
R['C'] = table('C. RECIPES + CORRECTIONS (everything a rule can derive is not stored)', recipe)
for n in R:
    print(n, 'R2 storage at 0.015 $/GB-month (BNE HOSTING.md): mid %.0f $/month' % (R[n]['total'][1] * 1e3 * 0.015))
print('\nper-tree records: 22.5 B x 3.0e12 trees (memory) = %.0f TB; at 4 B %.0f TB' % (22.5 * 3, 12))
print('L2 objects on land at 128 m: %.2f billion; objects of 256 KB for C mid: %.1f million' % (A * 1e6 / .016384 / 1e9, R['C']['total'][1] * TB / 256e3 / 1e6))
# ---- compile time ------------------------------------------------------------------------------------------------------
y = 24 * 365.25
built = 3.0e6; rest = (A - 3.0 - 14.2) * 1e6
print('\ncore-min/km2: Fells 18.3 (speed1), Baltimore plan %.1f, 1,024 m sparse chunks %.1f' % (52.3 * 60 / 238.03, 6.9 * 60 / (116 * 1.048576)))
print('built-up: %.0f to %.0f core-years; other ice-free land at the sparse rate %.0f, at the 20 s fixed cost alone %.0f core-years' % (built * 13.18 / 60 / y, built * 18.3 / 60 / y, rest * 3.40 / 60 / y, rest / 1.048576 * 20 / 3600 / y))
print('raw lidar at Baltimore density %.1f MB/km2 x 18.4 M km2 = %.2f PB' % (15562757989 / 277 / 1e6, 15562757989 / 277 * 18.37e6 / 1e15))
rho = 297934 / 3150
print('Baltimore City today: %.0f Fells-equivalent km2 x 12.55 = %.2f GB' % (rho, rho * tot / F / 1e9))
if len(sys.argv) > 1:
    with open(sys.argv[1], 'w') as fh: json.dump(R, fh, indent=1)
