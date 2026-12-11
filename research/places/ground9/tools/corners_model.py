"""GROUND-9 A: block corners of our compiled carriageway (ground6 ctx2.pkl = same road geometry as level 23 sites) -> corners.json"""
import pickle, json, numpy as np, shapely, sys
O = np.array([362580.0, 4349475.0])
d = pickle.load(open('<data>/build/tmp/ground6/ctx2.pkl', 'rb'))
car = shapely.union_all([g for r, k, g in d['roads'] if r == 'road_car'])
box = shapely.box(*d['bbox']); inner = shapely.buffer(box, -30)
out = []
for pg in shapely.get_parts(car):
    for ring in pg.interiors:                      # block rings (holes of the carriageway)
        blk = shapely.Polygon(ring)
        r = shapely.simplify(blk.exterior, 0.15)
        c = np.array(r.coords)[:-1]; n = len(c)
        if blk.area < 150: continue
        # orient CCW
        ccw = shapely.is_ccw(blk.exterior)
        for i in range(n):
            a, b, e = c[i-1], c[i], c[(i+1) % n]
            u, v = b-a, e-b; lu, lv = np.hypot(*u), np.hypot(*v)
            if lu < 1e-6 or lv < 1e-6: continue
            ang = np.degrees(np.arctan2(u[0]*v[1]-u[1]*v[0], u@v))   # signed turn
            if not ccw: ang = -ang
            if ang > 20 and shapely.within(shapely.Point(b), inner):    # convex block corner = concave in road
                out.append(dict(v=(b-O).tolist(), turn=float(ang), lu=float(lu), lv=float(lv),
                                dir_in=(u/lu).tolist(), dir_out=(v/lv).tolist(), blk_area=float(blk.area)))
json.dump(out, open('corners_model.json', 'w'))
print(len(out)); import collections
print(np.histogram([o['turn'] for o in out], bins=[20,40,60,80,100,120,140,160,181]))
sys.path.insert(0, '<repo>'); sys.path.insert(0, '.')
from priv import private_zone
PZ = private_zone()
keep = [o for o in out if not shapely.contains_xy(PZ, *(np.array(o['v']) + O))]
print('private removed', len(out) - len(keep))
for i, o in enumerate(keep): o['id'] = i
json.dump(keep, open('corners_model.json', 'w'))
