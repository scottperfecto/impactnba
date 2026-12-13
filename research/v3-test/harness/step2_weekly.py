"""Step 2 item 5: weekly prediction test. Ratings from every game before week n, scored on week n's lineups (weeks 4+), pooled."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from step2 import *

act = json.load(open(f"{R}/step2_actual.json")); FA = act["final"]
K, F = int(FA.get("K", 0)), (int(FA["fade"]) if FA.get("fade") else None)
def wgroups(bname, K, F):
    G = {}
    for s in DEV:
        W = base(s, bname, weekly=True)
        for n, Rb in W.items():
            r = pred_rows(s, actual(Rb, K, F), week=n)
            if len(r["x"]) == 0: continue
            for k, v in lin_groups(r).items(): G[k] = G.get(k, 0) + v
    return G
# weeks summed within team-season, so the bootstrap resamples team-seasons as in the plan
Gf = wgroups(FA["base"], K, F); Gr = wgroups("raw", 0, None); Gab = wgroups("AB", 0, None)
out = {}
for name, Gb in (("vs_raw", Gr), ("vs_AB_noG1", Gab)):
    r = compare(Gf, Gb, "pred", DEV); out[name] = r; print("weekly final", name, fmt(r))
json.dump(out, open(f"{R}/step2_weekly.json", "w"), indent=1, default=str)
