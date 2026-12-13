"""Step 2 analysis (run list signed off Dec 11, 2026). Uses cache2 from step2_cache.py. Development seasons only."""
import os, sys, json, collections, numpy as np
R = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"
sys.path.insert(0, R)
from run import DEV, G2_OK
from report import FOLDS, lin_groups, stab_groups, skill_from, corr_from
from step2_cache import base, scoring
import engine as E

RNG = np.random.default_rng(20261211)

# ---------- transforms ----------
def g1(net, poss, K, fade=None):
    if not K: return net
    Ke = K * np.clip(1 - poss / fade, 0, None) if fade else K
    return net * poss / (poss + Ke)

def actual(Rb, K, fade=None):
    return {t: (ids, g1(net, poss, K, fade), poss) for t, (ids, net, poss) in Rb.items()}

def season_players(Rfull):
    """{pid: (main team, poss, rating)} from a full-season base rating dict"""
    acc = collections.defaultdict(list)
    for t, (ids, net, poss) in Rfull.items():
        for i, v, p in zip(ids, net, poss): acc[i].append((t, p, v))
    return {i: (max(L, key=lambda x: x[1])[0], sum(x[1] for x in L), sum(x[1] * x[2] for x in L) / sum(x[1] for x in L)) for i, L in acc.items()}

def prev_n(s, k): y = int(s[:4]) - k; return f"{y}-{str(y + 1)[2:]}"

_P = {}
def prior(s, bname, hist=(1,)):
    """{pid: (team of most recent history season, value)}; value = sum w p r / (sum w p + 3000); development seasons only"""
    key = (s, bname, hist)
    if key in _P: return _P[key]
    acc = {}
    for k, wt in enumerate(hist, 1):
        p = prev_n(s, k)
        if p not in DEV: continue
        for i, (t, ps, r) in season_players(base(p, bname)["full"]).items():
            a = acc.setdefault(i, [None, 0.0, 0.0, k])
            if a[0] is None or k < a[3]: a[0], a[3] = t, k
            a[1] += wt * ps * r; a[2] += wt * ps
    _P[key] = {i: (a[0], a[1] / (a[2] + 3000)) for i, a in acc.items()}
    return _P[key]

def projected(Rb, pr, K, Kact, fade=None, tc=0.0, Rfb=None):
    """players with a prior: blend this season's (unshrunk) net with it; no usable prior -> Actual IMPACT.
    tc = weight (share of K) for players whose prior comes from another team."""
    out = {}
    for t, (ids, net, poss) in Rb.items():
        a = g1(net, poss, Kact)
        if Rfb is not None and t in Rfb:                     # no-prior fallback = Actual IMPACT from another base
            fm = dict(zip(Rfb[t][0], g1(Rfb[t][1], Rfb[t][2], Kact))); a = np.array([fm.get(i, x) for i, x in zip(ids, a)])
        new = a.copy()
        Ke = K * np.clip(1 - poss / fade, 0, None) if fade else np.full(len(poss), float(K))
        for j, i in enumerate(ids):
            if i not in pr: continue
            team, v = pr[i]; w = 1.0 if team == t else tc
            if w <= 0: continue
            k = w * Ke[j]
            if k <= 0: continue
            new[j] = (poss[j] * net[j] + k * v) / (poss[j] + k)
        out[t] = (ids, new, poss)
    return out

# ---------- scoring rows ----------
def pred_rows(s, R, which="second", week=None, only=None):
    agg = scoring(s)["second"] if week is None else scoring(s)["weekly"][week]
    out = {"x": [], "y": [], "w": [], "g": []}
    for t, (Ls, y, w) in agg.items():
        if t not in R: continue
        rm = dict(zip(R[t][0], R[t][1]))
        x = np.array([sum(rm.get(i, 0.0) for i in L) for L in Ls]); x = x - (w * x).sum() / w.sum()
        keep = np.ones(len(Ls), bool) if only is None else np.array([any(i in only.get(t, ()) for i in L) for L in Ls])
        if keep.sum() < 2: continue
        out["x"] += list(x[keep]); out["y"] += list(y[keep]); out["w"] += list(w[keep]); out["g"] += [f"{s}|{t}"] * int(keep.sum())
    return {k: np.array(v) for k, v in out.items()}

