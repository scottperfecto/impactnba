"""IMPACT rebuild engine (test plan signed off Dec 10, 2026).

A rating config is a dict; anything missing means "off" (raw on/off):
  A: share of actual 3PT / opponent-FT results kept (1.0 = off). Own 3s -> shooter 3P% regressed with 200
     league-average attempts; opponent 3s and FTs -> that opponent team's average (window).
  B: ridge strength for the opposing-five adjustment (None = off)
  C: None | "games" (off minutes only from games he played) | "sched" (adjust each possession for the opponent
     team's window offensive/defensive points per possession)
  D: weight on garbage-time possessions (1.0 = off)
  E: None | dict of fitted freshness effects {"a": array(6), "b": array(6)} (offense five / defense five
     average seconds into the stint, 2-minute bins, last bin 10+ min)
  F: ridge strength for the within-team teammate adjustment that shrinks toward the player's own on/off part,
     times one league-wide scale per side fit in the same window (None = off)
  G1: K for shrinking toward 0 (0 = off)
  G2: weight (possessions) of last season's rating as a starting point (0 = off); needs prior={pid: (team, poss, rating)}
"""
import numpy as np, scipy.sparse as sp, collections

def shots_in(d, mask):
    """shots belonging to rows in mask, re-indexed to the masked rows"""
    newix = np.cumsum(mask) - 1
    keep = mask[d["sh_row"]]
    return newix[d["sh_row"][keep]], d["sh_pid"][keep], d["sh_tid"][keep], d["sh_kind"][keep], d["sh_made"][keep]

