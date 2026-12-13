"""Study harness on possession-level NBA.com data (probe/pp_<season>.json.gz).
Tests: (1) opponent shooting target for the luck adjustment: league average vs opponent team average vs opposing
shooters' own skill; (2) garbage time: all possessions vs excluded vs down-weighted.
Base model = v2 candidate: harmonic x dependence^2, pad 400, own 3s to shooter skill, 50% of actual kept,
opponent adjustment (ridge 1000)."""
import sys, os, gzip, json, collections, datetime as dt, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from study import Half, lineup_net, onoff
from dep import imp_dep
import scipy.sparse as sp

D = os.path.dirname(os.path.abspath(__file__))
SEASONS = os.environ.get("SEASONS", "2023-24,2024-25,2025-26").split(",")
START = {"2023-24": "2023-10-24", "2024-25": "2024-10-22", "2025-26": "2025-10-21"}
ALPHA = 0.5; PAD = 400; K = 3000; LAM = 1000

def garbage(period, secs, margin):
    """Cleaning-the-Glass-style rule on the score margin at the start of the possession, 4th quarter only."""
    if period != 4: return False
    m = abs(margin)
    return (secs > 540 and m >= 25) or (360 < secs <= 540 and m >= 20) or (secs <= 360 and m >= 10)

def load(s):
    d = json.load(gzip.open(f"{D}/pp/pp_{s}.json.gz", "rt"))
    G = {g["GameId"]: g["Date"] for g in json.load(open(f"{D}/games_{s}.json"))["results"]}
    st = dt.date.fromisoformat(START[s]); out = []
    for r in d["rows"]:
        if r[0] not in G: continue
        blk = (dt.date.fromisoformat(G[r[0]]) - st).days // 14
        out.append(r + [blk, garbage(r[1], r[2], r[7])])
    return out

def skill_tables(rows):
    """per-player regressed 3P% and FT%, per-team 3P% and FT% (as shooters), league averages"""
    P3 = collections.defaultdict(lambda: [0, 0]); PF = collections.defaultdict(lambda: [0, 0])
    T3 = collections.defaultdict(lambda: [0, 0]); TF = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        for pid, tid, kind, made in r[10]:
            if kind == 3: P3[pid][0] += made; P3[pid][1] += 1; T3[tid][0] += made; T3[tid][1] += 1
            else: PF[pid][0] += made; PF[pid][1] += 1; TF[tid][0] += made; TF[tid][1] += 1
    lg3 = sum(v[0] for v in T3.values()) / sum(v[1] for v in T3.values())
    lgf = sum(v[0] for v in TF.values()) / sum(v[1] for v in TF.values())
    p3 = {k: (v[0] + 200 * lg3) / (v[1] + 200) for k, v in P3.items()}
    pf = {k: (v[0] + 100 * lgf) / (v[1] + 100) for k, v in PF.items()}
    t3 = {k: v[0] / v[1] for k, v in T3.items()}; tf = {k: v[0] / v[1] for k, v in TF.items()}
    return lg3, lgf, p3, pf, t3, tf

def adjust(rows, opp_target, alpha=ALPHA):
    """returns per-row (pts_off_adj, pts_def_adj). Own 3s -> shooter skill; opponent... wait: every row is one
    possession of `off` vs `def`; its offense shots are 'own' for off and 'opponent' for def. So each row gets
    two adjusted point totals: as seen by the offense team's ratings and as seen by the defense team's ratings."""
    lg3, lgf, p3, pf, t3, tf = skill_tables(rows)
    k = 1 - alpha; outO = np.zeros(len(rows)); outD = np.zeros(len(rows))
    for n, r in enumerate(rows):
        pts = r[8]; eo = ed = 0.0  # expected-minus-actual from each side's point of view
        for pid, tid, kind, made in r[10]:
            if kind == 3:
                act = 3 * made
                eo += 3 * p3.get(pid, lg3) - act                       # offense's own 3s -> shooter skill (L4)
                tgt = {"league": lg3, "team": t3.get(tid, lg3), "shooter": p3.get(pid, lg3)}[opp_target]
                ed += 3 * tgt - act                                    # same shots, as the defense's opponent 3s
            else:
                tgt = {"league": lgf, "team": tf.get(tid, lgf), "shooter": pf.get(pid, lgf)}[opp_target]
                ed += tgt - made                                       # opponent FTs (own FTs not adjusted)
        outO[n] = pts + k * eo; outD[n] = pts + k * ed
    return outO, outD

def opp_strength(rows, ptsD, w):
    """ridge O/D on possessions: pts/100 = mu + O(offense five) - D(defense five); possession weights w"""
    ids = sorted({p for r in rows for p in r[5].split("-") + r[6].split("-")}); ix = {p: i for i, p in enumerate(ids)}; n = len(ids)
    ri, ci, vv = [], [], []
    for k, r in enumerate(rows):
        for p in r[5].split("-"): ri.append(k); ci.append(ix[p]); vv.append(1.0)
        for p in r[6].split("-"): ri.append(k); ci.append(n + ix[p]); vv.append(-1.0)
    X = sp.csr_matrix((vv, (ri, ci)), shape=(len(rows), 2 * n)); y = 100 * np.asarray(ptsD, float)
    mu = (w * y).sum() / w.sum(); XtW = X.T.multiply(w).tocsr()
    b = np.linalg.solve((XtW @ X).toarray() + LAM * np.eye(2 * n), XtW @ (y - mu))
    O = {p: b[ix[p]] for p in ids}; Dd = {p: b[n + ix[p]] for p in ids}
    SO = np.array([sum(O[p] for p in r[5].split("-")) for r in rows]); SD = np.array([sum(Dd[p] for p in r[6].split("-")) for r in rows])
    return SO - (w * SO).sum() / w.sum(), SD - (w * SD).sum() / w.sum()

