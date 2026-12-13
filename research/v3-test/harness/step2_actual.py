"""Step 2 items 1-4 (Actual IMPACT)."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from step2 import *

S = DEV; out = {}
A = lambda b, K=0, fade=None: {"kind": "actual", "base": b, "K": K, **({"fade": fade} if fade else {})}

# item 1: G1 on top of A+B, K 0 / 400 / 1000 / 3000
print("== item 1: G1 on A+B")
for K in (0, 400, 1000, 3000):
    print(f"  K {K:5d}: pred {pooled(A('AB', K), S, 'pred'):.3f}  stab {pooled(A('AB', K), S, 'stab'):.3f}")
r = folded([A("AB", K) for K in (400, 1000, 3000)], A("AB", 0), S, "pred"); out["item1_keep"] = r
print("  keep test (fold-chosen vs K 0), pred:", fmt(r), r["chosen"])
rs = folded([A("AB", K) for K in (400, 1000, 3000)], A("AB", 0), S, "stab"); out["item1_keep_stab"] = rs
print("  (info) stab:", fmt(rs))
pp = {K: pooled(A("AB", K), S, "pred") for K in (400, 1000, 3000)}; st = {K: pooled(A("AB", K), S, "stab") for K in (400, 1000, 3000)}
top = max(pp.values()); near = [K for K in pp if top - pp[K] <= 0.002]; Kc = max(near, key=lambda K: st[K])
keepG1 = r["ci90"][0] > 0
print("  G1 kept:", keepG1, " K chosen:", Kc if keepG1 else None); out["K"] = Kc if keepG1 else 0
K = out["K"]

# item 2: fade at 1,000 possessions
if K:
    print("== item 2: fade G1 to zero at 1,000 poss")
    for m in ("pred", "stab"):
        r = head2head(A("AB", K, 1000), A("AB", K), S, m); out[f"item2_{m}"] = r; print(f"  {m}:", fmt(r))
    fade = 1000 if out["item2_pred"]["diff"] >= -0.002 else None
    print("  fade adopted:", bool(fade)); out["fade"] = fade
else: fade = None
F = fade

# item 3: C on top
print("== item 3: C (opponent team strength) on top")
for m in ("pred", "stab"):
    r = head2head(A("ABC", K, F), A("AB", K, F), S, m); out[f"item3_{m}"] = r; print(f"  {m}:", fmt(r))
keepC = out["item3_pred"]["ci90"][0] > 0 and out["item3_stab"]["ci90"][0] > 0
print("  C kept:", keepC); out["C"] = keepC
fb = "ABC" if keepC else "AB"; final = A(fb, K, F); out["final"] = final

# item 4: remove one
print("== item 4: remove one kept fix")
drops = {"A": fb.replace("A", "") or "raw", "B": fb.replace("B", "") or "raw"}
if keepC: drops["C"] = "AB"
for fx, b in drops.items():
    for m in ("pred", "stab"):
        r = head2head(final, A(b, K, F), S, m); out[f"item4_{fx}_{m}"] = r; print(f"  without {fx} ({b}) {m}: final", fmt(r))
if K:
    for m in ("pred", "stab"):
        r = head2head(final, A(fb, 0), S, m); out[f"item4_G1_{m}"] = r; print(f"  without G1 {m}: final", fmt(r))
print("== final vs raw on/off")
for m in ("pred", "stab"):
    r = head2head(final, A("raw", 0), S, m); out[f"final_vs_raw_{m}"] = r; print(f"  {m}:", fmt(r))
json.dump(out, open("/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h/step2_actual.json", "w"), indent=1, default=str)
