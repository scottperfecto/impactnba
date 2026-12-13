"""Step 1 of the signed-off plan: each fix alone vs raw on/off, on the 21 development seasons. Caches per-season
measure rows and full-season ratings. Set-aside seasons are never loaded here."""
import os, sys, pickle, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E
from season import load, measures

R = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h"
SET_ASIDE = {"2004-05", "2007-08", "2008-09", "2009-10"}
DEV = ["2000-01", "2001-02", "2002-03", "2003-04", "2005-06", "2006-07", "2010-11", "2011-12", "2012-13", "2013-14",
       "2014-15", "2015-16", "2016-17", "2017-18", "2018-19", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
assert not SET_ASIDE & set(DEV) and len(DEV) == 21
OLD = [s for s in DEV if int(s[:4]) <= 2018]          # seasons with stint (entry-time) data, for fix E
def prev(s): y = int(s[:4]) - 1; return f"{y}-{str(y + 1)[2:]}"
G2_OK = [s for s in DEV if prev(s) in DEV]            # starting point needs last season, and only from development seasons

# Dec 13 re-run on corrected data: the settings that were kept, plus each dropped fix at the setting the site quotes
GRID3 = {"base": [{}], "AR": [{"A": 0.25, "Acush": 100, "Ahist": "3yr321"}], "B4": [{"B": 100}],
         "C": [{"C": "games"}, {"C": "sched"}], "D": [{"D": 0.5}, {"D": 0.0}], "E": [{"E": "fit"}],
         "F": [{"F": 30000}, {"F": 1000}], "G1": [{"G1": 400}]}
GRID = {"base": [{}],
        "A": [{"A": a} for a in (0.0, 0.25, 0.5, 0.75)],
        "B": [{"B": b} for b in (1000, 3000)],
        "B3": [{"B": 300}], "B4": [{"B": 100}],   # logged plan change Dec 11
        "C": [{"C": c} for c in ("games", "sched")],
        "D": [{"D": x} for x in (0.5, 0.25, 0.0)],
        "E": [{"E": "fit"}],
        "F": [{"F": f} for f in (30000, 10000, 3000, 1000)],
        "G1": [{"G1": k} for k in (400, 1000, 3000)],
        "G2": [{"G2": k} for k in (1500, 3000, 6000)],
        # logged plan change Dec 11: own-3s target from the shooter's last three seasons (development seasons only), cushion grid
        "AR": [{"A": 0.25, "Acush": 100, "Ahist": "3yr321"}],   # logged plan change Dec 11: recency-weighted history
        "AH": [{"A": a, "Acush": c, "Ahist": h} for h in ("none", "3yr") for c in (100, 200, 400) for a in (0.25, 0.5)]}
GRID.update(GRID3)
key = lambda c: ",".join(f"{k}={v}" for k, v in sorted(c.items()) if not isinstance(v, dict)) or "raw"
def shooter_totals(d):
    t3 = d["sh_kind"] == 3; out = {}
    for p, m in zip(d["sh_pid"][t3], d["sh_made"][t3]):
        a = out.setdefault(int(p), [0, 0]); a[0] += int(m); a[1] += 1
    return out
def history(s, weights=(1, 1, 1)):
    """3PM/3PA over the previous three seasons that are development seasons (set-aside and missing seasons skipped);
    weights = (last season, two ago, three ago)"""
    y = int(s[:4]); H = {}
    for k, wt in zip((1, 2, 3), weights):
        p = f"{y - k}-{str(y - k + 1)[2:]}"
        if p not in DEV: continue
        for pid, (m, a) in shooter_totals(load(p)).items():
            h = H.setdefault(pid, [0, 0]); h[0] += wt * m; h[1] += wt * a
    return {k: tuple(v) for k, v in H.items()}

def stint_cells(d):
    st = d["stint"]; ok = ~np.isnan(st[:, 0])
    bo = np.clip((np.nanmean(st[ok, :5], 1) // 120).astype(int), 0, 5); bd = np.clip((np.nanmean(st[ok, 5:], 1) // 120).astype(int), 0, 5)
    S = np.zeros((6, 6)); N = np.zeros((6, 6))
    np.add.at(S, (bo, bd), d["pts"][ok]); np.add.at(N, (bo, bd), d["w"][ok])
    return S, N

def fit_fresh(cells):
    """additive fit pts/poss = mu + a[bo] + b[bd] on summed cells (weighted least squares), a and b centered"""
    S = sum(c[0] for c in cells); N = sum(c[1] for c in cells)
    rows, y, w = [], [], []
    for i in range(6):
        for j in range(6):
            if N[i, j] > 0:
                x = np.zeros(13); x[0] = 1; x[1 + i] = 1; x[7 + j] = 1; rows.append(x); y.append(S[i, j] / N[i, j]); w.append(N[i, j])
    X, y, w = np.array(rows), np.array(y), np.array(w)
    b = np.linalg.lstsq(X * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0]
    a, bb = b[1:7], b[7:13]; mean = N.sum(1) / N.sum(); meanb = N.sum(0) / N.sum()
    return {"a": a - (mean * a).sum(), "b": bb - (meanb * bb).sum()}

if __name__ == "__main__":
    os.makedirs(f"{R}/cache", exist_ok=True)
    fixes = sys.argv[1:] or list(GRID)
    cells = {}
    if "E" in fixes:
        for s in OLD: cells[s] = stint_cells(load(s))
        pickle.dump({s: fit_fresh([cells[o] for o in OLD if o != s]) for s in OLD}, open(f"{R}/cache/fresh_fits.pkl", "wb"))
    for s in DEV:
        d = load(s); T = time.time(); prior = None
        for fx in fixes:
            if fx == "E" and s not in OLD: continue
            if fx == "G2":
                if s not in G2_OK: continue
                if prior is None: prior = E.prior_from(load(prev(s)), {})
            for cfg in GRID[fx]:
                fn = f"{R}/cache/{s}__{key(cfg)}.pkl"
                if os.path.exists(fn): continue
                c = dict(cfg)
                if fx == "AR":
                    c["Ahist"] = history(s, (3, 2, 1))
                if fx == "AH":
                    if c["Ahist"] == "3yr":
                        if "_hist" not in locals() or _hist[0] != s: _hist = (s, history(s))
                        c["Ahist"] = _hist[1]
                    else: c["Ahist"] = None
                if fx == "E": c["E"] = fit_fresh([cells[o] for o in OLD if o != s])     # fit on the other seasons only
                m = measures(d, c, s, prior if fx == "G2" else None)
                full = E.rate(d, np.ones(len(d["pts"]), bool), c, prior if fx == "G2" else None)
                m["full"] = full
                pickle.dump(m, open(fn, "wb"))
        print(s, f"{time.time() - T:.0f}s", flush=True)
    print("DONE", flush=True)
