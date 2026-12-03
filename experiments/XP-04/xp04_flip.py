"""XP-04 EXPLORATORY: cost-model ranking-flip map and value-of-information.  Stdlib only.
Re-uses research/reports/R-024/cost_model.py UNMODIFIED, loaded by path (read in full before use; treated as local project code).
All outputs are PROJECTIONS under assumed workloads, not costs, and not a provider recommendation.
Run:  cd experiments/XP-04 && nice -n 19 python3 -I xp04_flip.py --seed 20261203
"""
import argparse, copy, csv, hashlib, importlib.util, json, math, os, random, resource, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R24 = os.path.normpath(os.path.join(HERE, "..", "..", "research", "reports", "R-024"))

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()

def load_model(path):
    spec = importlib.util.spec_from_file_location("cost_model_r024", path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

# (name, lo, hi, scale, group, label)   group: W workload-measurable, A assumption, P price/term factor
INPUTS = [
    ("tb",          1,    1000,  "log", "W", "stored TB (public subset P5)"),
    ("mult",        0.1,  100,   "log", "W", "delivery multiple (delivered/stored per month)"),
    ("get_kb",      9,    4096,  "log", "W", "client GET size KB (BNE means 9..1040 KB; 4 MB upper)"),
    ("obj_kb",      64,   16384, "log", "W", "stored object/pack size KB (obj>=get enforced)"),
    ("req_hit",     0.0,  0.99,  "lin", "W", "CDN request hit ratio"),
    ("byte_hit",    0.0,  0.99,  "lin", "W", "CDN byte hit ratio"),
    ("fanout",      1.0,  3.0,   "lin", "W", "origin requests per missed client request (range_fanout)"),
    ("churn",       0.01, 0.10,  "log", "W", "monthly rewrite fraction"),
    ("peak",        2.0,  6.0,   "lin", "W", "peak_to_mean (drives [Nb] capacity flags and server count)"),
    ("labor",       500,  6000,  "log", "A", "self-host labor USD/month"),
    ("fx",          0.9,  1.3,   "lin", "A", "EUR/USD"),
    ("p_request",   0.5,  1.5,   "lin", "P", "factor on all request prices (class A/B, Worker req)"),
    ("p_egress",    0.5,  1.5,   "lin", "P", "factor on origin egress/retrieval USD/TB prices"),
    ("p_egr_allow", 0.0,  2.0,   "lin", "P", "factor on free egress allowances (ratio/included/free TB)"),
    ("p_cdn",       0.5,  1.5,   "lin", "P", "factor on CDN delivery prices and flat plans"),
    ("p_storage",   0.5,  1.5,   "lin", "P", "factor on storage and server prices"),
    ("p_minobj",    0.0,  2.0,   "lin", "P", "factor on minimum billable object size / metadata per object"),
]
NAMES = [i[0] for i in INPUTS]
SPEC = {i[0]: i for i in INPUTS}
PF = ("p_request", "p_egress", "p_egr_allow", "p_cdn", "p_storage", "p_minobj")

def mapu(name, u):
    _, lo, hi, sc = SPEC[name][:4]
    return math.exp(math.log(lo) + u * (math.log(hi) - math.log(lo))) if sc == "log" else lo + u * (hi - lo)

def lhs(n, d, rng):
    cols = []
    for _ in range(d):
        c = [(i + rng.random()) / n for i in range(n)]; rng.shuffle(c); cols.append(c)
    return [[cols[j][i] for j in range(d)] for i in range(n)]

class Work:
    """One deep copy of prices.json, mutated in place from (inputs, per-leaf factors); nominal values kept."""
    def __init__(self, cfg):
        self.cfg = cfg; self.refs = []   # (container,key,orig,cat,verified_status,path)
        for pn, p in cfg["providers"].items():
            for k in ("min_object_kb", "metadata_kb_per_object"):
                if p.get(k): self.refs.append((p, k, p[k], "p_minobj", None, f"providers/{pn}/{k}"))
            self._walk(p, f"providers/{pn}", "prov")
        for cn, c in cfg["cdns"].items():
            self._walk(c, f"cdns/{cn}", "cdn")
            for pl in c.get("plans", []):
                self.refs.append((pl, "usd", pl["usd"], "p_cdn", None, f"cdns/{cn}/plan/{pl['name']}"))
        a = cfg["assumptions"]
        self.a_refs = dict(fx=(a["eur_usd"], "v"), labor=(a["labor_usd_month"]["self_server"], "v"))
        self.orig_a = dict(peak=a["peak_to_mean"], fanout=a["range_fanout"], churn=a["monthly_churn"])
        self.nom_a = {k: c[kk] for k, (c, kk) in self.a_refs.items()}
        self.leaf_idx = {s: [i for i, r in enumerate(self.refs) if r[4] == s] for s in ("primary-raw", "primary-earlier", "unverified")}

    def _walk(self, o, path, kind):
        if isinstance(o, dict):
            if "v" in o and "verified" in o:
                if isinstance(o["v"], (int, float)) and not isinstance(o["v"], bool):
                    self.refs.append((o, "v", o["v"], self._cat(path, kind), o["verified"], path))
                return
            for k, x in o.items(): self._walk(x, f"{path}/{k}", kind)
        elif isinstance(o, list):
            for i, x in enumerate(o): self._walk(x, f"{path}[{i}]", kind)

    @staticmethod
    def _cat(path, kind):
        if kind == "cdn": return "p_request" if "per_m_requests" in path else "p_cdn"
        if "class_a_per_m" in path or "class_b_per_m" in path: return "p_request"
        if "/egress/" in path:
            if any(t in path for t in ("free_ratio", "included_tb", "free_tb")): return "p_egr_allow"
            return "p_egress"
        if "retrieval_per_tb" in path: return "p_egress"
        return "p_storage"

    def apply(self, x, leaf_f=None):
        for i, (c, k, o, cat, st, path) in enumerate(self.refs):
            f = x.get(cat, 1.0)
            if leaf_f and i in leaf_f: f *= leaf_f[i]
            c[k] = o * f
        a = self.cfg["assumptions"]
        a["peak_to_mean"] = x.get("peak", self.orig_a["peak"]); a["range_fanout"] = x.get("fanout", self.orig_a["fanout"])
        a["monthly_churn"] = x.get("churn", self.orig_a["churn"])
        for k, (c, kk) in self.a_refs.items(): c[kk] = x.get(k, self.nom_a[k])

def evaluate(cm, W, x, leaf_f=None):
    W.apply(x, leaf_f)
    get = x["get_kb"]; obj = max(x["obj_kb"], get)
    w = dict(req_hit=x["req_hit"], byte_hit=x["byte_hit"], obj_kb=obj, get_kb=get)
    m = cm.M(W.cfg, w)
    return [m.stack(st, x["tb"], x["mult"]) for st in W.cfg["stacks"]]

def winner(res, clean):
    best = None; bi = -1
    for i, (c, fl) in enumerate(res):
        if c is None or (clean and fl): continue
        if best is None or c < best: best, bi = c, i
    return bi

def top3(res, clean):
    L = sorted((c, i) for i, (c, fl) in enumerate(res) if c is not None and not (clean and fl))
    return tuple(i for _, i in L[:3])

BASE = dict(tb=25, mult=3, get_kb=1024, obj_kb=4096, req_hit=0.9, byte_hit=0.9, fanout=1.0, churn=0.03, peak=3.0, labor=1500, fx=1.1)
SCEN = {  # labelled scenario parameters ONLY (workload-assumptions.md S1..S3; BNE public means as GET sizes). Not forecasts.
    "S1_small_dev_packed":        dict(tb=5,   mult=0.3, get_kb=1024, obj_kb=4096, req_hit=0.25, byte_hit=0.25),
    "S2_beta_packed":             dict(tb=50,  mult=3,   get_kb=1024, obj_kb=4096, req_hit=0.8,  byte_hit=0.8),
    "S2_beta_tiles83_unpacked":   dict(tb=50,  mult=3,   get_kb=83,   obj_kb=83,   req_hit=0.8,  byte_hit=0.8),
    "S2_beta_tiles83_packed4M":   dict(tb=50,  mult=3,   get_kb=83,   obj_kb=4096, req_hit=0.8,  byte_hit=0.8),
    "S3_growth_packed":           dict(tb=500, mult=10,  get_kb=1024, obj_kb=4096, req_hit=0.95, byte_hit=0.95),
    "S3_growth_tiles60_unpacked": dict(tb=500, mult=10,  get_kb=60,   obj_kb=60,   req_hit=0.95, byte_hit=0.95),
}
def scen(name):
    d = dict(BASE); d.update(SCEN[name]); return d
def with_input(x, name, val):
    y = dict(x); y[name] = val; return y
def levels(name, n):
    return [mapu(name, i / (n - 1)) for i in range(n)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--n-joint", type=int, default=6000)
    ap.add_argument("--n-base", type=int, default=250)
    ap.add_argument("--levels", type=int, default=9)
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--model", default=os.path.join(R24, "cost_model.py"))
    ap.add_argument("--prices", default=os.path.join(R24, "prices.json"))
    args = ap.parse_args()
    t0 = time.time(); c0 = time.process_time()
    os.makedirs(args.out, exist_ok=True)
    cm = load_model(args.model)
    cfg0 = json.load(open(args.prices))
    prov = dict(model_sha256=sha(args.model), prices_sha256=sha(args.prices), python=sys.version.split()[0], seed=args.seed)

    # ---------- fail-first checks (run is BLOCKED if any fails)
    ff = {}
    bad = copy.deepcopy(cfg0)
    bad["providers"]["ovh_mz"]["storage_tiers"][0][1]["v"] *= 1.074
    ff["audit_trips_on_corrupted_prices"] = len(cm.audit(bad)) > 0
    ff["audit_clean_on_real_prices"] = len(cm.audit(cfg0)) == 0
    W = Work(copy.deepcopy(cfg0))
    x1 = scen("S2_beta_packed"); x1.update(req_hit=0.95, byte_hit=0.60)
    x2 = dict(x1); x2.update(req_hit=0.60, byte_hit=0.95)
    r1 = evaluate(cm, W, x1); r2 = evaluate(cm, W, x2)
    ff["swapped_req_byte_hit_changes_output"] = any(a[0] != b[0] for a, b in zip(r1, r2) if a[0] is not None and b[0] is not None)
    nom = evaluate(cm, W, x1)
    pert = evaluate(cm, W, dict(x1, p_request=1.5, p_egress=1.5, p_cdn=1.5, p_storage=1.5))
    nom2 = evaluate(cm, W, x1)
    ff["price_hook_changes_output"] = any(a[0] != b[0] for a, b in zip(nom, pert) if a[0] is not None)
    ff["nominal_restored_exactly"] = nom == nom2
    names = [s["name"] for s in W.cfg["stacks"]]
    ref = evaluate(cm, W, dict(BASE, tb=100, mult=10))
    ff["reproduces_R024_R2CF_100TB_10x_1538"] = round(ref[names.index("R2 + CF cache")][0]) == 1538
    ff["reproduces_R024_B2BunnyVol_5195"] = round(ref[names.index("B2 + Bunny volume")][0]) == 5195
    if not all(ff.values()):
        json.dump(dict(status="BLOCKED", fail_first=ff), open(os.path.join(args.out, "results.json"), "w"), indent=1)
        print("BLOCKED", ff); sys.exit(3)

    NS = len(names)
    uidx = W.leaf_idx["unverified"]; eidx = W.leaf_idx["primary-earlier"]
    leafmeta = {i: W.refs[i][5] for i in range(len(W.refs))}
    status_counts = {s: len(v) for s, v in W.leaf_idx.items()}

    # ---------- joint LHS (fixed seed). Extra dims = per-leaf factors for unverified (U) and unverified+primary-earlier (X) runs.
    rng = random.Random(args.seed)
    nd = len(INPUTS) + len(uidx) + len(eidx)
    U = lhs(args.n_joint, nd, rng)
    dummy = [rng.random() for _ in range(args.n_joint)]
    dummy2 = [rng.random() for _ in range(args.n_joint)]
    X = []; LU = []; LX = []
    for row in U:
        X.append({n: mapu(n, row[j]) for j, n in enumerate(NAMES)})
        lu = {i: 0.5 + row[len(INPUTS) + k] for k, i in enumerate(uidx)}
        lx = dict(lu); lx.update({i: 0.5 + row[len(INPUTS) + len(uidx) + k] for k, i in enumerate(eidx)})
        LU.append(lu); LX.append(lx)
    def runjoint(variant):
        out = []
        for x, lu, lx in zip(X, LU, LX):
            xx = dict(x)
            if variant == "N":
                for k in PF: xx[k] = 1.0
            out.append(evaluate(cm, W, xx, {"B": None, "N": None, "U": lu, "X": lx}[variant]))
        return out
    JR = {v: runjoint(v) for v in ("N", "B", "U", "X")}

    def tally(res, clean):
        win = [0] * NS; t3 = [0] * NS; none = 0; minratio = [float("inf")] * NS; within = [0] * NS; tie10 = 0
        for r in res:
            wi = winner(r, clean)
            if wi < 0: none += 1; continue
            win[wi] += 1
            for i in top3(r, clean): t3[i] += 1
            b = r[wi][0]
            t = top3(r, clean)
            if len(t) > 1 and r[t[1]][0] <= 1.10 * b: tie10 += 1
            for i, (c, fl) in enumerate(r):
                if c is None or (clean and fl): continue
                if b > 0: minratio[i] = min(minratio[i], c / b)
                if c <= 1.25 * b: within[i] += 1
        return dict(win=win, top3=t3, none=none, minratio=minratio, within25=within, tie10=tie10)
    T = {(v, c): tally(JR[v], c) for v in JR for c in (False, True)}
    n = args.n_joint
    with open(os.path.join(args.out, "wins_by_stack.csv"), "w", newline="") as f:
        wr = csv.writer(f); hdr = ["stack"]
        for v, vl in (("N", "listprice-nominal"), ("B", "price-factors+-50%"), ("U", "+unverified+-50%"), ("X", "+unverified+primary-earlier+-50%")):
            for c, cl in ((False, "ALL"), (True, "CAPCLEAN")): hdr.append(f"win_share[{vl}|{cl}]")
        hdr += ["top3_share[B|ALL]", "within25pct_share[B|ALL]", "min_cost_ratio_to_cheapest[B|ALL]", "never_cheapest_in_any_run", "never_top3[B|ALL]", "abs_win_share_shift_B_to_U[ALL]"]
        wr.writerow(hdr)
        for i, nm in enumerate(names):
            row = [nm]
            for v in ("N", "B", "U", "X"):
                for c in (False, True): row.append(f"{T[(v, c)]['win'][i] / n:.4f}")
            tb_ = T[("B", False)]
            row += [f"{tb_['top3'][i] / n:.4f}", f"{tb_['within25'][i] / n:.4f}", f"{tb_['minratio'][i]:.3f}",
                    int(all(T[k]["win"][i] == 0 for k in T)), int(tb_["top3"][i] == 0),
                    f"{abs(T[('U', False)]['win'][i] - T[('B', False)]['win'][i]) / n:.4f}"]
            wr.writerow(row)

    # ---------- OAT flip rates over baseline points (price factors = 1 at baseline)
    rb = random.Random(args.seed + 1)
    Bu = lhs(args.n_base, len(INPUTS), rb)
    BP = []
    for row in Bu:
        x = {n_: mapu(n_, row[j]) for j, n_ in enumerate(NAMES)}
        for k in PF: x[k] = 1.0
        BP.append(x)
    oat = {}
    for nm in NAMES:
        lv = levels(nm, args.levels); fa = fc = t3c = dist = 0
        for x in BP:
            wa = []; wc = []; ts = []
            for val in lv:
                r = evaluate(cm, W, with_input(x, nm, val))
                wa.append(winner(r, False)); wc.append(winner(r, True)); ts.append(frozenset(top3(r, False)))
            fa += len(set(wa)) > 1; fc += len(set(wc)) > 1; dist += len(set(wa)); t3c += len(set(ts)) > 1
        oat[nm] = dict(flip_rate_ALL=fa / len(BP), flip_rate_CAPCLEAN=fc / len(BP), top3set_change_rate_ALL=t3c / len(BP),
                       mean_distinct_winners_ALL=dist / len(BP), group=SPEC[nm][4], label=SPEC[nm][5], lo=SPEC[nm][1], hi=SPEC[nm][2])
    with open(os.path.join(args.out, "oat_flip_rates.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["input", "group", "range_lo", "range_hi", "flip_rate_ALL", "flip_rate_CAPCLEAN", "top3set_change_rate_ALL", "mean_distinct_winners_ALL", "label"])
        for nm in sorted(NAMES, key=lambda k: -oat[k]["flip_rate_ALL"]):
            o = oat[nm]; wr.writerow([nm, o["group"], o["lo"], o["hi"], f"{o['flip_rate_ALL']:.3f}", f"{o['flip_rate_CAPCLEAN']:.3f}", f"{o['top3set_change_rate_ALL']:.3f}", f"{o['mean_distinct_winners_ALL']:.2f}", o["label"]])

    # ---------- named-scenario fine sweeps: flip boundaries
    fb = []
    nm_ = lambda i: names[i] if i >= 0 else "none"
    for sn in SCEN:
        x0 = scen(sn)
        for nm in NAMES:
            lv = levels(nm, 61); prev = None; nflip = 0; first = None
            for k, val in enumerate(lv):
                r = evaluate(cm, W, with_input(x0, nm, val)); cur = (winner(r, False), winner(r, True))
                if prev is not None and cur != prev:
                    fb.append([sn, nm, f"{lv[k-1]:.4g}", f"{val:.4g}", nm_(prev[0]), nm_(cur[0]), nm_(prev[1]), nm_(cur[1])]); nflip += 1
                if first is None: first = cur
                prev = cur
            if nflip == 0: fb.append([sn, nm, "none", "none", nm_(first[0]), nm_(first[0]), nm_(first[1]), nm_(first[1])])
    with open(os.path.join(args.out, "flip_boundaries.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["scenario", "input_swept", "between_value_lo", "and_value_hi", "cheapest_before[ALL]", "cheapest_after[ALL]", "cheapest_before[CAPCLEAN]", "cheapest_after[CAPCLEAN]"])
        wr.writerows(fb)
    scen_win = {}
    for sn in SCEN:
        r = evaluate(cm, W, scen(sn)); a, c = winner(r, False), winner(r, True)
        scen_win[sn] = dict(inputs=scen(sn), cheapest_ALL=nm_(a), cost_ALL=round(r[a][0], 1), cheapest_CAPCLEAN=nm_(c),
                            cost_CAPCLEAN=round(r[c][0], 1) if c >= 0 else None, top3_ALL=[names[i] for i in top3(r, False)])

    def map2d(sn, a, b, na=13, nb=13):
        x0 = scen(sn); rows = []
        for va in levels(a, na):
            for vb in levels(b, nb):
                r = evaluate(cm, W, with_input(with_input(x0, a, va), b, vb))
                rows.append([f"{va:.4g}", f"{vb:.4g}", nm_(winner(r, False)), nm_(winner(r, True))])
        with open(os.path.join(args.out, f"map2d_{sn}_{a}_x_{b}.csv"), "w", newline="") as f:
            wr = csv.writer(f); wr.writerow([a, b, "cheapest_ALL", "cheapest_CAPCLEAN"]); wr.writerows(rows)
    map2d("S2_beta_tiles83_packed4M", "obj_kb", "req_hit")
    map2d("S2_beta_tiles83_unpacked", "get_kb", "req_hit")
    map2d("S2_beta_packed", "tb", "mult")
    map2d("S2_beta_packed", "req_hit", "byte_hit")

    # ---------- VOI on joint (B) samples: choose ONE stack; regret = capped relative cost excess over the per-sample cheapest
    CAP = 5.0
    def regmat(res, clean):
        M_ = []
        for r in res:
            wi = winner(r, clean)
            if wi < 0: M_.append(None); continue
            b = r[wi][0]
            M_.append([min(CAP, c / b - 1.0) if (c is not None and not (clean and fl)) else CAP for c, fl in r])
        return M_
    def voi_for(R, keys):
        idx = [i for i, row in enumerate(R) if row is not None]
        base = min(sum(R[i][s] for i in idx) for s in range(NS)) / len(idx)
        bins = {}
        for i in idx: bins.setdefault(keys[i], []).append(i)
        tot = sum(min(sum(R[i][s] for i in mem) for s in range(NS)) for mem in bins.values())
        return base, tot / len(idx)
    def qbin(vals, k):
        order = sorted(range(len(vals)), key=lambda i: vals[i]); b = [0] * len(vals)
        for rank, i in enumerate(order): b[i] = min(k - 1, rank * k // len(vals))
        return b
    voi = {}
    for clean in (False, True):
        R = regmat(JR["B"], clean); cl = "CAPCLEAN" if clean else "ALL"
        cols = {nm: [x[nm] for x in X] for nm in NAMES}; cols["DUMMY_control"] = dummy; cols["DUMMY2_control"] = dummy2
        k8 = {nm: qbin(cols[nm], 8) for nm in cols}; k4 = {nm: qbin(cols[nm], 4) for nm in cols}
        for nm in cols:
            base, cond = voi_for(R, [(b,) for b in k8[nm]])
            _, c4 = voi_for(R, [(b,) for b in k4[nm]])
            voi.setdefault(nm, {})[cl] = dict(base_regret=base, regret_given_input=cond, voi=base - cond, voi_4bins=base - c4)
        for pair in (("req_hit", "byte_hit"), ("get_kb", "obj_kb"), ("tb", "mult"), ("DUMMY_control", "DUMMY2_control")):
            base, cond = voi_for(R, [(k4[pair[0]][i], k4[pair[1]][i]) for i in range(n)])
            voi.setdefault("+".join(pair), {})[cl] = dict(base_regret=base, regret_given_input=cond, voi=base - cond, voi_4bins=float("nan"))
        s = min(range(NS), key=lambda s: sum(r[s] for r in R if r is not None))
        cnt = sum(1 for r in R if r is not None)
        voi.setdefault("_best_fixed_stack", {})[cl] = dict(stack=names[s], mean_capped_rel_regret=sum(r[s] for r in R if r is not None) / cnt)
    floor = max(voi["DUMMY_control"]["ALL"]["voi"], voi["DUMMY2_control"]["ALL"]["voi"], voi["DUMMY_control+DUMMY2_control"]["ALL"]["voi"])
    with open(os.path.join(args.out, "voi.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["input_or_pair", "group", "base_regret_ALL", "regret_given_ALL", "VOI_ALL", "VOI_CAPCLEAN", "VOI_ALL_4bins", "above_1.5x_noise_floor_ALL"])
        for k in sorted((k for k in voi if k != "_best_fixed_stack"), key=lambda k: -voi[k]["ALL"]["voi"]):
            v = voi[k]; g = SPEC[k][4] if k in SPEC else ("control" if "DUMMY" in k else "pair")
            wr.writerow([k, g, f"{v['ALL']['base_regret']:.4f}", f"{v['ALL']['regret_given_input']:.4f}", f"{v['ALL']['voi']:.4f}", f"{v['CAPCLEAN']['voi']:.4f}", f"{v['ALL']['voi_4bins']:.4f}", int(v['ALL']['voi'] > 1.5 * floor)])

    # ---------- one-leaf +-50% price sensitivity (baseline workload points, other prices nominal)
    sub = BP[:min(150, len(BP))]
    nomw = [winner(evaluate(cm, W, x), False) for x in sub]
    nomc = [winner(evaluate(cm, W, x), True) for x in sub]
    leafrows = []
    def leafscan(i, pts):
        ch = chc = 0; neww = set()
        for k, x in enumerate(pts):
            h = hc = False
            for f in (0.5, 1.5):
                r = evaluate(cm, W, x, {i: f}); wa = winner(r, False); wc = winner(r, True)
                if wa != nomw[k]: h = True; neww.add(names[wa])
                if wc != nomc[k]: hc = True
            ch += h; chc += hc
        leafrows.append([leafmeta[i], W.refs[i][4] or "plan(no flag)", W.refs[i][2], f"{ch/len(pts):.3f}", f"{chc/len(pts):.3f}", len(pts), ";".join(sorted(neww))])
    for i in uidx + eidx: leafscan(i, sub)
    for i in W.leaf_idx["primary-raw"]: leafscan(i, sub[:60])
    leafrows.sort(key=lambda r: -float(r[3]))
    with open(os.path.join(args.out, "price_leaf_sensitivity.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(["price_path", "verified_status", "nominal_v", "winner_change_rate_ALL(+-50%)", "winner_change_rate_CAPCLEAN", "n_points", "new_winners_ALL"]); wr.writerows(leafrows)

    with open(os.path.join(args.out, "joint_samples.csv"), "w", newline="") as f:
        wr = csv.writer(f); wr.writerow(NAMES + ["cheapest_B_ALL", "cheapest_B_CAPCLEAN", "cheapest_U_ALL", "cheapest_X_ALL", "cheapest_N_ALL"])
        for x, rB, rU, rX, rN in zip(X, JR["B"], JR["U"], JR["X"], JR["N"]):
            wr.writerow([f"{x[k]:.5g}" for k in NAMES] + [nm_(winner(rB, False)), nm_(winner(rB, True)), nm_(winner(rU, False)), nm_(winner(rX, False)), nm_(winner(rN, False))])

    cpu = time.process_time() - c0; ru = resource.getrusage(resource.RUSAGE_SELF)
    key = lambda v, c: f"{v}|{'CAPCLEAN' if c else 'ALL'}"
    res = dict(label="EXPLORATORY: PROJECTIONS under assumed workloads; not comparative evidence; no provider choice",
               provenance=prov, fail_first=ff, args=vars(args), price_leaf_counts_by_status=status_counts,
               unverified_leaves=[leafmeta[i] for i in uidx],
               ranges={k: dict(lo=SPEC[k][1], hi=SPEC[k][2], scale=SPEC[k][3], group=SPEC[k][4], label=SPEC[k][5]) for k in NAMES},
               stacks=names, oat=oat, scenarios_nominal=scen_win,
               wins={key(v, c): {names[i]: T[(v, c)]["win"][i] for i in range(NS) if T[(v, c)]["win"][i]} for (v, c) in T},
               runner_up_within_10pct_share={key(v, c): T[(v, c)]["tie10"] / n for (v, c) in T},
               no_winner_samples={key(v, c): T[(v, c)]["none"] for (v, c) in T},
               never_cheapest={key(v, c): [names[i] for i in range(NS) if T[(v, c)]["win"][i] == 0] for (v, c) in T},
               never_cheapest_in_all_runs=[names[i] for i in range(NS) if all(T[k]["win"][i] == 0 for k in T)],
               never_top3_B_ALL=[names[i] for i in range(NS) if T[("B", False)]["top3"][i] == 0],
               voi=voi, voi_noise_floor_ALL=floor,
               cpu_seconds=round(cpu, 1), wall_seconds=round(time.time() - t0, 1), peak_rss_mb=round(ru.ru_maxrss / 1024))
    json.dump(res, open(os.path.join(args.out, "results.json"), "w"), indent=1)
    print(f"done cpu={cpu:.1f}s wall={time.time()-t0:.1f}s rss={ru.ru_maxrss/1024:.0f}MB")

main()
