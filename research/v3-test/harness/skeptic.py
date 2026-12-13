"""Skeptic-review checks (logged in the test plan change log Dec 13, 2026 before any results). Report-only.
(1) shrunk baseline  (2) Fix A steadiness without shared shooter history  (3) steadiness at 300+  (4) season-level bootstrap
(5) possession audit is in skeptic_audit.py"""
import os, sys, json, pickle, collections, numpy as np
R = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"
sys.path.insert(0, R); sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/study")
import engine as E
from season import load
import step3 as S3
from step3 import SA, BUILT, base_all, scoring_all, method, rows, history_all, C3
from step2 import actual, projected, season_players, prev_n, lin_groups, stab_groups, skill_from, corr_from

RNG = np.random.default_rng(20261213)
DEV = ["2000-01", "2001-02", "2002-03", "2003-04", "2005-06", "2006-07"] + [f"{y}-{str(y+1)[2:]}" for y in range(2010, 2019)] + \
      [f"{y}-{str(y+1)[2:]}" for y in range(2020, 2026)]
CK = f"{R}/cache_sk"; os.makedirs(CK, exist_ok=True)

def cached(fn, f):
    fn = f"{CK}/{fn}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    v = f(); pickle.dump(v, open(fn, "wb")); return v

# ---------- extra methods ----------
def full_raw(p):
    return cached(f"{p}__rawfull", lambda: E.rate(load(p), np.ones(len(load(p)["pts"]), bool), {}))

def prior_raw(s, hist=(3, 2, 1)):
    acc = {}
    for k, wt in enumerate(hist, 1):
        p = prev_n(s, k)
        if p not in BUILT: continue
        for i, (t, ps, r) in season_players(full_raw(p)).items():
            a = acc.setdefault(i, [None, 0.0, 0.0, k])
            if a[0] is None or k < a[3]: a[0], a[3] = t, k
            a[1] += wt * ps * r; a[2] += wt * ps
    return {i: (a[0], a[1] / (a[2] + 3000)) for i, a in acc.items()}

def stab_only(s, name):
    """even/odd ratings for steadiness-only variants (cheap; used on development seasons too)"""
    def f():
        d = load(s); blk = d["day"] // 14; W = {"even": blk % 2 == 0, "odd": blk % 2 == 1}
        cfg = {"raw": {}, "A_hist": {"A": 0.25, "Acush": 100, "Ahist": history_all(s)}, "A_nohist": {"A": 0.25, "Acush": 100},
               "AB_hist": {"A": 0.25, "Acush": 100, "Ahist": history_all(s), "B": 100}, "AB_nohist": {"A": 0.25, "Acush": 100, "B": 100}}[name]
        return {w: E.rate(d, m, cfg) for w, m in W.items()}
    return cached(f"{s}__stab_{name}", f)

def meth(s, m):
    if m == "rawK": return {w: actual(Rb, 400) for w, Rb in base_all(s, "raw").items()}
    if m == "rawproj":
        pr = prior_raw(s); return {w: projected(Rb, pr, 3000, 400, None, 1.0, None) for w, Rb in base_all(s, "raw").items()}
    if m == "actual_nohist":
        B = cached(f"{s}__ABnh", lambda: {w: E.rate(load(s), mk, {"A": 0.25, "Acush": 100, "B": 100}) for w, mk in S3.windows(load(s)).items()})
        return {w: actual(Rb, 400) for w, Rb in B.items()}
    return method(s, m)

_M = {}
def M(s, m):
    if (s, m) not in _M: _M[(s, m)] = meth(s, m)
    return _M[(s, m)]

def groups(m, meas, seasons=SA, min_poss=1000):
    G = {}
    for s in seasons:
        X = M(s, m); Sc = scoring_all(s)
        if meas == "pred": G.update(lin_groups(rows(s, X["first"], Sc["second"])))
        elif meas == "stab": G.update(stab_groups(E.stab_rows(X["even"], X["odd"], s, min_poss)))
        elif meas == "weekly":
            for w in [k for k in Sc if k.startswith("w")]:
                if w in X:
                    r = rows(s, X[w], Sc[w])
                    if len(r["x"]):
                        for k, v in lin_groups(r).items(): G[k] = G.get(k, 0) + v
    return G

def val(G, meas, c=None): return corr_from(G, c) if meas == "stab" else skill_from(G, c)

