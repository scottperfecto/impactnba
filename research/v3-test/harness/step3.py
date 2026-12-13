"""Step 3: one final run on the set-aside seasons (signed-off plan + change log through Dec 12, 2026)."""
import os, sys, json, pickle, collections, numpy as np
R = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"
sys.path.insert(0, R); sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/study")
import engine as E
from season import load
from step2 import actual, projected, season_players, prev_n, lin_groups, stab_groups, skill_from, corr_from
from step2_cache import lineup_agg
from study import Half, impact as impact_v1

SA = os.environ.get("SA_OVERRIDE", "2004-05,2007-08,2008-09,2009-10").split(",")
BUILT = set(f[:7] for f in os.listdir(f"{R}/data"))
RNG = np.random.default_rng(20261212)
C3 = f"{R}/cache3" + os.environ.get("C3_SUFFIX", ""); os.makedirs(C3, exist_ok=True)

def history_all(s, weights=(3, 2, 1)):
    y = int(s[:4]); H = {}
    for k, wt in zip((1, 2, 3), weights):
        p = prev_n(s, k)
        if p not in BUILT: continue
        d = load(p); t3 = d["sh_kind"] == 3
        for pid, m in zip(d["sh_pid"][t3], d["sh_made"][t3]):
            h = H.setdefault(int(pid), [0, 0]); h[0] += wt * int(m); h[1] += wt
    return {k: tuple(v) for k, v in H.items()}

def windows(d):
    blk = d["day"] // 14; wk = d["day"] // 7; n = len(d["pts"])
    W = {"full": np.ones(n, bool), "first": blk < 6, "even": blk % 2 == 0, "odd": blk % 2 == 1}
    for k in range(4, int(wk.max()) + 1):
        if (wk == k).sum(): W[f"w{k}"] = wk < k
    return W

def v12_rate(d, mask):
    out = {}
    for t, T in E.teams(d, mask, {}, raw=True).items():
        acc = collections.defaultdict(lambda: [0.0] * 5)
        for L, a, b, c, e in zip(T.lineups, T.op, T.dp, T.pts, T.opp):
            x = acc[L]; x[0] += a; x[1] += b; x[2] += c; x[3] += e
        h = Half(dict(acc)); v = impact_v1(h, "base", 0)
        pm = dict(zip(T.ids, T.poss)); out[t] = (h.ids, np.nan_to_num(v), np.array([pm[i] for i in h.ids]))
    return out

def base_all(s, name):
    fn = f"{C3}/{s}__{name}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    d = load(s); W = windows(d)
    if name == "raw": f = lambda m: E.rate(d, m, {})
    elif name == "AB": c = {"A": 0.25, "Acush": 100, "Ahist": history_all(s), "B": 100}; f = lambda m: E.rate(d, m, c)
    elif name == "A": c = {"A": 0.25, "Acush": 100, "Ahist": history_all(s)}; f = lambda m: E.rate(d, m, c)
    elif name == "v12": f = lambda m: v12_rate(d, m)
    elif name == "dec10":
        pr = E.prior_from(load(prev_n(s, 1)), {"A": 0.5}) if prev_n(s, 1) in BUILT else {}
        f = lambda m: E.rate(d, m, {"A": 0.5, "G2": 3000}, pr)
    out = {w: f(m) for w, m in W.items()}; pickle.dump(out, open(fn, "wb")); return out

def scoring_all(s):
    fn = f"{C3}/{s}__scoring.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    d = load(s); blk = d["day"] // 14; wk = d["day"] // 7
    out = {"full": lineup_agg(d, np.ones(len(d["pts"]), bool)), "second": lineup_agg(d, blk >= 6)}
    for k in range(4, int(wk.max()) + 1):
        if (wk == k).sum(): out[f"w{k}"] = lineup_agg(d, wk == k)
    pickle.dump(out, open(fn, "wb")); return out

def full_base(p, b):
    """full-season rating on base b (history from every built season before p) for a history season"""
    fn = f"{C3}/{p}__{b}full.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    c = {"A": 0.25, "Acush": 100, "Ahist": history_all(p), **({"B": 100} if b == "AB" else {})}
    d = load(p); r = E.rate(d, np.ones(len(d["pts"]), bool), c)
    pickle.dump(r, open(fn, "wb")); return r

def prior_all(s, b, hist=(3, 2, 1)):
    acc = {}
    for k, wt in enumerate(hist, 1):
        p = prev_n(s, k)
        if p not in BUILT: continue
        Rf = full_base(p, b)
        for i, (t, ps, r) in season_players(Rf).items():
            a = acc.setdefault(i, [None, 0.0, 0.0, k])
            if a[0] is None or k < a[3]: a[0], a[3] = t, k
            a[1] += wt * ps * r; a[2] += wt * ps
    return {i: (a[0], a[1] / (a[2] + 3000)) for i, a in acc.items()}

