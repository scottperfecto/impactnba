"""Exploratory (Dec 12, after step 3): Projected / Actual IMPACT vs the BPM-style box rating on the 10 development
seasons that have half-season box data (2012-13..2018-19, 2020-21..2022-23). Box data exists only by half
(first 84 days / rest), so steadiness here is first half vs second half for every method."""
import sys, pickle, numpy as np
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"); sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/study")
from step2 import *
from step2_cache import cfg_for
from season import load
SEAS = ["2012-13", "2013-14", "2014-15", "2015-16", "2016-17", "2017-18", "2018-19", "2020-21", "2021-22", "2022-23"]
HC = "/tmp/claude-0/s/677346600498/scratchpad/holdout/cache"
def second_base(s, name):
    fn = f"{R}/cache2/{s}__{name}__second.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    d = load(s); r = E.rate(d, d["day"] // 14 >= 6, cfg_for(name, s)); pickle.dump(r, open(fn, "wb")); return r
def box(s, h, poss_from):
    B = pickle.load(open(f"{HC}/{s}.pkl", "rb"))[f"box_{h}"]; out = {}
    for t, (ids, v, _) in B.items():
        pm = dict(zip(*poss_from[int(t)][::2])) if int(t) in poss_from else {}
        t = int(t); ii = [int(i) for i in ids]; out[t] = (ii, np.asarray(v, float), np.array([pm.get(i, 0.0) for i in ii]))
    return out
def methods(s):
    b = {n: base(s, n) for n in ("raw", "AB", "A")}; sec = {n: second_base(s, n) for n in ("raw", "AB", "A")}
    pr = prior(s, "A", (3, 2, 1))
    M = {"raw": (b["raw"]["first"], sec["raw"]), "actual": (actual(b["AB"]["first"], 400), actual(sec["AB"], 400)),
         "projected": (projected(b["A"]["first"], pr, 3000, 400, None, 1.0, b["AB"]["first"]), projected(sec["A"], pr, 3000, 400, None, 1.0, sec["AB"])),
         "box": (box(s, 0, b["raw"]["first"]), box(s, 1, sec["raw"]))}
    return M
G = {m: {"pred": {}, "stab": {}} for m in ("raw", "actual", "projected", "box")}
for s in SEAS:
    M = methods(s)
    for m, (R1, R2) in M.items():
        G[m]["pred"].update(lin_groups(pred_rows(s, R1)))
        G[m]["stab"].update(stab_groups(E.stab_rows(R1, R2, s)))
    print(s, "done", flush=True)
for me in ("stab", "pred"):
    print(f"== {me} ({'first half vs second half' if me == 'stab' else 'first 84 days -> rest of season'})")
    for m in G: print(f"  {m:9s} {val(G[m][me], me):.3f}")
    for a, b_ in (("projected", "box"), ("actual", "box"), ("raw", "box")):
        r = compare(G[a][me], G[b_][me], me, SEAS); print(f"  {a} vs box: {fmt(r)}")
    for era, ss in (("2010s", SEAS[:7]), ("2020s", SEAS[7:])):
        sub = lambda m: {k: v for k, v in G[m][me].items() if k.split('|')[0] in ss}
        print(f"   {era}: " + "  ".join(f"{m} {val(sub(m), me):.3f}" for m in G))
