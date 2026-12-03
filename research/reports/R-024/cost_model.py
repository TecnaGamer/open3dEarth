"""R-024 cost model (revised R-024r). Stdlib only.
Usage: python -I cost_model.py prices.json [--req-hit 0.9] [--byte-hit 0.9] [--hit 0.9] [--obj-kb 4096] [--get-kb 1024]
                                         [--mults 1,10] [--tb 100,500] [--archive 1]
All outputs are PROJECTIONS from prices.json + assumptions; USD/month, ex-tax. 'n/a' = not priced / policy-limited.
Cell suffix '[Nb]' = the origin request or bandwidth load exceeds the provider's DOCUMENTED per-bucket default by N buckets
(price is a tariff projection only; capacity not demonstrated). '[>cap]' = exceeds even the documented bucket count.
Units: every price is stored in USD (or EUR) per DECIMAL TB. Entries with native_v/native_unit are audited against the
conversion (GiB/TiB-billed tariffs: OVH, AWS S3, CloudFront) at load; the script aborts on mismatch.
Hit rates: --req-hit is the fraction of client requests served by the CDN cache; --byte-hit is the fraction of bytes. They are
separate (a cache can serve many small requests but few bytes, or the reverse). --hit sets both. A stack with no CDN has both 0."""
import json, math, sys

UNIT = {"GB": 1e9, "GiB": 2**30, "TB": 1e12, "TiB": 2**40}
SEC_MONTH = 2.592e6  # 30 days

def v(x):
    if isinstance(x, dict): x = x.get("v")
    return x if isinstance(x, (int, float)) else None

def audit(o, path="", errs=None):
    errs = [] if errs is None else errs
    if isinstance(o, dict):
        if "native_v" in o:
            exp = o["native_v"] * 1e12 / UNIT[o["native_unit"]]
            if abs(o["v"] - exp) > 1e-3 * max(abs(exp), 1e-9) + 1e-4:
                errs.append(f"{path}: v={o['v']} but native {o['native_v']}/{o['native_unit']} = {exp:.4f} per decimal TB")
        for k, x in o.items(): audit(x, f"{path}/{k}", errs)
    elif isinstance(o, list):
        for i, x in enumerate(o): audit(x, f"{path}[{i}]", errs)
    return errs

def tier_cost(tiers, qty):
    """tiers [[upto_decimal_TB|None, price_per_TB]] graduated, cumulative bounds."""
    cost, prev = 0.0, 0.0
    for upto, p in tiers:
        p = v(p)
        top = qty if upto is None else min(qty, upto)
        if top > prev:
            if p is None: return None
            cost += (top - prev) * p
        prev = upto if upto is not None else qty
        if qty <= prev: break
    return cost

