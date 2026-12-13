import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from study import *

def imp_dep(h, kind="team", power=1.0, floor=2.0, sample="tog", pad=0):
    P = pairs(h, pad); G, A = P["G"], P["A"]
    tO, tD = P["tO"], P["tD"]
    def rt(a, p, base): return np.where(p + pad > 0, 100 * (a + pad * base / 100) / np.maximum(p + pad, 1e-9), base)
    ON = {k: h.M.T @ getattr(h, k) for k in ("op", "dp", "pts", "opp")}
    OFF = {k: getattr(h, k).sum() - ON[k] for k in ON}
    if kind == "team":
        dO = np.abs(tO - rt(OFF["pts"], OFF["op"], tO)); dD = np.abs(tD - rt(OFF["opp"], OFF["dp"], tD))
    elif kind == "net":
        x = np.abs((tO - tD) - (rt(OFF["pts"], OFF["op"], tO) - rt(OFF["opp"], OFF["dp"], tD))); dO = dD = x
    elif kind == "minutes":
        x = 20 * ON["op"] / h.op.sum(); dO = dD = x  # share of team possessions, scaled to ~0-20
    elif kind == "rapm":
        x = np.abs(rapm(h, 2000)); dO = dD = x
    depO = np.maximum(dO, floor) ** power; depD = np.maximum(dD, floor) ** power
    out = 0
    for side, d, okk, dep in (("op", P["dO"], P["okO"], depO), ("dp", P["dD"], P["okD"], depD)):
        g, a = G[side], A[side]
        smp = g if sample == "tog" else 2 / (1 / np.maximum(g, 1) + 1 / np.maximum(a, 1))
        w = np.where(okk, smp * dep[None, :], 0)
        v = (w * d).sum(1) / np.maximum(w.sum(1), 1e-9)
        out = out + (v if side == "op" else -v)
    return out

def main():
    V = {"On/off": lambda h: onoff(h)}
    for samp, pad, lab in (("tog", 0, "v1.2"), ("harm", 400, "v1.3c")):
        for p in (0, 0.5, 1, 2, 3):
            V[f"{lab} dep^{p}"] = (lambda samp, pad, p: lambda h: imp_dep(h, "team", p, 2, samp, pad))(samp, pad, p)
        for fl in (0.5, 5):
            V[f"{lab} floor {fl}"] = (lambda samp, pad, fl: lambda h: imp_dep(h, "team", 1, fl, samp, pad))(samp, pad, fl)
        for kind in ("net", "minutes", "rapm"):
            for p in (1, 2):
                V[f"{lab} dep={kind}^{p}"] = (lambda samp, pad, kind, p: lambda h: imp_dep(h, kind, p, 0.5 if kind == "rapm" else 2, samp, pad))(samp, pad, kind, p)
    
    data, nmap = load()
    pred = {m: {"x": [], "y": [], "w": [], "g": []} for m in V}; stab = {m: ([], []) for m in V}; full = {}
    for (s, t), bl in sorted(data.items()):
        first, second = split_blocks(data, s)
        hA = Half(agg(bl[b] for b in first if b in bl)); hB = Half(agg(bl[b] for b in second if b in bl))
        hE = Half(agg(bl[b] for b in bl if b % 2 == 0)); hO = Half(agg(bl[b] for b in bl if b % 2 == 1)); hF = Half(agg(bl.values()))
        yB, wB = lineup_net(hB); ok = (hB.op > 0) & (hB.dp > 0); yB = yB - (wB[ok] * yB[ok]).sum() / wB[ok].sum()
        for m, f in V.items():
            r = f(hA); r = r * hA.poss / (hA.poss + 3000); rm = {i: r[k] for k, i in enumerate(hA.ids)}
            x = np.array([sum(rm.get(i, 0.0) for i in L) for L in hB.lineups]); x = x - (wB[ok] * x[ok]).sum() / wB[ok].sum()
            P = pred[m]; P["x"] += list(x[ok]); P["y"] += list(yB[ok]); P["w"] += list(wB[ok]); P["g"] += [s + t] * int(ok.sum())
            rE, rO = f(hE), f(hO)
            for k, i in enumerate(hE.ids):
                if i in hO.ix and hE.min[k] >= 500 and hO.min[hO.ix[i]] >= 500: stab[m][0].append(rE[k]); stab[m][1].append(rO[hO.ix[i]])
            rF = f(hF)
            for k, i in enumerate(hF.ids):
                if hF.min[k] >= 1000: full.setdefault(m, []).append(rF[k])
    def skill(x, y, w):
        b = (w * x * y).sum() / (w * x * x).sum(); return 100 * (1 - (w * (y - b * x) ** 2).sum() / (w * y * y).sum())
    A = {m: [np.array(pred[m][k]) for k in "xywg"] for m in V}
    G = np.unique(A["On/off"][3]); idx = {g: np.where(A["On/off"][3] == g)[0] for g in G}; rng = np.random.default_rng(4)
    boots = [np.concatenate([idx[g] for g in rng.choice(G, len(G))]) for _ in range(300)]
    n = len(stab["On/off"][0]); sb = [rng.integers(0, n, n) for _ in range(500)]
    sc = lambda m, b: np.corrcoef(np.array(stab[m][0])[b], np.array(stab[m][1])[b])[0, 1]
    print(f"{'variant':26s} {'skill':>6s} {'Δpred vs on/off 90%':>22s} {'stab':>6s} {'Δstab 90%':>18s} {'r on/off':>8s}")
    for m in V:
        x, y, w, g = A[m]; s0 = skill(x, y, w)
        d = [skill(x[b], y[b], w[b]) - skill(*[A["On/off"][j][b] for j in range(3)]) for b in boots]
        st = np.corrcoef(*stab[m])[0, 1]; ds = [sc(m, b) - sc("On/off", b) for b in sb]
        ro = np.corrcoef(full[m], full["On/off"])[0, 1]
        print(f"{m:26s} {s0:6.3f} [{np.percentile(d,5):+.3f},{np.percentile(d,95):+.3f}] {st:6.3f} [{np.percentile(ds,5):+.3f},{np.percentile(ds,95):+.3f}] {ro:8.3f}", flush=True)

if __name__ == "__main__":
    main()
