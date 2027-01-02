"""Daily WOWY Viewer files for a season, built from the per-game files (wowy_build.py) and the v3.0 possessions.

  python3 scripts/v3/wowy_daily.py --season 2026-27 --data /tmp/out --test research/wowy/results/shrink_test.json

Reads  <data>/<season>_rs_games.json, <data>/<season>_rs.json (names), <data>/v3/pp/pp_<season>.json.gz,
       <data>/v3/summary/ (history), <data>/v3/wowy/<season>/g/*.json
Writes <data>/v3/wowy/<season>/
  meta.json        teams, each team's games [gid, date, opponent, home], player names, stat columns, the shrinkage test's
                   cushion and status per stat, the minimum possessions
  adj/<TEAM>.json  raw and IMPACT-adjusted points per "gid|period|lineup" (refit daily as games are added); "gt" holds
                   the garbage-time part
  days.json        league totals through each date (cols in the file), all possessions and without garbage time, for
                   the league-average rows on /spurs
  league_sq.json   NBA shot quality vectors (wowy_stats.SQ) for the same keys as league.json, for the pair cards (raw)
  league.json      League View: each player's season vector per team ("TEAM|pid") and each pair's vector with the
                   teammate on ("TEAM|B|A"), for pairs with 100+ possessions both with and without; off = season - on
Vectors use the columns in wowy_stats.py.
(Dec 14, 2026: first version. Dec 21, 2026: days.json, garbage time in adj. Jan 1, 2027: NBA shot quality columns
from <data>/v3/wowy/<season>/sq/, raw, for the pair cards.)
"""
import sys, os, json, gzip, glob, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import wowy_adjust, wowy_stats as W
from build import load_summary, prev