class M:
    def __init__(s, cfg, w):
        s.c, s.a, s.w = cfg, cfg["assumptions"], w
        s.fx = {"USD": 1.0, "EUR": v(s.a["eur_usd"])}
    def usd(s, prov, x): return None if x is None else x * s.fx[prov.get("currency", "USD")]

    # ---- storage with minimum billable object size, metadata, minimum TB
    def billed_tb(s, p, tb):
        obj = s.w["obj_kb"]
        infl = max(1.0, p.get("min_object_kb", 0) / obj)
        meta = (tb * 1e9 / obj) * p.get("metadata_kb_per_object", 0) / 1e9  # TB
        b = tb * infl + meta
        return max(b, p.get("min_billable_tb", 0))

    def storage(s, name, tb):
        p = s.c["providers"][name]
        if p.get("kind") == "server": return None
        b = s.billed_tb(p, tb)
        base = tier_cost(p["storage_tiers"], max(b - p.get("included_storage_tb", 0), 0))
        if base is None: return None
        tot = base + (v(p["base_monthly"]) if "base_monthly" in p else 0)
        return s.usd(p, max(tot, p.get("min_monthly", 0)))

    def egress(s, p, stored, out_tb):
        e = p["egress"]; m = e["mode"]
        if m in ("free", "free_to_own_cdn", "server_unmetered"): return 0.0
        if m == "metered": return s.usd(p, out_tb * v(e["usd_per_tb"]))
        if m == "included": return s.usd(p, max(out_tb - v(e["included_tb"]), 0) * v(e["usd_per_tb"]))
        if m == "ratio": return s.usd(p, max(out_tb - v(e["free_ratio"]) * stored, 0) * v(e["usd_per_tb"]))
        if m == "policy_ratio": return 0.0 if out_tb <= v(e["free_ratio"]) * stored else None
        if m == "metered_tiers":
            c = tier_cost(e["tiers"], max(out_tb - v(e["free_tb"]), 0)); return s.usd(p, c)
        raise ValueError(m)

    def cdn_cost(s, cd, dl_tb, creq_m):
        """CDN charge on VIEWER bytes and VIEWER requests (cache hits are billable by CDNs that bill on delivery)."""
        if "plans" in cd:  # flat-rate plan: cheapest plan whose allowances cover bytes AND requests
            ok = [pl["usd"] for pl in cd["plans"] if pl["tb"] >= dl_tb and pl["req_m"] >= creq_m and pl["usd"] > 0]
            return min(ok) if ok else None
        base = cd.get("base_monthly", 0)
        req = max(creq_m - cd.get("free_requests_m", 0), 0) * v(cd["per_m_requests"]) if "per_m_requests" in cd else 0.0
        if cd.get("cache_free"):
            return None if v(cd["tiers"][0][1]) is None else base + req
        c = tier_cost(cd["tiers"], dl_tb)
        return None if c is None else max(c + req, cd.get("min_monthly", 0))

    # ---- one stack
    def load(s, tb, mult, cdn_on):
        w = s.w; dl = tb * mult
        creq_m = dl * 1e3 / w["get_kb"]                       # viewer requests, millions (1 TB = 1e9 KB)
        rh, bh = (w["req_hit"], w["byte_hit"]) if cdn_on else (0.0, 0.0)
        o_req_m = creq_m * (1 - rh) * s.a["range_fanout"]     # origin requests, millions
        o_tb = dl * (1 - bh) * s.a["range_amplification"]     # origin bytes
        pk = s.a["peak_to_mean"]
        return dict(dl=dl, creq_m=creq_m, o_req_m=o_req_m, o_tb=o_tb,
                    get_s=o_req_m * 1e6 / SEC_MONTH * pk, gbps=o_tb * 8e12 / SEC_MONTH / 1e9 * pk)

    def cap_flag(s, p, L):
        cp = p.get("cap");
        if not cp: return ""
        need = 1
        if "get_per_s_bucket" in cp: need = max(need, math.ceil(L["get_s"] / cp["get_per_s_bucket"]))
        if "gbps_bucket" in cp: need = max(need, math.ceil(L["gbps"] / cp["gbps_bucket"]))
        if "gbps_account" in cp and L["gbps"] > cp["gbps_account"]: return " [>acct]"
        if need > 1: return " [>cap]" if (p.get("max_buckets") and need > p["max_buckets"]) else f" [{need}b]"
        return ""

    def stack(s, st, tb, mult):
        if st.get("hybrid"):
            cd = s.c["cdns"][st["cdn"]]
            pub = tb * st["public_fraction"]
            can = s.storage(st["canonical"], tb); L = s.load(tb, mult, True)
            pu = s.run_object(st["public"], pub, L, st["cdn"], None)
            bk = s.storage(st["backup"], tb)
            return (None, "") if None in (can, pu[0], bk) else (can + pu[0] + bk, pu[1])
        p = s.c["providers"][st["store"]]
        if p.get("kind") == "server": return s.server(st, p, tb, mult)
        L = s.load(tb, mult, bool(st["cdn"]))
        r, flag = s.run_object(st["store"], tb * st.get("copies", 1), L, st["cdn"], st.get("partner"))
        if r is not None and st.get("backup"):
            b = s.storage(st["backup"], tb); r = None if b is None else r + b
        return r, flag

    def run_object(s, name, stored, L, cdn, partner):
        w, p = s.w, s.c["providers"][name]
        cd = s.c["cdns"].get(cdn) if cdn else None
        st = s.storage(name, stored)
        if st is None: return None, ""
        cdn_c = 0.0
        if cd:
            cdn_c = s.cdn_cost(cd, L["dl"], L["creq_m"])
            if cdn_c is None: return None, ""
        if cd and partner and partner in p["egress"].get("partner_free", []): eg = 0.0
        elif cd and cd.get("cache_free") and p["egress"]["mode"] == "free": eg = 0.0
        elif cd and name in cd.get("origin_free_for", []): eg = 0.0
        else: eg = s.egress(p, stored, L["o_tb"])
        if eg is None: return None, ""
        puts_m = stored * s.a["monthly_churn"] * 1e3 / w["obj_kb"]
        req = s.usd(p, L["o_req_m"] * v(p["class_b_per_m"]) + puts_m * v(p["class_a_per_m"]))
        ret = s.usd(p, L["o_tb"] * v(p["retrieval_per_tb"])) if p.get("retrieval_per_tb") else 0.0
        if req is None or ret is None: return None, ""
        return st + cdn_c + eg + req + ret, s.cap_flag(p, L)

    def server(s, st, p, tb, mult):
        a = s.a; n_copies = st.get("copies", 1); cdn = st.get("cdn")
        L = s.load(tb, mult, bool(cdn))
        by_cap = math.ceil(tb * n_copies / v(p["usable_tb"]))
        cap_each = p["uplink_gbps"] * a["bw_util_cap"]
        by_bw = math.ceil(L["gbps"] / cap_each) + a["server_degraded_extra"]  # survive one server down
        n = max(by_cap, by_bw, n_copies)
        setup = v(p["setup_once"]) / v(a["server_setup_amort_months"]) if "setup_once" in p else 0
        c = n * s.usd(p, v(p["server_monthly"]) + setup) + v(a["labor_usd_month"]["self_server"])
        if cdn:
            cc = s.cdn_cost(s.c["cdns"][cdn], L["dl"], L["creq_m"])
            if cc is None: return None, ""
            c += cc
        return c, ""

    def archive(s, name, obj_kb):
        """cold-class $/TB-month at obj_kb and one-off restore $/TB (retrieval + GET requests; excludes internet egress)."""
        p = s.c["providers"][name]; old = s.w["obj_kb"]; s.w["obj_kb"] = obj_kb
        try:
            stg = s.storage(name, 1.0)
            ret = v(p.get("retrieval_per_tb")) if p.get("retrieval_per_tb") else 0.0
            cb = v(p["class_b_per_m"])
            if ret is None or cb is None: rest = None
            else: rest = s.usd(p, ret + (1e3 / obj_kb) * cb)
        finally: s.w["obj_kb"] = old
        return stg, rest

