"""Count stats added to the WOWY Viewer after the shrinkage test (Dec 14, 2026; logged in the test plan's change log).
Runs them through the frozen test unchanged (same seasons, halves, pairs, grid, rules) by reusing shrink_test.py.

  python3 research/wowy/shrink_test_add.py <same arguments as shrink_test.py>   -> results/shrink_test_add.json
"""
import os, sys, json, pickle
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shrink_test as T

C = T.C
ADD = {
    "fga_per100": (lambda x: x[C["fga"]], lambda x: x[C["offp"]], "r"),
    "fg3a_per100": (lambda x: x[C["fg3a"]], lambda x: x[C["offp"]], "r"),
    "fta_per100": (lambda x: x[C["fta"]], lambda x: x[C["offp"]], "r"),
    "oreb_per100": (lambda x: x[C["oreb"]], lambda x: x[C["offp"]], "r"),
    "dreb_per100": (lambda x: x[C["dreb"]], lambda x: x[C["defp"]], "r"),
}
for z in T.ZN:
    ADD[f"{z}_fga_per100"] = ((lambda zz: lambda x: x[C[f"{zz}_a"]])(z), lambda x: x[C["offp"]], "r")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    for k in ("raw", "games", "pp", "summaries", "out"): ap.add_argument("--" + k, required=True)
    a = ap.parse_args(); rng = np.random.default_rng(T.SEED)
    T.S.update(ADD)
    data = {s: pickle.load(open(f"{a.out}/.pairs_{s}.pkl", "rb")) if os.path.exists(f"{a.out}/.pairs_{s}.pkl") else T.pairs(s, a) for s in T.TUNE + T.HOLD}
    tune = [r for s in T.TUNE for r in data[s]]; hold = [r for s in T.HOLD for r in data[s]]
    report = {"note": "count stats added Dec 14, 2026, run through the frozen test unchanged", "stats": {}}
    for stat in ADD:
        tune_err = {}
        for K in T.GRID:
            E = T.errors(tune, stat, K); tune_err[K] = sum(w * e for _, w, e, *_ in E) / max(1e-9, sum(w for _, w, *_ in E))
        best = min(T.GRID, key=lambda K: (round(tune_err[K], 12), K))
        E0, EK = T.errors(hold, stat, 0), T.errors(hold, stat, best)
        cl = sorted({c for c, *_ in EK}); ix = {c: i for i, c in enumerate(cl)}
        s0, sk, sw = np.zeros(len(cl)), np.zeros(len(cl)), np.zeros(len(cl))
        for (c, w, e, *_), (_, _, e0, *_) in zip(EK, E0): s0[ix[c]] += w * e0; sk[ix[c]] += w * e; sw[ix[c]] += w
        imp = (s0.sum() - sk.sum()) / sw.sum(); bs = []
        for _ in range(T.BOOT):
            j = rng.integers(0, len(cl), len(cl)); bs.append((s0[j].sum() - sk[j].sum()) / sw[j].sum())
        lo, hi = np.percentile(bs, [5, 95])
        x = np.array([v[3] for v in EK]); y = np.array([v[4] for v in EK]); w = np.array([v[1] for v in EK]); se = np.array([v[5] for v in EK])
        r = T.wcorr(x, y, w); z = np.abs(x) / np.maximum(se, 1e-12)
        lab = np.where(z >= 2, "likely real", np.where(z >= 1, "maybe", "too early"))
        keep = {L: {"n": int((lab == L).sum()), "sign_kept": round(float(np.mean(np.sign(x[lab == L]) == np.sign(y[lab == L]))), 3) if (lab == L).any() else None} for L in ("likely real", "maybe", "too early")}
        report["stats"][stat] = {"K": best, "hold_improvement": round(float(imp), 8), "hold_interval90": [round(float(lo), 8), round(float(hi), 8)],
                                 "pass": bool(lo > 0), "hold_corr": round(r, 3), "noisy": bool(r < 0.05), "labels": keep, "n_hold": len(EK)}
        print(f"{stat:20s} K={best:5d} pass={lo > 0!s:5s} corr={r:.3f} likely={keep['likely real']}", flush=True)
    json.dump(report, open(f"{a.out}/shrink_test_add.json", "w"), indent=1)
