"""IMPACT v3.0 playoff test (addendum signed off Dec 12, 2026). Actual IMPACT only.
Every window is per team: that team's playoff games (both teams' possessions). Ratings, the ridge (B) and the
shooting averages (A) for a team use only its window, plus that season's regular season where the plan says so."""
import sys, os, json, gzip, pickle, collections, numpy as np, scipy.sparse as sp
sys.path.insert(0, "/home/claude/impactnba/scripts/v3"); sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/study")
sys.path.insert(0, "/tmp/claude-0/s/677346600498/scratchpad/rebuild3/h")
import v3
from study import Half, impact as impact_v1
from report import lin_groups, stab_groups, skill_from, corr_from

S = "/tmp/claude-0/s/677346600498/scratchpad"; REPO = "/home/claude/impactnba"
CACHE = f"{S}/rebuild3/h/cache_po"; os.makedirs(CACHE, exist_ok=True)
def prev(s, k): y = int(s[:4]) - k; return f"{y}-{str(y + 1)[2:]}"

def po_rows(s):
    f = f"{S}/rebuild3/po/pp_{s}.json.gz" if int(s[:4]) <= 2018 else f"{S}/rebuild3/pp_po_live/pp_{s}.json.gz"
    return json.load(gzip.open(f, "rt"))["rows"]

def summary(s):
    f = f"{REPO}/data/v3/summary/{s}.json"
    return json.load(open(f))["players"] if os.path.exists(f) else {}

