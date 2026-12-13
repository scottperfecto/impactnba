import json, glob, os, collections, itertools, sys
import numpy as np

D = os.path.dirname(os.path.abspath(__file__))
SEASONS = ["2023-24", "2024-25", "2025-26"]
FLOOR = 2.0

# ---------- load ----------
def load():
    data = collections.defaultdict(dict)  # (season, team) -> block -> rows
    names = collections.defaultdict(list)
    for f in glob.glob(f"{D}/halves/*.json"):
        s, t, b = os.path.basename(f)[:-5].split("_")
        d = json.load(open(f))
        rows = []
        for r in d["rows"]:
            ids = tuple(r["EntityId"].split("-"))
            if len(ids) != 5: continue
            rows.append((ids, r.get("OffPoss",0), r.get("DefPoss",0), r.get("Points",0), r.get("OpponentPoints",0), r.get("SecondsPlayed",0)))
            nm = set(x.strip() for x in r["Name"].split(","))
            for i in ids: names[i].append(nm)
        data[(s, t)][int(b)] = rows
    nmap = {}
    for i, lst in names.items():
        c = collections.Counter(n for st in lst for n in st)
        nmap[i] = c.most_common(1)[0][0]
    return data, nmap

def agg(blockrows):
    acc = {}
    for rows in blockrows:
        for ids, op, dp, p, o, sec in rows:
            a = acc.setdefault(ids, [0, 0, 0, 0, 0.0])
            a[0] += op; a[1] += dp; a[2] += p; a[3] += o; a[4] += sec
    return acc

class Half:
    """aggregated lineups for one team over a set of blocks"""
    def __init__(self, acc):
        self.lineups = list(acc.keys())
        ids = sorted({i for L in self.lineups for i in L})
        self.ids = ids; self.ix = {i: k for k, i in enumerate(ids)}
        n, m = len(ids), len(self.lineups)
        M = np.zeros((m, n))
        for r, L in enumerate(self.lineups):
            for i in L: M[r, self.ix[i]] = 1
        v = np.array([acc[L] for L in self.lineups], float)
        self.M, self.op, self.dp, self.pts, self.opp, self.sec = M, v[:, 0], v[:, 1], v[:, 2], v[:, 3], v[:, 4]
        self.min = M.T @ self.sec / 60
        self.poss = M.T @ (self.op + self.dp)

# ---------- rating methods ----------
def onoff(h, pad=0):
    M = h.M; tO = 100 * h.pts.sum() / h.op.sum(); tD = 100 * h.opp.sum() / h.dp.sum()
    rt = lambda a, p, base: np.where(p + pad > 0, 100 * (a + pad * base / 100) / np.maximum(p + pad, 1e-9), base)
    on_op, on_dp, on_a, on_b = M.T @ h.op, M.T @ h.dp, M.T @ h.pts, M.T @ h.opp
    of_op, of_dp, of_a, of_b = h.op.sum() - on_op, h.dp.sum() - on_dp, h.pts.sum() - on_a, h.opp.sum() - on_b
    r = (rt(on_a, on_op, tO) - rt(of_a, of_op, tO)) - (rt(on_b, on_dp, tD) - rt(of_b, of_dp, tD))
    r[(on_op == 0) | (of_op == 0)] = 0
    return r

def pairs(h, pad=0):
    """pair-level matrices: index [p,t]"""
    M = h.M; tO = 100 * h.pts.sum() / h.op.sum(); tD = 100 * h.opp.sum() / h.dp.sum()
    def rt(a, p, base): return np.where(p + pad > 0, 100 * (a + pad * base / 100) / np.maximum(p + pad, 1e-9), base)
    G = {k: M.T @ (M * getattr(h, k)[:, None]) for k in ("op", "dp", "pts", "opp")}  # together [p,t]
    ON = {k: M.T @ getattr(h, k) for k in ("op", "dp", "pts", "opp")}
    A = {k: ON[k][None, :] - G[k] for k in G}  # t on, p off  [p,t]
    OFF = {k: getattr(h, k).sum() - ON[k] for k in ON}
    dO = rt(G["pts"], G["op"], tO) - rt(A["pts"], A["op"], tO)
    dD = rt(G["opp"], G["dp"], tD) - rt(A["opp"], A["dp"], tD)
    depO = np.maximum(np.abs(tO - rt(OFF["pts"], OFF["op"], tO)), FLOOR)
    depD = np.maximum(np.abs(tD - rt(OFF["opp"], OFF["dp"], tD)), FLOOR)
    n = len(h.ids); eye = np.eye(n, dtype=bool)
    okO = (G["op"] > 0) & (A["op"] > 0) & ~eye
    okD = (G["dp"] > 0) & (A["dp"] > 0) & ~eye
    return dict(G=G, A=A, dO=dO, dD=dD, depO=depO, depD=depD, okO=okO, okD=okD, tO=tO, tD=tD)

