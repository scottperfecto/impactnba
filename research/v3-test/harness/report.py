"""Step 1 report: each fix alone vs raw on/off. Settings chosen by season folds; everything per the signed-off plan."""
import os, sys, pickle, json, collections, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import DEV, OLD, G2_OK, GRID, key, R

RNG = np.random.default_rng(20261210)
ERA = lambda s: "2000s" if int(s[:4]) < 2010 else ("2010s" if int(s[:4]) < 2020 else "2020s")

def folds():
    rng = np.random.default_rng(20261210); out = [[] for _ in range(5)]; k = 0
    for era in ("2000s", "2010s", "2020s"):
        ss = [s for s in DEV if ERA(s) == era]; rng.shuffle(ss)
        for s in ss: out[k % 5].append(s); k += 1
    return [sorted(f) for f in out]
FOLDS = folds()

_C = {}
def C(s, cfg):
    k = (s, key(cfg))
    if k not in _C: _C[k] = pickle.load(open(f"{R}/cache/{s}__{key(cfg)}.pkl", "rb"))
    return _C[k]

# ---- group-level sufficient statistics ----
def lin_groups(rows):
    g = rows["g"]; out = {}
    for gg in np.unique(g):
        m = g == gg; x, y, w = rows["x"][m], rows["y"][m], rows["w"][m]
        out[gg] = np.array([(w * x * x).sum(), (w * x * y).sum(), (w * y * y).sum()])
    return out
def stab_groups(rows):
    g = rows["g"]; out = {}
    for gg in np.unique(g):
        m = g == gg; a, b, w = rows["a"][m], rows["b"][m], rows["w"][m]
        out[gg] = np.array([w.sum(), (w * a).sum(), (w * b).sum(), (w * a * a).sum(), (w * b * b).sum(), (w * a * b).sum()])
    return out
def skill_from(groups, counts=None):
    """LOSO-slope skill (%) from {season|team: [Sxx, Sxy, Syy]} with optional bootstrap counts"""
    seas = collections.defaultdict(lambda: np.zeros(3))
    for i, (g, v) in enumerate(groups.items()): seas[g.split("|")[0]] += v * (1 if counts is None else counts[i])
    tot = sum(seas.values()); err = 0.0; syy = 0.0
    for s, v in seas.items():
        if len(seas) > 1: o = tot - v
        else: o = v
        b = o[1] / o[0] if o[0] > 0 else 0.0
        err += v[2] - 2 * b * v[1] + b * b * v[0]; syy += v[2]
    return 100 * (1 - err / syy)
def corr_from(groups, counts=None):
    v = sum(val * (1 if counts is None else counts[i]) for i, val in enumerate(groups.values()))
    W, A, B, AA, BB, AB = v
    ca = AA - A * A / W; cb = BB - B * B / W; cab = AB - A * B / W
    return cab / np.sqrt(ca * cb)

def rows_for(seasons, cfg, meas):
    G = {}
    for s in seasons:
        r = C(s, cfg)[meas]
        G.update(stab_groups(r) if meas == "stab" else lin_groups(r))
    return G
def value(G, meas, counts=None): return corr_from(G, counts) if meas == "stab" else skill_from(G, counts)

def boot_diff(Gf, Gb, meas, n=1000):
    keys = sorted(set(Gf) & set(Gb)); Gf = {k: Gf[k] for k in keys}; Gb = {k: Gb[k] for k in keys}
    out = []
    for _ in range(n):
        c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys))
        out.append(value(Gf, meas, c) - value(Gb, meas, c))
    return [float(np.percentile(out, 5)), float(np.percentile(out, 95))]

def evaluate(fx, meas):
    seasons = OLD if fx == "E" else (G2_OK if fx == "G2" else DEV)
    grid = GRID[fx]; chosen = []; Gf = {}
    for f in FOLDS:
        held = [s for s in f if s in seasons]; train = [s for s in seasons if s not in f]
        if not held: continue
        best = max(grid, key=lambda c: value(rows_for(train, c, meas), meas)) if len(grid) > 1 else grid[0]
        chosen.append((held, key(best))); Gf.update(rows_for(held, best, meas))
    Gb = rows_for(seasons, {}, meas)
    fv, bv = value(Gf, meas), value(Gb, meas)
    # per season: the fold-chosen setting vs raw, scored with slopes from the other development seasons
    per = {}
    for held, k in chosen:
        cfg = next(c for c in grid if key(c) == k)
        for s in held:
            if meas == "stab":
                per[s] = corr_from(rows_for([s], cfg, meas)) - corr_from(rows_for([s], {}, meas))
            else:
                # slope from the other seasons of the same config
                def sk(c):
                    G = rows_for(seasons, c, meas); seas_tot = collections.defaultdict(lambda: np.zeros(3))
                    for g, v in G.items(): seas_tot[g.split("|")[0]] += v
                    o = sum(seas_tot.values()) - seas_tot[s]; b = o[1] / o[0]; v = seas_tot[s]
                    return 100 * (1 - (v[2] - 2 * b * v[1] + b * b * v[0]) / v[2])
                per[s] = sk(cfg) - sk({})
    every = {key(c): value(rows_for(seasons, c, meas), meas) for c in grid}
    return {"fix": fx, "measure": meas, "seasons": len(seasons), "fix_value": fv, "raw_value": bv, "diff": fv - bv,
            "ci90": boot_diff(Gf, Gb, meas), "helped": sum(v > 0 for v in per.values()), "per_season": per,
            "by_era": {e: float(np.mean([v for s, v in per.items() if ERA(s) == e])) for e in ("2000s", "2010s", "2020s") if any(ERA(s) == e for s in per)},
            "chosen": chosen, "every_setting_pooled": every}

def movement(fx):
    seasons = OLD if fx == "E" else (G2_OK if fx == "G2" else DEV)
    out = {}
    for c in GRID[fx]:
        dif = []
        for s in seasons:
            Rf, Rb = C(s, c)["full"], C(s, {})["full"]
            for t in Rf:
                if t not in Rb: continue
                mb = {i: (v, p) for i, v, p in zip(*Rb[t])}
                for i, v, p in zip(*Rf[t]):
                    if i in mb and mb[i][1] >= 2000: dif.append(v - mb[i][0])
        dif = np.abs(np.array(dif)); out[key(c)] = {"median_abs_change": float(np.median(dif)), "share_over_2": float((dif > 2).mean()), "players": int(len(dif))}
    return out

if __name__ == "__main__":
    fixes = sys.argv[1:] or [f for f in GRID if f != "base"]
    res = {"folds": FOLDS, "results": [], "movement": {}}
    for fx in fixes:
        for meas in ("acc", "stab", "pred"):
            r = evaluate(fx, meas); res["results"].append(r)
            print(f"{fx:3s} {meas:5s} fix {r['fix_value']:7.3f} raw {r['raw_value']:7.3f} diff {r['diff']:+.3f} [{r['ci90'][0]:+.3f}, {r['ci90'][1]:+.3f}] helped {r['helped']}/{len(r['per_season'])} eras {json.dumps({k: round(v, 3) for k, v in r['by_era'].items()})} chosen {[k for _, k in r['chosen']]}", flush=True)
        res["movement"][fx] = movement(fx); print("   movement", json.dumps(res["movement"][fx]), flush=True)
    json.dump(res, open(f"{R}/step1_report_{'_'.join(fixes)}.json", "w"), indent=1, default=float)
