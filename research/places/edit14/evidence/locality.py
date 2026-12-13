import sys, numpy as np
sys.argv_ = sys.argv
exec(open("glbdiff.py").read().split("A, _, _ = nodes")[0])
A,_,_ = nodes(rel(sys.argv[1])+"/visual.glb"); B,_,_ = nodes(rel(sys.argv[2])+"/visual.glb")
c = np.array([float(sys.argv[3]), float(sys.argv[4])]); R = float(sys.argv[5])
rows=[]
for k in A:
    if A[k][0] != B[k][0]:
        pa = A[k][1]; d = np.hypot(pa[:,0]-c[0], pa[:,2]-c[1])
        rows.append((k[0], k[1][:28], round(float(d.min()),1), "TOPO" if A[k][1].shape!=B[k][1].shape else ""))
for r in sorted(rows, key=lambda r:-r[2]): print(r)
# also: any feature NOT changed whose footprint reaches within R of centre
un=[(k[0],k[1][:24],round(float(np.hypot(A[k][1][:,0]-c[0],A[k][1][:,2]-c[1]).min()),1)) for k in A if A[k][0]==B[k][0] and A[k][1] is not None and len(A[k][1]) and np.hypot(A[k][1][:,0]-c[0],A[k][1][:,2]-c[1]).min()<R]
print("unchanged features within R:", un)