def impact(h, weight="base", pad=0, P=None):
    P = P or pairs(h, pad)
    G, A = P["G"], P["A"]
    def W(side):
        g = G["op" if side == "O" else "dp"]; a = A["op" if side == "O" else "dp"]
        dep = (P["depO"] if side == "O" else P["depD"])[None, :]
        harm = 2 / (1 / np.maximum(g, 1) + 1 / np.maximum(a, 1))
        w = {"base": g * dep, "dep2": g * dep ** 2, "equal": np.ones_like(g), "poss": g, "repl": a,
             "harm": harm, "harm_dep": harm * dep, "nodep_equal_dep": dep * np.ones_like(g),
             "sqrt": np.sqrt(g) * dep}[weight]
        return np.where(P["okO"] if side == "O" else P["okD"], w, 0)
    wO, wD = W("O"), W("D")
    o = (wO * P["dO"]).sum(1) / np.maximum(wO.sum(1), 1e-9)
    d = (wD * P["dD"]).sum(1) / np.maximum(wD.sum(1), 1e-9)
    return o - d

def lineup_net(h):
    with np.errstate(divide="ignore", invalid="ignore"):
        y = 100 * (np.where(h.op > 0, h.pts / np.maximum(h.op, 1), 0) - np.where(h.dp > 0, h.opp / np.maximum(h.dp, 1), 0))
    w = (h.op + h.dp) / 2
    return y, w

def rapm(h, lam=2000):
    y, w = lineup_net(h)
    ok = (h.op > 0) & (h.dp > 0); X = h.M[ok]; y = y[ok]; w = w[ok]
    ybar = (w * y).sum() / w.sum()
    XtW = X.T * w
    b = np.linalg.solve(XtW @ X + lam * np.eye(X.shape[1]), XtW @ (y - ybar))
    return b

def context_impact(h, lam=2000, pad=0):
    """pair score after removing the quality of the other players on the floor (ridge base ratings)."""
    b = rapm(h, lam)
    M = h.M; S = M @ b
    w = (h.op + h.dp) / 2
    y, _ = lineup_net(h)
    ok = (h.op > 0) & (h.dp > 0); w = np.where(ok, w, 0); y = np.where(ok, y, 0)
    Gw = M.T @ (M * w[:, None]); ONw = M.T @ w; Aw = ONw[None, :] - Gw
    Gy = M.T @ (M * (w * y)[:, None]); Ay = (M.T @ (w * y))[None, :] - Gy
    GS = M.T @ (M * (w * S)[:, None]); AS = (M.T @ (w * S))[None, :] - GS
    n = len(h.ids); eye = np.eye(n, dtype=bool)
    okp = (Gw > 0) & (Aw > 0) & ~eye
    with np.errstate(divide="ignore", invalid="ignore"):
        d = (Gy / Gw - Ay / Aw) - (GS / Gw - AS / Aw) + b[:, None]
    P = pairs(h, pad)
    dep = ((P["depO"] + P["depD"]) / 2)[None, :]
    wt = np.where(okp, Gw * dep, 0)
    return np.nan_to_num((wt * np.nan_to_num(d)).sum(1) / np.maximum(wt.sum(1), 1e-9))