# ---------- a "spec" turns (season) into measure rows ----------
def spec_rows(spec, s, meas):
    kind = spec["kind"]; b = base(s, spec["base"])
    if kind == "actual":
        f = lambda Rb: actual(Rb, spec.get("K", 0), spec.get("fade"))
    else:
        pr = prior(s, spec["base"], spec.get("hist", (1,)))
        fb = base(s, spec["fb"]) if spec.get("fb") else None
        f = lambda Rb, w: projected(Rb, pr, spec["Kp"], spec.get("K", 0), spec.get("fade"), spec.get("tc", 0.0), fb[w] if fb else None)
    if kind == "actual":
        g = f; f = lambda Rb, w: g(Rb)
    if meas == "pred": return pred_rows(s, f(b["first"], "first"), only=spec.get("only", {}).get(s) if spec.get("only") else None)
    if meas == "stab": return E.stab_rows(f(b["even"], "even"), f(b["odd"], "odd"), s)

_G = {}
def groups(spec, seasons, meas):
    out = {}
    for s in seasons:
        k = (json.dumps({a: v for a, v in spec.items() if a != "only"}, sort_keys=True, default=str), id(spec.get("only")), s, meas)
        if k not in _G:
            r = spec_rows(spec, s, meas); _G[k] = stab_groups(r) if meas == "stab" else lin_groups(r)
        out.update(_G[k])
    return out
def val(G, meas, c=None): return corr_from(G, c) if meas == "stab" else skill_from(G, c)

def season_val(G, s, meas):
    if meas == "stab": return corr_from({k: v for k, v in G.items() if k.startswith(s + "|")})
    tot = collections.defaultdict(lambda: np.zeros(3))
    for g, v in G.items(): tot[g.split("|")[0]] += v
    o = sum(tot.values()) - tot[s]; b = o[1] / o[0]; v = tot[s]
    return 100 * (1 - (v[2] - 2 * b * v[1] + b * b * v[0]) / v[2])

def compare(Gf, Gb, meas, seasons, n=1000):
    keys = sorted(set(Gf) & set(Gb)); Gf = {k: Gf[k] for k in keys}; Gb = {k: Gb[k] for k in keys}
    d = []
    for _ in range(n):
        c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys)); d.append(val(Gf, meas, c) - val(Gb, meas, c))
    per = {s: season_val(Gf, s, meas) - season_val(Gb, s, meas) for s in seasons}
    return {"new": val(Gf, meas), "old": val(Gb, meas), "diff": val(Gf, meas) - val(Gb, meas),
            "ci90": [float(np.percentile(d, 5)), float(np.percentile(d, 95))], "helped": sum(v > 0 for v in per.values()), "n": len(per)}

def head2head(new, old, seasons, meas): return compare(groups(new, seasons, meas), groups(old, seasons, meas), meas, seasons)

def folded(grid, old, seasons, meas):
    """fold-chosen setting from grid vs old"""
    Gf = {}; chosen = []
    for f in FOLDS:
        held = [s for s in f if s in seasons]; train = [s for s in seasons if s not in f]
        if not held: continue
        best = max(grid, key=lambda sp: val(groups(sp, train, meas), meas))
        chosen.append(best); Gf.update(groups(best, held, meas))
    r = compare(Gf, groups(old, seasons, meas), meas, seasons); r["chosen"] = [json.dumps({a: v for a, v in c.items() if a != "only"}, default=str) for c in chosen]; return r

def pooled(spec, seasons, meas): return val(groups(spec, seasons, meas), meas)
def fmt(r): return f"{r['new']:.3f} vs {r['old']:.3f}  diff {r['diff']:+.3f} [{r['ci90'][0]:+.3f}, {r['ci90'][1]:+.3f}]  helped {r['helped']}/{r['n']}"
