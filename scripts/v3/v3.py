"""IMPACT v3.0 engine (signed off Dec 12, 2026; test plan and results: impactnba.com methodology, v3.0 tab).

Two numbers per player-team-season, each per 100 possessions with offense (O), defense (D) and net = O - D:
  Actual IMPACT    = on/off on adjusted possessions, pulled toward average by sample size.
                     Adjusted possessions: fix A (shooting luck) + fix B (opposing five). Pull: x * poss / (poss + 400).
  Projected IMPACT = this season's on/off with fix A only, blended with the player's last three seasons
                     (weights 3-2-1, pooled and pulled toward average with 3,000 possessions) at weight 3,000:
                     (poss * now + 3000 * history) / (poss + 3000). No history -> his Actual IMPACT.

Fix A: 25% of actual 3-point and opponent free-throw results kept. Own 3s are replaced by the shooter's expected
3P% (his last three seasons weighted 3-2-1 plus this season, with a 100-attempt cushion at league average);
opponent 3s and free throws by that opponent team's season average.
Fix B: every possession is adjusted for the opposing five, using ridge offensive/defensive ratings (strength 100)
fit on the same games.

Possession rows (NBA.com play-by-play via pbpstats):
  [game_id, period, secs, off_team, def_team, off_lineup, def_lineup, off_margin, pts_off, pts_def, shots, ...]
  shots = [[player_id, team_id, kind (3 = 3PA, 1 = FTA), made], ...]
"""
import collections
import numpy as np
import scipy.sparse as sp

A_KEEP, A_CUSH, B_RIDGE, G1_K, P_K, P_SHRINK = 0.25, 100, 100, 400, 3000, 3000
HIST_W = (3, 2, 1)
MIN_TEAM_GAMES = 20   # current season is published once the first team reaches 20 games


def arrays(rows):
    """possession rows -> column arrays; rows without exactly five players a side are dropped"""
    L = lambda x: x if isinstance(x, list) else str(x).split("-")
    keep = [r for r in rows if len(L(r[5])) == 5 and len(L(r[6])) == 5]
    n = len(keep)
    d = {"gid": np.array([int(r[0]) for r in keep], np.int64), "off": np.array([int(r[3]) for r in keep], np.int64),
         "dfn": np.array([int(r[4]) for r in keep], np.int64), "pts": np.array([r[8] for r in keep], float),
         "w": np.array([r[13] if len(r) > 13 else 1.0 for r in keep], float),   # possession share (pbpstats attribution)
         "off5": np.array([sorted(int(x) for x in L(r[5])) for r in keep], np.int64).reshape(n, 5),
         "def5": np.array([sorted(int(x) for x in L(r[6])) for r in keep], np.int64).reshape(n, 5)}
    sh = [(k, int(p or 0), int(t or 0), kind, made) for k, r in enumerate(keep) for p, t, kind, made in r[10]]
    sh = np.array(sh, np.int64).reshape(-1, 5)
    for j, name in enumerate(("sh_row", "sh_pid", "sh_tid", "sh_kind", "sh_made")): d[name] = sh[:, j]
    d["dropped"] = len(rows) - n
    return d


def shooting(d):
    """{pid: (3PM, 3PA)} for this season"""
    t3 = d["sh_kind"] == 3; out = collections.defaultdict(lambda: [0, 0])
    for p, m in zip(d["sh_pid"][t3], d["sh_made"][t3]): out[int(p)][0] += int(m); out[int(p)][1] += 1
    return {k: tuple(v) for k, v in out.items()}


def history_3p(summaries):
    """summaries: list of earlier seasons' summaries, most recent first -> {pid: (weighted 3PM, weighted 3PA)}"""
    H = collections.defaultdict(lambda: [0.0, 0.0])
    for wt, S in zip(HIST_W, summaries):
        if not S: continue
        for pid, v in S["players"].items():
            H[int(pid)][0] += wt * v[4]; H[int(pid)][1] += wt * v[5]
    return {k: tuple(v) for k, v in H.items()}