def fmt(x):
    if x is None: return "n/a"
    return f"{x:,.0f}" if x >= 100 else f"{x:,.1f}"

def main(argv):
    path = argv[1]; opt = dict(zip(argv[2::2], argv[3::2]))
    cfg = json.load(open(path)); a = cfg["assumptions"]
    errs = audit(cfg)
    if errs: print("UNIT AUDIT FAILED:\n" + "\n".join(errs)); sys.exit(2)
    h = float(opt.get("--hit", 0.9))
    w = dict(req_hit=float(opt.get("--req-hit", h)), byte_hit=float(opt.get("--byte-hit", h)),
             obj_kb=float(opt.get("--obj-kb", v(a["obj_kb"]))), get_kb=float(opt.get("--get-kb", v(a["get_kb"]))))
    m = M(cfg, w)
    mults = [float(x) for x in opt["--mults"].split(",")] if "--mults" in opt else a["download_multiples"]
    tbs = [float(x) for x in opt["--tb"].split(",")] if "--tb" in opt else a["storage_tb"]
    print(f"# USD/month ex-tax, PROJECTION. request-hit={w['req_hit']} byte-hit={w['byte_hit']} (CDN stacks only); stored object {w['obj_kb']:g} KB; client GET {w['get_kb']:g} KB; EUR/USD={m.fx['EUR']}; unit audit OK")
    print("# '[Nb]' = documented per-bucket default exceeded: N buckets needed (capacity not demonstrated); '[>acct]' = exceeds documented account bandwidth; n/a = not priced or policy-limited")
    if "--archive" in opt:
        print(f"\n## cold-class storage $/TB-month and one-off restore $/TB (stored object {w['obj_kb']:g} KB)\n\n| class | $/TB-mo | restore $/TB |\n|---|---:|---:|")
        for k in ("r2_ia", "ovh_oz_ia", "s3_gir", "s3_gdeep", "hetzner_box"):
            sg, rs = m.archive(k, w["obj_kb"]); print(f"| {cfg['providers'][k]['label']} | {fmt(sg)} | {fmt(rs) if rs is not None else 'UNVERIFIED'} |")
        return
    for mult in mults:
        print(f"\n## downloads = {mult}x stored per month\n")
        print("| stack | " + " | ".join(f"{t:g} TB" for t in tbs) + " |")
        print("|---|" + "---:|" * len(tbs))
        for st in cfg["stacks"]:
            cells = []
            for t in tbs:
                c, fl = m.stack(st, t, mult); cells.append(fmt(c) + (fl if c is not None else ""))
            print(f"| {st['name']} | " + " | ".join(cells) + " |")

if __name__ == "__main__": main(sys.argv)