def method(s, m):
    """{window: ratings} for a method"""
    if m in ("raw", "v12", "dec10"): return base_all(s, m)
    B = base_all(s, "AB")
    if m == "actual": return {w: actual(Rb, 400) for w, Rb in B.items()}
    if m == "projected":   # Dec 12: base A, last 3 seasons 3-2-1, K 3,000, team changers carried, no prior -> Actual IMPACT
        pr = prior_all(s, "A"); BA = base_all(s, "A")
        return {w: projected(Rb, pr, 3000, 400, None, 1.0, B[w]) for w, Rb in BA.items()}

def rows(s, Rt, agg):
    out = {"x": [], "y": [], "w": [], "g": []}
    for t, (Ls, y, w) in agg.items():
        if t not in Rt: continue
        rm = dict(zip(Rt[t][0], Rt[t][1])); x = np.array([sum(rm.get(i, 0.0) for i in L) for L in Ls]); x = x - (w * x).sum() / w.sum()
        out["x"] += list(x); out["y"] += list(y); out["w"] += list(w); out["g"] += [f"{s}|{t}"] * len(x)
    return {k: np.array(v) for k, v in out.items()}

def groups(m, meas):
    G = {}
    for s in SA:
        M = method(s, m); S = scoring_all(s)
        if meas == "acc": G.update(lin_groups(rows(s, M["full"], S["full"])))
        elif meas == "pred": G.update(lin_groups(rows(s, M["first"], S["second"])))
        elif meas == "stab": G.update(stab_groups(E.stab_rows(M["even"], M["odd"], s)))
        elif meas == "weekly":
            for w in [k for k in S if k.startswith("w")]:
                if w not in M: continue
                r = rows(s, M[w], S[w])
                if len(r["x"]):
                    for k, v in lin_groups(r).items(): G[k] = G.get(k, 0) + v
    return G

def val(G, meas, c=None): return corr_from(G, c) if meas == "stab" else skill_from(G, c)
def sval(G, s, meas):
    if meas == "stab": return corr_from({k: v for k, v in G.items() if k.startswith(s + "|")})
    tot = collections.defaultdict(lambda: np.zeros(3))
    for g, v in G.items(): tot[g.split("|")[0]] += v
    o = sum(tot.values()) - tot[s]; b = o[1] / o[0]; v = tot[s]
    return 100 * (1 - (v[2] - 2 * b * v[1] + b * b * v[0]) / v[2])

def compare(Gf, Gb, meas, n=1000):
    keys = sorted(set(Gf) & set(Gb)); Gf = {k: Gf[k] for k in keys}; Gb = {k: Gb[k] for k in keys}; d = []
    for _ in range(n):
        c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys)); d.append(val(Gf, meas, c) - val(Gb, meas, c))
    return {"new": val(Gf, meas), "old": val(Gb, meas), "diff": val(Gf, meas) - val(Gb, meas),
            "ci90": [float(np.percentile(d, 5)), float(np.percentile(d, 95))],
            "per_season": {s: sval(Gf, s, meas) - sval(Gb, s, meas) for s in SA}}

if __name__ == "__main__":
    METHODS = ["raw", "v12", "dec10", "actual", "projected"]; MEAS = ["stab", "pred", "weekly", "acc"]
    G = {(m, me): groups(m, me) for m in METHODS for me in MEAS}
    out = {"values": {}, "per_season": {}, "compare": {}}
    print("== values (pooled over 4 set-aside seasons)")
    for m in METHODS:
        out["values"][m] = {me: val(G[(m, me)], me) for me in MEAS}
        out["per_season"][m] = {me: {s: sval(G[(m, me)], s, me) for s in SA} for me in MEAS}
        print(f"  {m:9s} " + "  ".join(f"{me} {out['values'][m][me]:.3f}" for me in MEAS))
    print("== comparisons (new minus old, 90% interval, per season)")
    for new, old in (("actual", "raw"), ("actual", "v12"), ("actual", "dec10"), ("projected", "actual"), ("projected", "raw"), ("projected", "dec10")):
        for me in MEAS:
            r = compare(G[(new, me)], G[(old, me)], me); out["compare"][f"{new}_vs_{old}_{me}"] = r
            ps = " ".join(f"{s[:4]} {v:+.3f}" for s, v in r["per_season"].items())
            print(f"  {new} vs {old} {me:6s}: {r['diff']:+.3f} [{r['ci90'][0]:+.3f}, {r['ci90'][1]:+.3f}]   {ps}")
    json.dump(out, open(f"{R}/step3_results.json", "w"), indent=1, default=float)
