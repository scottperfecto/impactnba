"""USG% added to the WOWY Viewer after the shrinkage test (Dec 15, 2026; logged in the test plan's change log).
USG% needs the team's plays while the player is on (FGA + 0.44 FTA + TOV), which the frozen test's columns don't hold,
so this rebuilds the pairs with three team columns added and runs USG% through the frozen test unchanged
(same seasons, halves, pairs, grid, rules) by reusing shrink_test.py.

  python3 research/wowy/shrink_test_usg.py <same arguments as shrink_test.py>   -> results/shrink_test_usg.json
"""
import os, sys, json, gzip, pickle, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shrink_test as T

T.COLS += ["t_fga", "t_fta", "t_tov"]; T.C.update({k: i for i, k in enumerate(T.COLS)}); C = T.C
_base = T.base
def base(lo, c):
    v = np.zeros(len(T.COLS)); v[: len(T.COLS) - 3] = _base(lo, c)[: len(T.COLS) - 3]; return v
T.base = base


def season_data(season, a):
    """as shrink_test.season_data, plus the team's FGA, FTA and turnovers in each entry on every player's vector"""
    H = T.halves(f"{a.games}/{season}_rs_games.json")
    R = json.load(gzip.open(f"{a.raw}/{season}.json.gz", "rt"))
    P = json.load(gzip.open(f"{a.pp}/pp_{season}.json.gz", "rt")); rows = P["rows"] if isinstance(P, dict) else P
    out_dir = os.path.dirname(os.path.abspath(a.summaries))
    priors = [T.load_summary(out_dir, T.prev(season, k)) for k in (1, 2, 3)]
    adj = {}
    for h in (0, 1): adj.update(T.wowy_adjust.entries([r for r in rows if H.get(r[0]) == h], priors))
    tot = [collections.defaultdict(lambda: np.zeros(len(T.COLS))) for _ in range(2)]
    on = [collections.defaultdict(lambda: np.zeros(len(T.COLS))) for _ in range(2)]
    for gid, E in R["games"].items():
        if gid not in H: continue
        h = H[gid]
        for per, t, lu, lo, pl, vs in E:
            ids = lu.split("-")
            if len(ids) != 5: continue
            merged = collections.Counter()
            for c in pl.values(): merged.update(c)
            tv = base(lo, merged)
            ad = adj.get(f"{gid}|{per}|{t}|{lu}")
            for b in ids:
                v = base(lo, pl.get(b, {}))
                if ad: v[C["t_offp"]: C["t_proja"] + 1] = ad
                v[C["t_fga"]], v[C["t_fta"]], v[C["t_tov"]] = tv[C["fga"]], tv[C["fta"]], tv[C["tov"]]
                tot[h][(t, b)] += v
                for x in ids:
                    if x != b: on[h][(t, b, x)] += v
    return tot, on
T.season_data = season_data

ADD = {"usg_pct": (lambda x: x[C["fga"]] + 0.44 * x[C["fta"]] + x[C["tov"]],
                   lambda x: x[C["t_fga"]] + 0.44 * x[C["t_fta"]] + x[C["t_tov"]], "p")}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    for k in ("raw", "games", "pp", "summaries", "out"): ap.add_argument("--" + k, required=True)
    a = ap.parse_args(); rng = np.random.default_rng(T.SEED); T.S.update(ADD)
    data = {}
    for s in T.TUNE + T.HOLD:
        cache = f"{a.out}/.pairs_usg_{s}.pkl"
        data[s] = pickle.load(open(cache, "rb")) if os.path.exists(cache) else T.pairs(s, a)
        pickle.dump(data[s], open(cache, "wb")); print(s, len(data[s]), flush=True)
    tune = [r for s in T.TUNE for r in data[s]]; hold = [r for s in T.HOLD for r in data[s]]
    report = {"note": "USG% added Dec 15, 2026, run through the frozen test unchanged", "stats": {}}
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
        print(stat, report["stats"][stat], flush=True)
    json.dump(report, open(f"{a.out}/shrink_test_usg.json", "w"), indent=1)
