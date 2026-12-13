"""Plan's check: prediction/accuracy with garbage time removed from the TARGET lineups (ratings unchanged by this)."""
import sys, os, pickle, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, report as R
from season import load
from run import DEV
out = {}
for s in DEV:
    d = load(s); blk = d["day"] // 14; ng = ~d["garbage"]; allm = np.ones(len(d["pts"]), bool)
    for cfg in ({}, {"D": 0.5}, {"D": 0.25}, {"D": 0.0}):
        Rf = E.rate(d, allm, cfg); R1 = E.rate(d, blk < 6, cfg)
        out[(s, R.key(cfg))] = {"acc": E.lineup_rows(d, ng, Rf, s), "pred": E.lineup_rows(d, (blk >= 6) & ng, R1, s)}
    print(s, flush=True)
pickle.dump(out, open("garb_check.pkl", "wb"))
for meas in ("acc", "pred"):
    G = {k: {} for k in ("raw", "D=0.5", "D=0.25", "D=0.0")}
    for (s, k), v in out.items(): G[k].update(R.lin_groups(v[meas]))
    print(meas, {k: round(R.skill_from(g), 4) for k, g in G.items()})
    for k in ("D=0.5", "D=0.25", "D=0.0"):
        print("   ", k, "vs raw", round(R.skill_from(G[k]) - R.skill_from(G["raw"]), 4), [round(x, 4) for x in R.boot_diff(G[k], G["raw"], meas)])
