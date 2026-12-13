"""IMPACT v2.0 holdout run (frozen plan, Dec 8 2026; change log Dec 9). Computes per-season pieces and caches
them in OUT/cache, then scores T1-T5 and H1-H7 by group. Run once all holdout data is in."""
import sys, os, json, gzip, pickle, collections, datetime as dt
STUDY = "/tmp/claude-0/s/677346600498/scratchpad/study"
sys.path.insert(0, STUDY)
import numpy as np
from study import Half, lineup_net, onoff, impact as impact_v1
from dep import imp_dep
from box import box_ratings
import pp  # possession-level helpers (adjust, opp_strength, halves_for, raw_target, garbage)

H = "/tmp/claude-0/s/677346600498/scratchpad/holdout"; SITE = "/home/claude/impactnba/data"
OUT = f"{H}/cache"; os.makedirs(OUT, exist_ok=True)
LISTED = json.load(open(f"{SITE}/positions.json"))
K = 3000; PAD = 400
GROUPS = {"A": ["2020-21", "2021-22", "2022-23"], "B": [f"{y}-{str(y+1)[2:]}" for y in range(2012, 2019)], "C": ["2026-27"]}
V2 = lambda h: imp_dep(h, "team", 2, 2, "harm", PAD)

# ---------- priors (step 8): last season's v2-style rating from the site's full-season files ----------
def site_season(season):
    d = json.load(open(f"{SITE}/{season}_rs.json")); lg3 = d["lg3"]; out = collections.defaultdict(list)
    for t in d["teams"]:
        acc = {}
        for r in t["all"]:
            ids = tuple(r[0].split("-"))
            if len(ids) != 5: continue
            a = acc.setdefault(ids, [0, 0, 0, 0, 0]); a[0] += r[1]; a[1] += r[2]; a[2] += r[3]; a[3] += r[4] + 0.5 * 3 * (r[8] * lg3 - r[7])
        if not acc: continue
        h = Half(acc); v = V2(h)
        for k, i in enumerate(h.ids): out[i].append((str(t["id"]), h.poss[k], v[k]))
    res = {}
    for i, L in out.items():
        p = sum(x[1] for x in L); main = max(L, key=lambda x: x[1])[0]
        res[i] = (main, p, sum(x[2] * x[1] for x in L) / p)
    return res
def prev_season(s): y = int(s[:4]) - 1; return f"{y}-{str(y+1)[2:]}"
_PRI = {}
def priors(season):
    if season not in _PRI:
        try: _PRI[season] = site_season(prev_season(season))
        except FileNotFoundError: _PRI[season] = {}
    return _PRI[season]
def prior_vec(season, team, ids):
    P = priors(season); out = []
    for i in ids:
        x = P.get(i)
        out.append(x[2] * x[1] / (x[1] + 3000) if x and x[0] == str(team) else 0.0)
    return np.array(out)

# ---------- ratings for one window: team -> {method: (ids, values, poss)} ----------
def finish(season, team, h, r, method):
    if method == "v2":
        pr = prior_vec(season, team, h.ids); return (h.poss * r + K * pr) / (h.poss + K)
    return r * h.poss / (h.poss + K)

def rate_pp(season, rows, with_box=None):
    """possession-level window -> {team: {method: (ids, published_rating, raw_rating)}}"""
    adj = pp.halves_for(rows, "all", "team", True, True); raw = pp.raw_target(rows, False); out = {}
    for t in raw:
        hr = raw[t]; ha = adj.get(t)
        if ha is None: continue
        R = {"onoff_raw": (hr, onoff(hr)), "v12": (hr, impact_v1(hr, "base", 0)), "onoff_adj": (ha, onoff(ha)), "v2": (ha, V2(ha))}
        out[t] = {m: (h.ids, finish(season, t, h, r, m), r, h) for m, (h, r) in R.items()}
        out[t]["v2_noprior"] = (ha.ids, R["v2"][1] * ha.poss / (ha.poss + K), R["v2"][1], ha)
    return out

# ---------- Holdout B (pbpstats blocks; luck with league-average opponent shooting, no opponent step) ----------
def b_load(season):
    return json.load(gzip.open(f"{H}/hb_{season}.json.gz", "rt"))
