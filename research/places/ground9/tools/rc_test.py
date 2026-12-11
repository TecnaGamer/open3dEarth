import sys, pickle, json, numpy as np, shapely
sys.path.insert(0,'<repo>'); sys.path.insert(0,'.')
from types import SimpleNamespace as NS
from compiler.real import kerb_osm as K
from priv import private_zone   # private-zone filter lives outside the repo (data dir); not included
d=pickle.load(open('<data>/build/tmp/ground6/ctx2.pkl','rb'))
rc=[(2,role,NS(key=k,data={}),g) for role,k,g in d['roads'] if role=='road_car']
doc=json.load(open('<data>/derived/ground9_2026-12-10/kerb_obs.json'))
obs=[(c['xy'][0],c['xy'][1],c['r_mm']/1000) for c in doc['corners']]
P=dict(kerbs_osm=True,kerb_corner_radius_mm=3000,kerb_corner_max_mm=6500)
rep={}
out=K.round_corners(rc,d['bld'],obs,P,shapely.box(*d['bbox']),rep)
st=rep['kerb_corners']; r=st.pop('radius_mm_sorted'); print(st); print(np.percentile(r,[10,25,50,75,90]))
U0=shapely.union_all([g for *_,g in rc]); U1=shapely.union_all([g for *_,g in out])
print('area added m2',U1.area-U0.area, 'n',len(r), 'ideal', sum((1-np.pi/4)*(x/1000)**2 for x in r))
print('same way count', len(out)==len(rc), 'valid', all(shapely.is_valid(g) for *_,g in out))
# diagnose sharp corners
import collections
O=np.array([362580.0,4349475.0]); PZ=private_zone()
import compiler.real.kerb_osm as KK
U=U0; cnt=collections.Counter()
for pg in shapely.get_parts(U):
    for ring in pg.interiors:
        if shapely.Polygon(ring).area<40: continue
        for V,ang,lu,lv in KK._block_corners(ring):
            if min(lu,lv)<4.0: cnt['leg<4']+=1
            elif min(lu,lv)<6: cnt['leg4-6']+=1
            else: cnt['leg>=6']+=1
print(cnt)
