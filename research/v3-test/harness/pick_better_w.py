import sys, numpy as np
sys.path.insert(0, "."); import step3 as T
from pick_better import summ
def team_pairs_w(seasons, m, N):
    out = []
    for s in seasons:
        M = T.method(s, m)["first"]; S = T.scoring_all(s)["second"]
        for t, (Ls, y, w) in S.items():
            if t not in M: continue
            rm = dict(zip(M[t][0], M[t][1])); k = w >= N
            if k.sum() < 2: continue
            x = np.array([sum(rm.get(i, 0.0) for i in L) for L, kk in zip(Ls, k) if kk]); yy = y[k]; ww = w[k]
            iu = np.triu_indices(len(x), 1); a = np.sign(x[:, None] - x[None, :])[iu]; b = np.sign(yy[:, None] - yy[None, :])[iu]
            pw = np.minimum(ww[:, None], ww[None, :])[iu]; ok = b != 0
            out.append((((a == b) * pw)[ok].sum() + 0.5 * ((a == 0) * pw)[ok].sum(), pw[ok].sum()))
    return np.array(out, float)
print("== set-aside, every pair of lineups with 30+ possessions after day 84, each pair weighted by the smaller lineup's possessions")
for m in ("raw", "v12", "dec10", "actual", "projected"):
    v, lo, hi, n = summ(team_pairs_w(T.SA, m, 30)); print(f"  {m:9s} {100*v:5.1f}%  [{100*lo:.1f}, {100*hi:.1f}]")