class Season:
    def __init__(self, s):
        self.s = s
        self.d = v3.arrays(po_rows(s))
        self.reg = v3.arrays(json.load(gzip.open(f"{S}/rebuild3/pp/pp_{s}.json.gz" if int(s[:4]) <= 2018 else f"{S}/rebuild3/pp_live/pp_{s}.json.gz", "rt"))["rows"])
        H = collections.defaultdict(lambda: [0.0, 0.0])                # shooter history: this regular season 3, then 2, 1
        for wt, ss in ((3, s), (2, prev(s, 1)), (1, prev(s, 2))):
            for pid, v in summary(ss).items(): H[int(pid)][0] += wt * v[4]; H[int(pid)][1] += wt * v[5]
        self.hist3 = dict(H)
        r = self.reg; t3 = r["sh_kind"] == 3; ft = r["sh_kind"] == 1   # regular-season team shooting totals
        self.regT3 = collections.defaultdict(lambda: [0, 0]); self.regTF = collections.defaultdict(lambda: [0, 0])
        for t, m in zip(r["sh_tid"][t3], r["sh_made"][t3]): self.regT3[t][0] += m; self.regT3[t][1] += 1
        for t, m in zip(r["sh_tid"][ft], r["sh_made"][ft]): self.regTF[t][0] += m; self.regTF[t][1] += 1
        ids = np.unique(np.concatenate([r["off5"].ravel(), r["def5"].ravel(), self.d["off5"].ravel(), self.d["def5"].ravel()]))
        self.ix = {int(p): k for k, p in enumerate(ids)}; self.m = len(ids)
        Xr = self.X(r["off5"], r["def5"]); wr = r["w"]; yr = 100 * r["pts"] * (wr > 0)     # weighted by possession share (Dec 13 fix)
        self.reg_XtX = (Xr.T.multiply(wr) @ Xr).toarray(); self.reg_Xty = Xr.T @ yr; self.reg_X1 = Xr.T @ wr
        self.reg_sy, self.reg_n = yr.sum(), wr.sum()
        G = collections.defaultdict(set)
        for g, o, df in zip(self.d["gid"], self.d["off"], self.d["dfn"]): G[int(o)].add(int(g)); G[int(df)].add(int(g))
        self.games = {t: sorted(v) for t, v in G.items()}

    def X(self, off5, def5):
        n = len(off5); rr = np.repeat(np.arange(n), 5)
        io = np.vectorize(self.ix.get)(off5).ravel(); idd = np.vectorize(self.ix.get)(def5).ravel()
        return sp.csr_matrix((np.r_[np.ones(5 * n), -np.ones(5 * n)], (np.r_[rr, rr], np.r_[io, self.m + idd])), shape=(n, 2 * self.m))

    def sub(self, mask):
        d = self.d; keep = mask[d["sh_row"]]; newix = np.cumsum(mask) - 1
        out = {k: d[k][mask] for k in ("gid", "off", "dfn", "pts", "w", "off5", "def5")}
        out.update(sh_row=newix[d["sh_row"][keep]], sh_pid=d["sh_pid"][keep], sh_tid=d["sh_tid"][keep], sh_kind=d["sh_kind"][keep], sh_made=d["sh_made"][keep])
        return out

    def points(self, w, A, B):
        pts = w["pts"].astype(float); n = len(pts); pO, pD = pts.copy(), pts.copy()
        if A:
            r, pid, tid, kind, made = w["sh_row"], w["sh_pid"], w["sh_tid"], w["sh_kind"], w["sh_made"]
            t3 = kind == 3; ft = kind == 1
            P3 = collections.defaultdict(lambda: [0, 0]); T3 = {t: list(v) for t, v in self.regT3.items()}; TF = {t: list(v) for t, v in self.regTF.items()}
            for k, m in zip(pid[t3], made[t3]): P3[k][0] += m; P3[k][1] += 1
            for k, m in zip(tid[t3], made[t3]): T3.setdefault(k, [0, 0]); T3[k][0] += m; T3[k][1] += 1
            for k, m in zip(tid[ft], made[ft]): TF.setdefault(k, [0, 0]); TF[k][0] += m; TF[k][1] += 1
            a3 = np.array([v for v in T3.values()]).sum(0); af = np.array([v for v in TF.values()]).sum(0)
            lg3 = a3[0] / a3[1]; lgf = af[0] / af[1]
            Hh = lambda p: self.hist3.get(int(p), (0, 0))
            p3 = np.array([(P3[p][0] + Hh(p)[0] + v3.A_CUSH * lg3) / (P3[p][1] + Hh(p)[1] + v3.A_CUSH) for p in pid])
            tt3 = np.array([T3[t][0] / T3[t][1] if t in T3 and T3[t][1] else lg3 for t in tid])
            ttf = np.array([TF[t][0] / TF[t][1] if t in TF and TF[t][1] else lgf for t in tid])
            eo = np.zeros(n); ed = np.zeros(n)
            np.add.at(eo, r[t3], 3 * p3[t3] - 3 * made[t3]); np.add.at(ed, r[t3], 3 * tt3[t3] - 3 * made[t3]); np.add.at(ed, r[ft], ttf[ft] - made[ft])
            pO += (1 - v3.A_KEEP) * eo; pD += (1 - v3.A_KEEP) * ed
        if B:
            Xw = self.X(w["off5"], w["def5"]); pw = w["w"]; yw = 100 * pts * (pw > 0)
            XtX = (Xw.T.multiply(pw) @ Xw).toarray(); Xty = Xw.T @ yw; X1 = Xw.T @ pw; sy, nn = yw.sum(), pw.sum()
            if B == "B2": XtX = XtX + self.reg_XtX; Xty = Xty + self.reg_Xty; X1 = X1 + self.reg_X1; sy += self.reg_sy; nn += self.reg_n
            mu = sy / nn
            b = np.linalg.solve(XtX + v3.B_RIDGE * np.eye(2 * self.m), Xty - mu * X1)
            io = np.vectorize(self.ix.get)(w["off5"]); idd = np.vectorize(self.ix.get)(w["def5"])
            SO = b[:self.m][io].sum(1); SD = b[self.m:][idd].sum(1); SO -= (pw * SO).sum() / pw.sum(); SD -= (pw * SD).sum() / pw.sum()
            pO += pw * SD / 100; pD -= pw * SO / 100
        return pO, pD

    def rate(self, t, games, cfg):
        """team t's ratings from its games in `games`: {pid: (net, poss)} before any sample-size pull"""
        mask = np.isin(self.d["gid"], list(games)); w = self.sub(mask)
        if cfg == "v12":
            acc = collections.defaultdict(lambda: [0.0] * 5)
            for o, df, o5, d5, p, q in zip(w["off"], w["dfn"], map(tuple, w["off5"]), map(tuple, w["def5"]), w["pts"], w["w"]):
                if o == t: x = acc[tuple(map(str, o5))]; x[0] += q; x[2] += p
                elif df == t: x = acc[tuple(map(str, d5))]; x[1] += q; x[3] += p
            h = Half(dict(acc)); v = np.nan_to_num(impact_v1(h, "base", 0)); T = v3.teams(w, w["pts"], w["pts"])[t]
            pm = dict(zip(T.ids, T.poss)); return {int(i): (float(x), float(pm.get(int(i), 0))) for i, x in zip(h.ids, v)}
        A = cfg.startswith("A"); B = cfg.split("+")[1] if "+" in cfg else None
        pO, pD = (w["pts"].astype(float), w["pts"].astype(float)) if cfg == "raw" else self.points(w, A, B)
        T = v3.teams(w, pO, pD)[t]; O, D = v3.onoff(T)
        return {int(i): (float(o - dd), float(p)) for i, o, dd, p in zip(T.ids, O, D, T.poss)}

    def windows(self, t):
        g = self.games[t]; n = len(g)
        return {"first": g[: n // 2], "second": g[n // 2:], "h1": g[0::2], "h2": g[1::2], "full": g}

    def lineup_target(self, t, games):
        mask = np.isin(self.d["gid"], list(games)); d = self.d; agg = collections.defaultdict(lambda: np.zeros(4))
        for k in np.where(mask)[0]:
            if d["off"][k] == t: agg[tuple(d["off5"][k])] += (d["w"][k], 0, d["pts"][k], 0)
            elif d["dfn"][k] == t: agg[tuple(d["def5"][k])] += (0, d["w"][k], 0, d["pts"][k])
        Ls = [L for L, v in agg.items() if v[0] > 0 and v[1] > 0]
        if len(Ls) < 2: return None
        v = np.array([agg[L] for L in Ls]); y = 100 * (v[:, 2] / v[:, 0] - v[:, 3] / v[:, 1]); wt = (v[:, 0] + v[:, 1]) / 2
        return Ls, y - (wt * y).sum() / wt.sum(), wt

CFGS = ["raw", "v12", "A", "A+B1", "A+B2"]
def season_cache(s):
    fn = f"{CACHE}/{s}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn, "rb"))
    S_ = Season(s); out = {"teams": {}}
    for t in S_.games:
        W = S_.windows(t); e = {"tgt_second": S_.lineup_target(t, W["second"]), "tgt_full": S_.lineup_target(t, W["full"])}
        for c in CFGS:
            for wn in ("first", "h1", "h2", "full"): e[(c, wn)] = S_.rate(t, W[wn], c)
        out["teams"][t] = e
    pickle.dump(out, open(fn, "wb")); return out

def g1(R, K): return {i: (v * p / (p + K) if K else v, p) for i, (v, p) in R.items()}

def rows(seasons, cfg, K, meas, regref=False):
    out = {"x": [], "y": [], "w": [], "g": [], "a": [], "b": []}
    for s in seasons:
        C = season_cache(s)
        reg = None
        if regref:
            J = json.load(open(f"{REPO}/data/v3/{s}.json"))["teams"]
            reg = {int(t): {int(r["id"]): (r["act"][0] - r["act"][1], r["poss"]) for r in R} for t, R in J.items()}
        for t, e in C["teams"].items():
            g = f"{s}|{t}"
            if meas in ("pred", "acc"):
                tg = e["tgt_second" if meas == "pred" else "tgt_full"]
                if tg is None: continue
                R = reg.get(t, {}) if regref else g1(e[(cfg, "first" if meas == "pred" else "full")], K)
                Ls, y, w = tg; x = np.array([sum(R.get(int(i), (0.0, 0))[0] for i in L) for L in Ls]); x = x - (w * x).sum() / w.sum()
                out["x"] += list(x); out["y"] += list(y); out["w"] += list(w); out["g"] += [g] * len(x)
            else:
                a, b = g1(e[(cfg, "h1")], K), g1(e[(cfg, "h2")], K)
                for i, (v, p) in a.items():
                    if i in b and p >= 250 and b[i][1] >= 250:
                        out["a"].append(v); out["b"].append(b[i][0]); out["w"].append(min(p, b[i][1])); out["g"].append(g)
    return {k: np.array(v) for k, v in out.items()}

def groups(seasons, cfg, K, meas, regref=False):
    r = rows(seasons, cfg, K, meas, regref); return stab_groups(r) if meas == "stab" else lin_groups(r)
def val(G, meas, c=None): return corr_from(G, c) if meas == "stab" else skill_from(G, c)
RNG = np.random.default_rng(20261213)
def compare(Gf, Gb, meas, n=1000):
    keys = sorted(set(Gf) & set(Gb)); Gf = {k: Gf[k] for k in keys}; Gb = {k: Gb[k] for k in keys}; d = []
    for _ in range(n):
        c = np.bincount(RNG.integers(0, len(keys), len(keys)), minlength=len(keys)); d.append(val(Gf, meas, c) - val(Gb, meas, c))
    seas = sorted({k.split("|")[0] for k in keys})
    def sv(G, s):
        sub = {k: v for k, v in G.items() if k.startswith(s + "|")}
        if meas == "stab": return corr_from(sub) if len(sub) else np.nan
        tot = collections.defaultdict(lambda: np.zeros(3))
        for k, v in G.items(): tot[k.split("|")[0]] += v
        o = sum(tot.values()) - tot[s]; bb = o[1] / o[0]; v = tot[s]
        return 100 * (1 - (v[2] - 2 * bb * v[1] + bb * bb * v[0]) / v[2])
    per = [sv(Gf, s) - sv(Gb, s) for s in seas]
    return {"new": val(Gf, meas), "old": val(Gb, meas), "diff": val(Gf, meas) - val(Gb, meas),
            "ci90": [float(np.percentile(d, 5)), float(np.percentile(d, 95))], "helped": int(sum(np.nan_to_num(per) > 0)), "n": len(seas)}
def fmt(r): return f"{r['new']:.3f} vs {r['old']:.3f}  diff {r['diff']:+.3f} [{r['ci90'][0]:+.3f}, {r['ci90'][1]:+.3f}]  helped {r['helped']}/{r['n']}"

if __name__ == "__main__":
    for s in sys.argv[1:]:
        season_cache(s); print(s, "cached", flush=True)
