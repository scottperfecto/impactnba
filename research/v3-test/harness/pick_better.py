"""Report-only (Dec 13): 'given two of a team's lineups, how often does the rating pick the one that does better
over the rest of the season?' Ratings from the first 84 days; lineups with N+ possessions after that, all pairs within
a team; ties in the actual result skipped. Pooled over seasons; 90% interval from a bootstrap over team-seasons."""
import sys, numpy as np, collections
sys.path.insert(0, "."); import step3 as T
RNG = np.random.default_rng(20261213)
def team_pairs(seasons, m, N):
    out = []
    for s in seasons:
        M = T.method(s, m)["first"]; S = T.scoring_all(s)["second"]
        for t, (Ls, y, w) in S.items():
            if t not in M: continue
            rm = dict(zip(M[t][0], M[t][1])); k = w >= N
            if k.sum() < 2: continue
            x = np.array([sum(rm.get(i, 0.0) for i in L) for L, kk in zip(Ls, k) if kk]); yy = y[k]
            dx = np.sign(x[:, None] - x[None, :]); dy = np.sign(yy[:, None] - yy[None, :]); iu = np.triu_indices(len(x), 1)
            a, b = dx[iu], dy[iu]; ok = b != 0
            out.append(((a[ok] == b[ok]).sum() + 0.5 * ((a[ok] == 0).sum()), ok.sum()))
    return np.array(out, float)
def summ(P):
    v = P[:, 0].sum() / P[:, 1].sum(); bs = []
    for _ in range(1000):
        i = RNG.integers(0, len(P), len(P)); bs.append(P[i, 0].sum() / P[i, 1].sum())
    return v, np.percentile(bs, 5), np.percentile(bs, 95), int(P[:, 1].sum())
for N in (100, 250):
    print(f"== set-aside seasons, lineups with {N}+ possessions after day 84")
    for m in ("raw", "v12", "dec10", "actual", "projected"):
        v, lo, hi, n = summ(team_pairs(T.SA, m, N)); print(f"  {m:9s} {100*v:5.1f}%  [{100*lo:.1f}, {100*hi:.1f}]  pairs {n:,}")
