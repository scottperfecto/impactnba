"""WOWY Viewer shrinkage test (plan signed off and frozen Dec 14, 2026: Claude Doc "WOWY Viewer: shrinkage test plan").

  python3 research/wowy/shrink_test.py --raw <dir with <season>.json.gz from wowy_build.py>
        --games <dir with <season>_rs_games.json> --pp <dir with pp_<season>.json.gz> --summaries data/v3/summary
        --out research/wowy/results

Tuning seasons 2021-22 to 2023-24 pick one cushion K per stat; held-out seasons 2024-25 and 2025-26 check it.
Split halves: alternating two-week blocks by game date. Pairs: player B with teammate A on vs off, both directions,
at least 100 possessions on each side in both halves; each pair weighted by its harmonic-mean possessions.
"""
import sys, os, json, gzip, argparse, collections, datetime
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts", "v3"))
import wowy_adjust
from build import load_summary, prev

TUNE = ["2021-22", "2022-23", "2023-24"]; HOLD = ["2024-25", "2025-26"]
GRID = [0, 25, 50, 100, 200, 400, 800, 1600, 3200]
MIN_POSS = 100; BOOT = 2000; SEED = 20261214
Z = ("AtRim", "ShortMidRange", "LongMidRange", "Corner3", "Arc3")
ZN = ("rim", "paint", "mid", "corner3", "above3")

# base columns accumulated per player-entry
COLS = ["offp", "defp", "orebch", "drebch", "pts", "fga", "fgm", "fg3a", "fg3m", "fta", "ftm", "ast", "tov", "stl", "blk",
        "oreb", "dreb", "pf", "pfd", "astd"] + [f"{z}_a" for z in ZN] + [f"{z}_m" for z in ZN] + \
       ["t_offp", "t_defp", "t_ptsf", "t_ptsa", "t_actf", "t_acta", "t_projf", "t_proja"]
C = {k: i for i, k in enumerate(COLS)}


def base(lo, c):
    v = np.zeros(len(COLS))
    v[C["offp"]] = lo.get("OffPoss", 0); v[C["defp"]] = lo.get("DefPoss", 0)
    v[C["orebch"]] = sum(x for k, x in lo.items() if k.endswith("OffReboundOpportunities") and not k.startswith("SecondChance"))
    v[C["drebch"]] = sum(x for k, x in lo.items() if k.endswith("DefReboundOpportunities") and not k.startswith("SecondChance"))
    g = c.get
    for i, z in enumerate(Z):
        m = g("Assisted" + z, 0) + g("Unassisted" + z, 0); a = m + g("Missed" + z, 0) + g(z + "Blocked", 0)
        v[C[f"{ZN[i]}_a"]] = a; v[C[f"{ZN[i]}_m"]] = m
        v[C["fga"]] += a; v[C["fgm"]] += m; v[C["astd"]] += g("Assisted" + z, 0)
        if i >= 3: v[C["fg3a"]] += a; v[C["fg3m"]] += m
    v[C["ftm"]] = g("FtsMade", 0) + g("TechFtsMade", 0); v[C["fta"]] = v[C["ftm"]] + g("FtsMissed", 0) + g("TechFtsMissed", 0)
    v[C["pts"]] = 2 * v[C["fgm"]] + v[C["fg3m"]] + v[C["ftm"]]
    v[C["ast"]] = sum(g(z + "Assists", 0) for z in Z)
    v[C["tov"]] = g("BadPassTurnovers", 0) + g("LostBallTurnovers", 0) + g("DeadBallTurnovers", 0)
    v[C["stl"]] = g("BadPassSteals", 0) + g("LostBallSteals", 0)
    v[C["blk"]] = sum(g("Blocked" + z, 0) for z in Z)
    v[C["oreb"]] = sum(x for k, x in c.items() if k.endswith("OffRebounds") and not k.startswith("SecondChance"))
    v[C["dreb"]] = sum(x for k, x in c.items() if k.endswith("DefRebounds") and not k.startswith("SecondChance"))
    v[C["pf"]] = sum(x for k, x in c.items() if k.endswith(" Fouls") and k not in ("Double Fouls",) and "Technical" not in k)
    v[C["pfd"]] = sum(x for k, x in c.items() if k.endswith(" Fouls Drawn") and k not in ("Double Fouls Drawn",))
    return v