def adjusted_points(d, hist3, use_b):
    """per row: points as the offense sees them and as the defense sees them (a row is one lineup pair's part of a
    possession; per-possession adjustments are scaled by its possession share w)"""
    pts = d["pts"]; pw = d["w"]; n = len(pts); pO, pD = pts.copy(), pts.copy()
    r, pid, tid, kind, made = d["sh_row"], d["sh_pid"], d["sh_tid"], d["sh_kind"], d["sh_made"]
    t3 = kind == 3; ft = kind == 1
    lg3 = made[t3].mean(); lgf = made[ft].mean()
    P3, T3, TF = (collections.defaultdict(lambda: [0, 0]) for _ in range(3))
    for k, m in zip(pid[t3], made[t3]): P3[k][0] += m; P3[k][1] += 1
    for k, m in zip(tid[t3], made[t3]): T3[k][0] += m; T3[k][1] += 1
    for k, m in zip(tid[ft], made[ft]): TF[k][0] += m; TF[k][1] += 1
    H = lambda p: hist3.get(int(p), (0, 0))
    p3 = np.array([(P3[p][0] + H(p)[0] + A_CUSH * lg3) / (P3[p][1] + H(p)[1] + A_CUSH) for p in pid])
    tt3 = np.array([T3[t][0] / T3[t][1] if T3[t][1] else lg3 for t in tid])
    ttf = np.array([TF[t][0] / TF[t][1] if TF[t][1] else lgf for t in tid])
    eo = np.zeros(n); ed = np.zeros(n)
    np.add.at(eo, r[t3], 3 * p3[t3] - 3 * made[t3])          # offense's own 3s -> shooter's expected 3P%
    np.add.at(ed, r[t3], 3 * tt3[t3] - 3 * made[t3])         # the same shots as the defense's opponent 3s
    np.add.at(ed, r[ft], ttf[ft] - made[ft])                 # opponent free throws
    pO += (1 - A_KEEP) * eo; pD += (1 - A_KEEP) * ed
    if use_b:
        off5, def5 = d["off5"], d["def5"]
        ids, inv = np.unique(np.concatenate([off5.ravel(), def5.ravel()]), return_inverse=True); m = len(ids)
        io, idd = inv[:off5.size].reshape(-1, 5), inv[off5.size:].reshape(-1, 5)
        rr = np.repeat(np.arange(n), 5)
        X = sp.csr_matrix((np.r_[np.ones(5 * n), -np.ones(5 * n)], (np.r_[rr, rr], np.r_[io.ravel(), m + idd.ravel()])), shape=(n, 2 * m))
        y = 100 * pts / np.maximum(pw, 1e-9); y[pw <= 0] = 0.0; mu = (pw * y).sum() / pw.sum(); XtW = X.T.multiply(pw).tocsr()
        b = np.linalg.solve((XtW @ X).toarray() + B_RIDGE * np.eye(2 * m), XtW @ (y - mu))
        SO = b[:m][io].sum(1); SD = b[m:][idd].sum(1); SO -= (pw * SO).sum() / pw.sum(); SD -= (pw * SD).sum() / pw.sum()
        pO += pw * SD / 100; pD -= pw * SO / 100               # offense credited for a good defense faced, and vice versa
    return pO, pD


class Team:
    """one team's lineup x game rows"""
    def __init__(self, keys, v):
        self.lineups = [k[0] for k in keys]
        self.ids = sorted({i for L in self.lineups for i in L}); ix = {i: k for k, i in enumerate(self.ids)}
        self.M = np.zeros((len(keys), len(self.ids)))
        for r, L in enumerate(self.lineups):
            for i in L: self.M[r, ix[i]] = 1
        self.op, self.dp, self.pts, self.opp = v[:, 0], v[:, 1], v[:, 2], v[:, 3]
        self.poss = self.M.T @ (self.op + self.dp) / 2