def swaps(h, K=0):
    """four-man swaps: same four teammates, this player vs whoever else filled the fifth spot."""
    groups = collections.defaultdict(list)
    for r, L in enumerate(h.lineups):
        for p in L:
            groups[tuple(sorted(set(L) - {p}))].append((p, r))
    num = np.zeros(len(h.ids)); den = np.zeros(len(h.ids))
    for g, lst in groups.items():
        if len({p for p, _ in lst}) < 2: continue
        tot = np.array([[h.op[r], h.dp[r], h.pts[r], h.opp[r]] for _, r in lst]).sum(0)
        for p, r in lst:
            me = np.array([h.op[r], h.dp[r], h.pts[r], h.opp[r]]); ot = tot - me
            if min(me[0], me[1], ot[0], ot[1]) <= 0: continue
            d = 100 * (me[2] / me[0] - ot[2] / ot[0]) - 100 * (me[3] / me[1] - ot[3] / ot[1])
            wt = 2 / (1 / (me[0] + me[1]) + 1 / (ot[0] + ot[1]))
            k = h.ix[p]; num[k] += wt * d; den[k] += wt
    return num / (den + K) if K else np.where(den > 0, num / np.maximum(den, 1e-9), 0)

METHODS = {
    "On/off": lambda h: onoff(h),
    "IMPACT v1.2 (current)": lambda h: impact(h, "base"),
    "dependence squared": lambda h: impact(h, "dep2"),
    "equal weight per teammate": lambda h: impact(h, "equal"),
    "shared possessions only": lambda h: impact(h, "poss"),
    "sqrt(shared) x dependence": lambda h: impact(h, "sqrt"),
    "replacement sample": lambda h: impact(h, "repl"),
    "balanced sample (harmonic)": lambda h: impact(h, "harm"),
    "balanced sample x dependence": lambda h: impact(h, "harm_dep"),
    "IMPACT v1.2, pad 400": lambda h: impact(h, "base", pad=400),
    "balanced x dep, pad 400": lambda h: impact(h, "harm_dep", pad=400),
    "context-adjusted pairs": lambda h: context_impact(h),
    "four-man swaps": lambda h: swaps(h),
    "four-man swaps (shrunk)": lambda h: swaps(h, K=300),
    "within-team RAPM (benchmark)": lambda h: rapm(h, 2000),
}

# ---------- harness ----------
def split_blocks(data, season):
    tot = collections.Counter()
    for (s, t), bl in data.items():
        if s != season: continue
        for b, rows in bl.items(): tot[b] += sum(r[1] + r[2] for r in rows)
    bs = sorted(tot); c = np.cumsum([tot[b] for b in bs]); half = c[-1] / 2
    first = [b for b, x in zip(bs, c) if x <= half * 1.02]
    return first, [b for b in bs if b not in first]

def wcorr(x, y, w):
    mx = (w * x).sum() / w.sum(); my = (w * y).sum() / w.sum()
    return (w * (x - mx) * (y - my)).sum() / np.sqrt((w * (x - mx) ** 2).sum() * (w * (y - my) ** 2).sum())