# stat: (count fn, chances fn, kind) on an accumulated vector x. kind "p" = share/percentage, "r" = rate per chance
S = {
    "pts_per100": (lambda x: x[C["pts"]], lambda x: x[C["offp"]], "r"),
    "usage_per100": (lambda x: x[C["fga"]] + 0.44 * x[C["fta"]] + x[C["tov"]], lambda x: x[C["offp"]], "r"),
    "ts_pct": (lambda x: x[C["pts"]] / 2, lambda x: x[C["fga"]] + 0.44 * x[C["fta"]], "p"),
    "efg_pct": (lambda x: x[C["fgm"]] + 0.5 * x[C["fg3m"]], lambda x: x[C["fga"]], "p"),
    "fg3_pct": (lambda x: x[C["fg3m"]], lambda x: x[C["fg3a"]], "p"),
    "ft_pct": (lambda x: x[C["ftm"]], lambda x: x[C["fta"]], "p"),
    "ft_rate": (lambda x: x[C["fta"]], lambda x: x[C["fga"]], "r"),
    "fg3a_share": (lambda x: x[C["fg3a"]], lambda x: x[C["fga"]], "p"),
    "assisted_share": (lambda x: x[C["astd"]], lambda x: x[C["fgm"]], "p"),
    "ast_per100": (lambda x: x[C["ast"]], lambda x: x[C["offp"]], "r"),
    "tov_per100": (lambda x: x[C["tov"]], lambda x: x[C["offp"]], "r"),
    "tov_pct": (lambda x: x[C["tov"]], lambda x: x[C["fga"]] + 0.44 * x[C["fta"]] + x[C["tov"]], "p"),
    "oreb_pct": (lambda x: x[C["oreb"]], lambda x: x[C["orebch"]], "p"),
    "dreb_pct": (lambda x: x[C["dreb"]], lambda x: x[C["drebch"]], "p"),
    "stl_per100": (lambda x: x[C["stl"]], lambda x: x[C["defp"]], "r"),
    "blk_per100": (lambda x: x[C["blk"]], lambda x: x[C["defp"]], "r"),
    "pf_per100": (lambda x: x[C["pf"]], lambda x: x[C["defp"]], "r"),
    "fouls_drawn_per100": (lambda x: x[C["pfd"]], lambda x: x[C["offp"]], "r"),
    "on_ortg_raw": (lambda x: x[C["t_ptsf"]], lambda x: x[C["t_offp"]], "r"),
    "on_drtg_raw": (lambda x: x[C["t_ptsa"]], lambda x: x[C["t_defp"]], "r"),
}
for i, z in enumerate(ZN):
    S[f"{z}_share"] = ((lambda j: lambda x: x[C[f"{ZN[j]}_a"]])(i), lambda x: x[C["fga"]], "p")
    S[f"{z}_fg_pct"] = ((lambda j: lambda x: x[C[f"{ZN[j]}_m"]])(i), (lambda j: lambda x: x[C[f"{ZN[j]}_a"]])(i), "p")
PAIR = "pair_actual_net"          # League View's default sort