def teams(d, pO, pD):
    acc = collections.defaultdict(dict); pw = d["w"]
    for k, (o5, d5) in enumerate(zip(map(tuple, d["off5"]), map(tuple, d["def5"]))):
        a = acc[d["off"][k]].setdefault((o5, d["gid"][k]), [0.0, 0.0, 0.0, 0.0]); a[0] += pw[k]; a[2] += pO[k]
        b = acc[d["dfn"][k]].setdefault((d5, d["gid"][k]), [0.0, 0.0, 0.0, 0.0]); b[1] += pw[k]; b[3] += pD[k]
    return {int(t): Team(list(A), np.array(list(A.values()))) for t, A in acc.items()}


def _r(a, p): return np.where(p > 0, 100 * a / np.maximum(p, 1e-9), np.nan)


def onoff(T):
    """(O, D) on/off per player, per 100 possessions"""
    on = {k: T.M.T @ getattr(T, k) for k in ("op", "dp", "pts", "opp")}
    off = {k: getattr(T, k).sum() - on[k] for k in on}
    O = _r(on["pts"], on["op"]) - _r(off["pts"], off["op"]); D = _r(on["opp"], on["dp"]) - _r(off["opp"], off["dp"])
    return np.nan_to_num(O), np.nan_to_num(D)


def breakdown(T):
    """exact split of each player's on/off, per side: one piece per teammate plus a lineup-mix piece.
    Offense: piece(T) = shareO(T) x (team ORtg with both on - team ORtg with T on and him off), where shareO(T) is
    T's part of his offensive teammate slots (4 per possession, so shares add up to 1); the same for defense.
    mix = on/off - sum of pieces. Returns {pid: (pieces, mix)} with
    pieces {tid: [shareO, shareD, pieceO, pieceD, poss together, poss T without him]} and mix [O, D].
    season() appends [raw pieceO, raw pieceD, shooting-fix-only pieceO, pieceD] for the card's reconciliation."""
    O, D = onoff(T); out = {}
    n = len(T.ids); onpos = (T.op + T.dp)
    for a in range(n):
        ia = T.M[:, a] > 0; so, sd = 4 * T.op[ia].sum(), 4 * T.dp[ia].sum(); pieces = {}; tO = tD = 0.0
        for b in range(n):
            if b == a: continue
            ib = T.M[:, b] > 0; both = ia & ib; tw = ib & ~ia
            if onpos[both].sum() <= 0: continue
            shO = T.op[both].sum() / so if so else 0.0; shD = T.dp[both].sum() / sd if sd else 0.0
            pO = pD = 0.0               # teammate never played without him on that end: no comparison, left in the mix
            if T.op[both].sum() > 0 and T.op[tw].sum() > 0:
                pO = shO * float(_r(T.pts[both].sum(), T.op[both].sum()) - _r(T.pts[tw].sum(), T.op[tw].sum()))
            if T.dp[both].sum() > 0 and T.dp[tw].sum() > 0:
                pD = shD * float(_r(T.opp[both].sum(), T.dp[both].sum()) - _r(T.opp[tw].sum(), T.dp[tw].sum()))
            pieces[str(int(T.ids[b]))] = [round(shO, 4), round(shD, 4), round(pO, 2), round(pD, 2), round(onpos[both].sum() / 2), round(onpos[tw].sum() / 2)]
            tO += pO; tD += pD
        out[T.ids[a]] = (pieces, [round(float(O[a]) - tO, 2), round(float(D[a]) - tD, 2)])
    return out