def b_half(d, team, blocks, h):
    """luck-adjusted Half for team over given block indexes that make up half h (opp data by half)."""
    acc = {}
    for b in blocks:
        for r in d["blocks"].get(f"{team}_{b:02d}", {}).get("rows", []):
            ids = tuple(str(r["EntityId"]).split("-"))
            if len(ids) != 5: continue
            a = acc.setdefault(ids, np.zeros(7)); a += [r.get("OffPoss", 0) or 0, r.get("DefPoss", 0) or 0, r.get("Points", 0) or 0, r.get("OpponentPoints", 0) or 0, r.get("SecondsPlayed", 0) or 0, r.get("FG3M", 0) or 0, r.get("FG3A", 0) or 0]
    return acc
def b_league(d, h):
    m = a = ftp = fta = 0
    for k, v in d["player_half"].items():
        if not k.endswith(f"_{h}"): continue
        for r in v["rows"]: m += r.get("FG3M", 0) or 0; a += r.get("FG3A", 0) or 0
    for k, v in d["opp_half"].items():
        if not k.endswith(f"_{h}"): continue
        for r in v["rows"]: ftp += r.get("FtPoints", 0) or 0; fta += r.get("FTA", 0) or 0
    return m / a, ftp / fta
def b_rate(season, d, h, blocks, adjust=True):
    lg3, lgft = b_league(d, h); out = {}
    for key in {k.split("_")[0] for k in d["blocks"]}:
        acc = b_half(d, key, blocks, h)
        if not acc: continue
        raw = Half({k: list(v[:5]) for k, v in acc.items()})
        L = raw.lineups; v = np.array([acc[x] for x in L])
        opp = {str(r["EntityId"]): r for r in d["opp_half"].get(f"{key}_{h}", {}).get("rows", [])}
        o = np.array([[opp.get("-".join(x), {}).get(c, 0) or 0 for c in ("FG3M", "FG3A", "FtPoints", "FTA")] for x in L], float)
        # opponent shooting comes by half: scale to this window's share of the lineup's defensive possessions in the half
        full = b_half(d, key, [b for b in range(30) if (b < 6) == (h == 0)], h)
        fdp = np.array([full.get(x, np.zeros(7))[1] for x in L]); share = np.where(fdp > 0, v[:, 1] / np.maximum(fdp, 1), 0)
        o = o * share[:, None]
        PT = {str(r["EntityId"]): r for r in d["player_half"].get(f"{key}_{h}", {}).get("rows", [])}
        rate = np.array([(PT.get(i, {}).get("FG3A", 0) or 0) / max(PT.get(i, {}).get("OffPoss", 0) or 0, 1) for i in raw.ids])
        skill = np.array([((PT.get(i, {}).get("FG3M", 0) or 0) + 200 * lg3) / ((PT.get(i, {}).get("FG3A", 0) or 0) + 200) for i in raw.ids])
        wr = raw.M * rate[None, :]; exp_sk = np.where(wr.sum(1) > 0, (wr @ skill) / np.maximum(wr.sum(1), 1e-9), lg3)
        pts = v[:, 2] + 0.5 * 3 * (v[:, 6] * exp_sk - v[:, 5])
        oppts = v[:, 3] + 0.5 * 3 * (o[:, 1] * lg3 - o[:, 0]) + 0.5 * (o[:, 3] * lgft - o[:, 2])
        adjH = Half({x: [v[n, 0], v[n, 1], pts[n], oppts[n], v[n, 4]] for n, x in enumerate(L)})
        R = {"onoff_raw": (raw, onoff(raw)), "v12": (raw, impact_v1(raw, "base", 0)), "onoff_adj": (adjH, onoff(adjH)), "v2": (adjH, V2(adjH))}
        out[key] = {m: (hh.ids, finish(season, key, hh, r, m), r, hh) for m, (hh, r) in R.items()}
        out[key]["v2_noprior"] = (adjH.ids, R["v2"][1] * adjH.poss / (adjH.poss + K), R["v2"][1], adjH)
    return out
def b_target(d, blocks):
    out = {}
    for key in {k.split("_")[0] for k in d["blocks"]}:
        acc = {}
        for b in blocks:
            for r in d["blocks"].get(f"{key}_{b:02d}", {}).get("rows", []):
                ids = tuple(str(r["EntityId"]).split("-"))
                if len(ids) != 5: continue
                a = acc.setdefault(ids, [0, 0, 0, 0, 0]); a[0] += r.get("OffPoss", 0) or 0; a[1] += r.get("DefPoss", 0) or 0; a[2] += r.get("Points", 0) or 0; a[3] += r.get("OpponentPoints", 0) or 0; a[4] += r.get("SecondsPlayed", 0) or 0
        if acc: out[key] = Half(acc)
    return out