def boot(Gf, Gb, meas, level="team", n=1000):
    keys = sorted(set(Gf) & set(Gb)); Gf = {k: Gf[k] for k in keys}; Gb = {k: Gb[k] for k in keys}
    seas = sorted(set(k.split("|")[0] for k in keys)); idx = {s: [i for i, k in enumerate(keys) if k.startswith(s + "|")] for s in seas}
    d = []
    for _ in range(n):
        if level == "team":
            c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys))
        else:   # two-stage: seasons with replacement, then team-seasons within each drawn season
            c = np.zeros(len(keys), int)
            for s in RNG.choice(seas, len(seas)):
                ii = idx[s]; c += np.bincount(RNG.choice(ii, len(ii)), minlength=len(keys))
            if meas != "stab" and len(set(k.split("|")[0] for k, cc in zip(keys, c) if cc)) < 2: continue
        d.append(val(Gf, meas, c) - val(Gb, meas, c))
    return {"diff": val(Gf, meas) - val(Gb, meas), "ci90": [float(np.percentile(d, 5)), float(np.percentile(d, 95))], "new": val(Gf, meas), "old": val(Gb, meas)}

def f3(r): return f"{r['new']:.3f} vs {r['old']:.3f}  diff {r['diff']:+.3f} [{r['ci90'][0]:+.3f}, {r['ci90'][1]:+.3f}]"

if __name__ == "__main__":
    out = {}
    MEAS = ["stab", "pred", "weekly"]
    print("== (1) shrunk baselines, set-aside seasons")
    for new, old in (("actual", "rawK"), ("projected", "rawproj"), ("rawK", "raw"), ("rawproj", "rawK")):
        for me in MEAS:
            r = boot(groups(new, me), groups(old, me), me); out[f"1_{new}_vs_{old}_{me}"] = r
            print(f"  {new:9s} vs {old:8s} {me:6s} {f3(r)}", flush=True)

    print("== (2) Fix A steadiness without shared shooter history")
    for label, seasons in (("development", DEV), ("set-aside", SA)):
        G = {}
        for nm in ("raw", "A_hist", "A_nohist", "AB_hist", "AB_nohist"):
            g = {}
            for s in seasons:
                X = stab_only(s, nm)
                if nm.startswith("AB"): X = {w: actual(Rb, 400) for w, Rb in X.items()}
                g.update(stab_groups(E.stab_rows(X["even"], X["odd"], s)))
            G[nm] = g
        for new, old in (("A_hist", "raw"), ("A_nohist", "raw"), ("A_hist", "A_nohist"), ("AB_hist", "AB_nohist")):
            r = boot(G[new], G[old], "stab"); out[f"2_{label}_{new}_vs_{old}"] = r
            print(f"  {label:11s} {new:9s} vs {old:9s} {f3(r)}  ({100*(r['new']/r['old']-1):+.0f}%)", flush=True)
    for me in ("pred", "weekly"):
        r = boot(groups("actual", me), groups("actual_nohist", me), me); out[f"2_actual_vs_nohist_{me}"] = r
        print(f"  set-aside Actual vs Actual-no-history {me:6s} {f3(r)}", flush=True)

    print("== (3) steadiness at 300+ possessions in each half (vs 1,000+)")
    for m in ("raw", "v12", "dec10", "actual", "projected", "rawK", "rawproj"):
        v300 = val(groups(m, "stab", min_poss=300), "stab"); v1000 = val(groups(m, "stab"), "stab")
        out[f"3_{m}"] = {"300": v300, "1000": v1000}; print(f"  {m:9s} 300+ {v300:.3f}   1000+ {v1000:.3f}", flush=True)
    for new, old in (("actual", "raw"), ("projected", "raw"), ("projected", "actual"), ("actual", "rawK")):
        r = boot(groups(new, "stab", min_poss=300), groups(old, "stab", min_poss=300), "stab"); out[f"3_{new}_vs_{old}"] = r
        print(f"  300+ {new} vs {old}: {f3(r)}", flush=True)

    print("== (4) season-level bootstrap (set-aside), team-season interval beside it")
    for new, old in (("actual", "raw"), ("actual", "v12"), ("projected", "actual"), ("projected", "raw"), ("actual", "dec10"), ("projected", "dec10")):
        for me in MEAS:
            Gf, Gb = groups(new, me), groups(old, me)
            rt = boot(Gf, Gb, me); rs = boot(Gf, Gb, me, "season"); out[f"4_{new}_vs_{old}_{me}"] = {"team": rt, "season": rs}
            print(f"  {new:9s} vs {old:6s} {me:6s} {rt['diff']:+.3f}  team [{rt['ci90'][0]:+.3f}, {rt['ci90'][1]:+.3f}]  season [{rs['ci90'][0]:+.3f}, {rs['ci90'][1]:+.3f}]", flush=True)
    json.dump(out, open(f"{R}/skeptic_results.json", "w"), indent=1, default=float)