def season(rows, prior_summaries):
    """rows: this season's possessions. prior_summaries: the three previous seasons' summaries, most recent first
    (None where a season is missing). Returns (ratings, summary)."""
    d = arrays(rows); hist3 = history_3p(prior_summaries)
    raw = teams(d, d["pts"], d["pts"])
    TA = teams(d, *adjusted_points(d, hist3, use_b=False))
    TAB = teams(d, *adjusted_points(d, hist3, use_b=True))
    # Projected IMPACT history: pooled last three seasons of fix-A-only ratings, per side
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for wt, S in zip(HIST_W, prior_summaries):
        if not S: continue
        for pid, v in S["players"].items():
            if v[1] <= 0: continue
            a = acc[int(pid)]; a[0] += wt * v[1] * v[2]; a[1] += wt * v[1] * v[3]; a[2] += wt * v[1]
    prior = {p: (a[0] / (a[2] + P_SHRINK), a[1] / (a[2] + P_SHRINK), a[2]) for p, a in acc.items()}
    out = {}; summ = collections.defaultdict(lambda: [None, 0.0, 0.0, 0.0, 0, 0]); sh = shooting(d)
    for t in sorted(TAB):
        Tr, Ta, Tb = raw[t], TA[t], TAB[t]
        assert Tr.ids == Ta.ids == Tb.ids
        rO, rD = onoff(Tr); aO, aD = onoff(Ta); bO, bD = onoff(Tb); poss = Tb.poss
        g = poss / (poss + G1_K); actO, actD = bO * g, bD * g
        bd = breakdown(Tb); bdr = breakdown(Tr); bda = breakdown(Ta); rows_t = []
        for k, pid in enumerate(Tb.ids):
            if pid in prior:
                w = poss[k] / (poss[k] + P_K)
                pO = w * aO[k] + (1 - w) * prior[pid][0]; pD = w * aD[k] + (1 - w) * prior[pid][1]; share = w
            else:
                pO, pD, share = actO[k], actD[k], None
            pieces, mix = bd[pid]
            for tid, q in pieces.items():     # same teammate's piece before any fix and with the shooting fix only
                r_, a_ = bdr[pid][0].get(tid), bda[pid][0].get(tid)
                q += [r_[2] if r_ else 0.0, r_[3] if r_ else 0.0, a_[2] if a_ else 0.0, a_[3] if a_ else 0.0]
            rows_t.append({"id": str(int(pid)), "poss": round(float(poss[k])),
                           "raw": [round(float(rO[k]), 2), round(float(rD[k]), 2)],
                           "adj": [round(float(bO[k]), 2), round(float(bD[k]), 2)],
                           "act": [round(float(actO[k]), 2), round(float(actD[k]), 2)], "own": round(float(g[k]), 3),
                           "proj": [round(float(pO), 2), round(float(pD), 2)],
                           "pshare": None if share is None else round(float(share), 3),
                           "pnow": [round(float(aO[k]), 2), round(float(aD[k]), 2)],
                           "phist": [round(prior[pid][0], 2), round(prior[pid][1], 2), round(prior[pid][2])] if pid in prior else None,
                           "pieces": pieces, "mix": mix})
            s = summ[pid]
            if s[0] is None or poss[k] > s[1]: s[0] = t
            s[1] += float(poss[k]); s[2] += float(poss[k] * aO[k]); s[3] += float(poss[k] * aD[k])
        out[str(t)] = rows_t
    players = {}
    for pid, s in summ.items():
        m, a = sh.get(pid, (0, 0))
        players[str(int(pid))] = [None if s[0] is None else int(s[0]), round(s[1]), round(s[2] / s[1], 3) if s[1] else 0.0, round(s[3] / s[1], 3) if s[1] else 0.0, m, a]
    for pid, (m, a) in sh.items():          # shooters who never appear in a full lineup still carry 3P history
        if str(pid) not in players: players[str(pid)] = [None, 0, 0.0, 0.0, m, a]
    meta = {"possessions": int(len(d["pts"])), "games": int(len(set(d["gid"].tolist()))), "dropped": int(d["dropped"])}
    return out, {"players": players, "meta": meta}
