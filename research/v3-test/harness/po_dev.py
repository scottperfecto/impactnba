"""Playoff test, development seasons: rules 1-3 of the signed-off addendum."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from po_test import *
from run import DEV
from report import FOLDS
out = {}
def H(new, old, Kn=0, Ko=0):
    return {m: compare(groups(DEV, new, Kn, m), groups(DEV, old, Ko, m), m) for m in ("stab", "pred")}
def keep(r): return (r["stab"]["ci90"][0] > 0 or r["pred"]["ci90"][0] > 0) and r["stab"]["ci90"][1] >= 0 and r["pred"]["ci90"][1] >= 0
def folded(cands, base, Kb=0):
    Gf = {m: {} for m in ("stab", "pred")}; chosen = []
    for f in FOLDS:
        held = [s for s in f if s in DEV]; train = [s for s in DEV if s not in f]
        best = max(cands, key=lambda c: val(groups(train, c[0], c[1], "pred"), "pred")); chosen.append(best)
        for m in Gf: Gf[m].update(groups(held, best[0], best[1], m))
    r = {m: compare(Gf[m], groups(DEV, base[0], base[1], m), m) for m in Gf}; r["chosen"] = chosen; return r

print("== pooled values (dev seasons)")
for c in CFGS:
    for K in ((0, 400, 1000, 3000) if c.startswith("A") else (0,)):
        print(f"  {c:5s} K{K:<5d} stab {val(groups(DEV, c, K, 'stab'), 'stab'):.3f}  pred {val(groups(DEV, c, K, 'pred'), 'pred'):.3f}  acc {val(groups(DEV, c, K, 'acc'), 'acc'):.3f}")
print(f"  regular-season Actual IMPACT as predictor (info): pred {val(groups(DEV, None, 0, 'pred', regref=True), 'pred'):.3f}")

print("== rule 1: A vs raw")
r = H("A", "raw"); out["A"] = r; print("  stab", fmt(r["stab"])); print("  pred", fmt(r["pred"])); kA = keep(r); print("  A kept:", kA)
base = "A" if kA else "raw"

print("== rule 2: B on top of", base)
pre = base + "+" if base == "A" else None
if base == "A":
    r = folded([("A", 0), ("A+B1", 0), ("A+B2", 0)], ("A", 0)); out["B"] = {k: v for k, v in r.items() if k != "chosen"}; out["B_chosen"] = r["chosen"]
    print("  folds chose:", r["chosen"]); print("  stab", fmt(r["stab"])); print("  pred", fmt(r["pred"]))
    for b in ("A+B1", "A+B2"):
        rr = H(b, "A"); print(f"  (info) {b} vs A  stab {fmt(rr['stab'])} | pred {fmt(rr['pred'])}")
    picks = {c for c, _ in r["chosen"]}
    if picks == {"A"} or not keep(r): print("  B: not kept")
    else:
        bpick = max(("A+B1", "A+B2"), key=lambda c: val(groups(DEV, c, 0, "pred"), "pred")); base = bpick; print("  B kept:", bpick)
else: print("  skipped (A not kept); B would be tested on raw")

print("== rule 3: G1 on", base)
r = folded([(base, K) for K in (400, 1000, 3000)], (base, 0)); out["G1"] = {k: v for k, v in r.items() if k != "chosen"}; out["G1_chosen"] = r["chosen"]
print("  folds chose:", r["chosen"]); print("  pred", fmt(r["pred"])); print("  (info) stab", fmt(r["stab"]))
K = 0
if r["pred"]["ci90"][0] > 0:
    pp = {k: val(groups(DEV, base, k, "pred"), "pred") for k in (400, 1000, 3000)}; stb = {k: val(groups(DEV, base, k, "stab"), "stab") for k in pp}
    top = max(pp.values()); K = max([k for k in pp if top - pp[k] <= 0.002], key=lambda k: stb[k])
print("  G1 K:", K)
out["final"] = {"cfg": base, "K": K}; print("== playoff candidate:", base, "K", K)
json.dump(out, open("/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h/po_dev.json", "w"), indent=1, default=str)
