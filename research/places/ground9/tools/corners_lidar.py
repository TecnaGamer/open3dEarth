"""GROUND-9 A: measure kerb-return radius at each block corner from lidar class-2 (local frame). Writes corners_lidar.json + debug PNGs."""
import json, numpy as np, shapely, sys
from PIL import Image, ImageDraw
CELL = 0.3
d = np.load('<data>/derived/lidar1_2026-12-08/work/frame.npz')
xyz, cls = d['xyz'], d['cls']; g = xyz[cls == 2]
x0, y0 = -270.0, -395.0; nx, ny = int(540/CELL), int(790/CELL)
ix = ((g[:, 0]-x0)/CELL).astype(int); iy = ((g[:, 1]-y0)/CELL).astype(int)
ok = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
S = np.zeros((ny, nx)); N = np.zeros((ny, nx))
np.add.at(S, (iy[ok], ix[ok]), g[ok, 2]); np.add.at(N, (iy[ok], ix[ok]), 1)
# 3x3 smoothing keeping validity
def box(a):
    p = np.pad(a, 1); return sum(p[i:i+a.shape[0], j:j+a.shape[1]] for i in range(3) for j in range(3))
S3, N3 = box(S), box(N); Z = np.where(N3 >= 2, S3/np.maximum(N3, 1), np.nan)
def zat(P):
    i = ((P[:, 0]-x0)/CELL).astype(int); j = ((P[:, 1]-y0)/CELL).astype(int)
    m = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
    out = np.full(len(P), np.nan); out[m] = Z[j[m], i[m]]; return out
def prof_edge(O, u, s0, s1, hmin=0.06, hmax=0.35):
    ss = np.arange(s0, s1, 0.1); P = O[None]+ss[:, None]*u[None]; z = zat(P)
    best, bs = 0, None
    for k in range(12, len(ss)-8):
        a = z[k-12:k-1]; b = z[k:k+8]
        if np.isnan(a).sum() > 4 or np.isnan(b).sum() > 3: continue
        st = np.nanmean(b)-np.nanmean(a)
        if hmin <= st <= hmax and st > best:
            best, bs = st, ss[k]
    return bs, best
def fitline(P):
    c = P.mean(0); u, s, vt = np.linalg.svd(P-c); return c, vt[0], s[-1]/np.sqrt(len(P))
def circ(P):
    A = np.c_[2*P, np.ones(len(P))]; b = (P**2).sum(1)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]; c = sol[:2]; r = np.sqrt(sol[2]+c@c); return c, r
def run(cs, debug_ids=()):
    res = []
    for o in cs:
        V = np.array(o['v']); l1 = -np.array(o['dir_in']); l2 = np.array(o['dir_out'])
        w = -(l1+l2); w /= np.hypot(*w); O = V+9*w
        L1, L2 = min(16, o['lu']), min(16, o['lv'])
        def nroad(l, lo):
            n = np.array([-l[1], l[0]]); return n if n@lo < 0 else -n
        n1, n2 = nroad(l1, l2), nroad(l2, l1)
        far = []
        for l, n, L in ((l1, n1, L1), (l2, n2, L2)):
            P = []
            for t in np.arange(8.0, L, 0.75):
                base = V+t*l
                s_, st = prof_edge(base+5.0*n, -n, 0.0, 5.0+4.0)
                if s_ is not None: P.append(base+5.0*n-s_*n)
            far.append(np.array(P).reshape(-1, 2))
        pts = []
        for ang in np.linspace(-50, 50, 101):
            u = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang))]); 
            c, s_ = np.cos(np.radians(ang)), np.sin(np.radians(ang))
            u = np.array([w[0]*c - w[1]*s_, w[0]*s_ + w[1]*c])
            u = -u                                          # ray from O toward the block corner
            ln = shapely.LineString([tuple(V+L1*l1), tuple(V), tuple(V+L2*l2)])
            h = shapely.intersection(ln, shapely.LineString([tuple(O), tuple(O+30*u)]))
            if h.is_empty: continue
            hp = shapely.get_coordinates(h)[0]; sm = np.hypot(*(hp-O))
            if abs(u@l1) > 0.9 and np.hypot(*(hp-V)) > 2 and (hp-V)@l1 > 0 or abs(u@l2) > 0.9 and (hp-V)@l2 > 0 and np.hypot(*(hp-V)) > 2: continue
            s, st = prof_edge(O, u, max(sm-4.0, 1.0), sm+5.0)
            if s is not None: pts.append(O+s*u)
        pts = np.array(pts).reshape(-1, 2)
        r = dict(id=o['id'], n_pts=len(pts), n_leg=[len(far[0]), len(far[1])])
        if len(far[0]) >= 5 and len(far[1]) >= 5:
            c1, d1, e1 = fitline(far[0]); c2, d2, e2 = fitline(far[1])
            M = np.c_[d1, -d2]
            if abs(np.linalg.det(M)) > 0.2:
                tt = np.linalg.solve(M, c2-c1); Vr = c1+tt[0]*d1
                dirs1 = d1 if d1@l1 > 0 else -d1; dirs2 = d2 if d2@l2 > 0 else -d2
                interior = np.degrees(np.arccos(np.clip(dirs1@dirs2, -1, 1)))
                allp = np.vstack([pts, far[0], far[1]]) if len(pts) else np.vstack(far)
                # closest measured kerb point to the sharp corner of the fitted legs, restricted to the arc zone (< 8 m from V on both legs)
                zone = pts[((pts-Vr)@l1 < 8.0) & ((pts-Vr)@l2 < 8.0)] if len(pts) else pts
                r.update(interior_deg=float(interior), leg_rms=[float(e1), float(e2)], vr=Vr.tolist(), shift_m=float(np.hypot(*(Vr-V))), n_zone=len(zone))
                if len(zone) >= 4:
                    apex = np.hypot(*(zone-Vr).T).min(); h_ = 1/np.sin(np.radians(interior)/2)-1
                    r['apex_m'] = float(apex); r['r_apex'] = float(apex/h_) if h_ > 0.05 else None
                    def dl(P, c, d): return abs((P-c)@np.array([-d[1], d[0]]))
                    arc = zone[(dl(zone, c1, d1) > 0.25) & (dl(zone, c2, d2) > 0.25)]
                    if len(arc) >= 5:
                        cc, rc = circ(arc); r['r_circ'] = float(rc); r['n_arc'] = len(arc)
        res.append(r)
        if o['id'] in debug_ids: np.save(f"dbg_{o['id']}.npy", np.vstack([pts, far[0], far[1]]))
    return res
if __name__ == '__main__':
    cs = json.load(open('corners_model.json'))
    res = run(cs)
    json.dump(res, open('corners_lidar.json', 'w'))
    ok = [r for r in res if r.get('r_apex') is not None]
    print(len(cs), 'corners;', sum(r['n_pts'] >= 12 for r in res), 'with >=12 kerb pts;', len(ok), 'with radius')
    ra = np.array([r['r_apex'] for r in ok]); print(np.percentile(ra, [5, 25, 50, 75, 95]).round(2))
    rc = np.array([r['r_circ'] for r in ok if r.get('r_circ')]); print(len(rc), np.percentile(rc, [5, 25, 50, 75, 95]).round(2))