MIN_POSS = 100

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--season", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--test", required=True, nargs="+", help="shrinkage test results (later files add stats)")
    ap.add_argument("--games", help="games list, if not <data>/<season>_rs_games.json (past seasons)")
    ap.add_argument("--pp", help="possession rows, if not <data>/v3/pp/pp_<season>.json.gz (past seasons)")
    a = ap.parse_args()
    s, D = a.season, a.data; out = f"{D}/v3/wowy/{s}"
    G = json.load(open(a.games or f"{D}/{s}_rs_games.json"))["games"]; S = json.load(open(f"{D}/{s}_rs.json"))
    names = {str(pid): p[0] for t in S["teams"] for pid, p in t["players"].items()}
    P = json.load(gzip.open(a.pp or f"{D}/v3/pp/pp_{s}.json.gz", "rt")); rows = P["rows"] if isinstance(P, dict) else P
    priors = [load_summary(f"{D}/v3", prev(s, k)) for k in (1, 2, 3)]
    gtc = {}
    for g in G:
        f = f"{out}/g/{g[0]}.json"
        if os.path.exists(f):
            c = json.load(open(f)).get("gtc")
            if c is not None: gtc[g[0]] = c
    adj, adj_gt = wowy_adjust.entries(rows, priors, gtc)
    T = {}
    for f in a.test: T.update(json.load(open(f))["stats"])

    abbr, games = {}, collections.defaultdict(list)
    tot = collections.defaultdict(lambda: np.zeros(len(W.COLS))); on = collections.defaultdict(lambda: np.zeros(len(W.COLS)))
    adj_out = collections.defaultdict(dict)
    gt_out = collections.defaultdict(dict)
    for k, v in adj_gt.items(): g_, per_, t_, lu_ = k.split("|"); gt_out[int(t_)][f"{g_}|{per_}|{lu_}"] = v
    gp, gon, gmix = collections.Counter(), collections.Counter(), collections.Counter()
    DC = ["pts", "offp", "fga", "fta", "tov", "oreb", "orebch"]; days = {}; run = [np.zeros(len(DC)), np.zeros(len(DC))]
    def totals(entries):
        z = np.zeros(len(DC))
        for per, t, lu, lo, pl, vs in entries:
            m = collections.Counter()
            for c in pl.values(): m.update(c)
            z += W.base(lo, m)[[W.C[k] for k in DC]]
        return z
    for g in sorted(G, key=lambda g: g[1]):
        f = f"{out}/g/{g[0]}.json"
        if not os.path.exists(f): continue
        F = json.load(open(f)); E = F["e"]; z = totals(E)
        sqf = f"{out}/sq/{g[0]}.json"; SQ = {}
        if os.path.exists(sqf):          # NBA shot quality for this game's lineups (sq_rows.py), same keys as E
            for per_, t_, lu_, qpl, qvs in json.load(open(sqf))["e"]:
                qt = collections.Counter()
                for c in qpl.values(): qt.update(c)
                SQ[(per_, t_, lu_)] = (qpl, qt, qvs)
        run[0] = run[0] + z; run[1] = run[1] + z - totals(F.get("gt", []))
        days[g[1]] = [[round(float(x), 1) for x in r_] for r_ in run]
        tids = sorted({e[1] for e in E})
        if len(tids) != 2: continue
        # team id -> abbreviation, from the boxscore pairing of the two teams in this game
        U, I = collections.defaultdict(set), {}
        for e in E:
            per, t, lu, lo, pl, vs = e
            ids_ = lu.split("-")
            if len(ids_) == 5 and lo.get("OffPoss", 0) + lo.get("DefPoss", 0) > 0:
                for b in ids_:
                    U[(t, b)] |= set(ids_); I[(t, b)] = I[(t, b)] & set(ids_) if (t, b) in I else set(ids_)
            ad = adj.get(f"{g[0]}|{per}|{t}|{lu}")
            if ad: adj_out[t][f"{g[0]}|{per}|{lu}"] = ad
            ids = lu.split("-")
            if len(ids) != 5: continue
            merged = collections.Counter()
            for c in pl.values(): merged.update(c)
            tvec = W.base(lo, merged)          # the whole team's counts in this entry, for USG%
            q = SQ.get((per, t, lu))
            for b in ids:
                v = W.base(lo, pl.get(b, {}))
                if q: W.sq_add(v, q[0].get(b, {}), q[1], q[2])
                if ad: v[W.ADJ] = ad
                v[W.C["t_fga"]], v[W.C["t_fta"]], v[W.C["t_tov"]] = tvec[W.C["fga"]], tvec[W.C["fta"]], tvec[W.C["tov"]]
                tot[(t, b)] += v
                for x in ids:
                    if x != b: on[(t, b, x)] += v
        for t in tids: games[t].append(g)
        for (t, b), u in U.items():          # games each pair played together, and games he played without the teammate
            gp[(t, b)] += 1
            for x in u - {b}: gon[(t, b, x)] += 1
            for x in u - I[(t, b)]: gmix[(t, b, x)] += 1
    for t, gl in games.items():
        common = None
        for g in gl: common = {g[2], g[3]} if common is None else common & {g[2], g[3]}
        abbr[t] = sorted(common)[0] if common and len(common) == 1 else str(t)

    os.makedirs(f"{out}/adj", exist_ok=True)
    for t, A in adj_out.items():
        json.dump({"team": abbr[t], "cols": wowy_adjust.COLS, "e": A, "gt": gt_out[t]}, open(f"{out}/adj/{abbr[t]}.json", "w"), separators=(",", ":"))
    json.dump({"cols": DC, "days": days}, open(f"{out}/days.json", "w"), separators=(",", ":"))
    status = {k: ("noisy" if v["noisy"] else "weak" if v["hold_corr"] < 0.10 else "signal") for k, v in T.items()}
    meta = {"season": s, "cols": W.COLS, "min_poss": MIN_POSS,
            "test": {k: {"K": v["K"], "status": status[k], "corr": v["hold_corr"]} for k, v in T.items()},
            "teams": {abbr[t]: {"id": t, "games": [[g[0], g[1], g[3] if g[2] == abbr[t] else g[2], int(g[3] == abbr[t])] for g in gl]}
                      for t, gl in games.items()},
            "players": {pid: names.get(pid, pid) for (t, pid) in tot}}
    json.dump(meta, open(f"{out}/meta.json", "w"), separators=(",", ":"))
    NB = len(W.COLS) - len(W.SQ)          # league.json keeps the tested columns; shot quality goes to league_sq.json,
    r = lambda v: [round(float(x), 2) for x in v[:NB]]    # loaded only when a pair card opens (keeps League View's first load small)
    rq = lambda v: [round(float(x), 2) for x in v[NB:]]
    poss = lambda v: (v[W.C["offp"]] + v[W.C["defp"]]) / 2
    league = {"season": s, "cols": W.COLS[:NB], "tot": {f"{abbr[t]}|{b}": r(v) for (t, b), v in tot.items()}, "on": {}, "g": {}}
    lsq = {"season": s, "cols": W.SQ, "tot": {f"{abbr[t]}|{b}": rq(v) for (t, b), v in tot.items() if v[NB]}, "on": {}}
    for (t, b, x), v in on.items():
        if poss(v) >= MIN_POSS and poss(tot[(t, b)] - v) >= MIN_POSS:
            k = f"{abbr[t]}|{b}|{x}"; league["on"][k] = r(v)
            if v[NB] or tot[(t, b)][NB]: lsq["on"][k] = rq(v)
            # games with the teammate on at some point; games with some time without him (he missed it, or sat)
            league["g"][k] = [gon[(t, b, x)], gp[(t, b)] - gon[(t, b, x)] + gmix[(t, b, x)]]
    json.dump(league, open(f"{out}/league.json", "w"), separators=(",", ":"))
    if lsq["tot"]: json.dump(lsq, open(f"{out}/league_sq.json", "w"), separators=(",", ":"))
    n = len(glob.glob(f"{out}/g/*.json"))
    print(s, "games", n, "teams", len(games), "players", len(tot), "League View pairs", len(league["on"]),
          "league.json KB", os.path.getsize(f"{out}/league.json") // 1024)
