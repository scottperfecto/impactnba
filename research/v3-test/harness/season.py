import pickle, time, numpy as np, engine as E
D = "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h/data"
def load(s): return pickle.load(open(f"{D}/{s}.pkl", "rb"))
def measures(d, cfg, season, prior=None):
    blk = d["day"] // 14; n = len(d["pts"]); allm = np.ones(n, bool)
    first, second = blk < 6, blk >= 6; even, odd = blk % 2 == 0, blk % 2 == 1
    out = {}
    Rf = E.rate(d, allm, cfg, prior); out["acc"] = E.lineup_rows(d, allm, Rf, season)
    R1 = E.rate(d, first, cfg, prior); out["pred"] = E.lineup_rows(d, second, R1, season)
    Re = E.rate(d, even, cfg, prior); Ro = E.rate(d, odd, cfg, prior); out["stab"] = E.stab_rows(Re, Ro, season)
    return out
if __name__ == "__main__":
    d = load("2010-11"); t = time.time()
    for cfg in ({}, {"A": 0.5}, {"A": 0.5, "B": 1000}, {"C": "games"}, {"F": 3000}, {"G1": 400}):
        t = time.time(); m = measures(d, cfg, "2010-11")
        x, y, w = m["pred"]["x"], m["pred"]["y"], m["pred"]["w"]
        b = (w*x*y).sum()/(w*x*x).sum(); sk = 100*(1 - (w*(y-b*x)**2).sum()/(w*y*y).sum())
        st = m["stab"]; print(cfg, f"pred skill(in-season slope) {sk:.3f}", f"stab r {E.wcorr(st['a'], st['b'], st['w']):.3f} n={len(st['a'])}", f"{time.time()-t:.1f}s", flush=True)