# ---------- box rating per half (reference + quadrant test) ----------
def box_half(player_rows_by_team, raw_by_team):
    T = {}
    for t, rows in player_rows_by_team.items():
        h = raw_by_team.get(t)
        if h is None or not rows: continue
        T[t] = (rows, 100 * (h.pts.sum() / h.op.sum() - h.opp.sum() / h.dp.sum()), h.pts.sum() - h.opp.sum())
    B = box_ratings(T, LISTED); out = {}
    for t, h in raw_by_team.items():
        v = np.array([B.get((t, i), (0.0, 0))[0] for i in h.ids]); w = h.min
        out[t] = (h.ids, v - (w * v).sum() / max(w.sum(), 1e-9), h)
    return out

# ---------- per-season computation (cached) ----------
def pp_rows(season):
    fn = f"{H}/pp_{season}.json.gz" if season != "2026-27" else f"{H}/pp_2026-27_full.json.gz"
    d = json.load(gzip.open(fn, "rt"))
    if season == "2026-27":
        G = {g[0]: g[1] for g in json.load(open(f"{SITE}/2026-27_rs_games.json"))["games"]}
    else:
        G = {g["GameId"]: g["Date"] for g in json.load(gzip.open(f"{H}/ha_{season}.json.gz", "rt"))["games"]}
    st = dt.date.fromisoformat(min(G.values())); rows = []
    for r in d["rows"]:
        if r[0] not in G: continue
        days = (dt.date.fromisoformat(G[r[0]]) - st).days
        rows.append(r + [days // 14, pp.garbage(r[1], r[2], r[7]), days // 7])
    return rows, d
def season_pieces(group, season):
    f = f"{OUT}/{season}.pkl"
    if os.path.exists(f): return pickle.load(open(f, "rb"))
    P = {"season": season, "group": group}
    if group in ("A", "C"):
        rows, d = pp_rows(season); P["built"] = d["ok"]; P["not_built"] = len(d["fails"])
        # rows: [..., 11]=block, [12]=garbage, [13]=week ; pp helpers expect garbage flag last, so pass a view
        V = lambda rs: [r[:11] + [r[11], r[12]] for r in rs]
        if group == "A":
            A_ = [r for r in rows if r[11] < 6]; B_ = [r for r in rows if r[11] >= 6]
            P["T1_rate"] = rate_pp(season, V(A_)); P["T1_target"] = pp.raw_target(V(B_), False)
            P["T3_even"] = rate_pp(season, V([r for r in rows if r[11] % 2 == 0])); P["T3_odd"] = rate_pp(season, V([r for r in rows if r[11] % 2 == 1]))
            P["full"] = rate_pp(season, V(rows))
            ha = json.load(gzip.open(f"{H}/ha_{season}.json.gz", "rt"))
            for hh, src in ((0, A_), (1, B_)):
                raw = pp.raw_target(V(src), False)
                pr = {k.split("_")[0]: v["rows"] for k, v in ha["player_half"].items() if k.endswith(f"_{hh}")}
                P[f"box_{hh}"] = box_half(pr, raw); P[f"raw_{hh}"] = raw
            P["T1_rate_B"] = rate_pp(season, V(B_))
        weeks = sorted({r[13] for r in rows}); P["T2"] = []
        for n in weeks:
            if n < 4: continue
            win = [r for r in rows if r[13] < n]; tgt = [r for r in rows if r[13] == n]
            if not tgt: continue
            P["T2"].append((n, rate_pp(season, V(win)), pp.raw_target(V(tgt), False)))
            print(" ", season, "week", n, flush=True)
    else:
        d = b_load(season); nb = max(int(k.split("_")[1]) for k in d["blocks"]) + 1
        first = list(range(0, 6)); second = list(range(6, nb))
        P["T1_rate"] = b_rate(season, d, 0, first); P["T1_target"] = b_target(d, second)
        P["T1_rate_B"] = b_rate(season, d, 1, second)
        for hh, bl in ((0, first), (1, second)):
            raw = b_target(d, bl); pr = {k.split("_")[0]: v["rows"] for k, v in d["player_half"].items() if k.endswith(f"_{hh}")}
            P[f"box_{hh}"] = box_half(pr, raw); P[f"raw_{hh}"] = raw
        P["full"] = None
    pickle.dump(P, open(f, "wb")); print("cached", season, flush=True)
    return P

if __name__ == "__main__":
    which = sys.argv[1:] or ["A", "B", "C"]
    for g in which:
        for s in GROUPS[g]: season_pieces(g, s)
    print("ALL PIECES DONE")