def halves_for(rows, mode, opp_target, use_opp=True, luck=True):
    """team -> Half built from these possessions, with luck + opponent adjustment and garbage-time handling"""
    gw = np.array([0.0 if (r[-1] and mode == "exclude") else (0.25 if (r[-1] and mode == "downweight") else 1.0) for r in rows])
    if luck: pO, pD = adjust(rows, opp_target)
    else: pO = pD = np.array([r[8] for r in rows], float)
    if use_opp:
        keep = gw > 0; SO, SD = np.zeros(len(rows)), np.zeros(len(rows))
        so, sd = opp_strength([r for r, k in zip(rows, keep) if k], np.array([r[8] for r in rows])[keep], gw[keep])
        SO[keep], SD[keep] = so, sd
        pO = pO + SD / 100            # offense credited for the defense it faced
        pD = pD - SO / 100            # defense forgiven for the offense it faced
    acc = collections.defaultdict(dict)
    for n, r in enumerate(rows):
        if gw[n] == 0: continue
        off, dfn = str(r[3]), str(r[4])
        a = acc[off].setdefault(tuple(r[5].split("-")), [0.0] * 5); a[0] += gw[n]; a[2] += gw[n] * pO[n]; a[4] += gw[n] * 14.4
        b = acc[dfn].setdefault(tuple(r[6].split("-")), [0.0] * 5); b[1] += gw[n]; b[3] += gw[n] * pD[n]; b[4] += gw[n] * 14.4
    return {t: Half(v) for t, v in acc.items()}

def raw_target(rows, exclude_garbage):
    acc = collections.defaultdict(dict)
    for r in rows:
        if exclude_garbage and r[-1]: continue
        a = acc[str(r[3])].setdefault(tuple(r[5].split("-")), [0, 0, 0, 0, 0]); a[0] += 1; a[2] += r[8]; a[4] += 14.4
        b = acc[str(r[4])].setdefault(tuple(r[6].split("-")), [0, 0, 0, 0, 0]); b[1] += 1; b[3] += r[8]; b[4] += 14.4
    return {t: Half(v) for t, v in acc.items()}

V2 = lambda h: imp_dep(h, "team", 2, 2, "harm", PAD)
if __name__ == "__main__":
    VARS = [("league", "all"), ("team", "all"), ("shooter", "all"), ("league", "exclude"), ("league", "downweight")]
    pred = {}; stab = {}
    for s in SEASONS:
        rows = load(s)
        A = [r for r in rows if r[11] < 6]; B = [r for r in rows if r[11] >= 6]
        E = [r for r in rows if r[11] % 2 == 0]; O = [r for r in rows if r[11] % 2 == 1]
        TB = {g: raw_target(B, g) for g in (False, True)}
        for ot, mode in VARS + [("raw", "all")]:
            luck = ot != "raw"; opp = ot != "raw"; tgt = ot if luck else "league"
            HA = halves_for(A, mode, tgt, opp, luck); HE = halves_for(E, mode, tgt, opp, luck); HO = halves_for(O, mode, tgt, opp, luck)
            for mname, f in (("v2", V2), ("on/off", onoff)):
                key = (mname, ot, mode)
                for t, h in HA.items():
                    r = f(h); rs = r * h.poss / (h.poss + K); rm = {i: rs[j] for j, i in enumerate(h.ids)}
                    for g in (False, True):
                        hb = TB[g].get(t)
                        if hb is None: continue
                        yB, wB = lineup_net(hb); ok = (hb.op > 0) & (hb.dp > 0); yB = yB - (wB[ok] * yB[ok]).sum() / wB[ok].sum()
                        x = np.array([sum(rm.get(i, 0.0) for i in L) for L in hb.lineups]); x = x - (wB[ok] * x[ok]).sum() / wB[ok].sum()
                        P = pred.setdefault(key + (g,), {"x": [], "y": [], "w": [], "s": [], "g": []})
                        P["x"] += list(x[ok]); P["y"] += list(yB[ok]); P["w"] += list(wB[ok]); P["s"] += [s] * int(ok.sum()); P["g"] += [s + t] * int(ok.sum())
                for t in HE:
                    if t not in HO: continue
                    he, ho = HE[t], HO[t]; re_, ro = f(he), f(ho)
                    for j, i in enumerate(he.ids):
                        if i in ho.ix and he.min[j] >= 500 and ho.min[ho.ix[i]] >= 500:
                            S = stab.setdefault(key, ([], [])); S[0].append(re_[j]); S[1].append(ro[ho.ix[i]])
            print("done", s, ot, mode, flush=True)
    pickle.dump({"pred": pred, "stab": stab}, open(f"{D}/pp_results.pkl", "wb"))