def main():
    data, nmap = load()
    out = {"methods": list(METHODS)}
    # prediction: rate on first half, predict second-half lineups (within team)
    pred = {m: {"x": [], "y": [], "w": [], "season": []} for m in METHODS}
    stab = {m: {"a": [], "b": []} for m in METHODS}
    full = {}
    shrinkK = [0, 1000, 3000, 6000, 12000]
    for (s, t), bl in sorted(data.items()):
        first, second = split_blocks(data, s)
        hA = Half(agg(bl[b] for b in first if b in bl)); hB = Half(agg(bl[b] for b in second if b in bl))
        hE = Half(agg(bl[b] for b in bl if b % 2 == 0)); hO = Half(agg(bl[b] for b in bl if b % 2 == 1))
        hF = Half(agg(bl.values()))
        yB, wB = lineup_net(hB); okB = (hB.op > 0) & (hB.dp > 0)
        yB = yB - (wB[okB] * yB[okB]).sum() / wB[okB].sum()
        for m, f in METHODS.items():
            rA = f(hA)
            for K in shrinkK:
                rk = rA * hA.poss / (hA.poss + K) if K else rA
                rmap = {i: rk[k] for k, i in enumerate(hA.ids)}
                x = np.array([sum(rmap.get(i, 0.0) for i in L) for L in hB.lineups])
                x = x - (wB[okB] * x[okB]).sum() / wB[okB].sum()
                pred[m].setdefault(K, {"x": [], "y": [], "w": [], "s": [], "g": []})
                P = pred[m][K]; P["x"] += list(x[okB]); P["y"] += list(yB[okB]); P["w"] += list(wB[okB]); P["s"] += [s] * int(okB.sum()); P["g"] += [s + t] * int(okB.sum())
            if m == "On/off":
                rB = rapm(hB, 2000); rmB = {i: rB[k] for k, i in enumerate(hB.ids)}
                x = np.array([sum(rmB[i] for i in L) for L in hB.lineups]); x = x - (wB[okB] * x[okB]).sum() / wB[okB].sum()
                pred.setdefault("ORACLE", {}).setdefault(0, {"x": [], "y": [], "w": [], "s": [], "g": []})
                P = pred["ORACLE"][0]; P["x"] += list(x[okB]); P["y"] += list(yB[okB]); P["w"] += list(wB[okB]); P["s"] += [s] * int(okB.sum()); P["g"] += [s + t] * int(okB.sum())
            rE, rO = f(hE), f(hO)
            for k, i in enumerate(hE.ids):
                if i in hO.ix and hE.min[k] >= 500 and hO.min[hO.ix[i]] >= 500:
                    stab[m]["a"].append(rE[k]); stab[m]["b"].append(rO[hO.ix[i]])
            rF = f(hF)
            for k, i in enumerate(hF.ids):
                full.setdefault((s, t, i), {"name": nmap.get(i, i), "min": hF.min[k], "season": s, "team": t, "nused": len(hF.ids)})[m] = rF[k]
    res = {}
    for m in METHODS:
        best = None
        for K in shrinkK:
            P = pred[m][K]; x, y, w, ss = map(np.array, (P["x"], P["y"], P["w"], P["s"]))
            r = wcorr(x, y, w)
            # leave-one-season-out skill: fit slope on two seasons, score the third vs predicting 0
            sse0 = sse = 0
            per = {}
            for s in SEASONS:
                tr = ss != s; te = ~tr
                beta = (w[tr] * x[tr] * y[tr]).sum() / (w[tr] * x[tr] ** 2).sum()
                e = ((w[te] * (y[te] - beta * x[te]) ** 2).sum()); e0 = (w[te] * y[te] ** 2).sum()
                sse += e; sse0 += e0; per[s] = 100 * (1 - e / e0)
            row = {"K": K, "r": r, "skill": 100 * (1 - sse / sse0), "per": per}
            if best is None or row["skill"] > best["skill"]: best = row
            res.setdefault(m, {})[f"K{K}"] = row
        res[m]["best"] = best
        a, b = np.array(stab[m]["a"]), np.array(stab[m]["b"])
        res[m]["stability"] = float(np.corrcoef(a, b)[0, 1]); res[m]["stab_n"] = len(a)
        F = [v for v in full.values() if v["min"] >= 1000]
        res[m]["corr_onoff"] = float(np.corrcoef([v[m] for v in F], [v["On/off"] for v in F])[0, 1])
    import pickle; pickle.dump(pred, open(f"{D}/pred.pkl", "wb"))
    json.dump(res, open(f"{D}/study_results.json", "w"), indent=1)
    json.dump([{k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in r.items()} for r in full.values()], open(f"{D}/study_full.json", "w"))
    print(f"{'method':32s} {'pred r':>7s} {'skill%':>7s} {'K':>5s} {'23-24':>6s} {'24-25':>6s} {'25-26':>6s} {'stab':>6s} {'vs on/off':>9s}")
    for m in METHODS:
        b = res[m]["best"]
        print(f"{m:32s} {b['r']:7.3f} {b['skill']:7.2f} {b['K']:5d} " + " ".join(f"{b['per'][s]:6.2f}" for s in SEASONS) + f" {res[m]['stability']:6.3f} {res[m]['corr_onoff']:9.3f}")
    print("stability n:", res["On/off"]["stab_n"])

if __name__ == "__main__":
    main()
