"""Exploratory (Dec 12): box rating given the same history and blend as Projected IMPACT. Logged, not a gate."""
import sys, pickle, collections, numpy as np
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"); sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/study")
exec(open("box_compare.py").read().split("G = {m")[0])
BOXS = set(SEAS)
def box_full(p):
    """full-season box approx: possession-weighted average of the two half ratings; {pid: (main team, poss, rating)}"""
    rf = base(p, "raw")["full"]; acc = collections.defaultdict(list)
    for h, Rp in ((0, base(p, "raw")["first"]), (1, second_base(p, "raw"))):
        for t, (ids, v, ps) in box(p, h, Rp).items():
            for i, x, q in zip(ids, v, ps):
                if q > 0: acc[i].append((t, q, x))
    return {i: (max(L, key=lambda z: z[1])[0], sum(z[1] for z in L), sum(z[1] * z[2] for z in L) / sum(z[1] for z in L)) for i, L in acc.items()}
def box_prior(s, hist=(3, 2, 1)):
    acc = {}
    for k, wt in enumerate(hist, 1):
        p = prev_n(s, k)
        if p not in BOXS: continue
        for i, (t, ps, r) in box_full(p).items():
            a = acc.setdefault(i, [None, 0.0, 0.0, k])
            if a[0] is None or k < a[3]: a[0], a[3] = t, k
            a[1] += wt * ps * r; a[2] += wt * ps
    return {i: (a[0], a[1] / (a[2] + 3000)) for i, a in acc.items()}
def blend(Rnow, pr, K):
    out = {}
    for t, (ids, v, ps) in Rnow.items():
        new = np.array([(p * x + K * pr[i][1]) / (p + K) if i in pr else x for i, x, p in zip(ids, v, ps)])
        out[t] = (ids, new, ps)
    return out
S9 = SEAS[1:]   # 2012-13 has no earlier box season
G = collections.defaultdict(lambda: {"pred": {}, "stab": {}})
for s in S9:
    M = methods(s); pr = box_prior(s)
    for m in ("projected", "box"):
        G[m]["pred"].update(lin_groups(pred_rows(s, M[m][0]))); G[m]["stab"].update(stab_groups(E.stab_rows(*M[m], s)))
    for K in (1500, 3000, 6000):
        R1, R2 = blend(M["box"][0], pr, K), blend(M["box"][1], pr, K)
        G[f"box+hist K{K}"]["pred"].update(lin_groups(pred_rows(s, R1))); G[f"box+hist K{K}"]["stab"].update(stab_groups(E.stab_rows(R1, R2, s)))
    print(s, "done", flush=True)
for me in ("pred", "stab"):
    print(f"== {me}")
    for m in G: print(f"  {m:16s} {val(G[m][me], me):.3f}")
    best = max([m for m in G if m.startswith("box+")], key=lambda m: val(G[m]["pred"], "pred"))
    print(f"  projected vs {best}: {fmt(compare(G['projected'][me], G[best][me], me, S9))}")
