"""Step 2 items 11-12: Projected IMPACT's base."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from step2 import *
from season import load
S = G2_OK
P = lambda b: {"kind": "projected", "base": b, "K": 400, "Kp": 3000, "hist": (3, 2, 1), "tc": 1.0}
def dec10_rows(s):
    d = load(s); blk = d["day"] // 14
    return pred_rows(s, E.rate(d, blk < 6, {"A": 0.5, "G2": 3000}, E.prior_from(load(prev_n(s, 1)), {"A": 0.5})))
Gd = {}
for s in S: Gd.update(lin_groups(dec10_rows(s)))
out = {}
for b in ("AB", "A", "B", "raw"):
    g = groups(P(b), S, "pred"); out[b] = {"pred": val(g, "pred")}
    if b != "AB": out[b]["vs_AB"] = compare(g, groups(P("AB"), S, "pred"), "pred", S)
    out[b]["vs_dec10"] = compare(g, Gd, "pred", S)
    print(f"base {b:3s}: pred {out[b]['pred']:.3f}" + (f" | vs A+B {fmt(out[b]['vs_AB'])}" if b != "AB" else "") + f" | vs Dec10 {fmt(out[b]['vs_dec10'])}")
r = folded([P("A"), P("B"), P("raw")], P("AB"), S, "pred"); out["rule"] = r
print("RULE fold-chosen vs A+B:", fmt(r), r["chosen"])
for b in ("AB", "A"):
    print(f"  (info) stab base {b}: {pooled(P(b), S, 'stab'):.3f}")
json.dump(out, open("step2_base.json", "w"), indent=1, default=str)
