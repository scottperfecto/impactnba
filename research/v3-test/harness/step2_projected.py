"""Step 2 items 6-10 (Projected IMPACT), built on the final Actual IMPACT from step2_actual.json. Prediction only."""
import sys, json
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
from step2 import *

act = json.load(open(f"{R}/step2_actual.json")); FA = act["final"]
FA = {k: (int(v) if k in ("K", "fade") else v) for k, v in FA.items()}
import os
b, Ka = os.environ.get("PROJ_BASE", FA["base"]), FA.get("K", 0)
FB = os.environ.get("PROJ_FB")
S = G2_OK; out = {"actual": FA}
P = lambda Kp, **kw: {"kind": "projected", "base": b, "K": Ka, "Kp": Kp, **({"fb": FB} if FB else {}), **kw}
if FA.get("fade"): print("note: Actual uses a G1 fade; Projected's no-prior players use Actual's K without fade for simplicity")

print("== pooled prediction by fixed K (info)")
for Kp in (1500, 3000, 6000, 12000, 24000): print(f"  Kp {Kp:6d}: {pooled(P(Kp), S, 'pred'):.3f}")
print(f"  Actual: {pooled(FA, S, 'pred'):.3f}")

# item 6: step up
print("== item 6: fixed K step-up")
cur = 1500
for nxt in (3000, 6000, 12000, 24000):
    r = head2head(P(nxt), P(cur), S, "pred"); out[f"item6_{nxt}_vs_{cur}"] = r; print(f"  {nxt} vs {cur}:", fmt(r))
    if r["ci90"][0] > 0: cur = nxt
    else: break
print("  fixed K chosen:", cur); out["Kp"] = cur; best = P(cur)

# item 7: fading K
print("== item 7: fading K")
grid = [P(k0, fade=n) for k0 in (3000, 6000) for n in (2500, 4000)]
for g in grid: print(f"  K0 {g['Kp']} fade {g['fade']}: {pooled(g, S, 'pred'):.3f}")
r = folded(grid, best, S, "pred"); out["item7"] = r; print("  fold-chosen fading vs best fixed:", fmt(r), r["chosen"])
if r["ci90"][0] > 0:
    best = max(grid, key=lambda g: pooled(g, S, "pred")); print("  fading adopted:", best)
out["after7"] = best

# item 8: multi-season history
print("== item 8: multi-season history")
grid = [{**best, "hist": (3, 2)}, {**best, "hist": (3, 2, 1)}]
for g in grid: print(f"  hist {g['hist']}: {pooled(g, S, 'pred'):.3f}")
r = folded(grid, best, S, "pred"); out["item8"] = r; print("  fold-chosen vs last season only:", fmt(r), r["chosen"])
if r["ci90"][0] > 0:
    best = max(grid, key=lambda g: pooled(g, S, "pred")); print("  multi-season adopted:", best["hist"])
out["after8"] = best

# item 9: team changers
print("== item 9: team changers")
hist = best.get("hist", (1,))
only = {}; corr = {"changer": [], "stayer": []}
for s in S:
    pr = prior(s, b, hist); fullb = base(s, b)["full"]; o = {}
    for t, (ids, net, poss) in fullb.items():
        o[t] = {i for i in ids if i in pr and pr[i][0] != t}
    only[s] = o
    last = season_players(base(prev_n(s, 1), b)["full"]); now = season_players(fullb)
    for i, (t, p, r_) in now.items():
        if i in last and p >= 1000 and last[i][1] >= 1000:
            corr["changer" if last[i][0] != t else "stayer"].append((last[i][2], r_, min(p, last[i][1])))
for k, L in corr.items():
    a = np.array(L); print(f"  last season vs this season rating, {k}s: r = {E.wcorr(a[:, 0], a[:, 1], a[:, 2]):.3f} (n={len(a)})")
    out[f"item9_corr_{k}"] = [float(E.wcorr(a[:, 0], a[:, 1], a[:, 2])), len(a)]
base9 = {**best, "only": only}
grid = [{**best, "tc": w, "only": only} for w in (0.25, 0.5, 1.0)]
for g in grid: print(f"  tc {g['tc']}: {pooled(g, S, 'pred'):.3f}  (start at average: {pooled(base9, S, 'pred'):.3f})")
r = folded(grid, base9, S, "pred"); out["item9"] = r; print("  fold-chosen carry vs start at average (team-changer lineups):", fmt(r), r["chosen"])
if r["ci90"][0] > 0:
    w = max((0.25, 0.5, 1.0), key=lambda w: pooled({**best, "tc": w, "only": only}, S, "pred")); best = {**best, "tc": w}; print("  carry adopted at weight", w)
out["final"] = {a: v for a, v in best.items() if a != "only"}

# item 10
print("== item 10: Projected vs Actual (development seasons with a previous development season)")
r = head2head(best, FA, S, "pred"); out["item10_pred"] = r; print("  pred:", fmt(r))
r = head2head(best, FA, S, "stab"); out["item10_stab_info_inflated"] = r; print("  stab (inflated, info only):", fmt(r))
r = head2head(best, {"kind": "actual", "base": "raw", "K": 0}, S, "pred"); out["item10_vs_raw_pred"] = r; print("  vs raw on/off pred:", fmt(r))
json.dump(out, open(f"{R}/step2_projected{os.environ.get('OUT_SUFFIX', '')}.json", "w"), indent=1, default=str)