def halves(games_file):
    G = json.load(open(games_file))["games"]
    d0 = min(datetime.date.fromisoformat(g[1]) for g in G)
    return {g[0]: ((datetime.date.fromisoformat(g[1]) - d0).days // 14) % 2 for g in G}


def season_data(season, a):
    """per half: tot[(team, B)] and on[(team, B, A)] accumulated base vectors"""
    H = halves(f"{a.games}/{season}_rs_games.json")
    R = json.load(gzip.open(f"{a.raw}/{season}.json.gz", "rt"))
    P = json.load(gzip.open(f"{a.pp}/pp_{season}.json.gz", "rt")); rows = P["rows"] if isinstance(P, dict) else P
    out_dir = os.path.dirname(os.path.abspath(a.summaries))
    priors = [load_summary(out_dir, prev(season, k)) for k in (1, 2, 3)]
    adj = {}
    for h in (0, 1):     # IMPACT adjustments fit within each half, as in the IMPACT test
        adj.update(wowy_adjust.entries([r for r in rows if H.get(r[0]) == h], priors))
    tot = [collections.defaultdict(lambda: np.zeros(len(COLS))) for _ in range(2)]
    on = [collections.defaultdict(lambda: np.zeros(len(COLS))) for _ in range(2)]
    for gid, E in R["games"].items():
        if gid not in H: continue
        h = H[gid]
        for per, t, lu, lo, pl, vs in E:
            ids = lu.split("-")
            if len(ids) != 5: continue
            ad = adj.get(f"{gid}|{per}|{t}|{lu}")
            for b in ids:
                v = base(lo, pl.get(b, {}))
                if ad: v[C["t_offp"]:] = ad
                tot[h][(t, b)] += v
                for x in ids:
                    if x != b: on[h][(t, b, x)] += v
    return tot, on


def pairs(season, a):
    """records per eligible pair: for each half, on and off vectors plus the player's whole-half vector"""
    tot, on = season_data(season, a); recs = []
    for key in set(on[0]) & set(on[1]):
        t, b, x = key; ok = True; d = []
        for h in (0, 1):
            vo = on[h][key]; vt = tot[h][(t, b)]; vf = vt - vo
            po, pf = (vo[C["offp"]] + vo[C["defp"]]) / 2, (vf[C["offp"]] + vf[C["defp"]]) / 2
            if po < MIN_POSS or pf < MIN_POSS: ok = False; break
            d.append((vo, vf, vt, po, pf))
        if ok:
            w = np.mean([2 / (1 / dd[3] + 1 / dd[4]) for dd in d])
            recs.append({"season": season, "team": t, "b": b, "a": x, "w": w, "h": d})
    return recs


def stat_change(rec, h, stat, K):
    vo, vf, vt, po, pf = rec["h"][h]
    if stat == PAIR:
        def net(v):
            if v[C["t_offp"]] <= 0 or v[C["t_defp"]] <= 0: return None
            return 100 * v[C["t_actf"]] / v[C["t_offp"]] - 100 * v[C["t_acta"]] / v[C["t_defp"]]
        n1, n2 = net(vo), net(vf)
        if n1 is None or n2 is None: return None
        n = min(po, pf); raw = n1 - n2
        se = 115 * np.sqrt(1 / vo[C["t_offp"]] + 1 / vo[C["t_defp"]] + 1 / vf[C["t_offp"]] + 1 / vf[C["t_defp"]])
        f = n / (n + K) if K else 1.0
        return raw * f, raw, se * f
    cnt, ch, kind = S[stat]
    co, no, cf, nf, ct, nt = cnt(vo), ch(vo), cnt(vf), ch(vf), cnt(vt), ch(vt)
    if no <= 0 or nf <= 0 or nt <= 0: return None
    p = ct / nt
    so, sf = (co + K * p) / (no + K), (cf + K * p) / (nf + K)
    var = p * (1 - p) if kind == "p" else max(p, 1e-9)
    se = np.sqrt(var / no * (no / (no + K)) ** 2 + var / nf * (nf / (nf + K)) ** 2)
    return so - sf, co / no - cf / nf, se


def errors(recs, stat, K):
    """weighted squared errors of half-h shrunk change vs the other half's raw change, both ways round"""
    out = []
    for r in recs:
        for h in (0, 1):
            x = stat_change(r, h, stat, K); y = stat_change(r, 1 - h, stat, 0)
            if x is None or y is None: continue
            out.append((r["season"] + str(r["team"]), r["w"], (x[0] - y[1]) ** 2, x[0], y[1], x[2]))
    return out


def wcorr(x, y, w):
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    return float(np.sum(w * (x - mx) * (y - my)) / np.sqrt(np.sum(w * (x - mx) ** 2) * np.sum(w * (y - my) ** 2)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("raw", "games", "pp", "summaries", "out"): ap.add_argument("--" + k, required=True)
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); rng = np.random.default_rng(SEED)
    data = {}
    import pickle
    for s in TUNE + HOLD:
        cache = f"{a.out}/.pairs_{s}.pkl"     # working cache, not published
        if os.path.exists(cache): data[s] = pickle.load(open(cache, "rb"))
        else: data[s] = pairs(s, a); pickle.dump(data[s], open(cache, "wb"))
        print(s, "eligible pairs", len(data[s]), flush=True)
    tune = [r for s in TUNE for r in data[s]]; hold = [r for s in HOLD for r in data[s]]
    report = {"frozen_plan": "Claude Doc 'WOWY Viewer: shrinkage test plan', signed off Dec 14, 2026",
              "pairs": {s: len(data[s]) for s in data}, "stats": {}}
    for stat in [PAIR] + list(S):
        tune_err = {}
        for K in GRID:
            E = errors(tune, stat, K); tune_err[K] = sum(w * e for _, w, e, *_ in E) / max(1e-9, sum(w for _, w, *_ in E))
        best = min(GRID, key=lambda K: (round(tune_err[K], 12), K))
        E0, EK = errors(hold, stat, 0), errors(hold, stat, best)
        cl = sorted({c for c, *_ in EK}); ix = {c: i for i, c in enumerate(cl)}
        s0, sk, sw = np.zeros(len(cl)), np.zeros(len(cl)), np.zeros(len(cl))
        for (c, w, e, *_), (_, _, e0, *_) in zip(EK, E0): s0[ix[c]] += w * e0; sk[ix[c]] += w * e; sw[ix[c]] += w
        imp = (s0.sum() - sk.sum()) / sw.sum()
        bs = []
        for _ in range(BOOT):
            j = rng.integers(0, len(cl), len(cl)); bs.append((s0[j].sum() - sk[j].sum()) / sw[j].sum())
        lo, hi = np.percentile(bs, [5, 95])
        x = np.array([v[3] for v in EK]); y = np.array([v[4] for v in EK]); w = np.array([v[1] for v in EK]); se = np.array([v[5] for v in EK])
        r = wcorr(x, y, w)
        z = np.abs(x) / np.maximum(se, 1e-12); lab = np.where(z >= 2, "likely real", np.where(z >= 1, "maybe", "too early"))
        keep = {L: {"n": int((lab == L).sum()), "sign_kept": round(float(np.mean(np.sign(x[lab == L]) == np.sign(y[lab == L]))), 3) if (lab == L).any() else None} for L in ("likely real", "maybe", "too early")}
        res = {"K": best, "tune_err": {str(k): round(v, 8) for k, v in tune_err.items()},
               "hold_improvement": round(float(imp), 8), "hold_interval90": [round(float(lo), 8), round(float(hi), 8)],
               "pass": bool(lo > 0), "hold_corr": round(r, 3), "noisy": bool(r < 0.05), "labels": keep, "n_hold": len(EK)}
        report["stats"][stat] = res
        print(f"{stat:22s} K={best:5d} pass={res['pass']!s:5s} corr={r:.3f} imp={imp:.3g} [{lo:.3g}, {hi:.3g}] likely={keep['likely real']}", flush=True)
    json.dump(report, open(f"{a.out}/shrink_test.json", "w"), indent=1)
