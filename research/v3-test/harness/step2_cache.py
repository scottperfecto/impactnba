"""Step 2: cache pre-shrink ratings for each base config and window, plus scoring rows (lineup aggregates).
G1, fades and priors are cheap post-transforms on these, so they are applied at report time (step2.py).
Set-aside seasons are never loaded."""
import os, sys, pickle, time, collections, numpy as np
R = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"
sys.path.insert(0, R)
import engine as E
from season import load
from run import DEV, history

C2 = f"{R}/cache2"
A_ = {"A": 0.25, "Acush": 100, "Ahist": "3yr321"}
BASES = {"AB": {**A_, "B": 100}, "ABC": {**A_, "B": 100, "C": "sched"},
         "A": dict(A_), "B": {"B": 100}, "AC": {**A_, "C": "sched"}, "BC": {"B": 100, "C": "sched"}, "raw": {}}

def masks(d):
    blk = d["day"] // 14; n = len(d["pts"])
    return {"full": np.ones(n, bool), "first": blk < 6, "even": blk % 2 == 0, "odd": blk % 2 == 1}

def lineup_agg(d, mask):
    """{team: (lineups, y centered, w)} for scoring, same as engine.lineup_rows"""
    out = {}
    for t, T in E.teams(d, mask, {}, raw=True).items():
        agg = collections.defaultdict(lambda: np.zeros(4))
        for L, a, b, c, e in zip(T.lineups, T.op, T.dp, T.pts, T.opp): agg[L] += (a, b, c, e)
        Ls = list(agg); v = np.array([agg[L] for L in Ls]); ok = (v[:, 0] > 0) & (v[:, 1] > 0)
        if ok.sum() < 2: continue
        v = v[ok]; Ls = [L for L, k in zip(Ls, ok) if k]
        y = 100 * (v[:, 2] / v[:, 0] - v[:, 3] / v[:, 1]); w = (v[:, 0] + v[:, 1]) / 2
        out[t] = (Ls, y - (w * y).sum() / w.sum(), w)
    return out

def cfg_for(name, s, _h={}):
    c = dict(BASES[name])
    if c.get("Ahist") == "3yr321":
        if s not in _h: _h[s] = history(s, (3, 2, 1))
        c["Ahist"] = _h[s]
    return c

def base(s, name, weekly=False):
    fn = f"{C2}/{s}__{name}{'__weekly' if weekly else ''}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    d = load(s); c = cfg_for(name, s)
    if weekly:
        wk = d["day"] // 7; out = {}
        for n in range(4, int(wk.max()) + 1):
            if (wk == n).sum() == 0: continue
            out[n] = E.rate(d, wk < n, c)
    else:
        out = {w: E.rate(d, m, c) for w, m in masks(d).items()}
    pickle.dump(out, open(fn, "wb")); return out

def scoring(s):
    fn = f"{C2}/{s}__scoring.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    d = load(s); blk = d["day"] // 14; wk = d["day"] // 7
    out = {"second": lineup_agg(d, blk >= 6),
           "weekly": {n: lineup_agg(d, wk == n) for n in range(4, int(wk.max()) + 1) if (wk == n).sum() > 0}}
    pickle.dump(out, open(fn, "wb")); return out

if __name__ == "__main__":
    os.makedirs(C2, exist_ok=True)
    names = sys.argv[1].split(","); weekly = len(sys.argv) > 2 and sys.argv[2] == "weekly"
    seasons = sys.argv[3].split(",") if len(sys.argv) > 3 else DEV
    for s in seasons:
        T = time.time(); scoring(s)
        for nm in names: base(s, nm, weekly)
        print(s, ",".join(names), "weekly" if weekly else "", f"{time.time() - T:.0f}s", flush=True)
    print("DONE", flush=True)