def adjusted_points(d, mask, cfg):
    """per row (garbage weight, possession weight, points as the offense sees them, points as the defense sees them).
    Dec 13 bug fix: rows are lineup pairs within a possession carrying pbpstats' possession share (pw) and the points
    scored while they were on; per-possession adjustments are scaled by pw."""
    pts = d["pts"][mask].astype(float); n = len(pts); pw = d["w"][mask].astype(float)
    w = np.where(d["garbage"][mask], cfg.get("D", 1.0), 1.0)
    pO, pD = pts.copy(), pts.copy()
    a = cfg.get("A", 1.0)
    if a < 1.0:
        r, pid, tid, kind, made = shots_in(d, mask)
        t3 = kind == 3; ft = kind == 1
        def rate_of(keys, sel):
            m = collections.defaultdict(lambda: [0, 0])
            for k, mm in zip(keys[sel], made[sel]): m[k][0] += mm; m[k][1] += 1
            return m
        lg3 = made[t3].mean(); lgf = made[ft].mean()
        P3 = rate_of(pid, t3); T3 = rate_of(tid, t3); TF = rate_of(tid, ft)
        cush = cfg.get("Acush", 200); H = cfg.get("Ahist") or {}             # history: {pid: (3PM, 3PA)} from earlier seasons
        p3 = np.array([(P3[p][0] + H.get(p, (0, 0))[0] + cush * lg3) / (P3[p][1] + H.get(p, (0, 0))[1] + cush) for p in pid])
        tt3 = np.array([T3[t][0] / T3[t][1] if T3[t][1] else lg3 for t in tid])
        ttf = np.array([TF[t][0] / TF[t][1] if TF[t][1] else lgf for t in tid])
        eo = np.zeros(n); ed = np.zeros(n)
        np.add.at(eo, r[t3], 3 * p3[t3] - 3 * made[t3])                     # offense's own 3s -> shooter skill
        np.add.at(ed, r[t3], 3 * tt3[t3] - 3 * made[t3])                    # same shots as the defense's opponent 3s
        np.add.at(ed, r[ft], ttf[ft] - made[ft])                            # opponent free throws
        pO += (1 - a) * eo; pD += (1 - a) * ed
    if cfg.get("C") == "sched":
        off, dfn = d["off"][mask], d["dfn"][mask]
        lg = (w * pts).sum() / (w * pw).sum()
        tO = collections.defaultdict(lambda: [0.0, 0.0]); tD = collections.defaultdict(lambda: [0.0, 0.0])
        for o, df, p, ww, q in zip(off, dfn, pts, w, pw): tO[o][0] += ww * p; tO[o][1] += ww * q; tD[df][0] += ww * p; tD[df][1] += ww * q
        Oppp = np.array([tO[o][0] / tO[o][1] for o in off]); Dppp = np.array([tD[x][0] / tD[x][1] for x in dfn])
        pO += pw * (lg - Dppp)       # offense credited for facing a good defense
        pD -= pw * (Oppp - lg)       # defense forgiven for facing a good offense
    if cfg.get("E") is not None:
        st = d["stint"][mask]; ok = ~np.isnan(st[:, 0])
        with np.errstate(all="ignore"):
            bo = np.clip(np.nan_to_num(np.nanmean(st[:, :5], 1) // 120).astype(int), 0, 5)
            bd = np.clip(np.nan_to_num(np.nanmean(st[:, 5:], 1) // 120).astype(int), 0, 5)
        eff = np.where(ok, cfg["E"]["a"][bo] + cfg["E"]["b"][bd], 0.0)
        pO -= pw * eff; pD -= pw * eff
    if cfg.get("B"):
        off5, def5 = d["off5"][mask], d["def5"][mask]
        ids, inv = np.unique(np.concatenate([off5.ravel(), def5.ravel()]), return_inverse=True); m = len(ids)
        io, idd = inv[:off5.size].reshape(-1, 5), inv[off5.size:].reshape(-1, 5)
        rows = np.repeat(np.arange(n), 5)
        X = sp.csr_matrix((np.r_[np.ones(5 * n), -np.ones(5 * n)], (np.r_[rows, rows], np.r_[io.ravel(), m + idd.ravel()])), shape=(n, 2 * m))
        fw = w * pw; y = 100 * pts / np.maximum(pw, 1e-9); y[pw <= 0] = 0.0
        mu = (fw * y).sum() / fw.sum(); XtW = X.T.multiply(fw).tocsr()
        b = np.linalg.solve((XtW @ X).toarray() + cfg["B"] * np.eye(2 * m), XtW @ (y - mu))
        SO = b[:m][io].sum(1); SD = b[m:][idd].sum(1)
        SO -= (fw * SO).sum() / fw.sum(); SD -= (fw * SD).sum() / fw.sum()
        pO += pw * SD / 100; pD -= pw * SO / 100
    return w, pw, pO, pD

class Team:
    """one team's lineup rows (lineup x game) in a window"""
    def __init__(self, keys, op, dp, pts, opp):
        self.lineups = [k[0] for k in keys]; self.game = np.array([k[1] for k in keys])
        ids = sorted({i for L in self.lineups for i in L}); self.ids = ids; ix = {i: k for k, i in enumerate(ids)}
        self.M = np.zeros((len(keys), len(ids)))
        for r, L in enumerate(self.lineups):
            for i in L: self.M[r, ix[i]] = 1
        self.op, self.dp, self.pts, self.opp = map(np.asarray, (op, dp, pts, opp))
        self.poss = self.M.T @ (self.op + self.dp) / 2

def teams(d, mask, cfg, raw=False):
    if raw: w = np.ones(mask.sum()); pw = d["w"][mask].astype(float); pO = pD = d["pts"][mask].astype(float)
    else: w, pw, pO, pD = adjusted_points(d, mask, cfg)
    acc = collections.defaultdict(dict)
    off, dfn, gid = d["off"][mask], d["dfn"][mask], d["gid"][mask]
    for k, (o5, d5) in enumerate(zip(map(tuple, d["off5"][mask]), map(tuple, d["def5"][mask]))):
        if w[k] == 0: continue
        a = acc[off[k]].setdefault((o5, gid[k]), [0.0, 0.0, 0.0, 0.0]); a[0] += w[k] * pw[k]; a[2] += w[k] * pO[k]
        b = acc[dfn[k]].setdefault((d5, gid[k]), [0.0, 0.0, 0.0, 0.0]); b[1] += w[k] * pw[k]; b[3] += w[k] * pD[k]
    out = {}
    for t, A in acc.items():
        keys = list(A); v = np.array([A[k] for k in keys])
        out[t] = Team(keys, v[:, 0], v[:, 1], v[:, 2], v[:, 3])
    return out

def onoff_parts(T, games_only=False):
    M = T.M
    on = {k: M.T @ getattr(T, k) for k in ("op", "dp", "pts", "opp")}
    if games_only:
        gidx, gi = np.unique(T.game, return_inverse=True)
        P = (M.T @ np.eye(len(gidx))[gi]) > 0                         # player x game: did he play
        tg = {k: np.bincount(gi, getattr(T, k), len(gidx)) for k in on}
        off = {k: P @ tg[k] - on[k] for k in on}
    else:
        off = {k: getattr(T, k).sum() - on[k] for k in on}
    r = lambda a, p: np.where(p > 0, 100 * a / np.maximum(p, 1e-9), np.nan)
    O = r(on["pts"], on["op"]) - r(off["pts"], off["op"]); D = r(on["opp"], on["dp"]) - r(off["opp"], off["dp"])
    return np.nan_to_num(O), np.nan_to_num(D)

def _lineup_xy(T, side):
    p, n = (T.pts, T.op) if side == 0 else (T.opp, T.dp)
    ok = n > 0; X = T.M[ok]; w = n[ok]; y = 100 * p[ok] / w; y = y - (w * y).sum() / w.sum()
    return X, w, y

def league_scale(TT, parts):
    """one scale per side: how on/off parts map to lineup results, fit across every team in the window"""
    num = np.zeros(2); den = np.zeros(2)
    for t, T in TT.items():
        for k in (0, 1):
            X, w, y = _lineup_xy(T, k); xb = X @ parts[t][k]
            num[k] += (w * xb * y).sum(); den[k] += (w * xb * xb).sum()
    return num / np.maximum(den, 1e-9)

def ridge_to_prior(T, O0, D0, lam, sO, sD):
    """within-team ridge on lineup rows, each player shrunk toward s * his own on/off part"""
    out = []
    for k, b0, s in ((0, O0, sO), (1, D0, sD)):
        X, w, y = _lineup_xy(T, k); XtW = X.T * w
        out.append(np.linalg.solve(XtW @ X + lam * np.eye(X.shape[1]), XtW @ y + lam * s * b0))
    return out

def rate(d, mask, cfg, prior=None):
    """{team: (ids, net rating, possessions)}"""
    out = {}; TT = teams(d, mask, cfg)
    parts = {t: onoff_parts(T, cfg.get("C") == "games") for t, T in TT.items()}
    if cfg.get("F"): sO, sD = league_scale(TT, parts)
    for t, T in TT.items():
        O, D = parts[t]
        if cfg.get("F"): O, D = ridge_to_prior(T, O, D, cfg["F"], sO, sD)
        net = O - D; poss = T.poss
        if cfg.get("G1"): net = net * poss / (poss + cfg["G1"])
        if cfg.get("G2") and prior is not None:
            pr = np.array([prior[i][2] * prior[i][1] / (prior[i][1] + 3000) if i in prior and prior[i][0] == t else 0.0 for i in T.ids])
            net = (poss * net + cfg["G2"] * pr) / (poss + cfg["G2"])
        out[t] = (T.ids, net, poss)
    return out

def prior_from(d, cfg):
    """last season's full-season rating with the same config (minus the starting point): {pid: (main team, poss, rating)}"""
    c = {k: v for k, v in cfg.items() if k != "G2"}
    acc = collections.defaultdict(list)
    for t, (ids, net, poss) in rate(d, np.ones(len(d["pts"]), bool), c).items():
        for i, v, p in zip(ids, net, poss): acc[i].append((t, p, v))
    return {i: (max(L, key=lambda x: x[1])[0], sum(x[1] for x in L), sum(x[1] * x[2] for x in L) / sum(x[1] for x in L)) for i, L in acc.items()}

# ---------------- scoring ----------------
def lineup_rows(d, mask, R, season):
    """x = sum of five ratings (team-centered), y = lineup net minus team net, w = possessions"""
    out = {"x": [], "y": [], "w": [], "g": []}
    for t, T in teams(d, mask, {}, raw=True).items():
        if t not in R: continue
        agg = collections.defaultdict(lambda: np.zeros(4))
        for L, a, b, c, e in zip(T.lineups, T.op, T.dp, T.pts, T.opp): agg[L] += (a, b, c, e)
        Ls = list(agg); v = np.array([agg[L] for L in Ls]); ok = (v[:, 0] > 0) & (v[:, 1] > 0)
        if ok.sum() < 2: continue
        v = v[ok]; Ls = [L for L, k in zip(Ls, ok) if k]
        y = 100 * (v[:, 2] / v[:, 0] - v[:, 3] / v[:, 1]); w = (v[:, 0] + v[:, 1]) / 2
        y = y - (w * y).sum() / w.sum()
        rm = dict(zip(R[t][0], R[t][1]))
        x = np.array([sum(rm.get(i, 0.0) for i in L) for L in Ls]); x = x - (w * x).sum() / w.sum()
        out["x"] += list(x); out["y"] += list(y); out["w"] += list(w); out["g"] += [f"{season}|{t}"] * len(x)
    return {k: np.array(v) for k, v in out.items()}

def stab_rows(Ra, Rb, season, min_poss=1000):
    out = {"a": [], "b": [], "w": [], "g": []}
    for t in Ra:
        if t not in Rb: continue
        mb = {i: (v, p) for i, v, p in zip(*Rb[t])}
        for i, v, p in zip(*Ra[t]):
            if i in mb and p >= min_poss and mb[i][1] >= min_poss:
                out["a"].append(v); out["b"].append(mb[i][0]); out["w"].append(min(p, mb[i][1])); out["g"].append(f"{season}|{t}")
    return {k: np.array(v) for k, v in out.items()}

def wcorr(a, b, w):
    ma, mb = (w * a).sum() / w.sum(), (w * b).sum() / w.sum()
    return (w * (a - ma) * (b - mb)).sum() / np.sqrt((w * (a - ma) ** 2).sum() * (w * (b - mb) ** 2).sum())
